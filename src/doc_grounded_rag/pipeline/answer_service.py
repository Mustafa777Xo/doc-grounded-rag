"""Assemble and validate an answer to one successful retrieval result."""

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
from doc_grounded_rag.contracts.answer import Claim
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
    supporting_quotes,
)
from doc_grounded_rag.generate.subject_check import mismatched_scope
from doc_grounded_rag.logging import current_run_id, get_logger, run_scope


class AnswerReport(BaseModel):
    run_id: str = Field(default_factory=current_run_id)
    schema_version: Literal["answer_run.v2"] = "answer_run.v2"
    query_id: str
    question: str
    model: str
    answer: AnswerWithCitations
    context: PackedContext | None = None
    faithfulness: Faithfulness | None = None
    proposed_reply: ModelReply | None = None
    reason: str | None = None
    # A warning to show beside a published answer. The answer itself is unchanged.
    caution: str | None = None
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


def _withheld(message: str) -> AnswerWithCitations:
    return AnswerWithCitations(
        status="insufficient_evidence", answer_text=message, claims=(), citations=()
    )


_NO_ANSWER = (
    "The passages do not establish an answer. "
    "Try naming the policy or asking about one condition."
)


def _resolve(
    reply: ModelReply,
    question: str,
    quotes: tuple[Claim, ...],
    context: PackedContext,
) -> tuple[AnswerWithCitations, str | None, Faithfulness | None]:
    """Publish exact quotes for a reply, or withhold it with a reason."""
    if reply.result == "missing":
        return _withheld(_NO_ANSWER), "model_abstained", None
    if reply.result == "ambiguous":
        # The length limit can cut the model's question short.
        complete = reply.clarify.endswith("?")
        message = reply.clarify if complete else "Which case do you mean?"
        return _withheld(message), "clarification_needed", None
    claims = supporting_quotes(reply, question, quotes)
    checks = check_claims(
        ((c.text, c.citation_ids) for c in claims),
        {s.citation.citation_id: s.text for s in context.segments},
    )
    if not claims or checks.flagged_claims:
        message = (
            "The answer could not be verified against the passages. "
            "Try naming the policy or asking about one condition."
        )
        return _withheld(message), "unsupported_claim", checks
    return map_citations(claims, context), None, checks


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
    caution = None
    inputs = outputs = None

    def usage(prompt_tokens: int, completion_tokens: int) -> None:
        nonlocal inputs, outputs
        inputs = (inputs or 0) + prompt_tokens
        outputs = (outputs or 0) + completion_tokens

    question = result.query.original_text
    query_id = result.query.query_id
    logger = get_logger(
        name="doc_grounded_rag.answer", level=settings.log_level, stream=sys.stderr
    )
    stage = "context_packing"
    try:
        context = pack_context(
            result.candidates,
            max_segments=settings.final_result_count,
            token_budget=settings.generation_evidence_tokens,
            token_offsets=offsets
            or partial(token_offsets, port=settings.generation_port),
        )
        prompt = build_grounded_prompt(result.query, context, style=style)
        answer = _withheld(_NO_ANSWER)
        reason: str | None = (
            "no_quotable_sentence" if context.segments else "empty_context"
        )
        if prompt.quotes:
            stage = "generation"
            client = provider or LocalChatProvider(
                settings.generation_model,
                settings.generation_port,
                settings.generation_max_tokens,
                on_usage=usage,
                on_reply=on_reply,
                replay_seed=replay_seed,
                timeout_seconds=settings.generation_timeout_seconds,
            )
            reply = generate_reply(prompt, client)
            answer, reason, checks = _resolve(reply, question, prompt.quotes, context)
            if (
                answer.grounded
                and isinstance(client, LocalChatProvider)
                and style == AnswerStyle.CONCISE
                and (
                    clarification := clarify_contrasting_rules(
                        client, question, answer, context
                    )
                )
            ):
                answer, reason = _withheld(clarification), "clarification_needed"
            if answer.grounded and (
                covers := mismatched_scope(client, question, answer, context)
            ):
                caution = (
                    "This may not answer your question. The quoted passage covers: "
                    f"{covers.rstrip('.')}."
                )
        if reason:
            logger.info(
                "Abstained: %s",
                reason,
                extra={
                    "stage": "guardrails",
                    "event": "abstention",
                    "query_id": query_id,
                },
            )
        report = AnswerReport(
            query_id=query_id,
            question=question,
            model=settings.generation_model,
            answer=answer,
            reason=reason,
            caution=caution,
        )
    except Exception as exc:
        if isinstance(exc, InvalidModelReply):
            stage = "reply_validation"
        report = AnswerReport.failure(
            query_id, question, settings.generation_model, stage, exc
        )
    report.context = context
    report.proposed_reply = reply
    report.faithfulness = checks
    report.input_tokens = inputs
    report.output_tokens = outputs
    report.latency_ms = (time.perf_counter() - started) * 1000
    logger.info(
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
