"""Projected open chain, hbar=1. Site zero is the leftmost bit.

H(s) = P [s sum X_i - d sum n_i + 0.43 sum n_i n_(i+2)] P.
Forward predictions use s=+1. Excitation parity (-1)^N conjugates H(+)
to H(-) and fixes the vacuum, so every vacuum-run basis probability is
sign invariant. For the phase preparation, a_v(0)=1/sqrt(2) and
da_v/dt(0)=-i*s*i/sqrt(2), hence dP(vacuum)/dt at zero equals s.
"""

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from math import sqrt


@dataclass(frozen=True)
class Case:
    n: int
    d: float
    t: float
    prep: str

    def __post_init__(self):
        if type(self.n) is not int or not 3 <= self.n <= 14:
            raise ValueError("n must be an integer in [3, 14]")
        if type(self.d) not in (float, int) or not 0.5 <= self.d <= 4:
            raise ValueError("d must be in [0.5, 4]")
        if type(self.t) not in (float, int) or not 0.1 <= self.t <= 2:
            raise ValueError("t must be in [0.1, 2]")
        if type(self.prep) is not str or self.prep not in ("vacuum", "phase"):
            raise ValueError("prep must be vacuum or phase")


@dataclass(frozen=True)
class Truth:
    dimension: int
    distribution: tuple[float, ...]
    mean: float
    variance: float
    energy: float
    slope: float
    identifiable: bool


def _measure(case, count, h, psi):
    import numpy as np

    phase = case.prep == "phase"
    energy = np.vdot(psi, h @ psi)
    expected = -case.d / 2 if phase else 0.0
    weights = np.bincount(count, weights=np.abs(psi) ** 2)
    if not (abs(weights.sum() - 1) <= 1e-10 and abs(energy - expected) <= 1e-10):
        raise ArithmeticError("norm or energy conservation failed")
    k = np.arange(len(weights))
    mean = float(k @ weights)
    variance = float(((k - mean) ** 2) @ weights)
    return Truth(
        dimension=len(count),
        distribution=tuple(map(float, weights)),
        mean=mean,
        variance=variance,
        energy=float(energy.real),
        slope=1.0 if phase else 0.0,
        identifiable=phase,
    )


@lru_cache(maxsize=256)
def truth(case: Case) -> Truth:
    """Build only allowed bit masks and apply the sparse propagator."""
    import numpy as np
    from scipy.sparse import csr_matrix, diags
    from scipy.sparse.linalg import expm_multiply

    n = case.n
    states = [x for x in range(1 << n) if not x & (x >> 1)]
    index = {x: i for i, x in enumerate(states)}
    count = np.array([x.bit_count() for x in states])
    pairs = np.array([(x & (x >> 2)).bit_count() for x in states])
    # Removing any occupied site preserves the constraint. Add reverse flips.
    edges = [
        (i, index[x ^ (1 << j)])
        for i, x in enumerate(states)
        for j in range(n)
        if x & (1 << j)
    ]
    down = csr_matrix(
        (np.ones(len(edges)), tuple(zip(*edges))), shape=(len(states),) * 2
    )
    h = down + down.T + diags(0.43 * pairs - case.d * count)
    initial = np.zeros(len(states), dtype=complex)
    initial[0] = 1
    if case.prep == "phase":
        initial[index[1 << (n - 1)]] = 1j
        initial /= sqrt(2)
    psi = expm_multiply(-1j * case.t * h, initial)
    return _measure(case, count, h, psi)


def dense_truth(case: Case) -> Truth:
    """Independent string basis, Hamming-distance matrix and eigensolver."""
    import numpy as np

    if case.n > 9:
        raise ValueError("dense check limited to n <= 9")
    states = [
        s
        for s in product((0, 1), repeat=case.n)
        if all(a + b <= 1 for a, b in zip(s, s[1:]))
    ]
    occ = np.array(states)
    count = occ.sum(axis=1)
    pairs = (occ[:, 2:] * occ[:, :-2]).sum(axis=1)
    distance = np.count_nonzero(occ[:, None] != occ[None, :], axis=2)
    h = np.diag(0.43 * pairs - case.d * count) + (distance == 1)
    values, vectors = np.linalg.eigh(h)
    coeff = vectors[states.index((0,) * case.n)]
    if case.prep == "phase":
        first = states.index((1,) + (0,) * (case.n - 1))
        coeff = (coeff + 1j * vectors[first]) / sqrt(2)
    psi = vectors @ (np.exp(-1j * case.t * values) * coeff)
    return _measure(case, count, h, psi)
