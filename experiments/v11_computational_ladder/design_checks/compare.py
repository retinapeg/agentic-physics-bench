"""Compare two development runs exactly, omitting only elapsed-time measurements."""
import argparse
import hashlib
import json

from .analyze import _design_plan, validated
from .common import HERE, canonical


def fingerprint(folder):
    records = json.loads((folder/"runs.json").read_bytes())
    _design_plan(records)
    result = hashlib.sha256()
    n = 0
    for rec in records:
        result.update(canonical({k: v for k, v in rec.items() if k != "sha256"})+b"\n")
        for row in validated(folder, rec):
            del row["ns"]
            result.update(canonical(row)+b"\n")
            n += 1
    return {"cells": len(records), "draws": n, "untimed_sha256": result.hexdigest()}


def compare(original, replay):
    if original.resolve() == replay.resolve():
        raise ValueError("Expected a separate replay directory")
    primary, other = fingerprint(original), fingerprint(replay)
    if primary != other:
        raise ValueError(f"Exact comparison failed: {primary} vs {other}")
    return {"equal_excluding_timings": True, "original": primary, "replay": other}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", help="Replay evidence directory relative to design_checks")
    args = parser.parse_args()
    print(json.dumps(compare(HERE/"evidence", HERE/args.replay), indent=2))
