"""Set up whatever the app is missing, then open it on this machine.

Run with uv run --locked python scripts/start.py. The first run downloads about
3 GB. Later runs reuse it and work offline. Press Ctrl+C to stop the app.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from urllib.request import urlopen

from dev import ROOT, lab_build, lab_index, run_module, setup
from huggingface_hub import hf_hub_download

from doc_grounded_rag.config import Settings
from doc_grounded_rag.health import prefetch, readiness

TOOLS = ROOT / "data" / "tools"
LAB = ROOT / "lab"
MODEL_LOAD_SECONDS = 300


@dataclass(frozen=True)
class Archive:
    url: str
    sha256: str
    folder: str  # Created under data/tools; its presence means installed.
    programs: str  # Where the programs are inside that folder.


def _llama(asset: str, sha256: str, programs: str = "llama-b12857") -> Archive:
    release = "https://github.com/ggml-org/llama.cpp/releases/download/b12857"
    return Archive(
        f"{release}/llama-b12857-bin-{asset}", sha256, "llama-b12857", programs
    )


def _node(asset: str, sha256: str, programs: str = "/bin") -> Archive:
    name = f"node-v24.21.0-{asset}"
    folder = name.removesuffix(".zip").removesuffix(".tar.gz")
    return Archive(
        f"https://nodejs.org/dist/v24.21.0/{name}", sha256, folder, folder + programs
    )


# Pinned llama.cpp and Node.js builds. Other systems lack a pinned PyTorch wheel.
PLATFORMS = {
    ("Darwin", "arm64"): (
        _llama(
            "macos-arm64.tar.gz",
            "f0c8b4cf22c69aaad5690849a95a60c5eebb00e8b3b182b65536db2b377f76aa",
        ),
        _node(
            "darwin-arm64.tar.gz",
            "bed7eea5325e1108f32ce5228ddd6a5f0f08a499ee42aa7442aea583702f6057",
        ),
    ),
    ("Linux", "x86_64"): (
        _llama(
            "ubuntu-x64.tar.gz",
            "11602d2702fae8b6ecb337f8b0e395079c4bb17f1b847bca65fc06706d9d8b71",
        ),
        _node(
            "linux-x64.tar.gz",
            "6e1db87ef58b8819e5d5402eff1536491b18edd8eb7bee5ef7897876e88dc5ff",
        ),
    ),
    ("Linux", "aarch64"): (
        _llama(
            "ubuntu-arm64.tar.gz",
            "15baebb9e2b8bab5a953a996b4af5af24516042375280fc051cbd74c0ea799d7",
        ),
        _node(
            "linux-arm64.tar.gz",
            "724282c3b43aec998aa9527380465b45d229e021b58035f5f4f63095eabfe5d5",
        ),
    ),
    ("Windows", "AMD64"): (
        _llama(
            "win-cpu-x64.zip",
            "3a1691db2694fc4d203aab32eb25be22e84d1514ce06d792f5dcf04866f42318",
            programs="",
        ),
        _node(
            "win-x64.zip",
            "158f7685b44de51f6c0df1d153526cbcd3e1bc739a8dfc607721cef75de9e541",
            programs="",
        ),
    ),
}


def try_ipv4_first() -> None:
    """Keep a network with broken IPv6 from stalling the downloads for minutes.

    Python connects to a host's addresses one at a time, IPv6 first.
    """
    lookup = socket.getaddrinfo

    def ipv4_first(*args: Any, **kwargs: Any) -> list[Any]:
        return sorted(lookup(*args, **kwargs), key=lambda r: r[0] != socket.AF_INET)

    socket.getaddrinfo = ipv4_first


def install(archive: Archive, tools: Path = TOOLS) -> Path:
    """Return the archive's program folder, downloading it on first use."""
    folder = tools / archive.folder
    if not folder.is_dir():
        name = archive.url.rsplit("/", 1)[1]
        print(f"Downloading {name}", flush=True)
        tools.mkdir(parents=True, exist_ok=True)
        # Unpack beside the destination so an interrupted run leaves no partial tool.
        with TemporaryDirectory(dir=tools) as temporary:
            download = Path(temporary) / name
            with urlopen(archive.url, timeout=60) as source, download.open("wb") as out:
                shutil.copyfileobj(source, out)
            with download.open("rb") as file:
                digest = hashlib.file_digest(file, "sha256").hexdigest()
            if digest != archive.sha256:
                raise RuntimeError(f"{name} does not match its pinned checksum")
            unpacked = Path(temporary) / "unpacked"
            shutil.unpack_archive(download, unpacked)
            unpacked.rename(folder)
    return folder / archive.programs


