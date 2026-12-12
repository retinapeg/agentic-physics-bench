"""F3. Vectorised Lindblad generators in column-major order and exp(t L)."""
import math
from functools import lru_cache

import numpy as np
from scipy.integrate import solve_ivp
from scipy.linalg import expm, solve as linear_solve

from .common import Result

STEPS = (
    "Decay", "Resonant drive", "Detuned drive", "Resonant + dephasing",
    "Detuned + dephasing", "Two coupled qubits", "Three qubits", "Longer drive", "Strong coupling",
)


def draw(step, rng):
    u = rng.uniform
    n = 1 if step <= 5 else 2 if step == 6 else 3
    coupling = (.6, 1.25) if step <= 7 else (1., 1.65) if step == 8 else (1.65, 2.2)
    time = [(.3, .6), (.7, 1.7), (.9, 1.9), (1.1, 2.), (1.2, 2.4),
            (1.4, 2.5), (1.5, 2.6), (2.6, 3.3), (3.3, 4.)][step-1]
    return dict(N=n, Omega=u(.9, 2.) if step >= 2 else 0.,
                delta=-u(.4, 1.2) if step == 3 or step >= 5 else 0.,
                b=u(.15, .5) if n > 1 else 0., J=u(*coupling) if n > 1 else 0.,
                gamma=u(.3, .55) if step == 1 else u(.3, 1.2),
                phi=u(.1, .4) if step >= 4 else 0., t=u(*time))


def model(step):
    return ("For N qubits indexed from 1 let D = |0><1|, P = |1><1|, X = D + D^dagger, Z = 2P - I. "
            "Subscripts indicate the site. H/hbar = sum_j ((Omega/2) X_j + (delta + (j-1) b) P_j) "
            "+ J sum_{j=1}^{N-1} P_j P_{j+1}. Start in |1> at every site. Evolve rho by d rho/dt = "
            "-i[H/hbar,rho] + sum_{L,r} r (L rho L^dagger - (L^dagger L rho + rho L^dagger L)/2). "
            "At each site use (D_j,gamma) and (Z_j,phi/2). Find Tr(P_1 rho(t)).")


def units(step):
    return dict(N="1", Omega="rad/us", delta="rad/us", b="rad/us", J="rad/us",
                gamma="1/us", phi="1/us", t="us")


def answer_unit(step):
    return "1"


@lru_cache(maxsize=3)
def _terms(n):
    """Six constant superoperators. Site one is the leftmost tensor factor."""
    eye = np.eye(2**n)
    down = np.array([[0., 1.], [0., 0.]])

    def site(j):
        return np.kron(np.eye(2**j), np.kron(down, np.eye(2**(n-1-j))))

    def comm(h):
        return -1j*(np.kron(eye, h) - np.kron(h.T, eye))

    def dissipator(op):
        g = op.T @ op  # all jump matrices are real
        return np.kron(op, op) - .5*(np.kron(eye, g) + np.kron(g.T, eye))

    ds = [site(i) for i in range(n)]
    ps = [d.T @ d for d in ds]
    xx = sum(ds)
    nn = sum((p @ q for p, q in zip(ps, ps[1:])), np.zeros_like(eye))
    return (comm((xx+xx.T)/2), comm(sum(ps)), comm(sum(i*p for i, p in enumerate(ps))),
            comm(nn), sum(map(dissipator, ds)), .5*sum(dissipator(2*p-eye) for p in ps),
            ps[0].ravel(order="F"), eye.ravel(order="F"))


def _liouvillian(N, Omega, delta, b, J, gamma, phi, t):
    x, p, gradient, coupling, decay, dephase, obs, trace = _terms(N)
    L = Omega*x + delta*p + b*gradient + J*coupling + gamma*decay + phi*dephase
    return L, obs, trace


def solve(step, p):
    L, obs, trace = _liouvillian(**p)
    # |11...1><11...1| vectorises to the final column of the identity.
    rho = expm(p["t"]*L)[:, -1]
    pop = obs @ rho
    drift = float(abs(trace @ rho - 1.))
    if drift > 1e-10 or abs(pop.imag) > 1e-10 or not -1e-10 <= pop.real <= 1+1e-10:
        raise ArithmeticError("Invalid density evolution")
    return Result(float(pop.real), diagnostics={"trace_defect": drift})


def _steady(p):
    L, obs, trace = _liouvillian(**p)
    L[0, :] = trace
    rhs = np.zeros(len(trace))
    rhs[0] = 1.
    rho = linear_solve(L, rhs, assume_a="gen")
    return float((obs @ rho).real)


def _mean_field(N, Omega, delta, b, J, gamma, phi, t):
    """Product-state closure. Each neighbour changes the site's detuning by J <P>."""
    detunings = delta + b*np.arange(N)
    transverse = gamma/2 + phi
    def rhs(s, y):
        pop, re, im = y.reshape(3, N)  # population and coherence rho_01
        field = detunings.copy()
        field[:-1] += J*pop[1:]
        field[1:] += J*pop[:-1]
        return np.concatenate((Omega*im - gamma*pop, -transverse*re - field*im,
                               field*re - transverse*im - Omega*(pop-.5)))

    sol = solve_ivp(rhs, (0., t), np.r_[np.ones(N), np.zeros(2*N)],
                    method="DOP853", rtol=1e-10, atol=1e-12)
    if not sol.success:
        raise ArithmeticError(sol.message)
    return float(sol.y[0, -1])


def shortcuts(step, p):
    # The initial state has population one. The bare dissipative ground has zero population of |1>.
    out = {"initial": 1., "bare_ground": 0., "infinite_temperature": .5}
    if step >= 3:
        out.update(steady=_steady(p), undriven=math.exp(-p["gamma"]*p["t"]),
                   undamped=solve(step, dict(p, gamma=0., phi=0.)).value)
    if step >= 6:
        out["mean_field"] = _mean_field(**p)
    return out


def limits(step, p):
    """Closed forms for decay, Rabi flopping, and an off-diagonal eigenfrequency."""
    t, n = p["t"], p["N"]
    no_drive = dict(p, Omega=0.)
    unitary = dict(p, gamma=0., phi=0., J=0., b=0.)
    w = math.hypot(p["Omega"], p["delta"])
    rabi = 1. - ((p["Omega"]/w)*math.sin(w*t/2))**2 if w else 1.
    # Under diagonal H, the corner coherence has no incoming jump term.
    # Its frequency is E(all excited) - E(vacuum).
    L, _, _ = _liouvillian(**no_drive)
    freq = n*p["delta"] + n*(n-1)*p["b"]/2 + (n-1)*p["J"]
    predicted = np.exp((1j*freq-n*(p["gamma"]/2+p["phi"]))*t)
    idx = (2**n-1)*2**n
    got = expm(t*L)[idx, idx]
    return {
        "decay": (solve(step, no_drive).value, math.exp(-p["gamma"]*t)),
        "rabi": (solve(step, unitary).value, rabi),
        "coherence": (abs(got-predicted), 0.),
        "uncoupled_bloch": (solve(step, dict(p, J=0.)).value, _mean_field(**dict(p, J=0.))),
    }
