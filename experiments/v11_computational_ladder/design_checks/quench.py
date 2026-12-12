"""Néel-state quench. Method A uses a fixed-Sz dense real Hamiltonian."""

from functools import lru_cache
import math

import numpy as np
from scipy.linalg import eigh_tridiagonal

from .common import Result


_CELLS = (
    (2, "uniform"), (3, "staggered"), (3, "general"), (4, "staggered"),
    (4, "general"), (6, "general"), (8, "general"), (9, "general"), (10, "general"),
)
STEPS = tuple(f"N={n}, {pattern}" for n, pattern in _CELLS)


def draw(step, rng):
    n, pattern = _CELLS[step - 1]
    j = rng.uniform(0.8, 1.5)
    p = {"N": n, "J": j, "Delta": rng.uniform(0.55, 1.6)}
    if pattern == "uniform":
        p["h"] = rng.uniform(-1.1, 1.1) * j
    elif pattern == "staggered":
        p["h"] = rng.uniform(0.35, 1.1) * j
    else:
        for i in range(n):
            p[f"h{i + 1}"] = rng.uniform(-1.1, 1.1) * j
    if step == 1:
        jt = rng.uniform(0.10, 0.30)
    elif step <= 4:
        jt = rng.uniform(1.1, 2.2)
    else:
        jt = rng.uniform(1.4, 4.5)
    return {**p, "t": jt / j}


def units(step):
    n, pattern = _CELLS[step - 1]
    field = [f"h{i + 1}" for i in range(n)] if pattern == "general" else ["h"]
    return {"N": "1", "J": "rad/ps", "Delta": "1",
            **{key: "rad/ps" for key in field}, "t": "ps"}


def model(step):
    field = {
        "uniform": "Set h_j=h. ",
        "staggered": "Set h_j=(-1)^(j+1) h. ",
        "general": "Use h1,...,hN for the fields h_j in order. ",
    }[_CELLS[step - 1][1]]
    return ("On an open chain of N spins let S^a=sigma^a/2 for Pauli matrices sigma^a. "
            "H/hbar=J sum_{j=1}^{N-1} (S^x_j S^x_{j+1}+S^y_j S^y_{j+1}"
            "+Delta S^z_j S^z_{j+1}) + sum_{j=1}^N h_j S^z_j. "
            f"{field}Initially sigma^z_j has eigenvalue (-1)^(j+1) at every site. "
            "At time t find (1/N) sum_{j=1}^N (-1)^(j+1) <sigma^z_j(t)>.")


def answer_unit(step):
    return "1"


def _fields(step, p):
    n = p["N"]
    pattern = _CELLS[step - 1][1]
    if pattern == "uniform":
        return np.full(n, p["h"])
    if pattern == "staggered":
        return p["h"] * (-1) ** np.arange(n)
    return np.array([p[f"h{i + 1}"] for i in range(n)])


@lru_cache(None)
def _sector(n):
    # Site 1 is bit zero. A set bit means up. Exchange flips two unequal bits.
    initial = sum(1 << j for j in range(0, n, 2))
    basis = [s for s in range(1 << n) if s.bit_count() == initial.bit_count()]
    index = {s: i for i, s in enumerate(basis)}
    spin = 2.0 * ((np.array(basis)[:, None] >> np.arange(n)) & 1) - 1
    hopping = np.zeros((len(basis), len(basis)))
    for s, row in index.items():
        for j in range(n - 1):
            if spin[row, j] != spin[row, j + 1]:
                hopping[row, index[s ^ (3 << j)]] = 0.5
    zz = (spin[:, :-1] * spin[:, 1:]).sum(axis=1) / 4
    imbalance = spin @ spin[index[initial]] / n
    return hopping, zz, spin / 2, imbalance, index[initial]


def _imbalance(j, delta, fields, t):
    hopping, zz, sz, imbalance, initial = _sector(len(fields))
    hamiltonian = j * hopping
    hamiltonian.flat[::len(zz) + 1] += j * delta * zz + sz @ fields
    values, vectors = np.linalg.eigh(hamiltonian)
    phases = t * values
    # Real symmetric H, so the overlaps with the initial basis ket are real.
    overlaps = vectors[initial]
    real = vectors @ (np.cos(phases) * overlaps)
    imag = vectors @ (np.sin(phases) * overlaps)
    prob = real**2 + imag**2
    if abs(prob.sum() - 1) > 1e-11:
        raise ArithmeticError("Quench state lost norm")
    return float(imbalance @ prob)


def solve(step, p):
    return Result(_imbalance(p["J"], p["Delta"], _fields(step, p), p["t"]))


def _free(j, fields, t):
    """Open XX chain reduced to a tridiagonal one-particle hopping problem."""
    n = len(fields)
    freq, basis = eigh_tridiagonal(fields, np.full(n - 1, j / 2))
    occupied = basis @ (np.exp(-1j * t * freq[:, None]) * basis[::2].T)
    sigma_z = 2 * (abs(occupied)**2).sum(axis=1) - 1
    return float(sigma_z @ ((-1)**np.arange(n)) / n)


def shortcuts(step, p):
    result = {"initial": 1.0, "zero": 0.0}
    if step > 2:
        n, j, t = p["N"], p["J"], p["t"]
        result["short_time"] = 1 - (n - 1) * (j * t)**2 / n
        result["free"] = _free(j, _fields(step, p), t)
        # A common field adds only a global phase in this sector.
        result["uniform"] = _imbalance(j, p["Delta"], np.zeros(n), t)
    return result


def limits(step, p):
    j, d, t = p["J"], p["Delta"], p["t"]
    fields = _fields(step, p)
    answer = solve(step, p).value
    pairs = {
        "initial": (solve(step, {**p, "t": 0.0}).value, 1.0),
        "no_exchange": (solve(step, {**p, "J": 0.0}).value, 1.0),
        "free_fermion": (solve(step, {**p, "Delta": 0.0}).value, _free(j, fields, t)),
        "common_field_shift": (_imbalance(j, d, fields + 0.71, t), answer),
        "frequency_time_scaling": (_imbalance(2 * j, d, 2 * fields, t / 2), answer),
    }
    if step == 1:
        pairs["two_sites"] = (answer, math.cos(j * t))
    return pairs
