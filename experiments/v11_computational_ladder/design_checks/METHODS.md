# Numerical methods and design decisions

The implementation follows §§3–4 of the reviewed design. The comparison starts from a task block with a single observable. The primary calculation uses only displayed numbers and exact integers. The second calculation takes just the task string. Its code independently recognises the equation, rate conventions, measurement, boundary conditions, field names and units. An unrecognised model or malformed list aborts the measurement. The numerical approaches to the same problem are described below. The accompanying [Ising and quench notes](ising_quench.md) give the F1 and F2 ranges, formulae and contour checks.

## Sampling and evidence

Each seed initialises Python’s `random.Random` from the UTF-8 bytes of the compact JSON array `["V11", family, step, split, seed]`. Seeds use distinct blocks. With family number $f$, step $s$, block index $b$ and draw index $i$, use

$$
11{,}000{,}000 + 10^6 b + 10^5 f + 10^4 s + i .
$$

The blocks in order from zero are `dev-design`, `dev-limits`, `dev-test`, `dev-recheck` and `dev-narrow`. Each measured cell uses indices 0–1,999. These seed blocks are reserved for design work. Each nonstructural decimal is rounded to four significant figures before either method sees it. Structural integers remain integers. The public record contains only the task and accepted units. Its identifier is the first 12 hex characters of SHA-256 over sorted-key UTF-8 JSON without whitespace. Verification compares the full digest for repeated identifiers.

For the **design sample**, take exactly the first raw draw from each of 2,000 streams, compute all checks before exclusion and retain failed draws. For a **development example**, advance one stream until the first passing draw, keeping every earlier rejection and the per-coordinate margins in the private key. The 1,000-attempt safety limit raises an error without returning an unchecked example. The analysis reports both overlapping reasons and one first reason in check order, breaking shortcut ties alphabetically.

Method timings use the monotonic performance counter around each nominal call. A includes its convergence work, B includes prompt parsing. Nudge, shortcut and third-reference times are separate. The four worker processes each request one numerical-library thread. Repeated geometries can reuse exact basis data, spin assignments or density tables. Medians describe this mix of cold and warm calls.

## Gates

Let $r$ be method A’s answer, and $τ$ the absolute margin in the requested units. Use the step's constant directly for absolute grading or multiply the relative fraction by $|r|$. Require $|A-B|\le τ/100$. The extra F4 quadrature check uses the same margin. Grid and box changes for F5 must each fit within $τ/100$.

* **C1.** Perturb one displayed nonzero continuous input at a time without re-rounding. For relative step $h=10^{-6}$, record $e_i=\max_\pm |r(p_i(1\pm h))-r|/τ$. Require $\max_i e_i\le0.1$ and $\sum_i e_i\le0.25$. Integer indices, sizes and structural zeros stay fixed. A sampled decimal ratio is continuous even when it rounds to one.
* **C2.** Use centred differences $D_h=[r(p_i(1+h))-r(p_i(1-h))]/(2h)$. This derivative with respect to relative input change avoids division by a small input. The relative discrepancy $|D_h-D_{10h}|/|D_{10h}|$ must be at most 0.1 unless both changes at $10h$ are smaller than $τ/1000$. A vanishing denominator passes only if the finer derivative also vanishes or the exemption applies. For a selected root, event or eigenvalue, vary each continuous input by ±1 and ±2 units of its displayed last place as well. Check the same root branch, first directed event or ordered index. Numerical input spacing is checked against $10^{-8}|p_i|$. The calculations use binary64 or higher precision.
* **C3.** Require a separation of at least $10τ$ from a competing root, event or eigenvalue. Thermal averages, full-state expectations and a position at a fixed time select no discrete object. A numerical eigendecomposition used to propagate a state does not turn an expectation into an eigenvalue question.
* **Shortcuts.** Test each named value individually on every raw draw. A hit is within $τ$. Any value within $2τ$ excludes that draw, including equality. Trivial values 0 and 1 are in the requested unit. Equivalent shortcuts are counted once. At S1 and S2 only trivial limits appear. Elsewhere the lists below and in the F1–F2 notes apply. The defining closed form is never excluded on its own step.
* **Decision rules.** At least 500 hits by one shortcut trigger a family rerun at $10^{-4}$. The implementation checks all movable positions S3–S9, including the bridges and reserves. A separate audit checks that the identical families would rerun using only provisional L3–L5. A step with over 1,000 drops requires range narrowing. When both rules fire, first rerun the family, then measure the narrowed step in another fresh block.

