# Agentic Physics Bench V11 · Step 1

[Read the report](REPORT.md) · [Verification](VERIFICATION.md) · [Review proposed amendments](AMENDMENTS.md) · [Inspect the ladder](tables/ladder.json) · [Numerical methods](METHODS.md)

This directory contains the **offline development design check** for the reviewed `v11.0.0-design`. Its scope ends before the live harness. The only supported random namespaces are for development. The code contains no provider adapter, credentials or model requests.

## Authoritative inputs

The reviewed [protocol](../PROTOCOL.md) is the version from `handover/2026-12-12-neo`, commit `22879aac5aca018a9a9a910c9d61c1114bfe804b`. Its SHA-256 is `271d7f8e7c897761bc0782187c9afe0e95350bb77f81c4fe0795906f9d2dd270`. The first draft at `366aee4` differs. At measurement time the working file matched the reviewed blob exactly. Verification accepts those exact bytes on disk or reads that handover Git object directly. A shallow checkout containing just the earlier draft needs the reviewed object available locally. Verification never checks out a different branch or rewrites the file.

The two historical inputs used by the code are the reviewed protocol and V1’s velocity generator in `src/tasks.py`. V1’s exact-fraction test supplies the anchor calculation pattern. All new files live under this directory. The [environment record](evidence/environment.json) lists the numerical source hashes, Python, platform, dependencies and process settings. These are measurement receipts. The design remains open for review.

## Reproduce locally

From the repository root, enter the experiment directory. The measured environment used CPython 3.12.14 on Darwin arm64 and exactly the three versions in [requirements.txt](requirements.txt). The repository's existing standard-library CI remains unchanged.

```sh
cd experiments/v11_computational_ladder
uv venv --offline --python 3.12.14 design_checks/.venv
uv pip install --offline --link-mode copy --python design_checks/.venv/bin/python -r design_checks/requirements.txt
```

Skip setup if the environment already exists. Offline setup expects the Python runtime and packages in the local cache. A local wheelhouse with the same pins works as well. No installation is needed to read the report or unpack the JSON lines.

### Check the recorded results

Run these commands from `experiments/v11_computational_ladder`. Keep the single-thread settings on numerical libraries for reproducibility.

```sh
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
design_checks/.venv/bin/python -W error -m unittest discover -s design_checks/tests -v
design_checks/.venv/bin/python -W error -m design_checks.verify
design_checks/.venv/bin/python -W error -m design_checks.analyze --check
design_checks/.venv/bin/python -W error -m design_checks.figures --check
```

- `verify` checks all input and data hashes, development seeds, every regenerated public ID, spacing masks, sample counts, reasons, thresholds and replay decisions. By default it reruns the first, middle, last and worst-disagreement case per cell. `--numerical all` recomputes every case sequentially. `--numerical none` skips numerical replay.
- `analyze --check` recomputes all tables including the separate limiting-case samples and exact power enumeration. `figures --check` verifies the three SVGs against the underlying numbers. Derived files use exact text comparison on the pinned environment. Floating-point last bits can vary on another platform.
- To check the historical pin baseline independently, run `python3 -m unittest discover -s experiments/v4_knowledge_vault/tests -k test_historical_preservation_baseline -v` from the repository root with the historical commits present.

### Replay all measurements

Use a fresh output path so the measured evidence is preserved. The run waits for its local workers to finish. It checkpoints complete cells by atomic replacement and writes the run index last. If interrupted, add `--resume` with the same directory, worker count, environment and numerical code. It reuses complete cells of an unfinished run.

```sh
design_checks/.venv/bin/python -W error -u -m design_checks.run --workers 4 --output .scratch/replay
design_checks/.venv/bin/python -m design_checks.compare .scratch/replay
design_checks/.venv/bin/python -m design_checks.analyze --evidence .scratch/replay --output .scratch/tables
design_checks/.venv/bin/python -m design_checks.figures --evidence .scratch/replay --tables .scratch/tables --output .scratch/figures
```

The original four-worker run took 806.1 seconds on the measurement machine. A replay reuses exactly the design inputs as a reproducibility test. It adds no observations. The comparison excludes the `ns` timing dictionary and the compressed-file hashes that necessarily change with it. It compares all other values exactly, including checks, rejections and every shortcut. For a different platform, inspect absolute and relative discrepancies before interpreting a byte-level mismatch.

### Generate one development example

```python
from design_checks.ladder import generate

public, key = generate("F4", 7, "dev-test", 13479001)
print(public["task"])
```

`ladder.generate` uses the selected tolerances and ranges. The private key contains both reference answers, the optional third value, the cutoff, per-input nudge changes, shortcut margins and previous rejected draws. The ID is outside the task text. The low-level `trial.measure` evaluates exactly one unfiltered draw and requires the correct pass settings to replay a particular stage. Keep development tests on `dev-test`.

## Evidence map

| Artifact | Contents |
|---|---|
| [Run index](evidence/runs.json) | 56 cells, each with phase, inputs, count, gate decisions, filename and SHA-256 |
| [Compressed records](evidence/) | One gzip JSONL per cell in seed order. Unpack with `gzip -dc` or Python’s `gzip.open` |
| [Selected design](tables/ladder.json) | Nine steps per physics family, one anchor and a link to the selected pass for each |
| [Step results](tables/steps.csv) | Acceptance, peak shortcut, reference discrepancies, worst seeds and selection flags |
| [Drop reasons](tables/drops.csv) | Any-reason and mutually exclusive first-reason counts and rates |
| [Shortcut results](tables/shortcuts.csv) | Hits within τ and exclusions within 2τ, before filtering |
| [Conditioning](tables/stability.csv) | All draws and retained draws separately, in units of τ |
| [Solver diagnostics](tables/diagnostics.csv) | Winding, disk bounds, trace, apsis residuals, grid and box convergence |
| [Limits](tables/limits.csv) | Per-identity maximum error, actual and expected values, worst seed and failures |
| [Timing](tables/times.csv) | Per-operation medians, p95, means and elapsed sums. Worker times overlap |
| [Power](tables/power.csv) | Exact McNemar design power for 124 combinations of pair count, significance and baseline |

In a raw record, `a`, `b` and optional `c` are numerical answers, `tau` is the resulting absolute margin, `shortcuts` stores predictions in answer units and `ns` holds elapsed nanoseconds. `conditioning` stores the worst single and total normalized sensitivity, maximum non-exempt discrepancy, applicable gap and test counts. The seed and pass reproduce the full per-coordinate changes. An empty `reasons` array marks acceptance. A failed calculation raises an error rather than disappearing from the denominator.
