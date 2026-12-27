"""Rebuild a dataset from its committed policy PDF and authored questions.

Parses, normalizes and chunks the PDF exactly as CLI ingestion does, then
resolves the questions' page-and-quote labels against those chunks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from doc_grounded_rag.chunking import ChunkingPolicy, ChunkSplitter
from doc_grounded_rag.eval.fixture import label_queries, write_dataset
from doc_grounded_rag.ingest.normalize import TextNormalizer
from doc_grounded_rag.ingest.parser import PdfParser

FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures/evaluation"


@dataclass(frozen=True)
class Source:
    pdf: str
    sha256: str
    dataset_id: str
    corpus_id: str
    description: str
    label_provenance: str


SOURCES = {
    "doi_telework_v1": Source(
        pdf="doi-pb-25-01-telework-policy.pdf",
        sha256="f024bd743f46207b06b288e7de7084ee1df97aeba2bb100a9fef785bba3e99c9",
        dataset_id="doi-telework-queries.v1",
        corpus_id="doi-pb-25-01-telework.v1",
        description=(
            "U.S. Department of the Interior Personnel Bulletin 25-01 (Telework "
            "Policy), parsed from the committed public-domain PDF."
        ),
        label_provenance=(
            "Assistant-drafted from the extracted source text without retrieval "
            "or generation output; all 33 accepted by the owner on 2026-12-26 "
            "and frozen before any run."
        ),
    ),
    "irs_p526_v1": Source(
        pdf="irs-p526-charitable-contributions-2025.pdf",
        sha256="607011d9065a39b2fa3e08eda90c6313c581c2d4515f00fc23b0ae0a145435ae",
        dataset_id="irs-p526-queries.v2",
        corpus_id="irs-p526-2025.v1",
        description=(
            "IRS Publication 526 (2025), Charitable Contributions, parsed from "
            "the committed public-domain PDF."
        ),
        label_provenance=(
            "Assistant-drafted from the extracted source text before any "
            "retrieval or generation run, except p526-dev-33 to 39, which were "
            "added after the first runs, and 40 to 85, near-miss questions and "
            "controls added for #81. Development data, not owner-reviewed and "
            "not held-out evidence."
        ),
    ),
    "irs_p503_v1": Source(
        pdf="irs-p503-dependent-care-2025.pdf",
        sha256="3a00d0c1a1d6d3a88afdf418b79873f95f6d2de584c330ec67647139c09c5532",
        dataset_id="irs-p503-queries.v1",
        corpus_id="irs-p503-2025.v1",
        description=(
            "IRS Publication 503 (2025), Child and Dependent Care Expenses, parsed "
            "from the committed public-domain PDF."
        ),
        label_provenance=(
            "Assistant-drafted from the extracted source text and frozen before "
            "any retrieval or generation run on this document. Not owner-reviewed."
        ),
    ),
    "faa_ac107_v1": Source(
        pdf="faa-ac-107-2a-small-uas.pdf",
        sha256="9787897fb128e26a737b2d429cca57b83a81cfe2f0019a852f72111ee0b559d5",
        dataset_id="faa-ac107-queries.v1",
        corpus_id="faa-ac-107-2a.v1",
        description=(
            "FAA Advisory Circular 107-2A (2021), Small Unmanned Aircraft System, "
            "parsed from the committed public-domain PDF."
        ),
        label_provenance=(
            "Assistant-drafted from the extracted source text and frozen before "
            "any retrieval or generation run on this document. Not owner-reviewed."
        ),
    ),
}


def build(source: Source, source_dir: Path, output_dir: Path) -> None:
    pdf = source_dir / source.pdf
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != source.sha256:
        raise ValueError(f"{pdf} does not match the recorded source SHA-256")
    policy = ChunkingPolicy()
    document = TextNormalizer().normalize_document(PdfParser().parse(pdf))
    chunks = ChunkSplitter(policy).split_document(document)
    authored = json.loads((source_dir / "questions.json").read_text(encoding="utf-8"))
    write_dataset(
        output_dir,
        chunks=chunks,
        queries=label_queries(chunks, authored),
        policy=policy,
        dataset_id=source.dataset_id,
        corpus_id=source.corpus_id,
        description=source.description,
        label_provenance=source.label_provenance,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=sorted(SOURCES), required=True)
    parser.add_argument(
        "--source-dir", type=Path, help="Defaults to the committed fixture folder"
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    build(
        SOURCES[args.dataset],
        args.source_dir or FIXTURES / args.dataset,
        args.output_dir,
    )
    print(f"{args.dataset} written to {args.output_dir}")


if __name__ == "__main__":
    main()
