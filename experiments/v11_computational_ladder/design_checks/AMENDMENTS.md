# Proposed protocol amendments for review

**12 December 2026 · v11.0.0-design · No edits to the reviewed protocol**

This is a review queue for a future protocol pull request under §16. The first item records mandatory design-check outcomes. Items 2–4 make implementation choices explicit. Item 5 proposes a new rule for future samples and has **not** been applied. None of these authorises a pilot, spending, a freeze or held-out generation.

## 1. Adopt the measured F4 tolerance and ranges · §§3, 4.5, 14

Use **0.01% relative error** for every F4 step. Keep the small-angle pendulum at 1–2.2° to retain the L1 guarantee at that precision. At S7 draw the turning-point ratio from 1.70–1.85 and ε/(k r_min²) from 0.060–0.070 before rounding. Retain the other F4 ranges.

The circular linearisation is the linearised radial solution at the semi-latus rectum. With q = ε/(k p²), it gives 2π(√((1+3q)/(1−3q))−1). On the original S7, 502/2,000 draws passed within τ and 1,757/2,000 lay within 2τ. These crossed both §4.5 thresholds. Tightening alone gave 0/2,000 exclusions at the original S7 range. The separately mandated narrowing also gave 0/2,000. It changes the regime towards larger eccentricity and stronger perturbations. The extra filtering on S5 and S6 is an observable cost of the family-wide change.

The tighter S1 cap follows from the exact period. At 5° the relative small-angle error is about 0.000476, above 0.0001. At 2.2° it is about 0.000092. The measured gate used the tighter cap from the first recheck. All other families retain their initial tolerances.

## 2. Specify the step list and computational budget · §§3, 4.5, 9

Use [the design list](tables/ladder.json), [the spin specifications](ising_quench.md) and [the remaining methods](METHODS.md). Each family has nine steps. The starting indices are 1, 2, 5, 6 and 7. S3–S4 are available below provisional L3, S8–S9 above provisional L5. F3 uses coupled qubits throughout its upper range, with the three-qubit option at L5. No oscillator truncation or Kerr claim is involved. Retain the 64,000-token budget pending a separate pilot.

State that display rounding occurs **after** drawing physical parameters. Ranges constrain draws before rounding. For example, the largest reconstructed double-well depth was 1.80081 harmonic quanta. The closest three-term instanton prediction still missed by more than 2τ.

## 3. Clarify sampling and the two shortcut margins · §§4.1, 4.4–4.5, 7

Use the first raw candidate from each of 2,000 disjoint development streams per cell. Measure all named shortcuts against all 2,000 candidates, including candidates rejected on other grounds. For the same named formula, count a success at distance ≤ τ and an exclusion at distance ≤ 2τ. Report all applicable reasons alongside a mutually exclusive breakdown. For a generated example, continue the stream after each failure and return its first passing candidate. Keep the design namespaces separate from future samples.

When both thresholds fire, measure the tighter family first and the narrower step second on separate streams, retaining both results. Confirm whether future checks should also gate the four positions reachable by pilot moves. The code screened S3–S9. Checking only S5–S7 produces the same decision on these data. No bridge or reserve caused a change.

## 4. Specify numerical conventions · §§4.2–4.3

Use the coarse centred derivative as the denominator for the 10% C2 comparison. Use the larger absolute change at the coarser relative nudge for the τ/1,000 exemption. For labelled roots require continuation of the leading branch. For ordered one-dimensional eigenstates compare the same index in the ordered spectrum. For periods and apsidal angles compare the same first directed crossing and measure separation between adjacent events in the answer's units. C3 applies to selected objects, so it does not apply to expectations over all modes.

Use the τ/100 agreement margin for the additional turning-point quadrature and for F5 grid and box changes. These extra checks had no effect on selection. Record them as diagnostics and specify whether a failure should stop the design for review or exclude a candidate. The measured implementation would exclude it.

## 5. Decide how to handle repeated public tasks · §§4.1, 7, 10

Four distinct seed pairs produced identical displayed Ising tasks in 112,000 draws. Equal full SHA-256 digests confirmed identical content. The two draws in each pair remain in the reported design denominators.

| Step | Public ID | Development seeds |
|---|---|---|
| S1 | 81472b9b51a8 | 11111161, 11111365 |
| S7 | e5599070b65c | 11170959, 11171831 |
| S8 | bbc7f32e4b60 | 11180813, 11181232 |
| S9 | 4cfa61aed454 | 11191843, 11191896 |

**Proposal for review.** Before any future sample is shown to a model, compare full public digests in a predetermined order. If a task already exists in an earlier sample or the same plan, log a duplicate and advance that seed's stream. Stop for review if two different full digests share a 12-character ID. Decide explicitly whether the exclusion set includes offline design examples as well as pilot examples. Treat each task's intended cross-arm pairing as a single instance. This change needs approval because it adds an exclusion beyond §§4.2–4.4.
