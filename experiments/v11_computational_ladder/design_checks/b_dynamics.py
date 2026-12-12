"""Prompt-only reference for classical motion.

The Taylor coefficients are computed directly from the differential equation.
The period and apsidal advance also have independent turning-point integrals.
"""
from mpmath import mp

from .b_prompt import numbers, parse


_PENDULUM = (
    "A pendulum obeys q'' = -(g/l) sin(q), with q(0) = theta in degrees and q'(0) = 0. "
    "Convert the initial angle to radians. Find the full period."
)
_DUFFING = (
    "Solve m x'' + c x' + k x + k3 x^3 = F cos(omega t), with x(0) = x0 and x'(0) = v0. "
    "Find x(t)."
)
_ORBIT = (
    "A particle of mass m moves in V(r) = -k/r - epsilon/r^3 on a bound orbit with radial "
    "turning points r_min and r_max. Find the angle swept in one radial period minus 2 pi, "
    "positive for prograde advance."
)
_MODELS = {
    _PENDULUM: ("s", {"l": "m", "g": "m/s^2", "theta": "deg"}),
    _DUFFING: ("m", {"m": "kg", "c": "kg/s", "k": "N/m", "k3": "N/m^3", "F": "N",
                     "omega": "rad/s", "x0": "m", "v0": "m/s", "t": "s"}),
    _ORBIT: ("rad", {"m": "kg", "k": "J*m", "epsilon": "J*m^3", "r_min": "m", "r_max": "m"}),
}


def _read(prompt):
    model = prompt.partition("\n")[0]
    if model not in _MODELS:
        raise ValueError("Unknown equation, boundary condition or observable")
    unit, expected = _MODELS[model]
    text, fields = parse(prompt, unit, relative=True)
    if text != model:
        raise ValueError("Unexpected text after equation")
    numbers(fields, expected)  # Check field names, units and numeric syntax.
    return model, {name: mp.mpf(value) for name, (value, _) in fields.items()}


def _taylor(x, v, a, b, c, d, f, drive, omega, t):
    """Local series of x'' = a + b*x + c*x² + d*x³ + f*x' + drive*cos(omega*t)."""
    q = [x, v]
    square = []
    source = [drive * mp.cos(omega*t), -drive * omega * mp.sin(omega*t)]
    for n in range(29):  # order 30
        # Cauchy products, retaining only the new coefficient at each order.
        if c or d:
            square.append(mp.fdot(zip(q, q[n::-1])))
        rhs = (a if n == 0 else 0) + b*q[n] + f*(n+1)*q[n+1]
        if c:
            rhs += c * square[n]
        if d:
            rhs += d * mp.fdot(zip(q, reversed(square)))
        denom = (n+1)*(n+2)
        if drive:
            rhs += source[n]
            source.append(-omega**2 * source[n] / denom)
        q.append(rhs / denom)
    return q


def _advance(x, v, *, a=0, b=0, c=0, d=0, f=0, drive=0, omega=0, end=None, event=None):
    """Taylor continuation in time or angle. Localise the first matching crossing."""
    t = mp.zero
    for _ in range(1000):
        if end is not None and t >= end:
            return x
        q = _taylor(x, v, a, b, c, d, f, drive, omega, t)
        # Control four successive terms so an even or odd series cannot give
        # a spurious large step. Only step-size selection uses binary64.
        h = mp.mpf(min([0.5] + [(1e-23 / abs(float(q[n])))**(1/n)
                               for n in range(27, 31) if q[n]]))
        if end is not None:
            h = min(h, end - t)
        polynomial = q[::-1]
        new_x, new_v = mp.polyval(polynomial, h, derivative=True)
        if event == "descending" and new_x <= 0 < x:
            return t + mp.findroot(lambda s: mp.polyval(polynomial, s), (0, h))
        if event == "minimum" and v < 0 <= new_v:
            derivative = [i*q[i] for i in range(len(q)-1, 0, -1)]
            return t + mp.findroot(lambda s: mp.polyval(derivative, s), (0, h))
        t, x, v = t + h, new_x, new_v
    raise ArithmeticError("Taylor integration failed to reach its endpoint")


def _orbit(p):
    """Return the dimensionless constants of Binet's equation."""
    m, k, e = p["m"], p["k"], p["epsilon"]
    if not (p["r_max"] > p["r_min"] > 0 and m > 0 and k > 0 and e >= 0):
        raise ValueError("Invalid orbit inputs")
    hi, lo = 1/p["r_min"], 1/p["r_max"]
    # Equal energies at the two radial turning points give angular momentum².
    angular_sq = 2*m*(k + e*(hi**2 + hi*lo + lo**2))/(hi + lo)
    ratio = 2*m*e / angular_sq
    centre, radius = (hi + lo)/2, (hi - lo)/2
    B, D = 1 - 3*ratio*centre, ratio*radius
    if B <= D:
        raise ValueError("The inner turning point reaches the barrier")
    return B, D


@mp.workdps(35)
def solve(prompt: str) -> float:
    """Independent extended-precision Taylor evolution from displayed decimals."""
    model, p = _read(prompt)
    if model == _PENDULUM:
        # y = sin(q/2)/sin(theta/2), independent variable t*sqrt(g/l).
        # Energy conservation gives (y')² = (1-y²)(1-k² y²).
        k2 = mp.sin(mp.radians(p["theta"])/2)**2
        quarter = _advance(mp.one, mp.zero, b=-(1+k2), d=2*k2, event="descending")
        return float(4 * mp.sqrt(p["l"]/p["g"]) * quarter)
    if model == _ORBIT:
        # 1/r = centre + radius*y.  In the polar angle variable,
        # (y')² = (1-y²)(B-D*y).  The first minimum is the apocentre.
        B, D = _orbit(p)
        half = _advance(mp.one, mp.zero, a=-D/2, b=-B, c=3*D/2, event="minimum")
        return float(2*(half - mp.pi))
    m = p["m"]
    return float(_advance(p["x0"], p["v0"], b=-p["k"]/m, d=-p["k3"]/m,
                          f=-p["c"]/m, drive=p["F"]/m, omega=p["omega"], end=p["t"]))


@mp.workdps(35)
def quadrature(prompt: str) -> float:
    """Tanh–sinh integration after a sine/cosine change removes both singular endpoints."""
    model, p = _read(prompt)
    if model == _PENDULUM:
        k2 = mp.sin(mp.radians(p["theta"])/2)**2
        quarter = mp.quadts(lambda s: 1/mp.sqrt(1 - k2*mp.sin(s)**2), [0, mp.pi/2])
        return float(4 * mp.sqrt(p["l"]/p["g"]) * quarter)
    if model == _ORBIT:
        B, D = _orbit(p)
        half = mp.quadts(lambda s: 1/mp.sqrt(B - D*mp.cos(s)), [0, mp.pi])
        return float(2*(half - mp.pi))
    raise ValueError("A fixed-time position is not a turning-point integral")
