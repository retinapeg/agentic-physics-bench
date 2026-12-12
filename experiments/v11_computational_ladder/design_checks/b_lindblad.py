"""Method B. Integrate the density matrix directly in the occupation basis."""

from functools import lru_cache

import numpy as np
from scipy.integrate import solve_ivp

from .b_prompt import numbers, parse


_MODEL = (
    "For N qubits indexed from 1 let D = |0><1|, P = |1><1|, X = D + D^dagger, Z = 2P - I. "
    "Subscripts indicate the site. H/hbar = sum_j ((Omega/2) X_j + (delta + (j-1) b) P_j) "
    "+ J sum_{j=1}^{N-1} P_j P_{j+1}. Start in |1> at every site. Evolve rho by d rho/dt = "
    "-i[H/hbar,rho] + sum_{L,r} r (L rho L^dagger - (L^dagger L rho + rho L^dagger L)/2). "
    "At each site use (D_j,gamma) and (Z_j,phi/2). Find Tr(P_1 rho(t))."
)
_UNITS = {
    "N": "1", "Omega": "rad/us", "delta": "rad/us", "b": "rad/us", "J": "rad/us",
    "gamma": "1/us", "phi": "1/us", "t": "us",
}


@lru_cache(maxsize=3)
def _basis(n):
    # Site 1 is the least significant bit. D maps each occupied bit to 0.
    states = np.arange(2**n)
    occupied = states[:, None] >> np.arange(n) & 1
    lower = np.zeros((n, len(states), len(states)), dtype=complex)
    for j in range(n):
        cols = states[occupied[:, j] == 1]
        lower[j, cols - 2**j, cols] = 1
    adjacent = (occupied[:, :-1] * occupied[:, 1:]).sum(axis=1)
    distance = (occupied[:, None, :] != occupied[None, :, :]).sum(axis=2)
    count = occupied.sum(axis=1)
    return occupied, adjacent, distance, (count[:, None] + count[None, :]) / 2, lower


def population(N, Omega, delta, b, J, gamma, phi, t):
    if N not in (1, 2, 3) or min(gamma, phi, t) < 0:
        raise ValueError("Invalid qubit count, rate or time")
    occupied, adjacent, distance, losses, lower = _basis(N)
    dim = 2**N
    down = lower.sum(axis=0)
    h = Omega / 2 * (down + down.T.conj())
    h += np.diag(occupied @ (delta + b * np.arange(N)) + J * adjacent)
    # Each unequal bra/ket bit gets -phi from (phi/2)(Z rho Z - rho).
    loss = gamma * losses + phi * distance
    jumps = gamma * lower
    adjoint = lower.conj().transpose(0, 2, 1)
    initial = np.zeros((dim, dim), dtype=complex)
    initial[-1, -1] = 1

    def rhs(_, flat):
        rho = flat.reshape(dim, dim)
        coherent = -1j * (h @ rho - rho @ h)
        gain = (jumps @ rho @ adjoint).sum(axis=0)
        return (coherent + gain - loss * rho).ravel()

    sol = solve_ivp(rhs, (0.0, t), initial.ravel(), method="DOP853", rtol=2e-11, atol=2e-13)
    if not sol.success:
        raise ArithmeticError(sol.message)
    rho = sol.y[:, -1].reshape(dim, dim)
    if (abs(rho.trace() - 1) > 1e-9 or np.max(abs(rho - rho.conj().T)) > 1e-9
            or np.linalg.eigvalsh(rho)[0] < -1e-9):
        raise ArithmeticError("Density matrix failed trace, Hermiticity or positivity check")
    return float(rho.diagonal().real @ occupied[:, 0])


def solve(prompt: str) -> float:
    model, fields = parse(prompt, "1", relative=False)
    if model != _MODEL:
        raise ValueError("Unrecognised Hamiltonian, dissipator, initial state or observable")
    return population(**numbers(fields, _UNITS, ("N",)))
