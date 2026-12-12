# V11 offline design checks

**12 December 2026 · Step 1 · Reviewed design v11.0.0-design · For review**

All five families meet the numerical design requirements **after revising classical dynamics**. The initial orbital step failed both shortcut and rejection thresholds. The revision reduced shortcut success there to zero in the measured sample, while the tighter tolerance rejected more Duffing cases. No inference about unaided model accuracy or tool use follows from these computations.

The selected ladder retains **86,579 of 90,000 physics candidates** (96.20%). All 2,000 separate line-fit anchors passed. Across the original samples and reruns, **every one of 112,000 method pairs agreed** within τ/100, where τ is the absolute grading margin for that candidate. The measurements include all rejected draws. The [verification record](VERIFICATION.md) covers the independent checks and replay.

## Family decisions

Each physics row covers nine selected steps of 2,000 draws each. “Peak drop” is the highest rejection rate at any one step. “Best shortcut” is the highest single-shortcut success rate at provisional L3–L5, measured before exclusion. Smaller values are better for the last three numeric columns. The reference discrepancy must be at most 0.01 in units of τ.

| Family | Decision | Tolerance | Accepted | Peak drop | Best shortcut | Max A–B distance in τ |
|---|---|---|---:|---:|---:|---:|
| F1 · Ising | Pass | 0.1% relative | 17,961 | 0.95% | 0.35% | 2.58 × 10⁻¹⁰ |
| F2 · Quench | Pass | ±0.001 | 17,590 | 3.85% | 0.70% | 6.00 × 10⁻¹² |
| F3 · Open qubits | Pass | ±0.001 | 15,915 | 37.40% | 18.70% | 1.39 × 10⁻⁹ |
| F4 · Classical | Pass after revision | 0.01% relative | 17,157 | 31.10% | 0.10% | 3.49 × 10⁻⁶ |
| F5 · Bound states | Pass | 0.1% relative | 17,956 | 0.95% | 0.10% | 1.11 × 10⁻⁵ |
| F0 · Anchor | Pass | ±0.01 m/s² | 2,000 | 0% | Exempt | 8.88 × 10⁻¹⁴ |

The [step table](tables/steps.csv) includes each original and revised cell. A selected row has `selected=1`. The [design list](tables/ladder.json) records the proposed starting levels, answer tolerances, shortcuts and **64,000 output tokens** per episode. That budget comes from the protocol. Its adequacy remains untested.

## How the ladder changes

S1, S2, S5, S6 and S7 correspond to L1–L5. The two intermediate positions and two reserves in each row allow the later pilot to adjust L3–L5.

![Reference runtimes by method and computational step, with physical tasks and provisional levels](figures/ladder.svg)

**Figure 1.** Median elapsed time for a nominal reference, on the same logarithmic scale for every row. A includes each required convergence solve. B starts with the public text. The [timing table](tables/times.csv) includes mean, median, 95th percentile and total elapsed time for each method, the additional quadrature, nudges and shortcuts.

| Independent calculations | L1 median A / B (ms) | L5 median A / B (ms) |
|---|---:|---:|
| Integer Ising row transfer / enumeration or Kaufman products | 0.0079 / 0.013 | 0.662 / 0.527 |
| Sector diagonalisation / full-space Chebyshev evolution | 0.0189 / 0.103 | 0.400 / 0.558 |
| Vectorised Liouvillian exponential / matrix-form DOP853 | 0.0271 / 0.810 | 0.481 / 9.268 |
| Time-domain DOP853 / extended-precision Taylor evolution | 1.315 / 5.191 | 5.547 / 6.869 |
| Banded finite differences / Numerov shooting with node counts | 3.433 / 9.549 | 3.342 / 17.169 |

Measured runtime sometimes falls at a higher step. The orbit is faster than driven Duffing on both solvers. Fixed grids keep the F5 primary cost nearly flat. The 2, 3, 4, 6 and 8-spin starting levels require successively larger sectors, while some bridge steps increase field complexity at fixed size. Timing depends on numerical method, hardware, concurrent work and cache state. Only a separate pilot could establish a model difficulty gradient.

## What caused rejections

![Rejection rates and most successful shortcut per selected cell](figures/gates.svg)

**Figure 2.** One tolerance counts as shortcut success. Two tolerances exclude a candidate. The top panel counts the union of failures. The bottom panel shows the largest hit rate of any one shortcut, including the trivial lists at S1 and S2.

Of 3,421 rejections on the selected ladder, 835 failed sensitivity and 2,586 had a shortcut as their first failing check. There were no failures of smoothness, discrete identity, separation, grid or box convergence. The [reason table](tables/drops.csv) reports overlapping and exclusive counts. The [shortcut table](tables/shortcuts.csv) gives every formula’s hit and exclusion rates, including zeros.

