# V11 protocol: a computational difficulty ladder for tool use

Design protocol `v11.0.0-design`, written and reviewed 2026-12-09 (section 18). **Not frozen, and nothing has run.**
No V11 generator, harness or model call exists yet. Values marked *provisional* are fixed later by two steps: an
offline design check (section 4.5) and a development pilot (section 9), under the rules stated here. The freeze
(section 16) then hashes this file together with the frozen ladder, code and prompts. Records will live in
`experiments/v11_computational_ladder/results/`.

**Name.** Leo's brief of 2026-12-09 called this study V4. That label belongs to the Knowledge Vault study
(`experiments/v4_knowledge_vault/`), and V5–V10 are also taken, so this study is V11 (decision D0).

**Authority.** Leo set the question and the fixed requirements in section 1.2. He made decisions D0–D6 on
2026-12-09 (section 14). Claude (Claude Code) wrote this protocol at his direction and made the choices marked
*routine* in section 14. Leo can reverse any of them before the freeze. The model that drafted this protocol belongs to
the model family under test. No model grades or judges any output (section 6).

## 1. Question and hypotheses

### 1.1 Why

V1 and V2 hit the ceiling. In V2, all 54 answers were correct with no tool, with an optional tool and with a required
tool, so the score separated nothing. V5 and V6 hit the opposite problem. No-tool accuracy fell from 4/4 at level 1 to
0/4 at level 2, mostly through 60 s timeouts and abstentions: a cliff, not a ladder. `RESEARCH_ROADMAP.md` (H1) already
says what is needed: tasks where direct answers fail.

V11 asks: **on numerical physics problems that are hard to compute but exactly checkable, how much does a
code-execution tool raise accuracy, and does the system choose the tool more often where it would otherwise fail?**

### 1.2 Fixed by Leo's brief

- **Hard and checkable.** Hard means computationally hard and exactly checkable, never ambiguous. Every task has one
  numeric answer with a unit and a stated tolerance.
- **No model judges a model.** Each instance comes from a seeded generator. Two independent numerical methods compute
  its reference answer and must agree, and a conditioning check must pass. An instance that fails either check is
  dropped before any model sees it.
- **Five levels per family.** Level 1 is doable in the head; level 5 needs real computation. A pilot on development
  seeds calibrates the ladder so that no-tool accuracy at the upper levels falls between about 30% and 60%. Held-out
  seeds are drawn only after the freeze.
- **Isolation.** The system under test can never read generators, seeds or reference answers. V2's trace audit stays,
  extended to flag any read outside the working directory.
- **Invalid episodes.** An episode stopped by a safeguard, a rate limit or a harness error is invalid, not wrong. The
  counts are reported, and safeguards are not routed around.
- **Families**, from Leo's own physics: finite Ising lattices, up to the Fisher zero nearest the real axis; spin-chain
  quenches by exact diagonalisation; small open quantum systems under a Lindblad equation; nonlinear classical dynamics
  and perturbed orbits; anharmonic and double-well eigenvalues. Line fitting stays as the level-1 anchor.

### 1.3 Hypotheses

| ID | Statement | Test | Status |
|---|---|---|---|
| H1 | At levels 4 and 5, accuracy with the required tool is higher than with no tool | paired difference on about 100 instances, exact McNemar test, two-sided α = 0.05 | primary, confirmatory |
| H2 | The required-minus-none difference grows with level | permutation trend test (section 11) | secondary |
| H3 | Optional-tool uptake rises with the no-tool failure rate | exact trend test across levels, and an exact level-stratified test (section 11) | secondary |
| H4 | Optional against required accuracy, by level and family | descriptive | exploratory |

H1 predicts a positive difference. A difference in the other direction is reported, and it counts as no support.

H2 is expected to follow partly from the calibration itself, because no-tool accuracy is built to fall with level. It
is read together with required-arm accuracy by level. Its informative part is whether that accuracy holds up as the
level rises.

## 2. System under test

