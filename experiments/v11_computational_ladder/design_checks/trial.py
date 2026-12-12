"""Protocol §§4.1–4.4. One raw draw for measurement or first pass for an instance."""
from __future__ import annotations

import math
from time import perf_counter_ns

from . import anchor
from .common import Result, modules, public_id, render, stream

RELATIVE = (-1e-6, 1e-6, -1e-5, 1e-5)
DISPLAY = (-2, -1, 1, 2)


def prepare(family, step, rng, seed, tolerance, narrow=False):
    if family == "F0":
        public, strings = anchor.draw(rng, seed)
        return public, strings, {}
    spec, _ = modules(family)
    if narrow and (family, step) != ("F4", 7):
        raise ValueError("No narrowed specification for this cell")
    options = dict(narrow=narrow, tight=tolerance == 1e-4) if family == "F4" else {}
    return render(family, step, spec, spec.draw(step, rng, **options), tolerance)


def _values(spec, step, params, nominal):
    if hasattr(spec, "solve_many"):
        return spec.solve_many(step, params, nominal)
    return [spec.solve(step, q) for q in params]


def conditioning(spec, step, p, places, result, tau):
    """Recompute A at each one-coordinate perturbation, without display rounding."""
    relative, discrete = [], []
    check_object = result.target is not None
    for k, unit in places.items():
        # Resolution of the arithmetic, not the public decimal spacing.
        if math.ulp(p[k]) > abs(p[k])*1e-8:
            raise ArithmeticError("Insufficient nudge precision")
        relative.extend({**p, k: p[k]*(1+e)} for e in RELATIVE)
        if check_object:
            discrete.extend({**p, k: p[k]+d*unit} for d in DISPLAY)
    if check_object and hasattr(spec, "same_target"):
        # A stronger branch check is available for the leading complex root.
        same = [spec.same_target(step, p, q, result) for q in discrete]
        varied = _values(spec, step, relative, result)
    else:
        vals = _values(spec, step, relative + discrete, result)
        varied = vals[:len(relative)]
        same = [v.target == result.target and (v.gap is None or v.gap > 0)
                for v in vals[len(relative):]]
    if len(varied) != len(relative) or len(same) != len(discrete):
        raise ArithmeticError("Missing conditioning evaluations")
    if not all(math.isfinite(v.value) for v in varied):
        raise ArithmeticError("Non-finite nudge")
    effects, deviations, detail = [], [], {}
    for i, k in enumerate(places):
        lo, hi, lo10, hi10 = [v.value for v in varied[4*i:4*i+4]]
        effect = max(abs(lo-result.value), abs(hi-result.value))
        large = max(abs(lo10-result.value), abs(hi10-result.value))
        d1 = (hi-lo)/2e-6
        d10 = (hi10-lo10)/2e-5
        deviation = None
        if large >= tau/1000:
            # Relative to the coarser central derivative, in log-input units.
            deviation = abs(d1-d10)/abs(d10) if d10 else (1. if d1 else 0.)
            deviations.append(deviation)
        effects.append(effect/tau)
        detail[k] = {"changes": [v-result.value for v in (lo, hi, lo10, hi10)],
                     "effect_tau": effect/tau, "derivative_relative_error": deviation,
                     "display_same": same[4*i:4*i+4] if check_object else None}
    return {
        "max_tau": max(effects, default=0.), "sum_tau": math.fsum(effects),
        "smooth": max(deviations, default=0.), "smooth_tests": len(deviations),
        "relative_tests": len(relative), "display_tests": len(discrete),
        "changed": len(same)-sum(same),
        "gap_tau": None if result.gap is None else result.gap/tau,
    }, detail


def failures(row):
    """All applicable failures. The first in this order is the exclusive drop reason."""
    reasons = []
    tau = row["tau"]
    if abs(row["a"]-row["b"]) > tau/100:
        reasons.append("disagreement")
    if "c" in row and abs(row["a"]-row["c"]) > tau/100:
        reasons.append("quadrature")
    for name in ("grid_relative", "box_relative"):
        if row["diagnostics"].get(name, 0.)*abs(row["a"]) > tau/100:
            reasons.append(name)
    cond = row["conditioning"]
    if cond:  # F0 is exempt.
        if cond["max_tau"] > .1:
            reasons.append("C1_input")
        if cond["sum_tau"] > .25:
            reasons.append("C1_sum")
        if cond["smooth"] > .1:
            reasons.append("C2_derivative")
        if cond["changed"]:
            reasons.append("C2_object")
        if cond["gap_tau"] is not None and cond["gap_tau"] < 10:
            reasons.append("C3_gap")
    for name, value in sorted(row["shortcuts"].items()):
        if abs(value-row["a"]) <= 2*tau:
            reasons.append("shortcut/"+name)
    return reasons


def measure(family, step, rng, seed, tolerance=1e-3, narrow=False):
    """Score one unfiltered draw. B and quadrature receive only the task string."""
    public, p, places = prepare(family, step, rng, seed, tolerance, narrow)
    timings = {}
    def timed(name, fn, *args):
        start = perf_counter_ns()
        result = fn(*args)
        timings[name] = perf_counter_ns()-start
        return result

    if family == "F0":
        a = Result(timed("a", anchor.floating, p))
        b = timed("b", anchor.exact, public["task"])
        tau = .01
        cond, details, shortcuts = {}, {}, {}
    else:
        spec, other = modules(family)
        a = timed("a", spec.solve, step, p)
        b = timed("b", other.solve, public["task"])
        tau = tolerance if family in ("F2", "F3") else tolerance*abs(a.value)
        if not math.isfinite(tau) or tau <= 0:
            raise ArithmeticError("Non-positive tolerance")
        cond, details = timed("nudges", conditioning, spec, step, p, places, a, tau)
        shortcuts = timed("shortcuts", spec.shortcuts, step, p)
    row = dict(seed=seed, id=public_id(public), a=a.value, b=b, tau=tau, ns=timings,
               conditioning=cond, diagnostics=a.diagnostics, shortcuts=shortcuts)
    if family == "F4" and step not in (5, 6):
        row["c"] = timed("c", other.quadrature, public["task"])
    if not all(math.isfinite(v) for v in (a.value, b, row.get("c", 0.), *shortcuts.values())):
        raise ArithmeticError("Non-finite reference or shortcut")
    row["reasons"] = failures(row)
    return public, row, details


def generate(family, step, split, seed, *, tolerance=1e-3, narrow=False):
    """Return the first accepted public task and its separate key. Development only."""
    rng = stream(family, step, split, seed)
    rejected = []
    for attempt in range(1, 1001):
        public, row, detail = measure(family, step, rng, seed, tolerance, narrow)
        # Runtime is evidence for the design check, not part of a deterministic key.
        row.pop("ns")
        row.update(attempt=attempt, inputs=detail, reference=row["a"],
                   agreement_margin=row["tau"]/100-abs(row["a"]-row["b"]),
                   shortcut_margins={name: abs(value-row["a"])-2*row["tau"]
                                     for name, value in row["shortcuts"].items()})
        if not row["reasons"]:
            return public, dict(row, family=family, step=step, split=split, rejected=rejected)
        rejected.append(row)
    raise ArithmeticError("No accepted candidate in 1,000 consecutive draws")
