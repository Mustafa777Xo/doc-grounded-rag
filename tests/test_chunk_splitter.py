from __future__ import annotations

from pathlib import Path

import pytest

from doc_grounded_rag.chunking.ids import ChunkIdCollisionError
from doc_grounded_rag.chunking.splitter import ChunkingPolicy, ChunkSplitter
from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts.document import Document, ParsedPage


def _make_document(page_texts: tuple[str, ...]) -> Document:
    doc_id = "doc-1"
    source_file = "policy.pdf"
    return Document(
        doc_id=doc_id,
        source_file=source_file,
        source_path="data/raw/policy.pdf",
        total_pages=len(page_texts),
        pages=tuple(
            ParsedPage(
                doc_id=doc_id,
                source_file=source_file,
                page_number=page_number,
                text=text,
            )
            for page_number, text in enumerate(page_texts)
        ),
    )


def test_split_document_is_deterministic() -> None:
    document = _make_document(("Alpha beta gamma.\n\nDelta epsilon zeta.",))
    splitter = ChunkSplitter(
        policy=ChunkingPolicy(target_size=20, overlap=5, hard_max_size=30)
    )

    assert splitter.split_document(document) == splitter.split_document(document)


def test_sentence_passages_keep_offsets_and_whole_words_in_overlap() -> None:
    text = (
        "The first sentence finishes. Another sentence follows. "
        "This is the last sentence."
    )
    document = _make_document((text,))
    policy = ChunkingPolicy(target_size=32, overlap=5, hard_max_size=46)
    chunks = ChunkSplitter(policy, sentence_boundaries=True).split_document(document)

    assert len(chunks) == 3
    for chunk in chunks:
        assert text[chunk.char_start : chunk.char_end] == chunk.text
        assert chunk.char_start == 0 or text[chunk.char_start - 1].isspace()
        assert chunk.text.endswith(".")
        assert len(chunk.text) <= policy.hard_max_size


def test_split_short_page_returns_one_chunk_with_exact_metadata() -> None:
    text = "Short page."
    document = _make_document((text,))
    chunks = ChunkSplitter().split_document(document)

    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.chunk_id.startswith("doc-1-p0-s0-e11-")
    assert chunk.doc_id == "doc-1"
    assert chunk.source_file == "policy.pdf"
    assert chunk.page == 0
    assert chunk.chunk_index == 0
    assert chunk.char_start == 0
    assert chunk.char_end == len(text)
    assert chunk.text == text


def test_split_document_skips_empty_and_whitespace_pages() -> None:
    chunks = ChunkSplitter().split_document(_make_document(("", " \n\t ")))

    assert chunks == ()


def test_split_long_paragraph_respects_hard_max_size() -> None:
    words = [f"word{i:02d}" for i in range(30)]
    text = " ".join(words)
    splitter = ChunkSplitter(
        policy=ChunkingPolicy(target_size=40, overlap=8, hard_max_size=50)
    )

    chunks = splitter.split_document(_make_document((text,)))

    assert len(chunks) > 1
    assert all(len(chunk.text) <= 50 for chunk in chunks)
    assert all(
        chunk.text == text[chunk.char_start : chunk.char_end] for chunk in chunks
    )


def test_split_document_applies_character_overlap() -> None:
    text = "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda."
    splitter = ChunkSplitter(
        policy=ChunkingPolicy(target_size=24, overlap=6, hard_max_size=32)
    )

    chunks = splitter.split_document(_make_document((text,)))

    assert len(chunks) > 1
    assert chunks[1].char_start <= chunks[0].char_end
    assert chunks[0].char_end - chunks[1].char_start <= 6
    assert chunks[1].text == text[chunks[1].char_start : chunks[1].char_end]


def test_split_document_prefers_paragraph_boundaries() -> None:
    text = "First paragraph fits.\n\nSecond paragraph fits."
    splitter = ChunkSplitter(
        policy=ChunkingPolicy(target_size=25, overlap=0, hard_max_size=40)
    )

    chunks = splitter.split_document(_make_document((text,)))

    assert tuple(chunk.text for chunk in chunks) == (
        "First paragraph fits.",
        "Second paragraph fits.",
    )


def test_split_document_boundaries_match_regression_snapshot() -> None:
    text = (
        "Alpha beta gamma delta epsilon zeta.\n\n"
        "Eta theta iota kappa lambda mu.\n\n"
        "Nu xi omicron pi rho sigma tau."
    )
    splitter = ChunkSplitter(
        policy=ChunkingPolicy(target_size=38, overlap=5, hard_max_size=50)
    )

    chunks = splitter.split_document(_make_document((text,)))

    assert [chunk.to_dict() for chunk in chunks] == [
        {
            "chunk_id": "doc-1-p0-s0-e36-bd5b2ae8f607",
            "doc_id": "doc-1",
            "source_file": "policy.pdf",
            "page": 0,
            "chunk_index": 0,
            "char_start": 0,
            "char_end": 36,
            "text": "Alpha beta gamma delta epsilon zeta.",
        },
        {
            "chunk_id": "doc-1-p0-s31-e69-8f2c625e812c",
            "doc_id": "doc-1",
            "source_file": "policy.pdf",
            "page": 0,
            "chunk_index": 1,
            "char_start": 31,
            "char_end": 69,
            "text": "zeta.\n\nEta theta iota kappa lambda mu.",
        },
        {
            "chunk_id": "doc-1-p0-s64-e102-797344ccec47",
            "doc_id": "doc-1",
            "source_file": "policy.pdf",
            "page": 0,
            "chunk_index": 2,
            "char_start": 64,
            "char_end": 102,
            "text": "a mu.\n\nNu xi omicron pi rho sigma tau.",
        },
    ]


