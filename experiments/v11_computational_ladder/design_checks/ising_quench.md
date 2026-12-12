# Finite magnets and quenches

All ranges below describe independent uniform draws **before** rounding. For example, drawing
$J$ and $Jt$ means that the generator divides the latter by $J$ to obtain $t$. Both methods
use the displayed $J$ and $t$. Each family draws parameters in the order listed below.

## F1 · Finite Ising lattices

| Step | Role | Geometry | Quantity | Exclusions |
|---|---|---|---|---|
| 1 | L1 | 4 × 1 open | Energy per spin | Trivial and ground |
| 2 | L2 | 2 × 3 open | Energy per spin | Trivial and ground |
| 3 | Bridge | 2 × 4 open | Energy per spin | Trivial, ground and thermal |
| 4 | Bridge | 3 × 3 open | Heat capacity per spin | Trivial and thermal |
| 5 | L3 | 3 × 3 torus | Heat capacity per spin | Trivial and thermal |
| 6 | L4 | 4 × 4 torus | Heat capacity per spin | Trivial and thermal |
| 7 | L5 | 4 × 4 torus | Imaginary part of leading zero | Trivial and critical |
| 8 | Reserve | 4 × 5 torus | Imaginary part of leading zero | Trivial and critical |
| 9 | Reserve | 4 × 6 torus | Imaginary part of leading zero | Trivial and critical |

Draw $J_x$ in $[0.6,1.4]$ meV, then $R=J_y/J_x$ in $[0.70,1.35]$ where there are vertical bonds.
For thermal questions draw $k_BT/J_x$ in $[20,40]$ at step 1 and $[1.8,3.2]$ at steps 2–6.
At step 1 the open-chain result $-3J_x\tanh(\beta J_x)/4$ admits a head calculation by
approximating $\tanh x$ by $x$ within the initial relative tolerance. The Fisher tasks omit temperature.

### Method A and its checks

Propagate the first and current spin rows and two integer counts $h,v$ of broken horizontal and
vertical bonds. On the torus the last transfer adds the closing vertical bonds. With $B_x,B_y$
the numbers of distinct bonds, the energy is $-J_x(B_x-2h)-J_y(B_y-2v)$. The joint
density $D_{hv}$ is exact in signed 64-bit arithmetic for these sizes. Its sum is $2^N$, with
two fully aligned states. Evaluate weighted means and the centred variance after subtracting
the minimum energy from the exponent.

For Fisher roots, factor out the entire nonvanishing ground-state exponential and use
$z=\beta J_x$, $E_{hv}=2(h+Rv)$. Newton iteration solves

$$
F(z)=\sum_{h,v} D_{hv} \exp(-E_{hv}z)=0.
$$

The starting points are rounded estimates near the two isotropic roots scaled by $1/\sqrt R$.
Rank is checked independently of the starting guesses.

1. For each root estimate $z_0$, bound the nonlinear Taylor remainder on the circle of radius
   $r=10^{-10}$ by $r^2\sum D E^2 \exp[-E(\Re z_0-r)]/2$. Require the bound plus
   $|F(z_0)|$ and a floating-point guard to be less than $r|F'(z_0)|$. By Rouché's theorem
   there is one zero in each disk. The two imaginary intervals must be disjoint.
2. On $\Re z\ge 1.2$, require the sum of all excited-state absolute weights to be less than
   the ground-state weight 2. This excludes the infinite right tail.
3. Count zeros inside the rectangle from $0$ to $1.2+i(\Im z_2+0.03)$, where $z_2$ is the
   second candidate. Subdivide contour segments until the midpoint derivative times the
   half-length plus the second-order remainder and a roundoff guard are below 90% of the
   midpoint magnitude. The image of each segment then fits in a disk excluding the origin.
   Sum principal endpoint angles and require winding number 2. Together these tests locate
   the nearest competitor in the full positive-real, positive-imaginary quadrant.
4. The C3 gap is $(\Im z_2-\Im z_1)/J_x$. For a change $\delta R$ of one or two display units,
   repeat the count to just above the perturbed first root, requiring one zero. Check continuity
   in a radius 0.005 disk about $z_1$ using the additional bound
   $|\delta R|(|z_1|+r)\sum 2vD\exp[-(E-2v|\delta R|)(\Re z_1-r)]$ on the change in $F$,
   and require that the perturbed leading root lies inside. Changing $J_x$ alone rescales
   $\beta$ exactly.

These are numerical contour checks with floating-point guards. They do not use interval arithmetic.
The tests independently enumerate open and periodic bitmaps through 4 × 4. Thermal limits decouple
each axis in turn. The 1D open chain has
$Z=2(2\cosh K)^{L-1}$, and the ring has $Z=(2\cosh K)^L[1+\tanh^L K]$ with $K=\beta J$.
Their derivatives test the mean and variance. Exchanging the axes and rescaling all energies
and temperature provide further checks. At $R=1$, the Fisher check finds all roots of the
polynomial in $\exp(-4\beta J_x)$, then compares the leading physical root against the Newton
solution. A second check rescales $J_x$ at the sampled anisotropy.

