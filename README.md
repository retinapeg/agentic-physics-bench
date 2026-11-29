Agentic Physics Bench measures how language models use a numerical tool on physics tasks and checks which model actually produced each answer.

## Result

A call-by-call audit found that a server-side advisor had run in **31 of 48 unique development calls** even though the CLI's tools were switched off. Every answer in the first development stage had passed the numerical grader. The team discarded both affected stages, disabled the advisor and checked the usage record for every subsequent call. All **324 held-out calls** reported only the intended model, `claude-opus-5`. [First stage audit](results/v2/dev_stage1/advisor_audit.json) · [Second stage audit](results/v2/dev_stage2/advisor_audit.json) · [Held-out call records](results/v2/episodes_scored.jsonl)

Reproduce: `python3 src/headline_results.py`

## Run it

From the root of a fresh clone with Python 3.11 installed, run the offline analysis below. It uses the standard library and the committed records, so there are no packages to install or credentials to configure.

```sh
python3 src/headline_results.py
```

Each output row gives the recomputed value, the expected value and the source file. A successful run ends with `0 mismatches.`

## How it works

Claude estimates acceleration from synthetic data tables under three rules for a line-fitting tool: unavailable, optional or required. A deterministic grader compares each final answer with the answer key. A separate check inspects model identities and server-side activity in the CLI usage metadata. The audit counts calls shared between development stages only once. [Study protocol](EXPERIMENT_V2.md) · [Audit code](src/headline_results.py)

## Limits

The held-out study tested one model on one family of tasks. Every tool condition reached full accuracy, so the scores could not distinguish their performance on harder problems. The offline command checks saved records. Raw CLI traces are unpublished, so it skips an independent recount from those traces. Repeating live calls requires authenticated Claude Code access and was not part of this verification. [Scored summary](results/v2/summary_scored.md) · [Evidence manifest](results/RESULTS_MANIFEST.md)
