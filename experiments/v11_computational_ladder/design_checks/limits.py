"""Closed forms, limiting cases and invariances on distinct development streams."""
import math

from . import anchor
from .common import modules, seed_at, stream
from .trial import prepare

REPLICATES = 16
MAX_ERROR = 1e-8  # relative to max(1, |expected|), including zero-valued limits


def evaluate(family, step, tol, narrow, offset=0):
    checks = {}
    for i in range(offset, offset+REPLICATES):
        split = "dev-limits"
        seed = seed_at(family, step, split, i)
        rng = stream(family, step, split, seed)
        if family == "F0":
            t = [f"{j/2:.1f}" for j in range(10)]
            slope = 2*rng.randint(-250, 250)/100
            v0 = rng.randint(-100, 100)/100
            v = [f"{v0 + slope*float(x):.2f}" for x in t]
            task = anchor.TASK.format(times=", ".join(t), velocities=", ".join(v))
            pairs = {"linear_float": (anchor.floating((t, v)), slope),
                     "linear_exact": (anchor.exact(task), slope)}
        else:
            spec, _ = modules(family)
            _, p, _ = prepare(family, step, rng, seed, tol, narrow)
            pairs = spec.limits(step, p)
        if not pairs or (checks and set(checks) != set(pairs)):
            raise ValueError("Missing limiting check")
        for name, (actual, expected) in pairs.items():
            error = abs(actual-expected)/max(1., abs(expected))
            if not math.isfinite(error):
                raise ArithmeticError("Non-finite limiting check")
            checks.setdefault(name, []).append((float(error), seed, float(actual), float(expected)))
    for name, data in checks.items():
        error, seed, actual, expected = max(data)
        yield dict(check=name, n=len(data), max_scaled_error=error, worst_seed=seed,
                   actual=actual, expected=expected, failures=sum(v[0] > MAX_ERROR for v in data))
