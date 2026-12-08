from importlib.metadata import version

import doc_grounded_rag


def test_package_importable_with_matching_version() -> None:
    assert doc_grounded_rag.__version__ == "0.2.0"
    assert version("doc-grounded-rag") == doc_grounded_rag.__version__
