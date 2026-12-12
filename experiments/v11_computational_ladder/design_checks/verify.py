"""Replay displayed records, audit thresholds and optionally recompute numerical spot checks."""
from __future__ import annotations

import argparse
import hashlib
import json
import math

from .analyze import _design_plan, validated
from .common import DEV, HERE, LEVELS, canonical, stream
from .run import environment
from .trial import measure, prepare


def require(test, what):
    if not test:
        raise ValueError(what)


def _replay(rec, row):
    family, step, split, seed = rec["family"], rec["step"], rec["split"], row["seed"]
    _, replica, _ = measure(family, step, stream(family, step, split, seed), seed,
                            rec["tolerance"], rec["narrowed"])
    require(replica["id"] == row["id"] and replica["reasons"] == row["reasons"],
            f"Decision changed at {seed}")
    for key in ("a", "b", "c"):
        if key in row:
            require(abs(replica[key]-row[key]) < row["tau"]/1000, f"Changed {key} at {seed}")
    for key, value in row["shortcuts"].items():
        require(abs(replica["shortcuts"][key]-value) < row["tau"]/1000, f"Changed {key} at {seed}")


def verify(evidence, numerical):
    meta = json.loads((evidence/"environment.json").read_bytes())
    for k, v in environment().items():
        if k in ("sources", "protocol_sha256", "handover", "packages"):
            require(meta[k] == v, f"Stale source or package pin: {k}")
    records = json.loads((evidence/"runs.json").read_bytes())
    _design_plan(records)
    require({p.name for p in evidence.glob("*.gz")} == {r["file"] for r in records},
            "Unindexed or missing data")
    seen, seeds, duplicates = {}, set(), []
    spot_checks = 0
    required, tested = set(), set()
    for rec in records:
        f, s, split = rec["family"], rec["step"], rec["split"]
        rows = validated(evidence, rec)
        if split == DEV and rec["most_hits"] >= 500 and LEVELS.get(s) in (3, 4, 5):
            required.add(f)
        if split == "dev-recheck":
            tested.add(f)
        replay = {0, len(rows)//2, len(rows)-1,
                  max(range(len(rows)), key=lambda i: abs(rows[i]["a"]-rows[i]["b"])/rows[i]["tau"])}
        for i, row in enumerate(rows):
            seed = row["seed"]
            require(seed not in seeds, f"Repeated development seed {seed}")
            seeds.add(seed)
            rng = stream(f, s, split, seed)
            public, p, places = prepare(f, s, rng, seed, rec["tolerance"], rec["narrowed"])
            full = hashlib.sha256(canonical(public)).hexdigest()
            short = full[:12]
            require(short == row["id"], f"Public data changed at {seed}")
            require(str(seed) not in public["task"], f"Seed visible at {seed}")
            if short in seen:
                prev, original = seen[short]
                require(prev == full, f"Truncated ID collision at {seed}")
                duplicates.append((short, original, seed))
            else:
                seen[short] = full, seed
            require(all(x > 0 for x in row["ns"].values()), "Missing timing")
            c = row["conditioning"]
            if f != "F0":
                discrete = (f == "F1" and s >= 7) or (f == "F4" and s not in (5, 6)) or f == "F5"
                expected = {k for k, v in p.items() if type(v) is float and v != 0}
                require(set(places) == expected, f"Structural mask at {seed}")
                require(c["relative_tests"] == 4*len(expected), f"Missing relative nudges at {seed}")
                require(c["display_tests"] == 4*len(expected)*discrete, f"Display test count at {seed}")
                require((c["gap_tau"] is not None) == discrete, f"Missing gap at {seed}")
                require(("c" in row) == (f == "F4" and discrete), f"Missing quadrature at {seed}")
            else:
                require(not c and not row["shortcuts"], "Anchor is exempt from nudges and shortcuts")
            if not row["reasons"]:
                require(abs(row["a"]-row["b"]) <= row["tau"]/100, f"Reference disagreement at {seed}")
                require(all(abs(row["a"]-v) > 2*row["tau"] for v in row["shortcuts"].values()),
                        f"Accepted shortcut at {seed}")
                if c:
                    require(c["max_tau"] <= .1 and c["sum_tau"] <= .25 and c["smooth"] <= .1
                            and not c["changed"] and (c["gap_tau"] is None or c["gap_tau"] >= 10),
                            f"Conditioning failure at {seed}")
            if f == "F4" and s == 1:
                approx = 2*math.pi*math.sqrt(p["l"]/p["g"])
                require(abs(approx-row["a"]) <= row["tau"], f"Small-angle check at {seed}")
            if numerical == "all" or (numerical == "sample" and i in replay):
                _replay(rec, row)
                spot_checks += 1
    require(required == tested, "Rechecks differ from literal provisional L3–L5 rule")
    return dict(candidates=len(seeds), unique_public=len(seen), repeated_public=duplicates,
                numerical_replays=spot_checks, families_tightened=sorted(tested))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", default="evidence")
    parser.add_argument("--numerical", choices=["sample", "all", "none"], default="sample")
    args = parser.parse_args()
    print(json.dumps(verify(HERE/args.evidence, args.numerical), indent=2))
