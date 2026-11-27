# Reproduce the V2 physics experiment

Run one development task through the published line-fitting experiment. The offline smoke test feeds six recorded replies back into the original two-turn workflow. It regenerates the prompts, exercises the least-squares tool when requested, and checks each decision, final answer and score against its original episode. It needs Git and CPython 3.11.5. All Python dependencies are in the standard library.

## Start with a clean clone

The local release bundle contains this reproduction and the original release tags. From the directory containing the bundle, run the following in a macOS or Linux shell. The clone destination must be new.

```sh
git clone agentic-physics-bench.bundle physics-reproduction
cd physics-reproduction
```

If you already have a Git checkout containing this file and the release tags, start at its root. For CPython 3.11.5 already on your path, set `PY=python3.11`. To install the exact interpreter with `uv` just for this checkout, run the following once. Only this installation needs a download.

```sh
export UV_PYTHON_INSTALL_DIR="$PWD/.reproduction/python"
uv python install --no-bin --no-cache --install-dir "$UV_PYTHON_INSTALL_DIR" 3.11.5
PY="$(uv python find --managed-python 3.11.5)"
```

```sh
"$PY" reproduction/v2/reproduce.py smoke
```

**Expected output** is `completed: 3/3 correct, 6 replayed turns, 0 new provider calls`. The runner prints a fresh private output directory under `.reproduction/runs/`. Two runs produce byte-identical `episodes.jsonl` and `summary.json`. Each manifest records its own time, Git commit, changed inputs, file hashes, interpreter and settings. CPython 3.12 changes the floating-point sum enough to alter one rendered tool result in this case. The runner enforces [the exact interpreter version](reproduction/v2/.python-version).

## What gets measured

The [case configuration](reproduction/v2/case.json) selects development task `d2-02`, repetition 1, from the final V2 development records. The displayed velocity table and reference answer are in [dev_tasks.jsonl](data/v2/dev_tasks.jsonl) and [dev_keys.jsonl](data/v2/dev_keys.jsonl). The case configuration pins the published [episode file](results/v2/episodes_dev.jsonl) by SHA-256. The [V2 freeze manifest](data/v2/freeze_manifest.json) records the task seeds, call arguments and original settings.

| Policy | Observed action on this case | Recomputed final score |
| --- | --- | --- |
| No tool | Revises its numerical answer on turn two | Correct |
| Optional tool | Requests and receives one least-squares fit | Correct |
| Required tool | Requests and receives one least-squares fit | Correct |

A correct final reply gives a finite acceleration within **0.01 m/s²** of the least-squares slope of the displayed data, inclusive, in an accepted unit spelling. Turn one, tool compliance and final correctness are logged separately. A single development task demonstrates the workflow. Use the committed held-out records to check the published study-wide result.

```sh
"$PY" -m unittest discover -s reproduction/v2 -v
"$PY" src/headline_results.py
git status --short
```

The headline check should end with `0 mismatches`; the checkout should stay clean. It verifies the public records for all 162 V2 held-out episodes. The original private provider event streams were not published. The replay uses the public prompts, replies and tool evidence. Its output is an independent re-execution of the harness and scoring on those replies.

## Optional fresh model episode

A researcher with an authenticated **Claude Code 2.1.280** and access to **claude-opus-5** can collect one new observation on the same task in the required-tool condition. This run uses high effort, up to two CLI calls, a 600-second timeout per call, one permitted host tool execution, and zero retries. Native tools and the advisor are disabled. Temperature and top-p use CLI defaults. The protocol exposes no model sampling seed, so a new reply can differ. The preflight checks the release tag, inputs and local CLI version before inference. Availability of the historical model depends on the provider.

```sh
"$PY" reproduction/v2/reproduce.py live --allow-model-calls
```

Each invocation allocates a new directory. The live runner writes the manifest and an attempt record before the first model call. `live/raw/` holds the exact prompt text, parsed CLI events, stderr and per-call metadata. `live/episodes.jsonl` holds the graded episode and control checks. These local files can contain account or session information. The summary reports invalid or incomplete runs, and a failed preflight writes `failure.json`. An interrupted attempt can leave a manifest and partial evidence. Historical result files are never used as output destinations.

For the full study design and exclusion rules, read the [V2 protocol](EXPERIMENT_V2.md).