Each limiting identity is checked on 16 additional draws per pass, with disjoint indices 0–15, 16–31 and 32–47 for first, tighter and narrowed passes. The error is $|x-y|/\max(1,|y|)$, allowing zero-valued limits. A limit fails above $10^{-8}$. These samples supplement the full 2,000-pair comparisons.

## F0 · Velocity slope

V1’s `src/tasks.py` provides the ten-point generator and centred floating-point slope. Even and odd development seeds alternate negative and positive generating slopes. The second calculation parses the one-decimal times and two-decimal velocities into exact fractions and evaluates the rational slope as in V1’s tests. Noiseless lines with a varying intercept and slope check both answers. The absolute margin is 0.01 m/s². F0 is exempt from C1–C3 and shortcut exclusions.

## F1 and F2 · Independent second calculations

F1 B enumerates complete configurations on every open lattice. On a torus it evaluates Kaufman's four products for even and odd modes, pairing opposite modes and using the signed zero mode. A Chebyshev recurrence for the paired products avoids complex branch choices. Thermal derivatives use 24 complex samples on a circle and Cauchy coefficients. Fisher zeros use a separate Newton iteration and adaptive winding count. The tail bound uses at least four broken bonds in every excited state. Independent enumeration tests include every state of the 4 × 6 torus at a real point, a complex point and the estimated zero. The contour bounds are floating-point numerical checks.

F2 B constructs the full $2^N$ space. It evolves by a Chebyshev expansion of the propagator without projecting to one magnetisation sector. The A sector dimensions are 2, 3, 3, 6, 6, 20, 70, 126 and 252. Repeated sizes switch from a staggered field to independent site fields. Direct two-site and free-particle controls also test B.

## F3 · Driven dissipative qubits

Use the protocol's three-qubit alternative at the top. All nine steps ask for the first qubit's excited population with the same absolute margin. The following definitions also appear in the rendered task. With $D=|0\rangle\langle1|$, $P=|1\rangle\langle1|$, $X=D+D^\dagger$ and $Z=2P-I$,

$$
H/\hbar=\sum_{j=1}^N[(\Omega/2)X_j+(\delta+(j-1)b)P_j]+J\sum_{j=1}^{N-1}P_j P_{j+1}.
$$

Start fully excited and use the Lindblad jumps $D_j$ at rate $\gamma$ and $Z_j$ at rate $\phi/2$. Frequencies are in rad/µs, rates in 1/µs and time in µs. All nonzero ranges here and below are uniform before display rounding.

| S | Sites | Drive and dissipation | Coupling $J$ | Time |
|---|---:|---|---:|---:|
| 1 | 1 | Decay only | 0 | 0.3–0.6 |
| 2 | 1 | Resonant drive and decay | 0 | 0.7–1.7 |
| 3 | 1 | Detuned drive and decay | 0 | 0.9–1.9 |
| 4 | 1 | Resonant drive, decay, dephasing | 0 | 1.1–2.0 |
| 5 | 1 | Detuned drive, decay, dephasing | 0 | 1.2–2.4 |
| 6 | 2 | Same, plus field gradient | 0.6–1.25 | 1.4–2.5 |
| 7 | 3 | Same | 0.6–1.25 | 1.5–2.6 |
| 8 | 3 | Same | 1.0–1.65 | 2.6–3.3 |
| 9 | 3 | Same | 1.65–2.2 | 3.3–4.0 |

Draw in order $\Omega\in[0.9,2]$ when driven, $\delta\in[-1.2,-0.4]$ when detuned, $b\in[0.15,0.5]$ for more than one site, $J$, $\gamma\in[0.3,1.2]$ (upper bound 0.55 at S1), $\phi\in[0.1,0.4]$ when dephasing, then $t$. Unused terms are zero.

**References.** A forms tensor factors with the first site on the left and vectorises in column-major order. It exponentiates the $4^N$-dimensional Liouvillian. B builds occupation states with site one in the low bit. A direct matrix-form DOP853 solve uses the coherent commutator, bitwise coherence losses and explicit downward jumps. It checks trace, Hermiticity and positivity. Decay with no drive gives $e^{-\gamma t}$. Without dissipation or interactions the population is $1-\Omega^2\sin^2(wt/2)/w^2$ with $w^2=\Omega^2+\delta^2$ and the continuous limit at zero. The vacuum-to-fully-excited coherence with no drive tests the phase rate $N\delta+bN(N-1)/2+J(N-1)$ and attenuation $N(\gamma/2+\phi)$. A decoupled Bloch solution checks the same parameters without interactions.