def answer_model() -> str:
    """Return the pinned answer model, resuming or reusing an earlier download."""
    return hf_hub_download(
        "unsloth/Qwen3-4B-Instruct-2507-GGUF",
        "Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
        revision="a06e946bb6b655725eafa393f4a9745d460374c9",
        local_dir=ROOT / "data" / "models" / "qwen3-4b-instruct-2507",
    )


def ui_outdated(lab: Path = LAB) -> bool:
    """Whether the built UI is missing or older than the source it came from."""
    built = lab / "dist" / "index.html"
    sources = [*lab.glob("*.*"), *(lab / "src").rglob("*"), *(lab / "public").glob("*")]
    return not built.is_file() or any(
        path.is_file() and path.stat().st_mtime > built.stat().st_mtime
        for path in sources
    )


def component_ready(settings: Settings, name: str) -> bool:
    return bool(readiness(settings, None)["components"][name]["ready"])


def require_free_port(port: int, advice: str) -> None:
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(f"Port {port} is already in use. {advice}")


@contextmanager
def answer_server(
    command: Sequence[str], settings: Settings, log: Path
) -> Iterator[None]:
    """Run the answer model's server for as long as the app is open."""
    with log.open("wb") as output:
        process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + MODEL_LOAD_SECONDS
        while not component_ready(settings, "generator"):
            if process.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError(f"The answer model did not start. Details: {log}")
            time.sleep(0.5)
        yield
    finally:
        process.terminate()
        process.wait()


def start(port: int) -> None:
    system = (platform.system(), platform.machine())
    if system not in PLATFORMS:
        raise RuntimeError(
            f"No pinned downloads for {' '.join(system)}. Follow docs/lab.md instead."
        )
    llama, node = PLATFORMS[system]
    require_free_port(
        port, f"Is the app already open at http://127.0.0.1:{port}? If not, use --port."
    )
    setup()
    settings = Settings(
        docs_dir=Path("."),
        vector_index_path=Path("data/eval/benefits.sqlite"),
        vector_collection_name="benefits-v1",
    )
    require_free_port(
        settings.generation_port, "Stop that program or set GENERATION_PORT in .env."
    )

    if not all(component_ready(settings, name) for name in ("embedding", "reranker")):
        print("Downloading the search models (about 180 MB)", flush=True)
        prefetch(settings)
    print("Checking the answer model (2.5 GB on first use)", flush=True)
    model = answer_model()
    server = shutil.which("llama-server", path=install(llama))
    if server is None:
        raise RuntimeError(f"Delete {TOOLS / llama.folder}: llama-server is missing.")
    if ui_outdated():
        print("Building the app", flush=True)
        os.environ["PATH"] = f"{install(node)}{os.pathsep}{os.environ['PATH']}"
        lab_build()
    if not component_ready(settings, "index"):
        print("Indexing the sample document", flush=True)
        lab_index()

    print("Loading the answer model", flush=True)
    command = [
        server,
        *("--model", model, "--alias", settings.generation_model),
        *("--host", "127.0.0.1", "--port", str(settings.generation_port)),
        *("--ctx-size", "4096", "--parallel", "1"),
    ]
    with answer_server(command, settings, TOOLS / "llama-server.log"):
        print("Ready. Open the address below. Press Ctrl+C to stop.", flush=True)
        run_module("doc_grounded_rag.lab.server", "--port", str(port))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765, help="Port for the app")
    args = parser.parse_args()
    os.chdir(ROOT)
    try_ipv4_first()
    try:
        start(args.port)
    except KeyboardInterrupt:
        print("\nStopped.")
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        print(
            f"\n{exc}\nFinished steps are kept. Run the command again to continue.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
