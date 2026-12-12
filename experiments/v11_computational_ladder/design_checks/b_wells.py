"""Prompt-only reference for one-dimensional spectra by Numerov shooting."""

from .b_prompt import numbers, parse


_POLYNOMIAL = (
    "On the real line, H = -A d^2/dx^2 + a x^2 + b x^4 + d x^3, where A = hbar^2/(2m). "
    "For square-integrable states find E_n, counting from the ground state E_0."
)
_DOUBLE = (
    "On the real line, H = -A d^2/dx^2 + V0 (x^2/a^2 - 1)^2, where A = hbar^2/(2m). "
    "For square-integrable states find the splitting E_1 - E_0 between the first excited "
    "and ground states."
)


def _nodes(energy, potential, h2, index):
    """Count nodes from the left wall. Stop when the requested index is exceeded.

    Let z = h²(V-E), w = (1-z/12) ψ. The Numerov recursion is
    w[i+1] = (2 + z[i]/(1-z[i]/12)) w[i] - w[i-1]. Propagate the slope
    (w[i]-w[i-1])/w[i] to avoid overflow when crossing a forbidden region.
    All grid factors (1-z/12) are positive, so a sign change of w counts
    a node of ψ. At the left wall w[0]=0, w[1] is arbitrary and nonzero.
    """
    slope = 1.0
    count = 0
    for value in potential:
        z = h2 * (value - energy)
        slope += z / (1.0 - z / 12.0)
        ratio = 1.0 + slope  # w[i+1]/w[i]
        if ratio <= 0.0:
            count += 1
            if count > index:
                return count
            if ratio == 0.0:
                ratio = -1e-100  # count a grid-aligned zero only once
        slope /= ratio
    return count


def _eigenvalue(index, potential, h2):
    """Locate the jump from n to n+1 nodes. The potential minimum bounds E below."""
    low = min(potential)
    high = low + 1.0
    while _nodes(high, potential, h2, index) <= index:
        high = low + 2*(high - low)
        if high - low > 1e4:
            raise ArithmeticError("Failed to bracket bound state")
    while high - low > 1e-13 * max(1.0, abs(high)):
        mid = (high + low) / 2
        if _nodes(mid, potential, h2, index) > index:
            high = mid
        else:
            low = mid
    return (high + low) / 2


def _spectrum(prompt, cells=1600, extend=1.0):
    """Scale x = length*y so that the kinetic operator is -d²/dy²."""
    model, fields = parse(prompt, "meV", relative=True)
    if model == _POLYNOMIAL:
        p = numbers(fields, {"A": "meV*nm^2", "a": "meV/nm^2", "b": "meV/nm^4",
                             "d": "meV/nm^3", "n": "1"}, ("n",))
        A, a, b, d = p["A"], p["a"], p["b"], p["d"]
        if A <= 0 or a < 0 or b < 0 or (b == 0 and (a == 0 or d != 0)) or p["n"] < 0:
            raise ValueError("Unbound well or invalid eigenvalue index")
        length = min((A/a)**0.25 if a else float("inf"), (A/b)**(1/6) if b else float("inf"))
        wall = 9*extend
        indices = (p["n"],)

        def energy(y):
            x = length*y
            return x*x*(a + x*(d + x*b))

    elif model == _DOUBLE:
        p = numbers(fields, {"A": "meV*nm^2", "V0": "meV", "a": "nm"})
        A, depth, length = p["A"], p["V0"], p["a"]
        if min(A, depth, length) <= 0:
            raise ValueError("Invalid mass, depth or width")
        wall = 3*extend
        indices = (0, 1)

        def energy(y):
            return depth*(y*y - 1)**2

    else:
        raise ValueError("Unknown Hamiltonian, boundary condition or observable")
    scale = A / length**2
    h = 2*wall/cells
    potential = [energy(i*h - wall) / scale for i in range(1, cells)]
    if h*h * (max(potential) - min(potential)) >= 12:
        raise ArithmeticError("Grid too coarse for Numerov node counting")
    return [scale * _eigenvalue(n, potential, h*h) for n in indices]


def solve(prompt: str) -> float:
    """Return the requested eigenvalue or the odd-minus-even tunnel splitting."""
    levels = _spectrum(prompt)
    return levels[0] if len(levels) == 1 else levels[1] - levels[0]
