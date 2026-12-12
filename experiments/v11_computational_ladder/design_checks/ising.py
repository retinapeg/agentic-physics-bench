"""Finite, zero-field ferromagnet. Method A counts pairs of bond sums exactly."""

import math
from functools import lru_cache

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq

from .common import Result


# (Lx, Ly, periodic in both directions, observable)
_CELLS = (
    (4, 1, False, "u"),
    (2, 3, False, "u"),
    (2, 4, False, "u"),
    (3, 3, False, "c"),
    (3, 3, True, "c"),
    (4, 4, True, "c"),
    (4, 4, True, "zero"),
    (4, 5, True, "zero"),
    (4, 6, True, "zero"),
)
STEPS = tuple(
    f"{x}×{y} {'torus' if periodic else 'open'} {q if q != 'zero' else 'Fisher'}"
    for x, y, periodic, q in _CELLS
)


def draw(step, rng):
    lx, ly, _, quantity = _CELLS[step - 1]
    j = rng.uniform(0.6, 1.4)
    p = {"Lx": lx, "Ly": ly, "Jx": j}
    if ly > 1:
        p["R"] = rng.uniform(0.7, 1.35)
    if quantity != "zero":
        p["kBT"] = j * (rng.uniform(20, 40) if ly == 1 else rng.uniform(1.8, 3.2))
    return p


def units(step):
    _, ly, _, quantity = _CELLS[step - 1]
    result = {"Lx": "1", "Ly": "1", "Jx": "meV"}
    if ly > 1:
        result["R"] = "1"
    if quantity != "zero":
        result["kBT"] = "meV"
    return result


def model(step):
    _, ly, periodic, quantity = _CELLS[step - 1]
    boundaries = "periodic" if periodic else "open"
    h = ("H=-Jx sum_horizontal s_i s_j. " if ly == 1 else
         "H=-Jx sum_horizontal s_i s_j-Jy sum_vertical s_i s_j, where Jy=R*Jx. ")
    ask = {
        "u": "At beta=1/kBT, find <H>/N using weights exp(-beta H)/Z(beta).",
        "c": "At beta=1/kBT, find (<H^2>-<H>^2)/(N*kBT^2) using weights exp(-beta H)/Z(beta).",
        "zero": "Find the smallest positive Im(beta) with Z(beta)=0 and Re(beta)>0.",
    }[quantity]
    return ("On an Lx by Ly lattice of N=Lx*Ly spins s_i=+1 or -1, "
            "sum each nearest-neighbour bond once. "
            f"Both directions are {boundaries}. {h}Z(beta)=sum_states exp(-beta H). {ask}")


def answer_unit(step):
    return {"u": "meV", "c": "1", "zero": "1/meV"}[_CELLS[step - 1][3]]


def _bonds(x, y, periodic):
    return (x * y, x * y) if periodic else ((x - 1) * y, x * (y - 1))


@lru_cache(None)
def _density(x, y, periodic):
    """Row transfer with integer polynomial coefficients in broken x and y bonds.

    Preserve the first row for vertical closure. The table indices h,v are
    equivalent to bond sums Bx-2h and By-2v, without storing signed offsets.
    """
    if periodic and min(x, y) < 3:
        raise ValueError("Periodic directions require at least three sites")
    if x * y >= 63:
        raise ValueError("Too many states for int64 counts")
    bx, by = _bonds(x, y, periodic)
    rows = range(1 << x)
    broken = [(a ^ (a >> 1)) & ((1 << (x - 1)) - 1) for a in rows]
    horizontal = [broken[a].bit_count() + (periodic and ((a ^ (a >> (x - 1))) & 1))
                  for a in rows]
    table = np.zeros((len(rows), len(rows), bx + 1, by + 1), dtype=np.int64)
    for a in rows:
        table[a, a, horizontal[a], 0] = 1
    for _ in range(1, y):
        update = np.zeros_like(table)
        for curr in rows:
            h = horizontal[curr]
            for prev in rows:
                v = (prev ^ curr).bit_count()
                update[:, curr, h:, v:] += table[:, prev, :bx + 1 - h, :by + 1 - v]
        table = update
    counts = np.zeros((bx + 1, by + 1), dtype=np.int64)
    for first in rows:
        for last in rows:
            v = (first ^ last).bit_count() if periodic else 0
            counts[:, v:] += table[first, last, :, :by + 1 - v]
    if counts.sum() != 1 << (x * y) or counts[0, 0] != 2:
        raise ArithmeticError("Row transfer lost states")
    h, v = counts.nonzero()
    return h, v, counts[h, v]


