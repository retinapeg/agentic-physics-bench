"""F5. High-order centred kinetic operator and banded low-spectrum solves."""
import math
from functools import lru_cache

import numpy as np
from scipy.linalg import eig_banded

from .common import Result

STEPS = (
    "Harmonic", "Weak quartic", "Mild quartic", "Moderate quartic", "Mixed well",
    "Asymmetric, n = 2–4", "Split, 1–1.25", "Split, 1.25–1.5", "Split, 1.5–1.8",
)
QUARTIC = ((0., 0.), (.02, .07), (.18, .35), (.45, .90), (1., 2.4), (.65, 1.8))
DEPTH = ((1., 1.25), (1.25, 1.5), (1.5, 1.8))
# -d²/dy² + y⁴. Independently checked in tests, never used for the references.
PURE = (1.060362090484, 3.799673029801, 7.455697937987, 11.64474551138, 16.26182601885)


def draw(step, rng):
    A = rng.uniform(.6, 1.5)
    if step <= 6:
        a = rng.uniform(.6, 1.5)
        b = (rng.uniform(*QUARTIC[step-1])*math.sqrt(a**3/A)) if step > 1 else 0.
        d = (rng.choice((-1, 1))*rng.uniform(.35, .95)*math.sqrt(a*b)) if step == 6 else 0.
        n = rng.randint(0, 3) if step == 1 else rng.randint(2, 4) if step == 6 else 0
        return dict(A=A, a=a, b=b, d=d, n=n)
    a = rng.uniform(.9, 1.6)
    depth = rng.uniform(*DEPTH[step-7])
    return dict(A=A, V0=16*A*(depth/a)**2, a=a)


def model(step):
    if step <= 6:
        return ("On the real line, H = -A d^2/dx^2 + a x^2 + b x^4 + d x^3, where A = hbar^2/(2m). "
                "For square-integrable states find E_n, counting from the ground state E_0.")
    return ("On the real line, H = -A d^2/dx^2 + V0 (x^2/a^2 - 1)^2, where A = hbar^2/(2m). "
            "For square-integrable states find the splitting E_1 - E_0 between the first excited "
            "and ground states.")


def units(step):
    if step <= 6:
        return dict(A="meV*nm^2", a="meV/nm^2", b="meV/nm^4", d="meV/nm^3", n="1")
    return dict(A="meV*nm^2", V0="meV", a="nm")


def answer_unit(step):
    return "meV"


@lru_cache(None)
def _grid(width, half_cells):
    """14th-order stencil for -d². Dirichlet box with zero exterior values."""
    h = width/half_cells
    y = np.arange(1-half_cells, half_cells)*h
    m = 7
    band = np.zeros((m+1, len(y)))
    for k in range(1, m+1):
        weight = 2*(-1)**k*math.factorial(m)**2 / (
            math.factorial(m+k)*math.factorial(m-k)*k*k*h*h)
        band[k, :-k] = weight
        band[0] -= 2*weight
    return y, band


def _spectrum(step, p, width, cells):
    A, a = p["A"], p["a"]
    y, kinetic = _grid(width, cells)
    band = kinetic.copy()
    if step <= 6:
        scale = math.sqrt(A*a)
        x = y*(A/a)**.25
        band[0] += x**2*(a + p["d"]*x + p["b"]*x**2)/scale
        last = p["n"]+1
    else:
        scale = A/a**2
        band[0] += p["V0"]/scale * (y*y-1)**2
        last = 3
    eig = eig_banded(band, lower=True, eigvals_only=True, select="i", select_range=(0, last),
                     overwrite_a_band=True, check_finite=False)*scale
    if len(eig) != last+1 or not np.all(np.diff(eig) > 0):
        raise ArithmeticError("Unresolved spectrum")
    if step <= 6:
        n = p["n"]
        gap = min(np.diff(eig)[max(n-1, 0):n+1])
        return Result(float(eig[n]), float(gap), f"eigenvalue {n}")
    # The selected doublet must itself be resolved and separated from the next state.
    split = float(eig[1]-eig[0])
    return Result(split, float(min(np.diff(eig[:3]))), "doublet 0,1",
                  {"next_split_distance": float(abs(eig[3]-eig[2]-split))})


