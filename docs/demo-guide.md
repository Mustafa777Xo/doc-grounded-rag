# Run the benefits demo

The demo evaluates a synthetic policy on a local CPU. It produces cited
answers, clarification requests and an evaluation summary that can be opened
in the playground. Run the commands from the repository root on Windows,
macOS or Linux.

1. Install Git and uv. Run the following preparation. The model prefetch
   requires network access once. The commands recreate the environment and
   build a local index from the versioned fixture.

   ```sh
   uv sync --locked --extra dev
   uv run --locked --extra dev python scripts/dev.py setup
   uv run --locked --extra dev python scripts/benchmark_retrieval_stack.py prefetch
   uv run --locked --extra dev python scripts/dev.py lab-index
   ```

2. Prepare the Qwen2.5-1.5B-Instruct Q4_K_M GGUF and llama.cpp
   `b12857-2f94007cc`. The baseline model SHA-256 is
   `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`.
   Replace `MODEL.gguf` below with its local path. Leave the server running.
   [Generation setup](grounded-generation-and-citations.md#run-the-answer-pipeline)

   ```sh
   llama-server -m MODEL.gguf --alias rag-local --host 127.0.0.1 --port 8080 -c 4096
   ```

3. From another terminal, run the readiness check and the demo. For a
   nondefault generation port, pass `--port PORT` to both commands.

   ```sh
   uv run --locked --extra dev python scripts/dev.py health
   uv run --locked --extra dev python scripts/dev.py demo --model-file MODEL.gguf --runtime-version b12857-2f94007cc
   ```

The result on stdout includes a run ID, gate verdict, query times, metrics
and three examples. The waiting-period answer should cite eligibility, the
leave question should ask which type, and the unrelated discount question
should abstain. Inspect `demo.json`, `report.md` and the raw inputs/outputs
in the printed artifact directory. Each run has its own directory.
An operational failure or baseline regression exits 1. Use `--storage PATH`
to select an artifact root or `--timeout SECONDS` to change the process limit.
[Failure recovery](operations-runbook.md)

Compare your outputs with the [recorded clean-checkout demo and sample
answers](benchmarks/s6-release/README.md). Timing depends on the host.

For the browser, install Node 24.21.0 and run `scripts/dev.py lab-build`
through the same locked Python environment, then `scripts/dev.py lab`.
Open the printed loopback URL. Choose **Evaluations** to open the run or
**System health** to inspect the components. For the release gate, install
Chromium once from `lab/` with `npx playwright install chromium` after the
lab build. Linux hosts may also need `--with-deps`.
