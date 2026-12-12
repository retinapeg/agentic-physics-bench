"""Method B. Direct open-lattice enumeration and Kaufman's finite torus."""

from functools import lru_cache
import math

import numpy as np

from .b_prompt import numbers, parse


_LATTICE = (
    "On an Lx by Ly lattice of N=Lx*Ly spins s_i=+1 or -1, sum each nearest-neighbour bond once. "
)
_CHAIN = "H=-Jx sum_horizontal s_i s_j. "
_PLANE = "H=-Jx sum_horizontal s_i s_j-Jy sum_vertical s_i s_j, where Jy=R*Jx. "
_Z = "Z(beta)=sum_states exp(-beta H). "
_U = "At beta=1/kBT, find <H>/N using weights exp(-beta H)/Z(beta)."
_C = "At beta=1/kBT, find (<H^2>-<H>^2)/(N*kBT^2) using weights exp(-beta H)/Z(beta)."
_ZERO = "Find the smallest positive Im(beta) with Z(beta)=0 and Re(beta)>0."


@lru_cache(maxsize=8)
def _open_states(width, height):
    """Explicit spin assignments. No transfer matrix or histogram."""
    n = width * height
    if min(width, height) <= 0 or n > 16:
        raise ValueError("Open-lattice size outside the design")
    bits = np.arange(2**n)[:, None] >> np.arange(n) & 1
    s = (2 * bits - 1).reshape(-1, height, width)
    horizontal = (s[:, :, :-1] * s[:, :, 1:]).sum(axis=(1, 2))
    vertical = (s[:, :-1] * s[:, 1:]).sum(axis=(1, 2))
    return horizontal, vertical


def kaufman(z, ratio, width, height):
    """Return Z times exp[-N(1+R)z], with z = Jx*beta and R = Jy/Jx.

    Kaufman's four torus products use odd and even modes theta = pi*l/width,
    each with a cosh and a sinh product. Opposite modes are paired to remove
    all branch choices for complex beta. With Y=2*sinh(2*R*z) and
    cosh(gamma) = (cosh(2*z)*cosh(2*R*z)-sinh(2*z)*cos(theta))/sinh(2*R*z),
    each pair contributes 2*Y^height*(cosh(height*gamma) +/- 1), before
    ground-state scaling. The recurrence evaluates this even at Y=0.
    """
    if min(width, height) < 3:
        raise ValueError("A torus requires at least three sites along each axis")
    x = np.exp(-2 * z)
    y = np.exp(-2 * ratio * z)
    y_scaled = x * (1 - y*y)
    y2 = y_scaled**2
    offset = 2 * y_scaled**height
    constant = (1 + x*x) * (1 + y*y)
    slope = 2 * (1 - x*x) * y
    total = 0
    for parity in (0, 1):
        cosh_product = sinh_product = 1
        for l in range(parity, width + 1, 2):
            if l in (0, width):
                # Unpaired modes. Use gamma_0 = 2*(Kx - Ky*) with its sign,
                # gamma_pi = 2*(Kx + Ky*), exp(-2*Ky*) = tanh(Ky).
                sign = -1 if l == 0 else 1
                a = (1 + sign * y)**height
                b = (x * (1 - sign * y))**height
                cosh_product *= a + b
                sinh_product *= a - b
            else:
                coefficient = constant - slope * math.cos(math.pi * l / width)
                prev, current = 2, coefficient
                for _ in range(2, height + 1):
                    prev, current = current, coefficient * current - y2 * prev
                cosh_product *= current + offset
                sinh_product *= current - offset
        total += cosh_product + sinh_product
    return total / 2


def _thermal(z, ratio, width, height, jx, heat):
    # Cauchy coefficients avoid subtracting two almost-equal partition sums.
    # Every exponential frequency times the radius is <= 1. For this normalised
    # partition function, 24 samples leave factorially small aliasing errors.
    n = width * height
    radius = 1 / (2 * n * (1 + ratio))
    points = np.exp((2j * math.pi / 24) * np.arange(24))
    samples = kaufman(z + radius * points, ratio, width, height)
    value, first, second = np.fft.fft(samples).real[:3]
    slope = first / (radius * value)
    if heat:
        return float(z*z * (2 * second / (radius**2 * value) - slope*slope) / n)
    return float(-jx * (slope / n + 1 + ratio))