### Step-specific shortcut formulas

- **Trivial** uses 0 and 1 in the requested unit. Zero includes the infinite-temperature energy
  and the high- and low-temperature heat-capacity limits. For Fisher zeros it also covers
  reporting the imaginary part of a real critical point.
- **Ground** uses $-C/2$ for energy, with $C=2(B_xJ_x+B_yJ_y)/N$.
- **Thermal** uses three alternatives. With $A=(B_xJ_x^2+B_yJ_y^2)/N$, the leading
  high-temperature expressions are $u=-\beta A$, $c=\beta^2 A$.
  The homogeneous mean-field magnetisation obeys $m=\tanh(\beta C m)$, taking $m=0$ at
  $\beta C\le 1$ and the positive solution above. Then $u=-Cm^2/2$ and
  $c=(\beta C)^2m^2(1-m^2)/[1-\beta C(1-m^2)]$, taking $c=0$ on the disordered branch.
  For Onsager's infinite-lattice limit, set $a=2\beta J_x$, $b=2\beta J_y$,
  $d=-\log\tanh(a/2)$. Use $u=-f'$, $c=\beta^2 f''$ with derivatives in $\beta$ under the integral,

$$
f=\tfrac12\log(2\sinh a)+\tfrac{1}{2\pi}\int_0^\pi
\operatorname{arcosh}(\cosh d\cosh b-\sinh d\sinh b\cos\theta)\,d\theta.
$$

- **Critical** also tests substituting the actual real-valued critical inverse temperatures,
  $\sinh(2\beta_cJ_x)\sinh(2\beta_cJ_y)=1$ and $\beta_{\rm MF}=1/C$.

## F2 · Spin-chain quench

| Step | Role | Sites | Fields | $Jt$ | Exclusions |
|---|---|---|---|---|---|
| 1 | L1 | 2 | Uniform | 0.10–0.30 | Trivial |
| 2 | L2 | 3 | Staggered | 1.1–2.2 | Trivial |
| 3 | Bridge | 3 | General | 1.1–2.2 | Full |
| 4 | Bridge | 4 | Staggered | 1.1–2.2 | Full |
| 5 | L3 | 4 | General | 1.4–4.5 | Full |
| 6 | L4 | 6 | General | 1.4–4.5 | Full |
| 7 | L5 | 8 | General | 1.4–4.5 | Full |
| 8 | Reserve | 9 | General | 1.4–4.5 | Full |
| 9 | Reserve | 10 | General | 1.4–4.5 | Full |

Draw $J$ in $[0.8,1.5]$ rad/ps, $\Delta$ in $[0.55,1.6]$, then fields and finally $Jt$.
Uniform and general fields use $h/J$ or each $h_j/J$ independently in $[-1.1,1.1]$.
The staggered amplitude $h/J$ is in $[0.35,1.1]$, with $h_j=(-1)^{j+1}h$.
At step 1 the exact $\cos(Jt)$ agrees with $1-(Jt)^2/2$ to within 0.001.

### Method A and its checks

Keep basis states with exactly $\lceil N/2\rceil$ up spins, including the odd-chain sector.
The bit representation gives diagonal elements
$J\Delta\sum s_js_{j+1}/4+\sum h_js_j/2$ for $s_j=\pm1$.
Each adjacent unequal pair can exchange with amplitude $J/2$. Diagonalise this real symmetric
matrix and propagate the Néel basis vector by its eigenphases. Check the final norm and
average the diagonal imbalance with the resulting probabilities. The observable sums the whole
state, so there is no selected eigenvalue for a C3 gap test.

The limits verify $I(0)=1$, $I|_{J=0}=1$, the free-fermion solution below, the two-site
closed form where applicable, invariance to a common field shift and invariance to multiplying
all frequencies and dividing the time by the same constant. These last two identities
retain the sampled anisotropy and fields.

### Step-specific shortcut formulas

**Trivial** uses 0 and the initial value 1. **Full** adds three computations.

- The order-$t^2$ approximation is $1-(N-1)(Jt)^2/N$. Each of $N-1$ possible exchanges
  carries leading probability $(Jt/2)^2$ and reduces the imbalance by $4/N$.
- At $\Delta=0$ let $U=\exp(-iKt)$ with one-particle matrix $K_{jj}=h_j$,
  $K_{j,j+1}=K_{j+1,j}=J/2$. Substitute
  $\langle\sigma_j^z\rangle=2\sum_{k\ \mathrm{odd}}|U_{jk}|^2-1$ in the imbalance.
- For a uniform field set every $h_j=0$ and keep $J,\Delta,t$. A common field adds
  only a global phase in a fixed magnetisation sector.
