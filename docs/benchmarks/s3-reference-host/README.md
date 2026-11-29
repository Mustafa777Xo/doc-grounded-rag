# Sprint 3 reference host and paired development timing

Windows laptop `sprint3-windows-i7` is the designated sign-off host for the next validation. Its [hardware declaration](windows-plan.json) retains the 400 ms mixed p95 budget derived from the original 262.9 ms default run. The [415.8 ms held-out result](../fmla-keyword-slot/validation.md#result) stands. Development and CI can run on other machines.

## Compare profiles on the same host

Use the unchanged cross-encoder, the 19 frozen development questions, the 82-chunk FMLA index and a final cutoff of five. The control uses application retrieval defaults (20 dense, 20 keyword, RRF 60, 20 fused, no query aliases). The candidate uses the existing [FMLA profile](../../../configs/retrieval/fmla-full-union.env) (10 dense, 5 keyword, RRF 60, 15 fused and its payment alias). This measures the profile as a whole. Both use strict local models. Hold out the keyword-slot rule and the optional reader-context experiment for this comparison.

Run default, candidate, candidate, default in four fresh processes with first model load included per mode. Start each trial after a five-second CPU sample at or below 15%. Keep power mode and background activity comparable. Report the mixed p95, first request, candidate pool recall and final top-five quality. The untimed diagnostic reads each arm’s full channel and fused pools after its first timed comparison. Only development data is used here.

From the repository root, with the [FMLA index and cached models](../fmla-expanded-dev/README.md) present:

```sh
uv run --locked --extra dev python scripts/compare_host_profiles.py compare --plan docs/benchmarks/s3-reference-host/windows-plan.json --output-dir data/eval/fmla-v2/reference-host-pair
```

## Using another Mac, Linux or Windows PC

Declare the intended machine before measuring the candidate. For a new host with no existing budget:

```sh
uv run --locked --extra dev python scripts/compare_host_profiles.py declare --name my-development-laptop --output data/benchmarks/host-plan.json
uv run --locked --extra dev python scripts/compare_host_profiles.py compare --plan data/benchmarks/host-plan.json --output-dir data/benchmarks/paired-run
```

The runner measures the default first and writes `effective-plan.json` **before starting the candidate**. The new-host budget uses the project's existing formula: round the first default development p95 up to a 100 ms bucket, then add 100 ms. For subsequent runs on this host use that effective plan as `--plan`, with a new output directory. If the host already has a recorded budget, use that value at declaration with `--existing-budget-ms`. Keep the declaration and effective plan with the experiment evidence. Platform, CPU model, logical CPU count and rounded system RAM are checked on entry; identical hardware descriptions can occur on multiple machines, so the named machine still matters.

Use the measured baseline and candidate from the same host for speed comparisons. Report quality, dataset and index fingerprints, and model revisions alongside latency. An exploratory pass on another computer does not supersede a failed sign-off run. Formally changing the designated sign-off host starts a new baseline and budget record before any candidate is scored there, with a stated reason for the switch.

Issue #43 still requires one frozen candidate to pass the held-out ranking gain, candidate recall, failure and latency gates together. Review regressions and run real-model checks before promotion. Sprint closure also requires CI and the lab assessment tied to the final configuration.
