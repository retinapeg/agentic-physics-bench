"""F0 anchor. Reuse V1's generator, display and slope without invoking its writer."""
import importlib.util
import re
from fractions import Fraction

from .common import HERE, UNITS, check_public

_source = importlib.util.spec_from_file_location("v1_tasks", HERE.parents[2]/"src"/"tasks.py")
v1 = importlib.util.module_from_spec(_source)
_source.loader.exec_module(v1)

TASK = ("Velocity measurements of an object moving in a straight line:\n"
        "t (s): {times}\nv (m/s): {velocities}\n"
        "Report the acceleration as the least-squares slope of v against t "
        "in m/s^2, within ±0.01 m/s^2.")


def draw(rng, seed):
    case, _ = v1.make_case(rng, "", 1 if seed % 2 else -1, v1.SIGMA)
    t, v = case["t_s"], case["v_m_per_s"]
    public = {"task": TASK.format(times=", ".join(t), velocities=", ".join(v)),
              "accepted_units": UNITS["m/s^2"].copy()}
    check_public(public)
    return public, (t, v)


def floating(strings):
    t, v = strings
    return v1.ls_slope(list(map(float, t)), list(map(float, v)))


def exact(prompt):
    # V1's exact-fraction check (tests/test_tasks.py), reading only the task.
    _, times, speeds, _ = prompt.splitlines()
    t = times.removeprefix("t (s): ").split(", ")
    v = speeds.removeprefix("v (m/s): ").split(", ")
    if (len(t) != 10 or len(v) != 10 or not all(re.fullmatch(r"\d+\.\d", x) for x in t)
            or not all(re.fullmatch(r"-?\d+\.\d\d", y) for y in v)):
        raise ValueError("Invalid V1 display")
    x, y = list(map(Fraction, t)), list(map(Fraction, v))
    xb, yb = sum(x)/len(x), sum(y)/len(y)
    return float(sum((a-xb)*(b-yb) for a, b in zip(x, y))/sum((a-xb)**2 for a in x))
