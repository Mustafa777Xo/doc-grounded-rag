"""Assemble and validate an answer to one successful retrieval result."""

import re
import sys
import time
from collections.abc import Callable
from functools import partial
from typing import Literal

from pydantic import BaseModel, Field

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import (
    AnswerWithCitations,
    PackedContext,
    RetrievalResult,
)
from doc_grounded_rag.contracts.generation import ModelReply
from doc_grounded_rag.eval.faithfulness_checks import Faithfulness, check_claims
from doc_grounded_rag.generate import (
    AnswerStyle,
    CompletionProvider,
    InvalidModelReply,
    LocalChatProvider,
    build_grounded_prompt,
    generate_reply,
    pack_context,
)
from doc_grounded_rag.generate.citation_mapper import map_citations
from doc_grounded_rag.generate.context_packer import TokenOffsets
from doc_grounded_rag.generate.local_tokenizer import token_offsets
from doc_grounded_rag.generate.quote_selection import (
    clarify_contrasting_rules,
    select_responsive_quote,
)
from doc_grounded_rag.logging import current_run_id, get_logger, run_scope


class AnswerReport(BaseModel):
    run_id: str = Field(default_factory=current_run_id)
    schema_version: Literal["answer_run.v1"] = "answer_run.v1"
    query_id: str
    question: str
    model: str
    answer: AnswerWithCitations
    context: PackedContext | None = None
    faithfulness: Faithfulness | None = None
    proposed_reply: ModelReply | None = None
    focused_quote_used: bool = False
    reason: str | None = None
    error_stage: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: float = 0

    @property
    def failed(self) -> bool:
        return self.answer.status == "generation_error"

    @classmethod
    def failure(
        cls, query_id: str, question: str, model: str, stage: str, exc: Exception
    ) -> "AnswerReport":
        return cls(
            query_id=query_id,
            question=question,
            model=model,
            error_stage=stage,
            reason=type(exc).__name__,
            answer=AnswerWithCitations(
                status="generation_error", answer_text=str(exc), claims=(), citations=()
            ),
        )

    def to_dict(self) -> dict[str, object]:
        return {
            **self.model_dump(mode="json"),
            "citation_count": len(self.answer.citations),
            "abstained": self.answer.status == "insufficient_evidence",
        }


@run_scope()
def answer_retrieval(
    result: RetrievalResult,
    settings: Settings,
    *,
    provider: CompletionProvider | None = None,
    offsets: TokenOffsets | None = None,
    style: AnswerStyle = AnswerStyle.CONCISE,
    on_reply: Callable[[str], None] | None = None,
    replay_seed: int | None = None,
) -> AnswerReport:
    started = time.perf_counter()
    context = None
    checks = None
    reply = None
    focused_quote_used = False
    clarification = None
    inputs = outputs = None

    def usage(prompt_tokens: int, completion_tokens: int) -> None:
        nonlocal inputs, outputs
        inputs = (inputs or 0) + prompt_tokens
        outputs = (outputs or 0) + completion_tokens

    question = result.query.original_text
    query_id = result.query.query_id
    stage = "context_packing"
    try:
        context = pack_context(
            result.candidates,
            max_segments=settings.final_result_count,
            token_budget=settings.generation_evidence_tokens,
            token_offsets=offsets
            or partial(token_offsets, port=settings.generation_port),
        )
        reason = "empty_context"
        if context.segments:
            stage = "generation"
            prompt = build_grounded_prompt(result.query, context, style=style)
            client = provider or LocalChatProvider(
                settings.generation_model,
                settings.generation_port,
                settings.generation_max_tokens,
                on_usage=usage,
                json_output=True,
                on_reply=on_reply,
                replay_seed=replay_seed,
                timeout_seconds=settings.generation_timeout_seconds,
            )
            reply = generate_reply(prompt, client)
            stage = "citation_mapping"
            answer = map_citations(reply, context)
            stage = "faithfulness"
            evidence = {s.citation.citation_id: s.text for s in context.segments}
            checks = check_claims(
                ((c.text, c.citation_ids) for c in answer.claims),
                evidence,
            )
            reason = (
                "unsupported_claim"
                if checks.flagged_claims
                else "model_abstained"
                if answer.status == "insufficient_evidence"
                else ""
            )
            if reason == "model_abstained":
                # An unspecified referent needs the user's subject before a
                # single-passage retry could distinguish competing policies.
                match = re.fullmatch(
                    r"\s*(?:what|when|where|who)\s+(?:is|was)\s+the\s+([^\W\d_]+)\s*\??\s*",
                    question,
                    re.I,
                )
                if match:
                    clarification = f"Which {match[1].lower()} do you mean?"
                    reason = "clarification_needed"
            lead = context.segments[0]
            if (
                isinstance(client, LocalChatProvider)
                and style == AnswerStyle.CONCISE
                and clarification is None
                and (
                    reason
                    or lead.citation.citation_id
                    not in {c.citation_id for c in answer.citations}
                )
            ):
                stage = "generation"
                selected = select_responsive_quote(client, question, lead)
                if selected:
                    replacement = map_citations(selected, context)
                    verified = check_claims(
                        ((c.text, c.citation_ids) for c in replacement.claims), evidence
                    )
                    if not verified.flagged_claims:
                        reply, answer, checks = selected, replacement, verified
                        reason = ""
                        focused_quote_used = True
            if (
                not reason
                and isinstance(client, LocalChatProvider)
                and style == AnswerStyle.CONCISE
            ):
                stage = "generation"
                clarification = clarify_contrasting_rules(
                    client, question, answer, context
                )
                if clarification:
                    reason = "clarification_needed"
        if reason:
            get_logger(
                name="doc_grounded_rag.answer",
                level=settings.log_level,
                stream=sys.stderr,
            ).info(
                "Abstained: %s",
                reason,
                extra={
                    "stage": "guardrails",
                    "event": "abstention",
                    "query_id": query_id,
                },
            )
            answer = AnswerWithCitations(
                status="insufficient_evidence",
                answer_text=clarification
                or (
                    (
                        "The generated claims could not be verified "
                        "against their passages."
                        if reason == "unsupported_claim"
                        else "The passages do not establish an answer."
                    )
                    + " Try naming the policy or asking about one condition."
                ),
                claims=(),
                citations=(),
            )
        report = AnswerReport(
            query_id=query_id,
            question=question,
            model=settings.generation_model,
            answer=answer,
            reason=reason or None,
        )
    except Exception as exc:
        if isinstance(exc, InvalidModelReply):
            stage = "reply_validation"
        report = AnswerReport.failure(
            query_id, question, settings.generation_model, stage, exc
        )
    report.context = context
    report.proposed_reply = reply
    report.focused_quote_used = focused_quote_used
    report.faithfulness = checks
    report.input_tokens = inputs
    report.output_tokens = outputs
    report.latency_ms = (time.perf_counter() - started) * 1000
    get_logger(
        name="doc_grounded_rag.answer", level=settings.log_level, stream=sys.stderr
    ).info(
        "Answer finished",
        extra={
            "event": "answer_complete",
            "stage": report.error_stage or "generation",
            "query_id": query_id,
            "outcome": report.answer.status,
            "profile": settings.profile,
            "duration_ms": report.latency_ms,
        },
    )
    return report
