"""Method B. Full-space Chebyshev expansion of exp(-i H t / hbar)."""

from functools import lru_cache
import math

import numpy as np
from scipy.sparse import csr_matrix, diags, eye, kron
from scipy.special import jv

from .b_prompt import numbers, parse


_H = (
    "On an open chain of N spins let S^a=sigma^a/2 for Pauli matrices sigma^a. "
    "H/hbar=J sum_{j=1}^{N-1} (S^x_j S^x_{j+1}+S^y_j S^y_{j+1}+Delta S^z_j S^z_{j+1}) "
    "+ sum_{j=1}^N h_j S^z_j. "
)
_END = (
    "Initially sigma^z_j has eigenvalue (-1)^(j+1) at every site. "
    "At time t find (1/N) sum_{j=1}^N (-1)^(j+1) <sigma^z_j(t)>."
)


@lru_cache(maxsize=11)
def _operators(n):
    # X X + Y Y swaps the two antiparallel pair states, with coefficient 2.
    # The full Hilbert space includes all 2**n states, irrespective of S_z.
    swap = csr_matrix(([0.5, 0.5], ([1, 2], [2, 1])), shape=(4, 4))
    exchange = csr_matrix((2**n, 2**n))
    spins = []
    for j in range(n):
        left = eye(2**j)
        z = kron(kron(left, diags([1.0, -1.0])), eye(2**(n - j - 1)))
        spins.append(z.diagonal())
        if j < n - 1:
            exchange += kron(kron(left, swap), eye(2**(n - j - 2)), format="csr")
    z = np.array(spins)
    zz = (z[:-1] * z[1:]).sum(axis=0)
    observable = (-1)**np.arange(n) @ z / n
    initial = (observable == 1).astype(float)
    return exchange, z, zz, observable, initial


def _orders(x):
    # |J_k(x)| <= (x/2)^k/k! for real x >= 0 (Poisson integral).
    # Bound the tail by a geometric series, including the factor 2.
    k = max(1, math.ceil(x))
    while (math.log(2) + k * math.log(x / 2) - math.lgamma(k + 1)
           - math.log1p(-x / (2 * (k + 1)))) > math.log(2e-15):
        k += 1
    return np.arange(k)


def imbalance(J, Delta, fields, t):
    n = len(fields)
    if not 2 <= n <= 12 or t < 0:
        raise ValueError("Invalid chain length or time")
    exchange, z, zz, observable, initial = _operators(n)
    diagonal = J * Delta / 4 * zz + np.asarray(fields) @ z / 2
    # The maximum absolute row sum bounds the spectral radius.
    radius = float(abs(diagonal).max()) + (n - 1) * abs(J) / 2
    if radius * t == 0:
        return 1.0
    x = radius * t
    orders = _orders(x)
    weights = 2 * jv(orders, x) * (-1j)**orders
    weights[0] /= 2
    action = (J / radius) * exchange
    diagonal /= radius

    def scaled(v):
        return action @ v + diagonal * v

    previous, current = initial, scaled(initial)
    state = weights[0] * initial
    for weight in weights[1:]:
        state += weight * current
        previous, current = current, 2 * scaled(current) - previous
    probabilities = abs(state)**2
    if abs(probabilities.sum() - 1) > 1e-10:
        raise ArithmeticError("Chebyshev propagation violated normalisation")
    return float(observable @ probabilities)


def solve(prompt: str) -> float:
    model, fields = parse(prompt, "1", relative=False)
    n = int(fields["N"][0])
    if not 2 <= n <= 12:
        raise ValueError("Unsupported chain length")
    units = {"N": "1", "J": "rad/ps", "Delta": "1", "t": "ps"}
    if model == _H + "Use h1,...,hN for the fields h_j in order. " + _END:
        names = [f"h{i}" for i in range(1, n + 1)]
        units.update(dict.fromkeys(names, "rad/ps"))
        p = numbers(fields, units, ("N",))
        h = [p[name] for name in names]
    else:
        p = numbers(fields, units | {"h": "rad/ps"}, ("N",))
        if model == _H + "Set h_j=h. " + _END:
            h = [p["h"]] * n
        elif model == _H + "Set h_j=(-1)^(j+1) h. " + _END:
            h = [p["h"] * (-1)**i for i in range(n)]
        else:
            raise ValueError("Unrecognised spin, field, state or quench convention")
    return imbalance(p["J"], p["Delta"], h, p["t"])