**Shortcut list.** All steps test the bare ground 0, initial value 1 and infinite-temperature limit 1/2. S3–S9 add the trace-one null state of the sampled Liouvillian, the undriven value $e^{-\gamma t}$ and the unitary answer at $\gamma=\phi=0$. S6–S9 also test the product-state mean field. Set $d_j=\delta+(j-1)b+J\sum_{k\sim j}p_k$, $a=\gamma/2+\phi$, $z_j=\rho_{01,j}$ and integrate from $p_j=1,z_j=0$,

$$
\dot p_j=\Omega\,\mathrm{Im}\,z_j-\gamma p_j,\qquad
\dot z_j=(i d_j-a)z_j-i\Omega(p_j-1/2).
$$

## F4 · Classical motion

**Pendulum, S1–S4.** Draw length 0.5–2 m, $g$ from 8–12 m/s² and angle from 1–5°, 45–90°, 100–125° or 130–155° respectively. The tighter S1 uses 1–2.2°. Start at rest. A locates the first descending equator crossing, then multiplies its time by four. Consecutive crossings are half a period apart. B evolves $\sin(q/2)/\sin(q_0/2)$ by a Taylor series. Additional tanh–sinh quadrature evaluates the turning-point integral. The exact period $4\sqrt{l/g}\,K(\sin^2(q_0/2))$ checks all inputs, with $K$ in the parameter convention. Beyond the trivial 0 and 1, S3–S4 test $T_0=2\pi\sqrt{l/g}$ and $T_0(1+q_0^2/16)$ with $q_0$ in radians.

**Duffing, S5–S6.** In SI units draw $m,k\in[0.9,1.3]$, $k_3\in[0.4,1.2]$, $x_0\in[0.6,1.1]$ and $v_0\in[0.1,0.5]$. S5 sets $c,F,\omega$ to zero and uses $t\in[1.6,3]$. S6 uses $c\in[0.1,0.3]$, $F\in[0.4,0.85]$, $\omega\in[0.8,1.2]$ and $t\in[3,6]$. Draw order is $m,c,k,k_3,F,\omega,x_0,v_0,t$, skipping constants. Integrate

$$
m\ddot x+c\dot x+kx+k_3x^3=F\cos(\omega t).
$$

A rescales the time interval to [0,1]. B constructs independent time-series coefficients by Cauchy products. Check the exact forced linear solution and the initial acceleration, including the cubic term, by extrapolating a centred second difference. A separate test uses the Jacobi elliptic solution at zero drive and damping. In addition to 0, 1 and $x_0$, test the linear solution $x_L$ at $k_3=0$ and $x_L+k_3z$, where $m\ddot z+c\dot z+kz=-x_L^3$ with zero initial data. The finite-time sensitivity screen does not establish global absence of chaos.

**Orbit, S7–S9.** In SI units draw $m,k\in[0.8,2]$, $r_{\min}\in[0.9,1.2]$, then $e=\epsilon/(k r_{\min}^2)$ and $R=r_{\max}/r_{\min}$. These are sampling coordinates. The displayed inputs are $m,k,\epsilon,r_{\min},r_{\max}$.

| Step | $e$ | $R$ |
|---|---:|---:|
| S7 original | 0.04–0.07 | 1.35–1.85 |
| S7 narrowed | 0.06–0.07 | 1.70–1.85 |
| S8 | 0.075–0.11 | 1.9–2.6 |
| S9 | 0.12–0.16 | 2.7–3.6 |

Scale distance by $r_{\min}$ and time by $\sqrt{m r_{\min}^3/k}$. For $u=1/R$, equality of effective potentials fixes $h^2=2[1+e(1+u+u^2)]/(1+u)$. The energy $E=h^2/2-1-e$ must be negative and below the potential maximum, whose radius must be inside periapsis. A integrates $\ddot r=h^2/r^3-1/r^2-3e/r^4$ and $\dot\theta=h/r^2$ from periapsis to the first apoapsis. The answer is $2\theta_{\rm apo}-2\pi$. The apsidal separation is $\theta_{\rm apo}$ radians. B integrates the inverse-radius equation in polar angle and independently applies tanh–sinh quadrature. Check the Kepler limit, mass independence and

$$
4\sqrt{h^2/(2s)}\,K\big(e(1-u)/s\big)-2\pi,\qquad s=(1-eu)/(1+u)-eu .
$$

With $p=2/(1/r_{\min}+1/r_{\max})$ and $q=\epsilon/(kp^2)$, test 0 (Kepler), 1, the first-order advance $6\pi q$, the inverse-square analogue $2\pi(\sqrt{1+2q}-1)$ at fixed turning points, and the circular linearisation $2\pi(\sqrt{(1+3q)/(1-3q)}-1)$ at $p$.

