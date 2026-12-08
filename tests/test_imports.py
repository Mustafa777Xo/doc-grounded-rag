from importlib.metadata import version

import doc_grounded_rag


def test_installed_version_matches_package() -> None:
    assert version("doc-grounded-rag") == doc_grounded_rag.__version__
