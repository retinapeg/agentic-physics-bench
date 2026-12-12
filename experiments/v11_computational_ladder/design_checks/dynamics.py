"""F4. Time-domain integration with event location, including every input nudge."""
import math

import numpy as np
from scipy.integrate import solve_ivp
from scipy.special import ellipk

from .common import Result

STEPS = (
    "Pendulum 1–5°", "Pendulum 45–90°", "Pendulum 100–125°", "Pendulum 130–155°",
    "Free Duffing", "Driven Duffing", "Orbit, mild", "Orbit, moderate", "Orbit, eccentric",
)
ANGLES = ((1, 5), (45, 90), (100, 125), (130, 155))
ORBITS = ((1.35, 1.85, .04, .07), (1.9, 2.6, .075, .11), (2.7, 3.6, .12, .16))


def draw(step, rng, *, narrow=False, tight=False):
    u = rng.uniform
    if step <= 4:
        return dict(l=u(.5, 2), g=u(8, 12), theta=u(*((1., 2.2) if step == 1 and tight else ANGLES[step-1])))
    if step <= 6:
        drive = step == 6
        return dict(m=u(.9, 1.3), c=u(.1, .3) if drive else 0., k=u(.9, 1.3),
                    k3=u(.4, 1.2), F=u(.4, .85) if drive else 0.,
                    omega=u(.8, 1.2) if drive else 0., x0=u(.6, 1.1),
                    v0=u(.1, .5), t=u(3, 6) if drive else u(1.6, 3))
    lo, hi, emin, emax = ORBITS[step-7]
    if narrow and step == 7:
        lo, hi, emin, emax = 1.70, 1.85, .06, .07
    m, k, r = u(.8, 2), u(.8, 2), u(.9, 1.2)
    return dict(m=m, k=k, epsilon=k*r*r*u(emin, emax), r_min=r, r_max=r*u(lo, hi))


def model(step):
    if step <= 4:
        return ("A pendulum obeys q'' = -(g/l) sin(q), with q(0) = theta in degrees and q'(0) = 0. "
                "Convert the initial angle to radians. Find the full period.")
    if step <= 6:
        return ("Solve m x'' + c x' + k x + k3 x^3 = F cos(omega t), with x(0) = x0 and x'(0) = v0. "
                "Find x(t).")
    return ("A particle of mass m moves in V(r) = -k/r - epsilon/r^3 on a bound orbit with radial "
            "turning points r_min and r_max. Find the angle swept in one radial period minus 2 pi, "
            "positive for prograde advance.")


def units(step):
    if step <= 4:
        return dict(l="m", g="m/s^2", theta="deg")
    if step <= 6:
        return dict(m="kg", c="kg/s", k="N/m", k3="N/m^3", F="N",
                    omega="rad/s", x0="m", v0="m/s", t="s")
    return dict(m="kg", k="J*m", epsilon="J*m^3", r_min="m", r_max="m")


def answer_unit(step):
    return "s" if step <= 4 else "m" if step <= 6 else "rad"


def _integrate(rhs, end, initial, events=None):
    sol = solve_ivp(rhs, (0., end), initial, method="DOP853", events=events,
                    rtol=1e-12, atol=2e-14)
    if not sol.success:
        raise ArithmeticError(sol.message)
    if events and any(len(times) != 1 for times in sol.t_events):
        raise ArithmeticError("Ambiguous or missing first descending event")
    return sol


def _descending(index):
    def event(t, y):
        return y[index]
    event.direction = -1
    return event


def _periods(l, g, theta):
    # Time in sqrt(l/g). First descending zero gives a quarter period by symmetry.
    n = len(theta)
    def rhs(t, y):
        return np.concatenate((y[n:], -np.sin(y[:n])))
    amplitude = np.deg2rad(theta)
    if np.any((amplitude <= 0) | (amplitude >= np.pi)):
        raise ValueError("Not a libration")
    # K(sin²(theta/2)) <= pi / (2 sqrt(cos(theta/2))) by the AGM inequality.
    end = 1.01*np.pi/(2*np.sqrt(np.cos(amplitude.max()/2)))
    sol = _integrate(rhs, end, np.r_[amplitude, np.zeros(n)], [_descending(i) for i in range(n)])
    periods = 4*np.sqrt(l/g)*np.array(sol.t_events).ravel()
    return [Result(float(v), float(v/2), "descending equator 1") for v in periods]


def _positions(m, c, k, k3, F, omega, x0, v0, t):
    # Each independent trajectory uses the unit interval s = physical time / t.
    n = len(m)
    def rhs(s, y):
        x, v = y[:n], y[n:]
        accel = (F*np.cos(omega*t*s) - c*v - (k + k3*x*x)*x) / m
        return np.concatenate((t*v, t*accel))
    sol = _integrate(rhs, 1., np.r_[x0, v0])
    return [Result(float(x)) for x in sol.y[:n, -1]]