def _roots(energy, counts, ly, ratio):
    """Starting points in z=beta*Jx guide Newton only. Counts below decide rank."""
    starts = {
        4: (0.365 + 0.199j, 0.331 + 0.389j),
        5: (0.377 + 0.181j, 0.348 + 0.345j),
        6: (0.388 + 0.170j, 0.346 + 0.312j),
    }
    z = np.array(starts[ly]) / math.sqrt(ratio)
    for _ in range(25):
        terms = counts * np.exp(-z[:, None] * energy)
        delta = terms.sum(axis=1) / (terms @ energy)
        z += delta
        if np.max(abs(delta)) < 2e-15:
            break
    else:
        raise ArithmeticError("Unresolved Fisher zeros")
    if not (min(z.real) > 0 and 0 < z[0].imag < z[1].imag):
        raise ArithmeticError("Newton did not find two ordered roots")
    return z


def _winding(energy, counts, top):
    """Count roots in 0<Re(z), 0<Im(z)<top by the argument principle.

    Beyond the rectangle the two ground states dominate the other terms
    even if *all* phases oppose them. On each edge, Taylor's theorem bounds
    deviations from the midpoint value. An accepted segment lies inside a
    disk avoiding the origin, so the endpoint principal angle is sufficient.
    """
    right = 1.2
    if counts[1:] @ np.exp(-energy[1:] * right) >= counts[0]:
        raise ArithmeticError("No zero-free tail bound")
    corners = np.array([0, right, right + 1j * top, 1j * top, 0])
    start = np.linspace(corners[:-1], corners[1:], 32, endpoint=False).T.ravel()
    end = np.roll(start, -1)
    winding = 0.0
    for _ in range(14):
        mid = (start + end) / 2
        radius = abs(start - end) / 2
        terms = counts * np.exp(-mid[:, None] * energy)
        at_left = counts * np.exp(-np.minimum(start.real, end.real)[:, None] * energy)
        # The final term is a guard for roundoff relative to the absolute sum.
        bound = (radius * abs(terms @ energy) + 0.5 * radius**2 * (at_left @ (energy**2))
                 + 1e-12 * at_left.sum(axis=1))
        safe = bound < 0.9 * abs(terms.sum(axis=1))
        a = (counts * np.exp(-start[safe, None] * energy)).sum(axis=1)
        b = (counts * np.exp(-end[safe, None] * energy)).sum(axis=1)
        winding += np.angle(b / a).sum()
        if np.all(safe):
            turns = winding / (2 * math.pi)
            if abs(turns - round(turns)) > 1e-8:
                raise ArithmeticError("Non-integral winding number")
            return round(turns)
        split = mid[~safe]
        start, end = np.r_[start[~safe], split], np.r_[split, end[~safe]]
    raise ArithmeticError("Contour too close to a zero")


def _root_disk(energy, counts, v, z, radius, dr=0):
    """Rouché test for exactly one root in a disk, also for |delta R|<=dr."""
    terms = counts * np.exp(-energy * z)
    upper = counts * np.exp(-(energy - 2 * v * dr) * (z.real - radius))
    err = (abs(terms.sum()) + 1e-12 * upper.sum() + 0.5 * radius**2 * (upper @ (energy**2))
           + dr * (abs(z) + radius) * (upper @ (2 * v)))
    return err / (radius * abs(terms @ energy))