All F4 A calls run DOP853 at relative tolerance $10^{-12}$ and absolute tolerance $2\times10^{-14}$. For a candidate's nudges the uncoupled trajectories share adaptive time steps, with independent state vectors and events. Tests compare batch members with single solves. B uses 35-decimal-digit, order-30 Taylor continuation with the last four coefficients controlling step size. Its separate endpoint-regularised integrals also use 35 digits.

## F5 · Bound states

Write $A=\hbar^2/(2m)$. Draw $A\in[0.6,1.5]$ meV nm². At S1–S6 also draw $a\in[0.6,1.5]$ meV/nm² and use $V=ax^2+bx^4+dx^3$. With $\lambda=b\sqrt{A/a^3}$, draw the quartic term and then the asymmetry where present.

| Step | $\lambda$ | $d$ | Index |
|---|---:|---:|---:|
| 1 | 0 | 0 | 0–3 |
| 2 | 0.02–0.07 | 0 | 0 |
| 3 | 0.18–0.35 | 0 | 0 |
| 4 | 0.45–0.90 | 0 | 0 |
| 5 | 1.0–2.4 | 0 | 0 |
| 6 | 0.65–1.8 | random sign, magnitude 0.35–0.95 times $\sqrt{ab}$ | 2–4 |

At S7–S9 use $V_0(x^2/a^2-1)^2$. Draw $a\in[0.9,1.6]$ nm, then the depth $D=V_0/(\hbar\omega)$ in 1–1.25, 1.25–1.5 or 1.5–1.8. Here $\hbar\omega=4\sqrt{AV_0}/a$, so $V_0=16AD^2/a^2$. Round only after converting to physical parameters. The reported answer is the first doublet splitting.

**References.** A uses a 14th-order centred finite-difference stencil for the kinetic operator with zero exterior values. Its length unit is $(A/a)^{1/4}$ for polynomial wells and $a$ for double wells. Compare 96 and 192 intervals in a box of half-width 8 or 3.2 respectively. Enlarge both width and interval count by 25% at fixed spacing for the final solve and all nudges. Ascending indices identify bound states in one dimension. Check both adjacent gaps for an interior state. For a doublet check the smaller of $E_1-E_0$ and $E_2-E_1$, also recording the distance to the next doublet splitting. B instead shoots from the left wall with the Numerov recurrence on 1,600 intervals and locates jumps in the node count by bisection. Its domain is set independently. No eigenvalues or matrices pass between methods.

**Checks.** The oscillator limit is $(2n+1)\sqrt{Aa}$. Reflection with dilation checks the cubic sign and all other scales. A local oscillator checks the double-well curvature. At fixed $b=V_0/a^4$, coalesce the two minima by setting $a=z(A/b)^{1/6}$, with $z=0.004,0.002$. Cancel the leading $z^2$ term by extrapolation. The limiting split is $(Q_1-Q_0)(A^2 b)^{1/3}$, where $Q_n$ is the spectrum of $-d^2/dy^2+y^4$. Grid refinement tests verify these pure-quartic constants independently.

**Shortcuts.** All steps test 0 and 1. S3–S6 also test the harmonic value $H_n=(2n+1)\sqrt{Aa}$, $H_n+W_{nn}$, and

$$
H_n+W_{nn}+\sum_{j\ne n}\frac{|W_{jn}|^2}{2(n-j)\sqrt{Aa}},\qquad
W=bx^4+dx^3,\quad x=(A/a)^{1/4}(\hat a+\hat a^\dagger)/\sqrt2 .
$$

Test the scaled pure quartic $Q_n(A^2b)^{1/3}$ there and its ground-doublet difference at S7–S9. The local-oscillator and finite-order single-well expansions give zero splitting by symmetry. For $g=\hbar\omega/(32V_0)$ the other S7–S9 shortcuts are the one-, two- and three-term truncations of

$$
\frac{2\hbar\omega}{\sqrt{\pi g}} e^{-1/(6g)}
\left(1-\frac{71g}{12}-\frac{6299g^2}{288}\right).
$$

## Exact power

With independent Bernoulli outcomes within each pair, let $p_1=p_0+\Delta$, $g=(1-p_0)p_1$ and $l=p_0(1-p_1)$. The discordant count follows $\mathrm{Binomial}(n,g+l)$. Given $d$ discordances, gains follow $\mathrm{Binomial}(d,g/(g+l))$. For each $d$ determine both rejection tails under a fair coin using integer arithmetic. Sum their alternative probabilities weighted by the discordance distribution, then solve for 80% power. An independent test sums the joint multinomial probabilities over rejecting gain and loss counts. These are design calculations under an assumed joint distribution. No pair outcomes were observed.