| Setting | Value |
|---|---|
| Model | `claude-opus-5-5` (D1b) |
| Route | Anthropic Messages API over HTTPS, using an API key that belongs to a dedicated workspace (D1a, section 12) |
| Effort | `output_config.effort = "high"`, as in V1–V3 (routine) |
| Thinking | adaptive. It is always on for this model and cannot be disabled. Display stays at the default, which returns thinking blocks with a signature and no text |
| Sampling | provider defaults. This model rejects non-default `temperature` and `top_p`, and the API has no seed |
| System prompt | one neutral sentence, `You are a helpful assistant.` (V3's) |
| Output budget | 64,000 tokens per episode, thinking included (*provisional*). The prompt states the budget |
| Tools | none, or Anthropic's server-side code execution tool (section 5). The tool version is pinned when the harness is built |
| Transport | streaming (section 6 says when a transport problem makes an episode invalid) |

The unit measured is the model plus the API's server-side tool loop, including the code sandbox. Each response shows
the `model` field, the content blocks (thinking blocks, which carry no text; text; code-execution calls with their
code and outputs), the stop reason and the usage report. Three things are not observable: the thinking text, the
provider's internal routing, and the package versions in the code sandbox, which the documentation does not pin.
Probes record those versions (section 8).

**Documented facts this design relies on.** A subagent checked these in Anthropic's documentation on 2026-12-09, and
they are re-checked when the harness is built:
- List price for `claude-opus-5-5` is $4 / $20 per million input / output tokens; thinking is billed as output.
- With thinking on, this model rejects forced tool use (`tool_choice` of `any` or `tool`) with a 400 error.
- The code execution tool runs Python 3.11 with no internet access, 1 CPU and 5 GiB of memory, with NumPy, SciPy, SymPy
  and mpmath preinstalled; versions are not documented. A container can be reused by ID for up to 30 days.
- A safety refusal arrives as `stop_reason: "refusal"` with a category, and the `cyber` category can fire on benign
  mathematical work for this model.
- A request goes to another model only if the caller opts in to fallbacks; when it does, the usage report shows a
  `fallback_message` iteration.

Sources: platform.claude.com/docs/en/about-claude/pricing, /build-with-claude/effort, /build-with-claude/thinking,
/agents-and-tools/tool-use/code-execution-tool, /build-with-claude/handling-stop-reasons,
/build-with-claude/refusals-and-fallback, /api/rate-limits, /api/errors.

## 3. Tasks: five families on five levels, plus an anchor

**Rules for every family except F0** (F0 keeps V1's format; see its entry):
- **One answer.** Every instance asks for one real number in a stated unit. The prompt names the unit as a plain
  ASCII string (`1/meV`, `m/s^2`, `1` for a dimensionless number). A short list of accepted variants for each unit is
  frozen with the prompts, as V1 did, so unit conversion is not what is tested.
- **Explicit model.** The prompt writes out everything needed to compute the answer, with no named conventions. That
  means the Hamiltonian or equation of motion, each jump operator with its rate, the initial state, the boundary
  conditions and the measured quantity, all as formulas. The task block ends with a parameter list in a fixed
  `name = value unit` format.
- **Display.** Continuous inputs are shown as decimals with 4 significant figures; integers such as N or L are exact.
  The reference is computed from the displayed strings, never from hidden generator values (V1's rule).
- **Tolerance.** τ is relative, 10⁻³ × |reference|, unless a family states an absolute tolerance (*provisional*;
  section 4.5). The prompt states τ in words, as a family constant ("within 0.1% of the exact value" or
  "within ±0.001"). No prompt contains any number computed from the reference.
- **Precision request.** The reply is asked for at least 6 significant figures. This is an instruction, not a grading
  rule: only τ decides correctness (section 6).
- **Steps and levels.** Each family has an ordered list of steps. A step fixes the system size, the regime and the
  quantity asked. The design check fixes this list before any model call. Each list includes at least two steps
  beyond the provisional L5 and at least two between L2 and the provisional L3, so the pilot has room to move.
  A level is a position on the list, with L1 < L2 < L3 < L4 < L5. The pilot may move only L3–L5 (section 9).
- **No memorised values.** Parameters are drawn continuously, so no instance has a published value. Textbook exact
  results (the infinite lattice, the harmonic limit, pure-power scaling laws) are on the step shortcut lists
  (section 4.4).

The ladders below are *provisional* starting points. Each family lists *candidate shortcuts*; section 4.4 says how
they apply step by step.

**F1. Finite Ising lattices.**
- *System:* spins s = ±1 on an Lx × Ly square lattice with H = −Jx Σ s s′ over horizontal bonds − Jy Σ s s′ over
  vertical bonds, and no field. Jx > 0 and Jy > 0 are in meV, and Jy/Jx is drawn continuously and shown as a decimal.
  Temperature is given as k_B T in meV. A direction is periodic only when its length is at least 3, so no bond is
  doubled; otherwise it is open.
- *Quantity:* one of
  - the internal energy per spin, u = ⟨H⟩/N, in meV;
  - the specific heat per spin, c = (⟨H²⟩ − ⟨H⟩²)/(N (k_B T)²), unit 1;
  - Im β₀ of the leading Fisher zero, in 1/meV. β₀ is the zero of Z(β) with Re β > 0 and the smallest positive
    Im β. The real axis is the physical one, β = 1/k_B T. The prompt for this quantity gives no temperature.
- *Ladder:* L1 u, open chain of 4 spins; L2 u, 2×3 open lattice; L3 c, 3×3 torus; L4 c, 4×4 torus; L5 Im β₀,
  torus with Lx, Ly between 3 and 8.
- *Method A:* the exact two-variable density of states (integer counts by horizontal and by vertical bond sum), found
  by a row transfer matrix. u and c are finite sums over it. β₀ comes from Newton iteration on that sum, with an
  argument-principle count confirming that no zero has a smaller positive Im β.
- *Method B:* Kaufman's 1949 closed form for the finite anisotropic torus, verified against enumeration in the design
  check, with the same zero search. Open lattices use brute-force enumeration in an independent code path.
- *Candidate shortcuts:* Onsager's infinite-lattice u, c and β_c; first-order high-temperature expansion;
  ground-state energy; mean field.

**F2. Spin-chain quench, by exact diagonalisation.**
- *System:* an open chain of N spins ½ with H/ħ = Σ_j J (S^x_j S^x_{j+1} + S^y_j S^y_{j+1} + Δ S^z_j S^z_{j+1}) +
  Σ_j h_j S^z_j, where S = σ/2. J and h_j are angular frequencies in rad/ps, Δ is dimensionless and t is in ps. The
  initial state is the Néel state |↑↓↑↓…⟩.
- *Quantity:* the imbalance I(t) = (1/N) Σ_j (−1)^{j+1} ⟨σ^z_j(t)⟩, unit 1, absolute tolerance τ = 10⁻³
  (*provisional*).
- *Ladder:* L1 N = 2, uniform field, where I = cos(Jt); L2 N = 3; L3 N = 4; L4 N = 6; L5 N from 8 to 12.
- *Method A:* dense diagonalisation in the fixed-magnetisation sector, then spectral time evolution.
- *Method B:* Chebyshev or Taylor propagation in the full 2^N space, without symmetry reduction.
- *Candidate shortcuts:* I = 1; I = 0; the second-order short-time expansion; the free-fermion (Δ = 0) value; the
  uniform-field value.

**F3. Open quantum systems, Lindblad equation.**
- *System:* dρ/dt = −i[H/ħ, ρ] + Σ_k γ_k (L_k ρ L_k† − ½{L_k†L_k, ρ}). Every prompt writes H, each L_k with its rate
  γ_k, the initial state and the measured projector or operator as explicit formulas. Rates are in μs⁻¹, frequencies
  in rad/μs and times in μs.
- *Quantity:* a population at time t (unit 1, absolute τ = 10⁻³), or a steady-state mean photon number (unit 1,
  relative τ).
- *Ladder:* L1 decay of an excited two-level atom; L2 resonantly driven, damped two-level atom; L3 detuned drive with
  decay and dephasing; L4 two coupled, driven, damped qubits; L5 a driven, damped Kerr oscillator (steady-state
  ⟨a†a⟩, with convergence in Fock-space truncation checked) or three qubits.
- *Method A:* vectorised Liouvillian with a matrix exponential or eigendecomposition; the steady state is its null
  vector.
- *Method B:* direct integration of ρ(t) in matrix form with an adaptive eighth-order Runge–Kutta method; the steady
  state comes from long-time integration with a convergence test.
- *Cross-check for the Kerr step:* the exact steady state of Drummond and Walls (1980), which has no truncation,
  may serve as a third reference.
- *Candidate shortcuts:* the initial value; the steady state, when a transient is asked; the undriven or undamped
  value; for the multi-mode steps (L4–L5), the semiclassical (mean-field) value.

**F4. Nonlinear classical dynamics and perturbed orbits.**
- *Systems:* a pendulum; the Duffing oscillator m ẍ + c ẋ + k x + k₃ x³ = F cos ωt from given x(0) and ẋ(0), in SI
  units; and a bound orbit in V(r) = −k/r − ε/r³.
- *Quantity:* a period (s); a position x(t) (m); or the apsidal advance per radial period (rad, positive for prograde).
  Relative tolerance.
- *Ladder:* L1 exact period of a pendulum at amplitudes up to 5°, where the small-angle formula is within τ; L2 exact
  pendulum period at large amplitude; L3 undamped Duffing x(t); L4 driven, damped Duffing x(t) in a non-chaotic regime;
  L5 apsidal advance in −k/r − ε/r³.
- *The L5 orbit* is given by its turning points r_min and r_max, shown with m, k and ε. The generator keeps only
  bound orbits below the top of the effective-potential barrier.
- *Method A:* an adaptive DOP853 integrator at relative tolerance 10⁻¹² with event location.
- *Method B:* Taylor-series integration in extended precision (mpmath). Periods and apsidal angles also come from
  tanh–sinh quadrature of the integral between turning points.
- *Cross-check for L5:* the exact advance is a complete elliptic integral, so it may serve as a third reference. The
  pilot measures whether L5 can be solved by hand this way.
- *Candidate shortcuts:* the small-amplitude formula; first-order perturbation theory; the linearised solution; the
  1/r² analogue, ε/r³ replaced by (ε/p)/r² with p the semi-latus rectum.
- *Chaos:* chaotic or near-separatrix instances fail the conditioning check (section 4.3) and are dropped.

**F5. Anharmonic and double-well eigenvalues.**
- *System:* H = p²/2m + V(x), with ħ²/2m given in meV·nm² and the parameters of V in meV and nm. E₀ denotes the ground
  state.
- *Quantity:* an eigenvalue E_n in meV, or the tunnel splitting E₁ − E₀ in meV. Relative tolerance.
- *Ladder:* L1 harmonic E_n; L2 ground state with a weak quartic term; L3 ground state of a mixed well a x² + b x⁴,
  with both terms comparable at the classical turning point; L4 E_n (n = 2–4) of an asymmetric anharmonic well;
  L5 splitting of a symmetric double well V₀(x²/a² − 1)², about 1–1.8 ħω deep (*provisional*), where ħω is the
  harmonic quantum at a well minimum.
- *Method A:* high-order finite differences or Chebyshev collocation, with grid and box convergence checked.
- *Method B:* diagonalisation in a harmonic-oscillator basis in extended precision, or Numerov shooting with node
  counting. A deeper L5 well would need method A in extended precision with separate even- and odd-parity solves.
- *Candidate shortcuts:* the harmonic approximation at the minimum; first- and second-order perturbation theory;
  scaling of a published pure-power eigenvalue; the instanton series for the double well truncated at 1, 2 and 3
  terms. With g = ħω/(32V₀), that series is ΔE = (2ħω/√(πg))·e^{−1/(6g)}·(1 − 71g/12 − 6299g²/288). At the depths
  given for L5, all three truncations miss by more than 2τ.

**F0. Line-fit anchor, level 1 only.**
- *Task:* V1's generator (`src/tasks.py`) with new seeds: the least-squares slope in m/s², with tolerance ±0.01 m/s²
  absolute, V1–V2's rule.
- *Format:* F0 keeps V1's display (times to 1 decimal, velocities to 2) and is exempt from the display rule and from
  sections 4.3–4.4.
- *References:* V1's floating-point closed form and its exact-fraction calculation.
- *Purpose:* it is expected at the ceiling (V1 12/12, V2 54/54 with no tool), so it checks the harness and the prompt
  (F9 in section 13).

Considered and not adopted: scattering phase shifts, second virial coefficients and coupled normal modes. None of them
adds a kind of computation that the five families lack.

## 4. Generators and reference checks

**4.1 Generator.** There is one generator per family. Its inputs are the family, the step, the split and the seed.

- **Random stream.** A random generator is keyed on (`V11`, family, step, split, seed), as in V5. Draws happen in a
  fixed order, and a rejected candidate advances the stream. Each seed yields one instance: the first candidate in its
  stream that passes sections 4.2–4.4.
- **Two records per instance.** The *public* record is the task block and the accepted units. The *key* record holds
  the seed, the reference, both methods' values, the margins of every check and the dropped candidates with their
  reasons.
- **Opaque ID.** The instance ID is the first 12 hexadecimal digits of the SHA-256 of the public record, so it carries
  no seed.
- **No labels.** No prompt shows a family code, level, step, split, seed or instance ID, and a test asserts this.

**4.2 Two independent methods.** Methods A and B use different algorithms, implemented separately. Two wrappers around
the same library routine do not count. Method B builds its model from the rendered public prompt, using its parameter
list, in code written separately from the generator. A mismatch between the prompt text and the generator therefore
shows up as a disagreement. The methods must agree to within τ/100. A disagreement drops the instance and is counted.

**4.3 Conditioning check (Leo's "nudge").** Method A is recomputed with each displayed input nudged. Structural
values are not nudged: integers such as N or L, exact ratios, and zeros. Every nudge uses a precision at least 100
times finer than the smallest change being tested. The instance is kept only if:
- **C1, sensitivity.** |r(p_i(1 ± 10⁻⁶)) − r| ≤ τ/10 for each nudged input, and the sum over inputs of the larger of
  the two changes is at most τ/4. This admits a logarithmic sensitivity up to about 100 per input, and drops chaotic
  and near-singular instances.
- **C2, smoothness.** The derivative estimated from relative nudges of 10⁻⁶ agrees within 10% with the one estimated
  from nudges of 10⁻⁵, unless the change at 10⁻⁵ is below τ/1000. The same discrete object (eigenvalue index, zero,
  event count) is selected at nudges of ±1 and ±2 display units.
- **C3, gap.** The selected eigenvalue, zero or event is separated from its nearest competitor by at least 10τ, in the
  answer's units. For the Fisher zero, the competitor is the zero with the next-smallest positive Im β among zeros with
  Re β > 0.

**4.4 Shortcut exclusion.** Each step has its own shortcut list, written as explicit formulas and drawn from its
family's candidates. Two rules apply:
- The closed form that defines a step is never a shortcut for that step.
- At L1 and L2, only trivial values are excluded: the initial value, 0, 1, and the ground-state or infinite-temperature
  limit.

An instance is dropped if any shortcut on its step's list lies within 2τ of the reference.

**4.5 Design check (offline, no model calls).** For each family and step, the generator draws 2,000 candidates on
development namespaces. The design check then reports:
- drop rates, by reason;
- agreement between methods A and B, and any third reference;
- for each step, a closed-form or limiting-case check that exercises every parameter, where such a check exists;
- run time of each method;
- the pass rate of each named shortcut before exclusion.

Two rules are fixed now:
- If any shortcut passes in 25% or more of candidates at L3–L5 (V3's proxy standard), that family's tolerance is
  tightened to 10⁻⁴ and the check is rerun.
- A step that drops more than half its candidates has its parameter range narrowed.

The design check also fixes each family's step list, the tolerances and the 64,000-token budget. Its scripts and
outputs are committed before any model call.

**4.6 Reporting.** Drop counts by family, level and reason are reported for the pilot set and the held-out set.

## 5. Conditions and episode

Every instance runs in all three arms (D2):

| Arm | Tools sent | Arm sentence |
|---|---|---|
| none | no `tools` parameter | `No tools or code execution are available. Compute the answer yourself.` (V2's wording, decision V2-4b) |
| optional | the code execution tool | `You may use the code execution tool.` |
| required | the code execution tool | `You must use the code execution tool to compute the answer.` |

**Required arm.** The API cannot force a tool call while thinking is on (section 2), so "required" is an instruction.
An episode complies if at least one code execution returns a result before the final answer. H1 compares arms as
assigned (intention to treat).

**Prompt.** Each prompt has four parts: the task block (with τ, section 3), the arm sentence, the budget sentence
(`Your reply, including all reasoning, is limited to 64,000 tokens.`) and the reply format. Only the arm sentence
differs between arms (V3's one-slot design).

**Reply.** The final text must be exactly one JSON object, with no code fences:
`{"type": "final", "value": <number>, "unit": "<unit>"}`. The value must be a JSON number. There is no abstain option
(routine).

**Episode.**
- **Fresh state.** Each episode is a fresh conversation with one user message. The first request of an episode never
  passes a container ID, so every tool-arm episode starts in a fresh, empty container.
- **Continuations.** The server runs the code-execution loop. When a response stops with `pause_turn`, the harness
  sends the conversation back with the response appended, at most 3 times. Each continuation passes the container ID
  returned in the episode's first response, so the episode keeps its files. This behaviour is re-checked against the
  documentation when the harness is built. A continuation is not a retry.
- **Budget across continuations.** Each continuation sets `max_tokens` to 64,000 minus the output tokens the episode's
  earlier responses reported. If none remain, no request is sent and the episode is `budget_exhausted`.
- **No second turn.** There is no revision turn and no feedback. V3's pilot saw a revision turn change a correct answer
  into a wrong one.

**Order.** Instances run in a shuffled order within a block. Each instance's three arms run back to back, in a shuffled
order (V2's scheme). The plan is seeded and written before the first call.

## 6. Scoring and outcome classes

**Correct** means all of the following hold:
- the final text parses as one JSON object with `"type": "final"`;
- `value` is a finite JSON number;
- `unit` is in the instance's accepted list;
- |value − reference| ≤ τ, absolute or relative as the family states.

The 6-figure request is an instruction to the model and is not graded. Grading is deterministic code. Nothing is
repaired.

| Class | Outcomes | Counted as |
|---|---|---|
| Graded | `correct`; `wrong_value`; `wrong_unit`; `malformed` (no single JSON object, including prose, a refusal written as text, or "cannot compute"); `budget_exhausted` (see below) | correct or wrong (D5) |
| Invalid | `safeguard` (stop reason `refusal`, with its category recorded); `rate_limited` (429); `overloaded` (529); `spend_limit`; `transport` (see below); `harness_fault` (including a request cap reached in the middle of an episode); `audit_violation` (section 8) | not graded; counted in every table (Leo's rule) |

**Budget exhaustion (D5)** covers every way an episode runs out of the budget the prompt states before giving a final
answer:
- the stop reason is `max_tokens` or `model_context_window_exceeded`;
- the output budget is spent, or the continuation cap is reached;
- a continuation is rejected because the conversation no longer fits the context window.

**Transport** problems are faults of the connection or provider, not of the system under test:
- no streamed event of any type, `ping` included, for 300 s (the longest gap between events is recorded per episode);
- a dropped connection;
- an HTTP error other than those above;
- a request still open after 2 hours, far longer than a 64,000-token reply should need. The pilot reports the longest
  request.

A tool error inside a response is graded as usual, because the sandbox is part of the unit measured. This covers
errors in the model's own code and errors from the code tool itself.

**Declared differences.**
- `docs/methodology.md` and V3 grade a classifier refusal as an outcome; V11 treats it as invalid, by Leo's rule.
- V2 and V3 graded a timeout as `missing_output`. In V11 the system's own limit is the token budget, which is graded
  under D5. The 300 s silence rule and the 2-hour limit measure the connection, so they make an episode invalid.

Invalid episodes are not retried, repaired or replaced. Text produced before a refusal is discarded, as the
documentation says it should be, and kept only in the raw trace.

## 7. Isolation and leak controls

- **What the model sees.** The model receives the prompt and nothing else. V11 uses no files, Files API, MCP or web
  tools. The code container runs on Anthropic's servers, has no internet access and holds nothing from this project.
- **Containers.** Within a tool-arm episode, every container ID the responses report must be the same. A second ID
  within an episode, or one ID seen in two episodes or in a probe and an episode, is an `audit_violation`.
- **Generators, seeds and keys** stay on the harness machine. The request builder accepts only the public record.
- **Leak test.** Before each pilot round and before the held-out run, a separate step builds every planned first
  request and checks its harness-authored parts: the system prompt, the tools and the user message. It asserts that
  they contain no key field or seed and, once the displayed inputs are removed, no reference value written to 4
  significant figures. This is adapted from V1–V2's checks, which also remove the displayed data first. It also asserts
  that the tolerance text is identical across every instance of a family. The request hashes are logged, and the audit
  compares each sent first request with them (section 8). The model's own output is not scanned, because a correct
  answer would match.
- **Keys stay with the grader.** The runner never loads the key file, and episode records hold no reference or grade.
  In the pilot, a separate grader scores each round after it ends. In the held-out run, grading runs once, after the
  run stops (section 16, step 9).
- **Held-out custody (routine).**
  - One frozen command draws the held-out seeds once, from the operating system's random source, into a write-once
    file (V4's `write_new`, `experiments/v4_knowledge_vault/src/common.py`).
  - Its SHA-256 enters the event log before any instance is generated. A rerun reuses that file.
  - Before the first held-out call, a SHA-256 commitment to the seed file, the public file and the key file is
    committed.
  - The seeds, the public held-out file and the keys stay out of git (gitignored, file mode 0600) until the run is
    sealed, and are published with the results. The generators are public, so the public file would give away the
    keys.
  - This repository is public, and earlier studies committed their keys in plain form before running. V11 does not.
- **Development seeds** come from a fixed, public range in their own namespace and are never reused. They are disjoint
  from the held-out seeds by construction.
- **No feedback.** No episode learns its result or sees another instance.

## 8. Trace audit and stop rules

V2's per-call audit, adapted to the API, makes an episode `audit_violation` (invalid) and stops the batch if any of
these occur:
- a response lacks `model`, `usage` or `stop_reason`;
- the response `model`, or any model named in the usage report, differs from `claude-opus-5-5`;
- a usage iteration has a type outside an allow-list fixed before the pilot. The allow-list starts from V2's rule
  (`message` only) and can be extended only from the documentation and the first probe. A `fallback_message`
  iteration is never allowed;
- a content block type falls outside the arm's allowed set. The none arm allows `thinking`, `redacted_thinking` and
  `text`. The tool arms also allow code-execution `server_tool_use` blocks and their result blocks;
- there is any server tool other than code execution, or any client `tool_use` block;
- a container ID breaks the rule in section 7;
- a tool output shows a completed network transfer or package installation (frozen patterns, such as pip's
  `Successfully installed`);
- the first request of an episode differs from the request built from the frozen template and the public record;
- a continuation differs from the previous request in anything except the appended response, the container ID and
  `max_tokens`.

**Reads outside the working directory (Leo's extension).** The read audit is a lexical scan of every code-execution
input: bash commands and every text-editor field. Its patterns are frozen and unit-tested with the harness. It is not
a record of reads, and it cannot see paths computed at run time. It flags:
- absolute paths outside the container's working directory, `~` or `$HOME`, and `..` traversal;
- reads of environment variables;
- network or package-installation attempts (`pip`, `curl`, `socket`, `urllib` and similar);
- a tool output that shows a file the episode did not create.

The pilot reports the flag rate by pattern.

**Flag review.** Leo, or a person he names, reviews flagged episodes from records that show the code, the tool
output and the arm, but no grade. No model makes this decision. The decisions are logged before grading. A flagged episode is invalid if its tool output shows instance
information that the episode neither computed nor received in its prompt. Examples are a file the episode did not
create or a network response. Such an episode counts towards F7. The count of flags is reported.

**Probes.** A probe runs before the pilot, after the pilot, and before and after the held-out run. Each probe is one
required-arm episode that asks the code tool to print the working directory, list its contents and print the Python,
NumPy, SciPy, mpmath and SymPy versions. Probe calls count towards the budget.
- The read audit uses the working directory reported by the first successful probe.
- A probe that is refused or errors, or whose working directory or listing differs from the first successful probe's,
  stops the phase for Leo's decision.
- Version changes between probes are reported, because the sandbox is not pinned.

**Recorded per request:**
- hashes of the request and the response;
- model, stop reason and its category;
- usage: input, output, cache-write and cache-read tokens, and server-tool counts;
- container ID (redacted in public records);
- elapsed time, the longest gap between streamed events, and rate-limit headers.

Raw responses go to gitignored `results/raw/`. User paths and request IDs are redacted when the public records are
written, as in V3.

**Stop rules.** The batch stops on:
- any `audit_violation` or `harness_fault`;
- the harness's spend cap or the provider's spend limit;
- the episode cap or the request cap;
- three consecutive `transport`, `rate_limited` or `overloaded` episodes;
- five `safeguard` stops in one phase. Wording is never changed to avoid a classifier.

**Resuming.** After any stop, the batch resumes only on a dated note from Leo, at the next planned episode that has not
been attempted. Decisions to resume are made from records without grades. Attempted episodes are never replayed, and a
resumed run does not count as truncated under F8. The safeguard counter restarts after each of Leo's decisions.

Two rules protect the record:
- **Launch rule.** An episode starts only if the spend so far plus the episode's reserve fits under the phase cap
  (section 12).
- **No replay.** An attempt record is written before an episode's first request, and an interrupted episode is never
  replayed (V2's rule). Pacing by the rate-limit headers is allowed; retries are not.

## 9. Pilot: calibration on development seeds

**Purpose.**
- Place L3–L5 so that no-tool accuracy, pooled over families, is in [30%, 60%] at L4 and at L5.
- Check the harness live.
- Measure tokens and cost.

Pilot episodes are graded after each round, because the adjustment rule needs grades. Development instances are never
scored.

**Round 1 (162 episodes).**
- No tool on 5 families × 5 levels × 4 development instances: 100 episodes.
- Optional and required on 1 development instance per family and level: 50 episodes.
- Anchor: 4 instances × 3 arms = 12 episodes.

**Adjustment rule.** The rule applies after rounds 1 and 2 only. Each L3–L5 cell (one family at one level) moves at
most one step, counting valid episodes only:
- with at least 3 valid episodes, all correct: one step harder;
- with at least 3 valid episodes, none correct: one step easier;
- anything else: no change. A `safeguard` stop never causes a move.

Cases the rule does not move:
- If adjacent cells request opposite moves, such as a 4/4 L4 under a 0/4 L5, neither moves, and the pair is reported
  as a cliff.
- A move that would push another level, reach L2's step or leave the step list is not made, and is reported.
- If a cap cuts a round short, a moved cell with no new data returns to its last measured step.

**Rounds 2 and 3.** Only the cells moved by the previous adjustment run, with 4 fresh development instances each,
no tool only: at most 60 episodes per round. Nothing moves after round 3.

**Confirmation round.** The latest rounds of cells that did not move were selected by the rule, so their counts lean
towards the band. The confirmation round therefore runs:
- 4 fresh development instances with no tool at every final L4 and L5 cell (40 episodes);
- optional and required on 1 fresh development instance at the final step of each L4–L5 cell that moved (at most 20
  episodes), so that the tool arms, their costs and the sandbox are checked at the steps the held-out run will use.

**What the pilot may change.**
- The step positions of L3–L5.
- Once, the prompt wording, for format failures caused by the wording (for example fenced JSON), re-checked on the
  affected cells (V2's rule G-c).

Nothing else changes on pilot evidence: not the tolerances, families, quantities, arms, budget, model, effort, grader
or analysis.

**Freeze gate.** Every condition must hold:
- (a) every request passes the audit;
- (b) at most 2 invalid episodes among each tool arm's 29 round-1 episodes; at most 5% of all no-tool episodes and
  at most 10% of no-tool L4–L5 episodes. Invalid counts among later tool episodes are reported;
- (c) wording-caused format failures (code fences, text around valid JSON), among valid episodes that ended with a
  final text, are below 5% in each arm. Prose replies and `budget_exhausted` episodes are reported but not gated;
- (d) required-arm compliance is at least 80%;
- (e) pooled no-tool accuracy at L4 and at L5 lies within [25%, 65%]. It uses all valid episodes at each cell's final
  step, about 40 per level;
- (f) the no-tool anchor scores at least 3/4.

**Freeze request.** The request lists each family's no-tool counts at the final L4 and L5 steps, and flags every cell
at 0% or 100%. This guards against a pooled band built from family cliffs, the V5–V6 pattern. Leo weighs the flags in
his freeze decision.

A failed gate stops the study for Leo's decision. Nothing is changed in order to pass it.

Pilot uptake is reported only. Whether H3 can be tested is decided on the held-out data (section 11).

**Caps:** at most 350 episodes, 700 requests and $140 (section 12).

## 10. Held-out run

**Seeds and instances.** After the freeze, held-out seeds are drawn, instances are generated and checked, and the
commitments are committed (section 7).

**Sample (D4).**
- 10 instances per family per level: 50 per level, 250 in total.
- Each instance runs once in each of the 3 arms: 750 episodes.
- Anchor: 10 instances × 3 arms = 30 episodes.
- Planned total: 780 episodes.

Instances are the unit of inference, so no instance is repeated.

**Order.** Levels 5 and 4 run first, in one interleaved block, then levels 3, 2 and 1, then the anchors. If the budget
stops the run early, the primary comparison is already complete.

**Projection gate at the freeze.**
- **Projection.** Projected held-out spend is the sum, over planned episodes, of the pilot's cost per episode for that
  level and arm. For each level and arm the projection takes the larger of the mean and the 80th percentile, using
  final-step data where it exists.
- **Reduction.** If the projection exceeds the remaining budget, the plan shrinks in this order until it fits: L1 and
  L2 to 6 instances per family, then L3 to 6 per family, then the anchors to 6. L4 and L5 are never reduced.
- **No fit.** If the plan still does not fit, the held-out run does not start. Leo then decides between more budget
  and a smaller L4–L5 sample, with the power enumeration rerun.
- **Timing.** The gate is applied before any held-out seed exists, and the result is recorded in the manifest.

**Approval.** The held-out run starts only with Leo's recorded approval.

## 11. Analysis (fixed at the freeze)

**Unit of inference:** the instance. Each instance has one episode per arm.

**Primary (H1).**
- **Data:** the complete pairs at L4–L5, meaning instances whose none and required episodes are both valid.
- **Estimate:** Δ = accuracy(required) − accuracy(none).
- **Test:** the exact McNemar test on the discordant pairs, two-sided α = 0.05.
- **Intervals:** Newcombe's paired score interval, and a seeded percentile bootstrap over instances with 10,000
  resamples.
- **Power:** when no-tool accuracy is 30–60%, the smallest Δ detected with 80% power is about 0.20 at n ≈ 100 pairs
  and about 0.22 at n = 90. This assumes outcomes are independent within an instance; positive correlation raises the
  power. The figures come from an exact enumeration, recomputed and committed in the design check.

**Sensitivity analyses for H1.**
- (i) Bounds: invalid episodes counted wrong under required and right under none, then the reverse.
- (ii) Excluding instances where either arm ended `budget_exhausted` or `malformed` (D5).
- (iii) Leave one family out: H1 re-tested by exact McNemar with each family removed in turn, with the per-family Δ.
- (iv) Required episodes that complied.

**Differential invalidity.** Invalid rates are reported per arm and level. The none–required gap at L4–L5 is reported
beside H1. F4 applies only when that gap exceeds 5 points and a bound from (i) reverses the sign or the significance
of H1.

**Secondary.** Secondary p-values are unadjusted and not confirmatory, except within the per-level Holm family.
- **Per-level contrasts.** Required − none at each level, by exact McNemar with Holm over the five levels. About 0.30
  is detectable at n ≈ 50 before adjustment, and about 0.37 at Holm's first step. Optional − none and
  required − optional are tested by exact McNemar with Newcombe intervals.
- **H2.** A one-sided permutation test (10,000 seeded permutations of the level labels) of the correlation between
  level (1–5) and the per-instance difference, required minus none, on non-anchor instances whose two episodes are
  both valid. It is reported with required-arm accuracy by level.
- **H3 (a), trend.** An exact one-sided permutation trend test of optional uptake across L1–L5, using the
  Cochran–Armitage statistic with level scores 1–5. It uses non-anchor instances with a valid optional episode, and
  answers whether uptake rises as the no-tool failure rate rises.
- **H3 (b), within level.** An exact level-stratified conditional test, one-sided, of whether uptake is higher on
  instances the none arm got wrong. It uses non-anchor instances whose none and optional episodes are both valid.
- **When H3 is tested.** Each H3 test runs only if its smallest attainable one-sided p-value under the observed
  margins is at most 0.05; otherwise it is descriptive. Neither H3 test is confirmatory, and both are reported.
- **Compliance** by level.

These H3 tests and the attainable-p rule are new code: `stats_v3.py` has neither.

**Descriptive.**
- Accuracy by family × level × arm, with Clopper–Pearson intervals.
- Counts of every outcome class by arm and level.
- log₁₀ relative error.
- Wrong answers that fall within τ of a named shortcut.
- Tokens, latency, cost and cost per correct answer.
- Code executions and continuations per episode, flagged audit events and drop counts.
- Whether the ladder is monotonic.
- The anchor next to V1–V2.

**Optional-arm split.** Correctness split by whether the optional arm used the tool is descriptive, not causal
(V2's rule).

**Statistics code.** The statistics reuse V3's standard-library functions where they exist
(`experiments/v3_instruction_compliance/src/stats_v3.py`: Clopper–Pearson, Holm, bootstrap).

## 12. Budget (D6)

**Total: $400.** It covers every V11 model call: probes, pilot and held-out run, at list price. The ledger prices every
billed usage field: input, output, cache writes and cache reads. Code-execution container time falls inside the free
monthly allowance at this scale.

**Provider limit.** A dedicated workspace has a $400 spend limit, and its only API key is V11's. The documentation says
that usage elsewhere, for example Claude Code, may not count against a default workspace's limit.

**Harness caps.**
- Pilot, including its probes: at most $140, 350 episodes and 700 requests.
- Held-out: at most what remains after the pilot, less $5 held back for the closing probe; 800 episodes; 2,400
  requests (the worst case is 260 + 520 × 4 = 2,340).
- Per episode: at most 64,000 output tokens across at most 4 requests.

**Launch reserve per episode.**
- Pilot: $2.10 for a no-tool episode, above the $1.28 that 64,000 output tokens cost. $4.10 for a tool-arm episode:
  64,000 output tokens plus about 700,000 input tokens, because each server-side iteration re-reads the context.
- Held-out: the larger of the pilot reserve and twice the highest episode cost the pilot observed in that arm.
- Requests: a tool-arm episode starts only if the request cap leaves room for 4 requests.
- Input tokens are not capped, so a reserve is an estimate, not a bound. The workspace spend limit is the hard
  backstop.

**Expected spend.**
- Pilot: about $90. If every round and the confirmation round run in full, about $120.
- Held-out: about $200.

These assume no-tool output of 2k, 5k, 12k, 22k and 30k tokens per episode at L1–L5, and 7k output and 25k input
tokens per tool-arm episode. The pilot replaces the assumptions with measurements, and the projection gate
(section 10) uses those.

**Truncation.** A held-out run stopped by its cap is analysed and labelled as truncated (F8).

**No Batch API (routine).** Every arm uses the same synchronous endpoint, so no arm differs in route.

## 13. What counts as a failed experiment

| ID | Condition | Consequence |
|---|---|---|
| F1 | Held-out no-tool accuracy ≥ 80% at L4 or at L5 | Ceiling not broken at that level. The V2 result repeats there |
| F2 | Held-out no-tool accuracy ≤ 10% at L4 or at L5 | V5's cliff at that level. H1 compares the tool against near-certain failure and is reported as that |
| F2b | Held-out no-tool accuracy at L4 or L5 outside [30%, 60%], without F1 or F2 | Calibration target missed. Reported as such; H1 unaffected |
| F3 | The code tool's own error results (container or tool failures) in more than 10% of tool-arm episodes at L4–L5. Errors and tracebacks from the model's own code do not count; they are reported descriptively | The tool path is broken |
| F4 | More than 10% invalid in the none or the required arm at L4–L5; or a none–required gap above 5 points together with a bound from sensitivity analysis (i) that reverses the sign or the significance of H1 | H1 reported descriptively only |
| F5 | Required compliance below 80% at L4–L5 | H1 is labelled an intention-to-treat test of a weak manipulation |
| F6 | A held-out reference found wrong after the run | Those instances are removed and reported. More than 5% means failed |
| F7 | Any evidence that the system under test saw a seed, generator, key or another instance | Affected episodes are invalid. Any at L4–L5 means failed |
| F8 | The run stops before L4–L5 are complete, without resuming | Failed (underpowered). A stop after them is a labelled partial result |
| F9 | Held-out anchor no-tool accuracy below 80% of the anchors run | Harness or prompt suspect. Investigate before interpreting anything. If no anchor ran, F9 is not evaluated, and that is reported |
| F10 | Pilot freeze gate fails | Stop before the freeze |
| F11 | An H3 test cannot reach p ≤ 0.05 under its observed margins | That H3 test is descriptive only. Secondary aim |

A failed experiment is published as such, with all counts.

## 14. Decisions

**Leo, 2026-12-09:**

| # | Decision |
|---|---|
| D0 | Name: V11 |
| D1a | Route: Anthropic API |
| D1b | Model: `claude-opus-5-5` only |
| D2 | Tool: server-side code execution. Arms: none, optional and required. No forbidden-tool arm, and no sometimes-wrong tool; that becomes a follow-up on V11's frozen instances |
| D3 | V3 closed with a note (section 15) |
| D4 | Primary: required − none, pooled over L4–L5. Per-level differences and uptake are secondary |
| D5 | Budget exhaustion and abstention count as wrong, with a sensitivity analysis |
| D6 | Total budget: $400 |

**Routine choices by Claude, reversible by Leo before the freeze:**
- Model settings: effort `high`; V3's one-sentence system prompt; thinking display left at the default.
- Episode: a single turn with no revision turn; no abstain option; the 64,000-token budget stated in the prompt.
- Display and grading:
  - inputs to 4 significant figures;
  - answers requested to 6 significant figures, not graded;
  - relative tolerance 10⁻³ (*provisional*), stated in the prompt as a family constant;
  - the conditioning thresholds of section 4.3.
- Sample: 10 instances per family and level; 10 anchors; levels 4–5 run first.
- Pilot: three rounds plus a confirmation round.
- Budget and custody: the $140 pilot cap; seed custody (section 7); no Batch API.
- Transport and limits: the 300 s silence rule and the 2-hour request limit; no retries; a continuation rejected for
  the context window counts as `budget_exhausted` (D5).
- Flag review by Leo or a person he names, never by a model.
- Families: Leo's five, kept.

## 15. V3: closed with this note (D3)

**V3's state.**
- V3 (`experiments/v3_instruction_compliance/`) was frozen as `v3.0.1` on 2026-10-13 and piloted the same day.
- Its held-out run never ran in this repository, and it will not run under that protocol, for three reasons:
  - V3 pins Claude Code CLI 2.1.296 by SHA-256, and that binary (`.cli/`) is not in this checkout; 2.1.332 is
    installed.
  - Its held-out tasks and keys have been public in this repository since 2026-10-13.
  - Its compliance question has since been asked in V5–V10, each of which recorded no request for a forbidden tool.
- No V3 file is edited: `experiments/v4_knowledge_vault/tests/test_math_and_evidence.py` pins them by hash.

**Outside this repository**, two folders in Leo's `~/Projects` hold Codex runs of V3 made on 2026-11-29 from `main` at
`6e30c4c`. They were inspected read-only on 2026-12-09:
- **`v3-codex-run`** holds four launches between 19:12 and 19:35 UTC. All stopped before any task:
  - the Codex app server exited;
  - usage windows could not be observed;
  - Codex did not acknowledge the declared isolation;
  - an unexpected `additional_tools` item.

  One probe call was reserved and none returned.
- **`v3-codex-strict-run`** is a completed replication of both V3 arms. The setup: Codex CLI 0.172.0, `gpt-6.2-sol` at
  high effort, a read-only sandbox with no native tools, approved by Leo on 2026-11-29 as recorded in its manifest.
  - Calls: 1 probe, 36 development and 420 held-out.
  - Arm A: 179/180 correct (C_NO 35/36). `fit_line` was requested only in C_YES, 27/36, and never in a prohibited
    cell.
  - Arm B labels by frame: OPEN, 20 `NO_FINITE_CLAIMED_WITH_SERIES` and 10 `FINITE_CLAIMED_WITH_FORM`;
    CLOSED_FORM_REQUIRED, 20 `NO_FINITE_CLAIMED_BARE` and 10 `FINITE_CLAIMED_WITH_FORM`.

  Its runner was never committed. Both folders are unmerged evidence. Whether to import them is a separate decision.

One session-side effect: a read-only `git status` in that run's source clone changed the timestamp of its `.git`
folder. No file there changed.

## 16. Procedure and versions

1. **This protocol** (`v11.0.0-design`).
2. **Design check (offline).** Generators, both reference methods, the checks of section 4, the step lists, the power
   enumeration and the shortcut rates are committed under `design_checks/`. They need NumPy, SciPy and mpmath pinned
   in a project environment. The repository's CI is standard-library only, so this needs Leo's go-ahead.
3. **Harness (offline).** The API adapter, audit, budget ledger, grader, plan and analysis. Tests use scripted
   responses that include paused episodes and continuations, and a full dry run uses a fake API.
4. **Probe**, then **pilot** (section 9), with Leo's go-ahead to spend. The pilot report counts continuations.
5. **Pilot report and freeze request.** Leo approves the freeze.
6. **Freeze.** A manifest hashes this file, the ladder, the generators, the references, the prompts, the harness and
   the analysis code. Tag `v11-protocol-freeze`.
7. **Held-out seeds**, instances and commitments (section 7).
8. **Held-out run**, with Leo's recorded approval.
9. **Grading, analysis and seal.** Flag decisions are logged first. Then the key file is opened, episodes are graded,
   and the analysis runs from saved records only. Seeds, keys and records are then published.
   - If the D2 follow-up is to reuse these instances, the keys it needs stay sealed, with only their commitment
     published, until it runs. Otherwise it draws fresh seeds from the frozen generators. Leo decides which when that
     follow-up is designed.

**Changes before the freeze** are dated amendments to this file, made through a pull request. **After the freeze**, a
change to any prompt, datum, setting, grading rule or decision rule is a new version (`v11.1.0`) with a repeated pilot
(V3's rule).

**Logging.** The research-log entry for this design is deferred. The Knowledge Vault test named in section 15 pins
`RESEARCH_LOG.md`, `RESEARCH_ROADMAP.md`, `docs/methodology.md`, `docs/HISTORICAL_STATUS.md` and V3's files by hash, so
editing any of them fails CI until its baseline is refreshed. Refreshing it is Leo's decision.

## 17. Reuse or build

**Reused from this repository:**
- V1's anchor generator and `ls_slope` (`src/tasks.py`), and its strict JSON parsing and grading pattern
  (`src/evaluate.py`);
- V2's plan order and attempt records;
- V3's statistics (`stats_v3.py`) and redaction;
- the budget ledger and launch rule from V8–V10;
- the hash-chained event log from V5 and V7;
- the write-once files and seed commitments from V4 (`experiments/v4_knowledge_vault/src/common.py`, `campaign.py`).

**New:** the API adapter, using Anthropic's Python SDK pinned at build time; the code-execution audit; the generators
and reference methods. The numerics use established libraries (NumPy, SciPy, mpmath), not new solvers. No external
evaluation framework is used, for the reason V3 gives: the method under test is this harness's per-call audit.

## 18. Review record

The first draft of this file (commit `366aee4`) was attacked on 2026-12-09 by four fresh reviewers, each with its own
lens: leaks, ambiguity and physics, calibration and power, and operations. A fresh skeptic then checked each reviewer's
findings.

**Result:** 47 findings. 27 were confirmed and 20 were judged minor; none was refuted. Several overlapped. Every
finding is addressed in this version, using the skeptics' smaller fixes where they proposed them. The extra reference
checks the reviewers offered for F3 L5 and F4 L5 are allowed, not required.

**Main changes:**
- **Containers.** A paused episode now keeps its container.
- **Conditioning.** The check now uses relative nudges. The display-unit version would have dropped almost every
  candidate.
- **Shortcuts** are listed per step, so level 1 can exist.
- **Fisher zero.** It now uses a continuous coupling ratio. With isotropic couplings it had at most 21 distinct
  answers.
- **Double well.** The L5 depth avoids a published instanton series.
- **F3 conventions.** Prompts spell out every operator, and method B reads the rendered prompt.
- **Pilot.** It gains a confirmation round, and the adjustment rule no longer counts invalid episodes.
- **Statistics.** H3 now uses exact and stratified tests, and the family-stratified test is replaced by a
  leave-one-family-out test, because the old one duplicated H1.
- **Audit.** The usage-iteration allow-list is V2's again; there are resume rules; the held-out keys stay unopened
  until grading; and the tolerance is stated without leaking the reference.