def _advances(m, k, epsilon, r_min, r_max):
    # Scale radii by periapsis, time by sqrt(m r_min³/k), energy by k/r_min.
    # The mass then cancels. Equality of effective potentials determines h².
    if np.any((m <= 0) | (k <= 0) | (epsilon < 0) | (r_min <= 0) | (r_max <= r_min)):
        raise ValueError("Invalid orbit")
    u = r_min/r_max
    e = epsilon/(k*r_min**2)
    h2 = 2*(1 + e*(1 + u + u*u))/(1 + u)
    h = np.sqrt(h2)
    energy = h2/2 - 1 - e
    disc = h2**2 - 12*e
    if np.any(disc <= 0) or np.any(energy >= 0):
        raise ValueError("Unbound or absent barrier")
    barrier = 6*e/(h2 + np.sqrt(disc))
    # V_eff at the inner stationary point, using its stationarity equation.
    top = np.full_like(e, np.inf)
    i = e > 0
    top[i] = (e[i] - barrier[i]**2)/(2*barrier[i]**3)
    if np.any(barrier >= 1) or np.any(top <= energy):
        raise ValueError("Not below the barrier")
    inner = e/(-energy/u)  # Third root of r³ (E - V_eff).
    # Upper bound on half-period by replacing 1-inner/r by 1-inner.
    end = 1.01*np.max(np.pi*(1+1/u)/(2*np.sqrt(-2*energy*(1-inner))))
    n = len(u)
    def rhs(t, y):
        r, v = y[:n], y[n:2*n]
        ri = 1/r
        return np.concatenate((v, ((h2 - 3*e*ri)*ri - 1)*ri**2, h*ri**2))
    sol = _integrate(rhs, end, np.r_[np.ones(n), np.zeros(2*n)],
                     [_descending(n+j) for j in range(n)])
    results = []
    for j, event in enumerate(sol.y_events):
        apo, angle = event[0, j], event[0, 2*n+j]
        err = abs(apo*u[j]-1)
        if err > 1e-8:
            raise ArithmeticError("Wrong apsis")
        results.append(Result(float(2*(angle - np.pi)), float(angle), "apoapsis 1",
                              {"apsis_residual": float(err), "inner_radius": float(inner[j])}))
    return results


def solve_many(step, params, nominal_result):
    columns = {k: np.array([p[k] for p in params], dtype=float) for k in units(step)}
    fn = _periods if step <= 4 else _positions if step <= 6 else _advances
    return fn(**columns)


def solve(step, p):
    return solve_many(step, [p], None)[0]


def _linear_and_first(m, c, k, k3, F, omega, x0, v0, t):
    # z = dx/dk3 at k3=0. The first-order perturbation is x_lin + k3*z.
    def rhs(s, y):
        x, v, z, w = y
        return (v, (F*math.cos(omega*s) - c*v - k*x)/m, w, (-x**3-c*w-k*z)/m)
    x, _, z, _ = _integrate(rhs, t, [x0, v0, 0., 0.]).y[:, -1]
    return float(x), float(x + k3*z)


def shortcuts(step, p):
    out = {"zero": 0., "one": 1.}
    if step <= 2:
        return out
    if step <= 4:
        T = 2*math.pi*math.sqrt(p["l"]/p["g"])
        out.update(small_angle=T, first_order=T*(1+math.radians(p["theta"])**2/16))
    elif step <= 6:
        x, first = _linear_and_first(**p)
        out.update(initial=p["x0"], linear=x, first_order=first)
    else:
        semilatus = 2/(1/p["r_min"] + 1/p["r_max"])
        q = p["epsilon"]/(p["k"]*semilatus**2)
        out.update(first_order=6*math.pi*q,
                   inverse_square=2*math.pi*(math.sqrt(1+2*q)-1),
                   circular=2*math.pi*(math.sqrt((1+3*q)/(1-3*q))-1))
    return out


def _linear_exact(m, c, k, k3, F, omega, x0, v0, t):
    # Particular solution Re(C exp(i omega t)) plus the homogeneous transient.
    from cmath import exp
    C = F/(k-m*omega**2 + 1j*c*omega)
    a = c/(2*m)
    w = math.sqrt(k/m - a*a)
    A = x0 - C.real
    B = (v0 + omega*C.imag + a*A)/w
    return (C*exp(1j*omega*t)).real + math.exp(-a*t)*(A*math.cos(w*t)+B*math.sin(w*t))


def limits(step, p):
    actual = solve(step, p).value
    if step <= 4:
        z = math.sin(math.radians(p["theta"])/2)**2
        return {"elliptic_period": (actual, 4*math.sqrt(p["l"]/p["g"])*ellipk(z))}
    if step <= 6:
        linear = dict(p, k3=0.)
        # At a short time the acceleration checks the cubic coefficient as well.
        h = 1e-3
        acc = (p["F"]-p["c"]*p["v0"]-p["k"]*p["x0"]-p["k3"]*p["x0"]**3)/p["m"]
        def central(dt):
            return (solve(step, dict(p, t=dt)).value + solve(step, dict(p, t=-dt)).value
                    - 2*p["x0"])/(dt*dt)
        return {"linear_forced": (solve(step, linear).value, _linear_exact(**linear)),
                "initial_acceleration": ((4*central(h)-central(2*h))/3, acc)}
    u = p["r_min"]/p["r_max"]
    e = p["epsilon"]/(p["k"]*p["r_min"]**2)
    h2 = 2*(1+e*(1+u+u*u))/(1+u)
    scale = (1-e*u)/(1+u) - e*u
    exact = 4*math.sqrt(h2/(2*scale))*ellipk(e*(1-u)/scale) - 2*math.pi
    return {"kepler": (solve(step, dict(p, epsilon=0.)).value, 0.),
            "elliptic_advance": (actual, exact),
            "mass_invariance": (solve(step, dict(p, m=p["m"]*2)).value, actual)}