- **Ising.** All three Fisher steps passed on all draws. The smallest separation to the second zero was 628.94τ. The independent tests enumerate every configuration of each torus through 4 × 6 and evaluate the partition function at the estimated zero. The contour calculations use floating-point bounds, without formal interval certification.
- **Quench.** All 410 exclusions arose from shortcuts. The largest hit rate across all nine steps was 1.00% for the uniform-field substitution at the three-site bridge. The independent full-space solver retains every magnetisation sector.
- **Open systems.** The study uses the three-qubit option for L5. The product-state approximation succeeded on 354/2,000 L4 and 374/2,000 L5 draws. At L5, 711 draws were within 2τ of this shortcut. It was the only reason for 689 exclusions. This filtering materially changes the distribution of instances available for calibration.
- **Classical motion.** All 835 distinct sensitivity failures on the selected ladder were Duffing trajectories. For a position near zero, a small absolute displacement can consume a large fraction of the relative margin. This finite-time check does not exclude chaos at arbitrary later times.
- **Bound states.** Only the trivial answer 1 meV excluded draws (44). At L3 the ratio of quartic to quadratic potential energy at the turning point ranged from 0.782 to 1.567. All 6,000 double-well draws survived. The closest three-term instanton prediction missed by 2.233τ, near the upper depth edge. The highest depth reconstructed from displayed inputs was 1.8008 harmonic quanta. A [third basis calculation](tests/test_spectrum_audit.py) confirmed the selected spectral extremes. Further depth increases would require a fresh check.

## Why F4 changed

![Original orbit parameter plane, circular-approximation errors and outcomes of both revisions](figures/orbit.svg)

**Figure 3.** The circular linearisation at the semi-latus rectum passed on 502/2,000 original L5 draws (25.10%). The trigger was 500. The exact 95% binomial interval for that hit rate is 23.21–27.06%, so this is a close empirical decision. The rule uses the observed count. Independently evaluating the elliptic-integral expression gave the same decision. The last hit and first miss were 0.99930τ and 1.00047τ away.

| F4 sample | Draws | Rejected | L5 circular hits | L5 all rejections |
|---|---:|---:|---:|---:|
| Original nine steps at 0.1% | 18,000 | 1,884 | 502 / 2,000 | 1,757 / 2,000 |
| All nine at 0.01%, original orbit range | 18,000 | 843 | 0 / 2,000 | 0 / 2,000 |
| Narrowed L5 only at 0.01% | 2,000 | 0 | 0 / 2,000 | 0 / 2,000 |

**Sensitivity check.** Applying the original tolerance retrospectively to the fresh, original-range S7 draws gives 461 circular hits (23.05%) and 1,729 exclusions (86.45%). The tightening decision is sensitive to which sample was drawn. The narrowing decision is consistent across both samples. This [independent check](tests/test_orbit_decision.py) uses the arithmetic–geometric mean form of the elliptic integral and leaves the original decision intact.

Tightening alone eliminated the measured L5 shortcut hits. The original 87.85% drop rate independently required a narrower range. Both mandated changes are retained. S1 now uses angles from 1° to 2.2° so the small-angle period stays inside the tighter tolerance. Driven Duffing rejections rose from 77 to 622 per 2,000. The revised samples use fresh seeds, so that difference includes sampling variation.

## Numerical audit

The original 92,000 draws, 18,000 F4 rechecks and 2,000 narrower orbit draws used distinct development seeds. The totals below include superseded samples.

- 2,040,000 relative perturbations and 736,000 display-unit checks produced zero discrete-object changes. On the selected accepted sample the worst single and summed effects were 0.09989τ and 0.24757τ (limits 0.10 and 0.25). The largest tested derivative discrepancy was 8.16 × 10⁻⁶ (limit 0.10). The closest applicable gap was 268.52τ (minimum 10). See [stability](tables/stability.csv).
- All 30,000 additional pendulum and orbit quadratures agreed with A. The worst difference was 1.04 × 10⁻⁶τ. Relative grid and box changes in F5 stayed below 5.16 × 10⁻⁸ and 1.50 × 10⁻¹¹. See [solver diagnostics](tables/diagnostics.csv).
- All 2,816 [limiting-case and invariance comparisons](tables/limits.csv) passed across 56 measured cells. The worst error, divided by the larger of 1 and the expected magnitude, was 3.99 × 10⁻¹⁰. The reporting threshold was 10⁻⁸.
- Four Ising pairs produced identical public tasks after rounding, one each in S1, S7, S8 and S9. Full SHA-256 checks distinguish these identical records from truncated-hash collisions. The design counts the raw draws as specified. A future sample needs an explicit duplicate rule.

## Power and scope

[Exact two-sided McNemar enumeration](tables/power.csv) gives the following gains for 80% power under independent within-pair outcomes. Ranges span no-tool accuracy from 30% to 60% on a one-point grid. They describe assumed response probabilities.

| Complete pairs | Significance level | Required gain in percentage points |
|---:|---:|---:|
| 100 | 0.05 | 19.1–20.7 |
| 90 | 0.05 | 20.1–21.8 |
| 50 | 0.05 | 26.4–30.1 |
| 50 | 0.01, first Holm threshold | 30.8–36.1 |

Actual correlation and missing pairs could change these values. No experimental model calls, held-out generation, harness work or protocol freeze took place.

**Next decision.** Review the [proposed amendments](AMENDMENTS.md), especially F4’s tighter tolerance and the duplicate rule. The [methods](METHODS.md) and [reproduction guide](README.md) give the calculations, provenance and commands.