def _fisher(x, y, j, ratio):
    h, v, counts = _density(x, y, True)
    energy = 2 * (h + ratio * v)
    first, second = _roots(energy, counts, y, ratio)
    count = _winding(energy, counts, second.imag + 0.03)
    errors = [_root_disk(energy, counts, v, z, 1e-10) for z in (first, second)]
    if (count != 2 or max(errors) >= 1 or second.imag - first.imag <= 2e-10
            or min(first.real, second.real, first.imag) < 1e-10
            or max(first.real, second.real) > 1.2 - 1e-10):
        raise ArithmeticError("Leading pair not isolated")
    return Result(float(first.imag / j), float((second.imag - first.imag) / j),
                  "positive-real Fisher zero of lowest positive height",
                  {"winding": count, "real_z": float(first.real),
                   "second_imag_z": float(second.imag), "disk_ratio": float(max(errors))})


def solve(step, p):
    x, y = p["Lx"], p["Ly"]
    _, _, periodic, quantity = _CELLS[step - 1]
    j, ratio = p["Jx"], p.get("R", 0.0)
    if quantity == "zero":
        return _fisher(x, y, j, ratio)
    return Result(_thermal(x, y, periodic, quantity, j, ratio * j, p["kBT"]))


def _thermal(x, y, periodic, quantity, jx, jy, temp):
    h, v, counts = _density(x, y, periodic)
    bx, by = _bonds(x, y, periodic)
    energy = -jx * (bx - 2 * h) - jy * (by - 2 * v)
    weights = counts * np.exp(-(energy - energy.min()) / temp)
    prob = weights / weights.sum()
    mean = prob @ energy
    if quantity == "u":
        return float(mean / (x * y))
    var = prob @ ((energy - mean)**2)
    return float(var / (x * y * temp**2))


def same_target(step, p, varied_p, nominal_result):
    if nominal_result.target is None:
        return True
    # Changing Jx alone rescales beta but does not move z=beta*Jx.
    dr = abs(varied_p["R"] - p["R"])
    if dr == 0:
        return True
    h, v, counts = _density(p["Lx"], p["Ly"], True)
    e = 2 * (h + p["R"] * v)
    z = nominal_result.diagnostics["real_z"] + 1j * nominal_result.value * p["Jx"]
    # A disk containing one simple zero throughout the entire R interval
    # identifies the same branch. Confirm the nudged leading root is in it.
    varied_energy = 2 * (h + varied_p["R"] * v)
    first, _ = _roots(varied_energy, counts, p["Ly"], varied_p["R"])
    return bool(abs(first - z) < 0.005 and _root_disk(e, counts, v, z, 0.005, dr) < 1
                and _winding(varied_energy, counts, first.imag + 0.01) == 1)


def _onsager(jx, jy, temp, quantity):
    """Differentiate the infinite-lattice log partition function in beta."""
    a, b = 2 * jx / temp, 2 * jy / temp
    d = -math.log(math.tanh(a / 2))
    db = 2 * jy
    dd = -2 * jx / math.sinh(a)
    d2d = dd**2 * math.cosh(a)
    gap = d - b
    # cosh(gamma)-1 = cosh(d-b)-1 + sinh(d) sinh(b) (1-cos(theta)).
    # Use half angles to avoid losing the small critical denominator.
    sd, cd = math.sinh(d), math.cosh(d)
    sb, cb = math.sinh(b), math.cosh(b)
    m0 = 2 * math.sinh(gap / 2)**2
    m1 = math.sinh(gap) * (dd - db)
    m2 = math.cosh(gap) * (dd - db)**2 + math.sinh(gap) * d2d
    n0 = sd * sb
    n1 = cd * dd * sb + sd * cb * db
    n2 = (sd * dd**2 + cd * d2d) * sb + 2 * cd * dd * cb * db + sd * sb * db**2

    def derivative(theta):
        s = 2 * math.sin(theta / 2)**2
        m, dm = m0 + n0 * s, m1 + n1 * s
        denom = math.sqrt(m * (2 + m))
        if quantity == "u":
            return dm / denom
        return (m2 + n2 * s) / denom - (1 + m) * dm**2 / denom**3

    part, error = quad(derivative, 0, math.pi, epsabs=1e-10, epsrel=1e-10)
    if error > 1e-7 * max(abs(part), 1):
        raise ArithmeticError("Unresolved infinite-lattice shortcut")
    if quantity == "u":
        return -(jx / math.tanh(a) + part / (2 * math.pi))
    return (-0.5 * dd**2 + part / (2 * math.pi)) / temp**2