def _mesh(step):
    # Smaller box, then double its density, then widen by 25% at unchanged spacing.
    return (8., 96) if step <= 6 else (3.2, 96)


def solve(step, p):
    width, cells = _mesh(step)
    coarse = _spectrum(step, p, width, cells//2)
    fine = _spectrum(step, p, width, cells)
    wide = _spectrum(step, p, 1.25*width, 5*cells//4)
    grid = abs(coarse.value - fine.value)/abs(wide.value)
    box = abs(fine.value - wide.value)/abs(wide.value)
    return Result(wide.value, wide.gap, wide.target, {**wide.diagnostics, "grid_relative": grid, "box_relative": box})


def solve_many(step, params, nominal_result):
    # Same final mesh and eigenvalue indices as the three-mesh nominal solve.
    width, cells = _mesh(step)
    return [_spectrum(step, p, 1.25*width, 5*cells//4) for p in params]


@lru_cache(None)
def _powers(n):
    # Applying y^4 once raises the oscillator index by at most four.
    sup = np.diag(np.sqrt(np.arange(1, n+5)/2), 1)
    y = sup + sup.T
    return (y @ y @ y)[:, n], (y @ y @ y @ y)[:, n]


def shortcuts(step, p):
    out = {"zero": 0., "one": 1.}
    if step <= 2:
        return out
    A, a = p["A"], p["a"]
    if step <= 6:
        n, b, d = p["n"], p["b"], p["d"]
        e, l = math.sqrt(A*a), (A/a)**.25
        cubic, quartic = _powers(n)
        W = d*l**3*cubic + b*l**4*quartic
        base = (2*n+1)*e
        first = base + W[n]
        second = first + sum(w*w/(2*(n-j)*e) for j, w in enumerate(W) if j != n)
        out.update(harmonic=base, first_order=float(first), second_order=float(second),
                   pure_quartic=PURE[n]*(A*A*b)**(1/3))
    else:
        # Local harmonic and finite-order perturbation theory give identical
        # energies at the two minima, hence the same zero splitting above.
        v = p["V0"]
        hw = 4*math.sqrt(A*v)/a
        g = hw/(32*v)
        lead = 2*hw/math.sqrt(math.pi*g)*math.exp(-1/(6*g))
        out.update(instanton_1=lead, instanton_2=lead*(1-71*g/12),
                   instanton_3=lead*(1-71*g/12-6299*g*g/288),
                   pure_quartic=(PURE[1]-PURE[0])*(A*A*v/a**4)**(1/3))
    return out


def limits(step, p):
    A, a = p["A"], p["a"]
    result = solve(step, p).value
    if step <= 6:
        harmonic = dict(p, b=0., d=0.)
        # Dilation x -> s x, including reflection when s is negative.
        s = -1.7
        dilated = dict(p, A=A/s**2, a=a*s**2, b=p["b"]*s**4, d=p["d"]*s**3)
        return {"harmonic": (solve(step, harmonic).value, (2*p["n"]+1)*math.sqrt(A*a)),
                "reflection_dilation": (solve(step, dilated).value, result)}
    # Limit near either minimum is a local oscillator of curvature 8 V0/a².
    # Do not use its unphysical zero splitting as a reference.
    hw = 4*math.sqrt(A*p["V0"])/a
    local = dict(A=A, a=4*p["V0"]/a**2, b=0., d=0., n=0)
    scaled = dict(A=2*A, V0=8*p["V0"], a=a/2)
    # Coalescing minima at fixed quartic coefficient b. Hold the physical box
    # at ±8 (A/b)^(1/6), then cancel the O(z²) correction by extrapolation.
    b = p["V0"]/a**4
    def merging(z):
        radius = z*(A/b)**(1/6)
        q = dict(A=A, a=radius, V0=b*radius**4)
        return _spectrum(step, q, 8/z, 144).value
    extrapolated = (4*merging(.002)-merging(.004))/3
    return {"pure_quartic_split": (extrapolated, (PURE[1]-PURE[0])*(A*A*b)**(1/3)),
            "local_harmonic": (solve(1, local).value, .5*hw),
            "splitting_dilation": (solve(step, scaled).value, 8*result)}
