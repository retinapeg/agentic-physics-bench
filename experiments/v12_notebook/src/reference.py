"""Independent numerical checks for the development extension.

Tested with NumPy 2.5.5 and SciPy 1.18.1. Run python src/reference.py.
This toy chain has a precisely prescribed estimator. Its extrapolation
does not estimate the withheld FrontierPhysics device parameters.
"""

from functools import lru_cache
from math import pi, sin

import numpy as np
from scipy.optimize import brentq
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import eigsh


def weight(n):
    return sin(pi / (n + 2)) ** (-1 / 8)


@lru_cache(None)
def basis(n, alternate):
    if not alternate:
        labels = [q for q in range(1 << n) if q & (q >> 1) == 0]
        index = {m: k for k, m in enumerate(labels)}
        occ = np.array([[(q >> i) & 1 for i in range(n)] for q in labels])
        edges = [
            (index[m], index[m ^ (1 << j)])
            for m in labels
            for j in range(n)
            if m ^ (1 << j) in index
        ]
        interactions = (occ[:, 2:] * occ[:, :-2]).sum(axis=1) * 1.1 + (
            occ[:, 3:] * occ[:, :-3]
        ).sum(axis=1) * 0.22
        number = occ.sum(axis=1)
        mid = occ[:, n // 2] - occ[:, n // 2 + 1]
    else:
        states = [""]
        for _ in range(n):
            states = [
                s + b for s in states for b in "10" if not s.endswith("1") or b == "0"
            ]
        lookup = {s: i for i, s in enumerate(states)}
        edges = []
        interactions = []
        number = []
        mid = []
        for i, s in enumerate(states):
            on = [j for j, x in enumerate(s) if x == "1"]
            for j in on:
                h = lookup[s[:j] + "0" + s[j + 1 :]]
                edges.extend([(i, h), (h, i)])
            interactions.append(
                sum({2: 1.1, 3: 0.22}.get(j - k, 0) for j in on for k in on if j > k)
            )
            number.append(len(on))
            mid.append(int(s[n // 2]) - int(s[n // 2 + 1]))
    # Different sign conventions are gauge equivalent for diagonal observables.
    hop = coo_matrix(
        (np.full(len(edges), 3.0 if alternate else -3.0), tuple(zip(*edges))),
        shape=(len(number),) * 2,
    ).tocsr()
    return hop, np.array(number), np.array(interactions), np.array(mid)


@lru_cache(None)
def observable(n, d, alt=False):
    hop, num, inter, m = basis(n, alt)
    a = hop + diags(inter - d * num)
    _, vec = eigsh(
        a,
        k=1,
        which="SA",
        tol=1e-12,
        v0=np.random.default_rng(11 + int(alt)).normal(size=len(num)),
    )
    return abs(float((vec[:, 0] ** 2) @ m))


def crossing(n, alt=False):
    def f(d):
        def scale(size):
            return (1 / np.sin(np.pi / (size + 2))) ** 0.125 if alt else weight(size)

        return observable(n, d, alt) * scale(n) - observable(n + 4, d, alt) * scale(
            n + 4
        )

    if not alt:
        return brentq(f, 2, 12, xtol=1e-10)
    lo, hi = 2.0, 12.0
    z = f(lo)
    if z * f(hi) >= 0:
        raise ValueError("crossing bracket")
    for _ in range(32):
        m = (lo + hi) / 2
        if f(m) * z > 0:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def solve(alt=False):
    ns = [7, 9, 11, 13]
    ys = [crossing(n, alt) for n in ns]
    xs = 1 / (np.array(ns, dtype=float) + 4)
    if not alt:
        intercept = np.polyfit(xs, ys, 2)[-1]
    else:
        design = np.array([np.ones(4), xs, xs * xs])
        intercept = np.linalg.solve(design @ design.T, design @ ys)[0]
    return ys, float(intercept)


if __name__ == "__main__":
    a, b = solve(), solve(True)
    print(a, b)
    from study import GOLD

    assert abs(a[1] - GOLD[2]) < 1e-6
    assert np.allclose(a[0], b[0], atol=1e-7, rtol=0)
    assert abs(a[1] - b[1]) < 1e-6