def _mean_field(coupling, temp, quantity):
    a = coupling / temp
    if a <= 1:
        return 0.0
    m = brentq(lambda x: math.tanh(a * x) - x, 1e-10, 1.0)
    if quantity == "u":
        return -coupling * m**2 / 2
    return a**2 * m**2 * (1 - m**2) / (1 - a * (1 - m**2))


def shortcuts(step, p):
    x, y, periodic, quantity = _CELLS[step - 1]
    bx, by = _bonds(x, y, periodic)
    jx, jy = p["Jx"], p["Jx"] * p.get("R", 0.0)
    coupling = 2 * (bx * jx + by * jy) / (x * y)
    result = {"zero": 0.0, "one": 1.0}
    if quantity == "zero":
        # The actual imaginary part of either real critical point is zero.
        # Also catch answering with the real number itself.
        result["onsager_beta_c"] = brentq(
            lambda z: math.sinh(2 * jx * z) * math.sinh(2 * jy * z) - 1,
            0, 1 / min(jx, jy))
        result["mean_field_beta_c"] = 1 / coupling
    else:
        if quantity == "u":
            result["ground"] = -coupling / 2
        if step > 2:
            temp = p["kBT"]
            result["onsager"] = _onsager(jx, jy, temp, quantity)
            result["mean_field"] = _mean_field(coupling, temp, quantity)
            coeff = (bx * jx**2 + by * jy**2) / (x * y)
            result["high_temperature"] = (-coeff / temp if quantity == "u"
                                           else coeff / temp**2)
    return result


def _chain(length, periodic, quantity, j, temp):
    """Exact chain limit, including the ring's even-domain-wall constraint."""
    k = j / temp
    t = math.tanh(k)
    if periodic:
        numer = t + t**(length - 1)
        denom = 1 + t**length
        corr = numer / denom
        deriv = (1 + (length - 1) * t**(length - 2) - corr * length * t**(length - 1)) / denom
    else:
        deriv = (length - 1) / length
        corr = deriv * t
    return -j * corr if quantity == "u" else k**2 * (1 - t**2) * deriv


def limits(step, p):
    x, y, periodic, quantity = _CELLS[step - 1]
    jx, jy = p["Jx"], p["Jx"] * p.get("R", 0.0)
    answer = solve(step, p).value
    if quantity == "zero":
        # For R=1 the partition function is a polynomial in exp(-4 beta Jx).
        # Reconstruct *all* roots independently of Newton and the contour.
        h, v, counts = _density(x, y, True)
        coeff = np.bincount((h + v) // 2, weights=counts)
        ts = np.roots(coeff[::-1]).astype(complex)
        beta = -np.log(ts) / (4 * jx)
        positive = beta[(beta.real > 1e-8) & (beta.imag > 0)]
        return {
            "isotropic_polynomial": (solve(step, {**p, "R": 1.0}).value,
                                     float(positive.imag.min())),
            "energy_rescaling": (solve(step, {**p, "Jx": 2 * jx}).value, answer / 2),
            "ground_degeneracy": (float(counts[0]), 2.0),
            "infinite_temperature": (float(counts.sum()), float(2**(x * y))),
        }
    temp = p["kBT"]
    pairs = {
        "decoupled_rows": (_thermal(x, y, periodic, quantity, jx, 0, temp),
                           _chain(x, periodic, quantity, jx, temp)),
        "energy_temperature_scaling": (
            solve(step, {**p, "Jx": 2 * jx, "kBT": 2 * temp}).value,
            2 * answer if quantity == "u" else answer),
    }
    if y > 1:
        pairs["decoupled_columns"] = (_thermal(x, y, periodic, quantity, 0, jy, temp),
                                       _chain(y, periodic, quantity, jy, temp))
        pairs["exchange_axes"] = (_thermal(y, x, periodic, quantity, jy, jx, temp), answer)
    return pairs
