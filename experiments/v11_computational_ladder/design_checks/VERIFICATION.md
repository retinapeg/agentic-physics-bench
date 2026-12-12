# Verification record · 12 December 2026

## Scope

The reviewed working protocol matched the handover commit byte for byte. The original numerical run completed 56 cells, each with 2,000 raw draws, in **806.1 seconds** with four local workers. Its [environment](evidence/environment.json) and [run index](evidence/runs.json) identify the source inputs and measurement files.

The experimental system received zero requests. Experimental usage was zero input and output tokens, zero tool executions and $0 of the V11 budget. Model identity and response latency do not apply to this offline measurement. Implementation and reviews used Codex engineering agents in the GPT-6 family, separate from the experiment. The engineering task counter showed 493,842 tokens and 1,512 seconds at its interrupted checkpoint. The counter did not advance after resumption, so those are partial engineering figures only.

## Independent checks

- Separate implementers constructed A and prompt-only B. The two B implementations for spin problems and for classical motion and spectra shared only text parsing conventions with each other. B does not import the generator, primary Hamiltonian, solver or answer key.
- A second pass independently counted reasons and threshold decisions from the saved data. The spin and open-system audit covered 54,000 records. The classical and well audit covered 56,000, including superseded passes. The 2,000 anchors are checked against the V1 rational slope.
- Independent negative controls detect checksum and summary changes, reordered seeds, a one-unit-in-the-last-place change of tolerance, a substituted rejection reason, missing reruns and attempts to select a superseded F4 range.
- The [orbit audit](tests/test_orbit_decision.py) reconstructs all 6,000 displayed L5 orbit tasks. It computes the angle at 40-digit precision via an arithmetic–geometric mean, independently of both production solvers. The [spectrum audit](tests/test_spectrum_audit.py) checks all mixed-well ratios, double-well depths and instanton margins. It also checks eight selected spectra in 48- and 64-state oscillator bases using Gauss–Hermite quadrature.
- [Independent multinomial enumeration](tests/test_power.py) verifies the exact 80% power points for four baselines and all four sample-size and significance settings.

## Tests and handoff

The [reproduction commands](README.md) passed locally with **59 tests** and warnings treated as errors. Verification checked the 112,000 seed-to-public-record mappings, 111,996 distinct full public digests, four identical pairs, all recorded exclusions and 224 numerical replays. The nine derived files and three vector figures matched on regeneration. Rendered figures were inspected at full size, with separate checks on the plotted counts and labels.

For a separate handoff check, the staged implementation, tests, results and figures were extracted into a temporary directory with spaces in its name. The only additional inputs were the indexed V1 task source and the reviewed handover protocol. With no Git metadata and no inherited Python import path, a new CPython 3.12.14 environment was populated from the offline cache. All 59 tests passed there. The tables and figures matched, the public records and 224 numerical cases verified, and the example in the guide returned public ID `6680470a812a`.

## Exact numerical replay

A second directory contained only the 16 hashed numerical inputs, package initialiser, requirements and reviewed protocol. It used the same isolated interpreter as the first measurement. The four-worker computation finished in **948.4 seconds**. [The comparison](evidence/replay.json) matched all 112,000 records in all 56 cells, excluding only elapsed times and the resulting compressed-file hashes. These are deterministic repeats of the same inputs and contribute no additional observations.

The [comparison code](compare.py) hashes the canonical JSON of each cell's metadata followed by its ordered rows, one UTF-8 line per record, in the order specified by the run index. Both runs gave SHA-256 `1786e4c03e13de9c4eb9e37aca0bb840c4e2688140da472f9d61814eb7ba22ef`. The initial compressed measurements are retained. A single-platform replay does not establish cross-platform bitwise identity.

## Historical preservation

The repository CI comparison against V1 and V2 release tags verified 14 and 21 files respectively. The committed V3 manifest test and the V4 historical preservation baseline both passed. The V3 test checks files and settings with the historical CLI replaced by its test stand-in. No historical CLI was invoked. The only pre-existing working-file change was the reviewed V11 protocol. It was excluded from the Step 1 commit.
