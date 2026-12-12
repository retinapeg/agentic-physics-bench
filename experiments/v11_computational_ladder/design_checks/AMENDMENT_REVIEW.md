# Review of the V11 design amendments

**12 December 2026 · Recommendations for Leo · No protocol changes applied**

The [five proposals](AMENDMENTS.md) leave the measured Step 1 decisions intact. I recommend carrying the revised classical ladder into a dated protocol pull request, clarifying how the checks work and revising the proposed duplicate rule before adoption. The numerical evidence cannot establish the difficulty experienced by a model.

| Proposal | Recommendation | Decision for the pull request |
|---|---|---|
| 1. Classical dynamics | Adopt | Keep both original triggers, the family-wide 0.01% tolerance and the measured S1 and S7 ranges. |
| 2. Steps and budget | Clarify | Bind ranges before rounding. Fix the 64,000-token limit across the episode. |
| 3. Sampling | Clarify | Use one denominator per cell and screen every position reachable by L3–L5. |
| 4. Numerical checks | Clarify | Count finite failures. Stop if a required calculation cannot be validated. |
| 5. Repeated tasks | Revise before adoption | Define which tasks count as identical, what prior samples count and the order of selection. |

## 1. Retain both F4 changes (§§3, 4.5, 14)

The original S7 circular approximation succeeded **502 times** against a threshold of **at least 500**. The step lost **1,757 candidates** against a separate threshold of **more than 1,000**. The first decision is close. A second sample cannot override the original rule.

| S7 sample, 2,000 draws each | At 0.1%, hits / exclusions | At 0.01%, hits / exclusions |
|---|---:|---:|
| Original range, first sample | **502 / 1,757** | 0 / 0 |
| Original range, fresh sample | 461 / 1,729 | **0 / 0** |
| Narrowed range, fresh sample | 0 / 114 | **0 / 0** |

Bold entries use the measured tolerance. The other entries reclassify the same stored circular predictions at one and two tolerances. They add no draws. The [independent orbit test](tests/test_orbit_decision.py) checks the underlying formula. Zero observed hits does not establish a zero population rate.

Use 1–2.2° at S1. At 2.2° the small-angle period differs from the exact period by 0.009215%, below the 0.01% limit. At 5° it differs by 0.04759%. Use the measured S7 intervals of 1.70–1.85 for the turning-point ratio and 0.060–0.070 for ε/(k r_min²). The rule required narrowing. The particular endpoints were design choices.

**Cost to the rest of the family.** Holding the two [Duffing recheck samples](evidence/runs.json) fixed, relaxing the tolerance back to 0.1% would reduce exclusions from 217 to 26 at S5 and from 622 to 83 at S6. This comparison rescales both C1 effects by 1/10 and widens agreement and shortcut margins tenfold. Every tested C2 derivative already passed and the exemption can only expand. In the measured S6 sample the median absolute position was 0.195 m among rejected draws and 0.828 m among retained draws. Future results concern the filtered population.

## 2. Specify the ladder and rounding order (§§2–3, 5, 9, 12)

Use the [nine steps per family](tables/ladder.json) with initial positions 1, 2, 5, 6 and 7. F3 S5 uses one qubit, S6 two and S7–S9 three. No Kerr calculation was tested. Keep 64,000 output tokens for the **whole episode**, including thinking and continuations. Section 9 permits no budget change on pilot evidence. Offline solver timings cannot validate this limit.

Draw within each specified range and convert to physical parameters. Round continuous inputs to four significant figures, keep structural integers exact and retain F0's display exception. Evaluate both references and all checks on displayed inputs. Reconstructing the ratios from those inputs put 7 of 2,000 selected F4 S7 draws and 6 of 6,000 F5 double wells just outside their respective step ranges. The highest reconstructed depth was 1.800814 harmonic quanta. The closest three-term shortcut missed by 2.233τ. A second range filter after rounding would change the sample.

## 3. Specify the two gates (§§4.1, 4.4–4.5, 9)

Use the first draw from each of 2,000 distinct development streams, including rejected draws. Count a hit for each named formula at distance ≤ τ. Exclude a candidate if any listed formula lies within 2τ, including equality. Report all reasons and one first reason. Count a rejected candidate once for the narrowing rule.