def _winding(top, ratio, width, height):
    """Count positive-real zeros up to Im(z)=top by a controlled polygon.

    Every nonconstant spin state breaks >=4 bonds. At and beyond 'right'
    the excited terms have total modulus <1, below the two ground terms.
    Scaling by a nonvanishing exponential does not affect the winding.
    """
    n = width * height
    right = n * math.log(2) / (8 * min(1, ratio))
    frequency = 2 * n * (1 + ratio)
    vertices = [0, right, right + 1j * top, 1j * top, 0]
    path = np.concatenate([
        np.linspace(a, b, math.ceil(frequency * abs(b - a)), endpoint=False)
        for a, b in zip(vertices, vertices[1:])
    ])
    start, end = path, np.roll(path, -1)
    phase = 0.0
    for _ in range(20):
        p, q = kaufman(np.stack([start, end]), ratio, width, height)
        # Since Z = sum exp(-w*z), 0 <= w <= frequency, |Z''| is bounded
        # everywhere on a segment by frequency^2 Z(min Re(z)). The error of
        # linear interpolation is at most |dz|^2 sup|Z''| / 8. Acute angles
        # keep the chord at least min(|p|,|q|)/sqrt(2) from zero.
        real_bound = kaufman(np.minimum(start.real, end.real), ratio, width, height)
        error = (frequency * abs(end - start))**2 * real_bound / 8
        product = p.conj() * q
        safe = (product.real > 0) & (error < 0.5 * np.minimum(abs(p), abs(q)))
        phase += np.angle(product[safe]).sum()
        if safe.all():
            count = phase / (2 * math.pi)
            if abs(count - round(count)) > 1e-8:
                raise ArithmeticError("Nonintegral partition-function winding")
            return round(count)
        start, end = start[~safe], end[~safe]
        mid = (start + end) / 2
        start, end = np.r_[start, mid], np.r_[mid, end]
    raise ArithmeticError("Unable to separate the contour from zero")


def leading(ratio, width, height):
    """Newton in z=beta*Jx. The initial estimate never decides root order."""
    z = (0.37 + 0.82j / math.sqrt(width * height)) / math.sqrt(ratio)
    step = 1e-6
    stencil = np.array([0, -step, step])
    for _ in range(16):
        value, left, right = kaufman(z + stencil, ratio, width, height)
        if abs(right - left) <= 1e-14:
            break
        delta = 2 * step * value / (right - left)
        z -= delta
        if not (z.real > 0 and z.imag > 0):
            break
        if abs(delta) < 1e-13 and abs(value) < 1e-10:
            if _winding(z.imag * 1.2, ratio, width, height) != 1:
                raise ArithmeticError("Kaufman contour did not isolate the first zero")
            return complex(z)
    raise ArithmeticError("Kaufman Newton solve did not converge")


def solve(prompt: str) -> float:
    model = prompt.partition("\n")[0]
    if model.endswith(_ZERO):
        task, unit = _ZERO, "1/meV"
    elif model.endswith(_C):
        task, unit = _C, "1"
    else:
        task, unit = _U, "meV"
    _, fields = parse(prompt, unit, relative=True)
    units = {"Lx": "1", "Ly": "1", "Jx": "meV"}
    chain = int(fields["Ly"][0]) == 1
    if not chain:
        units["R"] = "1"
    if task != _ZERO:
        units["kBT"] = "meV"
    p = numbers(fields, units, ("Lx", "Ly"))
    width, height, jx, ratio = p["Lx"], p["Ly"], p["Jx"], p.get("R", 0.0)
    tail = (_CHAIN if chain else _PLANE) + _Z + task
    if jx <= 0 or (not chain and ratio <= 0) or p.get("kBT", 1) <= 0:
        raise ValueError("Invalid temperature or coupling")
    if model == _LATTICE + "Both directions are periodic. " + tail:
        if task == _ZERO:
            return leading(ratio, width, height).imag / jx
        return _thermal(jx / p["kBT"], ratio, width, height, jx, task == _C)
    if task == _ZERO or model != _LATTICE + "Both directions are open. " + tail:
        raise ValueError("Unrecognised boundaries, Hamiltonian or observable")
    horizontal, vertical = _open_states(width, height)
    energies = -jx * (horizontal + ratio * vertical)
    weights = np.exp((energies.min() - energies) / p["kBT"])
    mean = np.average(energies, weights=weights)
    if task == _C:
        mean = np.average((energies - mean)**2, weights=weights) / p["kBT"]**2
    return float(mean / (width * height))
