from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[1] / "scripts" / "dev.py"


def test_setup_works_after_relocation_and_preserves_local_env(tmp_path: Path) -> None:
    project = tmp_path / "renamed project with spaces"
    scripts = project / "scripts"
    scripts.mkdir(parents=True)
    runner = scripts / "dev.py"
    shutil.copyfile(RUNNER, runner)
    defaults = "DOCS_DIR=data/pdfs\nPROFILE=dev\n"
    (project / ".env.example").write_text(defaults, encoding="utf-8")

    # Execute from a different directory: paths must be relative to the script.
    subprocess.run([sys.executable, str(runner), "setup"], cwd=tmp_path, check=True)
    assert (project / ".env").read_text(encoding="utf-8") == defaults
    assert (project / "data" / "pdfs").is_dir()
    assert not (tmp_path / ".env").exists()

    custom = "DOCS_DIR=private-pdfs\nPROFILE=test\n"
    (project / ".env").write_text(custom, encoding="utf-8")
    subprocess.run([sys.executable, str(runner), "setup"], cwd=tmp_path, check=True)
    assert (project / ".env").read_text(encoding="utf-8") == custom
