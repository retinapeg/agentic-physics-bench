"""Read a rendered task, without consulting its generator, step or answer key."""

import math
import re


def parse(prompt: str, unit: str, *, relative: bool) -> tuple[str, dict[str, tuple[str, str]]]:
    model, request, heading, *lines = prompt.split("\n")
    tolerances = ("0.1% of the exact value", "0.01% of the exact value") if relative else (
        "±0.001", "±0.0001"
    )
    if heading != "Parameters" or request not in (
        f"Return at least 6 significant figures in {unit}, within {tol}." for tol in tolerances
    ):
        raise ValueError("Unrecognised quantity, units or tolerance")
    fields = {}
    for line in lines:
        name, value = line.split(" = ")
        decimal, label = value.split(" ")
        if name in fields or not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", decimal):
            raise ValueError(f"Malformed or repeated parameter: {line}")
        fields[name] = decimal, label
    return model, fields


def numbers(
    fields: dict[str, tuple[str, str]], expected: dict[str, str], integers: tuple[str, ...] = ()
) -> dict[str, float | int]:
    if {name: label for name, (_, label) in fields.items()} != expected:
        raise ValueError("Wrong parameters or units for the specified model")
    values = {name: int(s) if name in integers else float(s) for name, (s, _) in fields.items()}
    if not all(map(math.isfinite, values.values())):
        raise ValueError("Nonfinite parameter")
    return values