def test_chunk_ids_and_indexes_are_stable_global_and_ordered() -> None:
    document = _make_document(("Page one text.", "Page two text."))
    splitter = ChunkSplitter()
    chunks = splitter.split_document(document)

    assert chunks == splitter.split_document(document)
    assert chunks[0].chunk_id.startswith("doc-1-p0-s0-e14-")
    assert chunks[1].chunk_id.startswith("doc-1-p1-s0-e14-")
    assert chunks[0].chunk_id != chunks[1].chunk_id
    assert tuple(chunk.chunk_index for chunk in chunks) == (0, 1)
    assert tuple(chunk.page for chunk in chunks) == (0, 1)


class CollidingChunkIdGenerator:
    def generate(
        self,
        *,
        doc_id: str,
        page: int,
        char_start: int,
        char_end: int,
        text: str,
    ) -> str:
        _ = doc_id
        _ = page
        _ = char_start
        _ = char_end
        _ = text
        return "duplicate"


def test_splitter_surfaces_chunk_id_collisions() -> None:
    splitter = ChunkSplitter(
        policy=ChunkingPolicy(target_size=8, overlap=0, hard_max_size=12),
        id_generator=CollidingChunkIdGenerator(),
    )

    with pytest.raises(ChunkIdCollisionError, match="duplicate"):
        splitter.split_document(_make_document(("alpha beta gamma delta",)))


def test_chunking_policy_from_settings() -> None:
    settings = Settings(
        docs_dir=Path("data/pdfs"),
        chunk_size=300,
        chunk_overlap=30,
        chunk_hard_max=450,
    )

    policy = ChunkingPolicy.from_settings(settings)

    assert policy.target_size == 300
    assert policy.overlap == 30
    assert policy.hard_max_size == 450


def test_chunking_policy_rejects_invalid_values() -> None:
    with pytest.raises(ValueError, match="target_size"):
        ChunkingPolicy(target_size=0)
    with pytest.raises(ValueError, match="overlap"):
        ChunkingPolicy(target_size=10, overlap=10)
    with pytest.raises(ValueError, match="hard_max_size"):
        ChunkingPolicy(hard_max_size=0)
    with pytest.raises(ValueError, match="target_size"):
        ChunkingPolicy(target_size=20, overlap=5, hard_max_size=10)


def test_min_size_merges_short_header_and_footer_blocks_on_a_page() -> None:
    body = "Members may enroll within thirty days of hire. " * 2
    text = f"3 | Header\n\nSection title\n\n{body.strip()}\n\nPage footer"
    document = _make_document((text,))
    policy = ChunkingPolicy(target_size=60, overlap=0, hard_max_size=140)

    original = ChunkSplitter(policy).split_document(document)
    merged = ChunkSplitter(
        ChunkingPolicy(target_size=60, overlap=0, hard_max_size=140, min_size=40)
    ).split_document(document)

    # Without min_size the short header and footer become their own passages.
    assert [c.text for c in original][0] == "3 | Header\n\nSection title"
    assert original[-1].text == "Page footer"
    assert len(merged) == 1
    assert merged[0].text == text
    assert (merged[0].char_start, merged[0].char_end) == (0, len(text))


def test_min_size_never_exceeds_hard_max_size() -> None:
    text = "Short\n\n" + "x" * 50
    policy = ChunkingPolicy(target_size=40, overlap=0, hard_max_size=50, min_size=20)
    chunks = ChunkSplitter(policy).split_document(_make_document((text,)))

    assert [c.text for c in chunks] == ["Short", "x" * 50]
    assert all(len(c.text) <= policy.hard_max_size for c in chunks)


def test_repeated_running_lines_alone_are_dropped_with_stable_offsets() -> None:
    pages = (
        "1 | Example College\n\nCore values are excellence and integrity.",
        "2 | Example College",
        "3 | Example College\n\nStaff follow the code of conduct.",
        "4 | Example College",
    )
    document = _make_document(pages)
    policy = ChunkingPolicy(target_size=20, overlap=0, hard_max_size=60)

    kept = ChunkSplitter(policy).split_document(document)
    dropped = ChunkSplitter(policy, drop_repeated_lines=True).split_document(document)

    assert "2 | Example College" in [c.text for c in kept]
    assert [c.text for c in dropped] == [
        "Core values are excellence and integrity.",
        "Staff follow the code of conduct.",
    ]
    assert [c.chunk_index for c in dropped] == [0, 1]
    for chunk in dropped:
        page_text = pages[chunk.page]
        assert page_text[chunk.char_start : chunk.char_end] == chunk.text


def test_repeated_lines_need_three_text_pages() -> None:
    document = _make_document(("Header", "Header"))
    chunks = ChunkSplitter(drop_repeated_lines=True).split_document(document)

    assert [c.text for c in chunks] == ["Header", "Header"]


def test_chunking_policy_rejects_invalid_min_size() -> None:
    with pytest.raises(ValueError, match="min_size"):
        ChunkingPolicy(target_size=20, overlap=5, hard_max_size=30, min_size=21)
    with pytest.raises(ValueError, match="min_size"):
        ChunkingPolicy(min_size=-1)
