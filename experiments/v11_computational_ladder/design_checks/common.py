"""The public boundary and development-only random streams (§§3 and 4.1)."""
from __future__ import annotations

import hashlib
import json
import math
import random
import re
from dataclasses import dataclass, field
from decimal import Decimal
from importlib import import_module
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAMILIES = {"F1": "ising", "F2": "quench", "F3": "lindblad", "F4": "dynamics", "F5": "wells"}
LEVELS = {1: 1, 2: 2, 5: 3, 6: 4, 7: 5}
COUNT = 2_000
BUDGET = 64_000
PROTOCOL_SHA256 = "271d7f8e7c897761bc0782187c9afe0e95350bb77f81c4fe0795906f9d2dd270"
HANDOVER = "22879aac5aca018a9a9a910c9d61c1114bfe804b"
DEV = "dev-design"
SPLITS = (DEV, "dev-limits", "dev-test", "dev-recheck", "dev-narrow")
UNITS = {
    "1": ["1", "dimensionless"], "meV": ["meV"], "1/meV": ["1/meV", "meV^-1"],
    "s": ["s"], "m": ["m"], "rad": ["rad"], "m/s^2": ["m/s^2", "m/s²", "m s^-2"],
}


@dataclass(frozen=True)
class Result:
    """gap in answer units. target identifies the selected discrete object, if any."""
    value: float
    gap: float | None = None
    target: str | None = None
    diagnostics: dict[str, float] = field(default_factory=dict)


def modules(family):
    name = FAMILIES[family]
    return (import_module(f".{name}", __package__), import_module(f".b_{name}", __package__))


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False,
                      ensure_ascii=False).encode("utf-8")


def public_id(public):
    return hashlib.sha256(canonical(public)).hexdigest()[:12]


def stream(family, step, split, seed):
    if split not in SPLITS:
        raise ValueError("Only development design namespaces are supported")
    if type(seed) is not int or not 0 <= seed < 2**64:
        raise ValueError("Expected unsigned 64-bit seed")
    if family not in (*FAMILIES, "F0") or type(step) is not int or not 1 <= step <= (1 if family == "F0" else 9):
        raise ValueError("Unknown family or step")
    return random.Random(canonical(["V11", family, step, split, seed]))


def seed_at(family, step, split, index):
    """Disjoint public blocks. The first 2,000 addresses per design cell are used."""
    if not 0 <= index < 10_000:
        raise ValueError(index)
    return 11_000_000 + 1_000_000 * SPLITS.index(split) + 100_000 * int(family[1]) + 10_000 * step + index


def decimal4(x):
    # Round before choosing decimal places, including when the exponent changes.
    if not math.isfinite(x):
        raise ValueError("Non-finite input")
    return format(Decimal(format(x, ".3e")), "f")


def render(family, step, spec, raw, tolerance=1e-3):
    units = spec.units(step)
    if set(raw) != set(units):
        raise ValueError("Missing or extra parameters")
    shown = {k: str(raw[k]) if type(raw[k]) is int else decimal4(raw[k]) for k in units}
    # A sees the displayed values and the structural integers only.
    parsed = {k: int(s) if type(raw[k]) is int else float(s) for k, s in shown.items()}
    places = {k: float(Decimal(1).scaleb(Decimal(s).as_tuple().exponent))
              for k, s in shown.items() if type(raw[k]) is not int and parsed[k] != 0}
    answer = spec.answer_unit(step)
    if tolerance not in (1e-3, 1e-4):
        raise ValueError("Unsupported design tolerance")
    tol = (f"±{tolerance:g}" if family in ("F2", "F3")
           else f"{100*tolerance:g}% of the exact value")
    params = "\n".join(f"{k} = {shown[k]} {u}" for k, u in units.items())
    prompt = (spec.model(step) +
              f"\nReturn at least 6 significant figures in {answer}, within {tol}.\nParameters\n" + params)
    public = {"task": prompt, "accepted_units": UNITS[answer].copy()}
    check_public(public)
    return public, parsed, places


def check_public(public):
    if set(public) != {"task", "accepted_units"}:
        raise ValueError("Private field in public record")
    if re.search(r"\b(?:F[0-5]|L[1-5]|S[1-9]|family|level|step|seed|split|instance|id|heldout|dev)\b",
                 public["task"], re.IGNORECASE):
        raise ValueError("Private label in prompt")
    if public_id(public) in public["task"]:
        raise ValueError("ID in prompt")