Apply the 500-hit test to each formula separately within each eligible step. I recommend S3–S9 because two permitted moves can take L3 to S3 or L5 to S9. The narrower reading, S5–S7, produces the same decision here. The highest single-formula count on the four other positions was 110, at F3 S9. Apply the >1,000 rejection rule at every step. If both rules fire, first rerun the family at 10⁻⁴ in its existing absolute or relative convention, then measure the narrowed step on another fresh stream. Retain both results. Refer any unresolved breach for review.

[The runner](run.py#L74-L81) screens S3–S9. [The verifier](verify.py#L48-L51) additionally [requires](verify.py#L96) that the rerun families match the S5–S7 reading. A future S3-only trigger would fail this second assertion. Once the scope is agreed, test that case and retain the narrower comparison as a reported diagnostic.

## 4. Define failures and missing evidence (§§4.2–4.3)

Use the coarser centred derivative as the C2 denominator. Exempt an input only if both absolute changes at ±10⁻⁵ are below τ/1,000. Otherwise a zero denominator passes only when the fine derivative is also zero. The implementation checks the spacing of input numbers. This alone cannot certify the accuracy of arbitrarily small output differences.

Track the leading Fisher branch, the same ordered eigenstate or the first directed event at ±1 and ±2 display units. For a doublet use min(E₁−E₀, E₂−E₁) as the gap. The distance to the next splitting is diagnostic. Compare neighbouring events in answer units. An expectation over all modes selects no single eigenvalue.

For each required finite comparison, reject and count a residual above τ/100. Equality passes. Keep A–B, the F4 turning-point quadrature against A and both F5 convergence checks separate. The largest extra residual was 0.00005152τ. All 30,000 quadratures and both metrics for all 18,000 spectra were present. No extra check changed selection.

**Guard to add before reuse.** Stop for missing, nonfinite or unresolved required results. [The failure classifier](trial.py#L80-L90) defaults absent grid and box changes to zero. Removing both diagnostics from an in-memory copy of accepted F5 seed 11590000 still returned no failure. Require both fields explicitly and test missing values separately from valid zeros. The archived row is complete.

## 5. Keep paired tasks together and protect against repeats (§§4.1, 5–7, 9–10)

The [four identical pairs](AMENDMENTS.md#L33-L42) were accepted Ising draws. None was a truncated-ID collision. Preserve every original denominator. I recommend the following prospective rule, subject to explicit approval.

1. Retain the public SHA-256 and 12-character ID. Also compare the physical problem using its equations, geometry, initial and boundary conditions, observable, units and displayed inputs. A wording change, tolerance change or unit alias list must not disguise the same problem. Stop on a shared short ID with different full digests.
2. Include reconstructible public development tasks, including superseded and rejected design draws, and earlier pilot plans. Record a commitment to the prior list and a fixed selection order before allocating tasks. Keep private records under §7 custody. Reproducing the selection requires both the prior list and that order in addition to the seed.
3. Specify which arms share each task before selection. Section 9 schedules some pilot instances in fewer than three arms. Treat intended sharing as one instance. Add each allocated instance to the exclusion list before selecting the next one in the same plan.
4. Before exposure only, record a duplicate privately and advance the same seed's stream to the first eligible candidate. Report duplicate counts separately. Never replace an invalid episode.

**Why include the physical scale?** For the three Fisher steps, the probability of drawing a displayed (Jx, R) pair already in that step's design sample is about 0.12%. Excluding a repeated coupling ratio R alone would remove 62–65% of the raw distribution. Rescaling Jx at fixed R leaves Jx·Im β₀ unchanged. This is shared mathematical structure and remains a limitation. A broader exclusion would require a separate design assessment.

These probabilities use the [independent uniform draws](ising_quench.md) and the observed distinct displayed pairs. Sum the products of the two rounding-bin widths divided by 0.8 × 0.65. For R alone sum its distinct widths divided by 0.65. Bin widths are 0.0001 below one, 0.001 above one and 0.00055 at one, clipped at range endpoints. No future samples enter the calculation.

## Review record

The working protocol matched the [reviewed handover](README.md#authoritative-inputs) at `22879aa` byte for byte. The [measurement record](VERIFICATION.md) belongs to `b0efbd7`. Three independent reviews covered physics and ranges, numerical decisions, and sampling. The local checks passed again with 59 tests, 112,000 public-record checks, 224 numerical spot replays, nine derived files and three figures. The review used existing development evidence only. No experimental requests, spending, held-out generation, harness work or freeze occurred. Section 16 reserves protocol edits for a dated pull request.
