"""Measure 2,000 *unfiltered* development draws per step, then apply §4.5."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
import os
import platform
import subprocess
from time import perf_counter

from .common import (COUNT, DEV, FAMILIES, HANDOVER, HERE, PROTOCOL_SHA256, canonical, seed_at,
                     stream)
from .trial import measure

CELLS = [("F0", 1)] + [(family, step) for family in FAMILIES for step in range(1, 10)]
CHUNK = 100


def digest(data):
    return hashlib.sha256(data).hexdigest()


def environment():
    import numpy
    import scipy
    import mpmath
    installed = dict(numpy=numpy.__version__, scipy=scipy.__version__, mpmath=mpmath.__version__)
    pins = dict(line.split("==") for line in (HERE/"requirements.txt").read_text().splitlines())
    if installed != pins:
        raise RuntimeError(f"Use the isolated pinned environment. Found {installed}")
    protocol = HERE.parent/"PROTOCOL.md"
    if digest(protocol.read_bytes()) != PROTOCOL_SHA256:
        # The reviewed handover is a separate Git object from the first draft.
        rel = protocol.relative_to(HERE.parents[2])
        data = subprocess.check_output(["git", "show", f"{HANDOVER}:{rel}"], cwd=HERE.parents[2])
        if digest(data) != PROTOCOL_SHA256:
            raise ValueError("Missing reviewed design protocol")
    sources = ["common", "anchor", "trial", "run", "b_prompt",
               *FAMILIES.values(), *("b_"+name for name in FAMILIES.values())]
    hashes = {name+".py": digest((HERE/(name+".py")).read_bytes()) for name in sources}
    hashes["../../../src/tasks.py"] = digest((HERE.parents[2]/"src/tasks.py").read_bytes())
    return dict(python=platform.python_version(), packages=installed, system=platform.system(),
                release=platform.release(), arch=platform.machine(), protocol_sha256=PROTOCOL_SHA256,
                handover=HANDOVER, sources=hashes)


def cell_path(out, family, step, split):
    return out/f"{split}-{family}-s{step}.jsonl.gz"


def read_rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def _block(job):
    family, step, split, tol, narrow, start = job
    rows = []
    for i in range(start, start+CHUNK):
        seed = seed_at(family, step, split, i)
        rng = stream(family, step, split, seed)
        try:
            _, row, _ = measure(family, step, rng, seed, tol, narrow)
        except Exception as exc:
            raise RuntimeError(f"{family} step {step} {split} seed {seed}") from exc
        rows.append(row)
    return rows


def decisions(step, rows):
    """Within tau counts as success. Within twice tau causes rejection."""
    successes = Counter(k for r in rows for k, x in r["shortcuts"].items()
                        if abs(x-r["a"]) <= r["tau"])
    drops = sum(bool(r["reasons"]) for r in rows)
    return dict(n=len(rows), rejected=drops, most_hits=max(successes.values(), default=0),
                tighten=step >= 3 and any(4*n >= len(rows) for n in successes.values()),
                narrow=2*drops > len(rows))


def measure_cells(pool, out, cells, split, began):
    jobs = []
    assert COUNT % CHUNK == 0
    for (family, step), (tol, narrow) in cells.items():
        if not cell_path(out, family, step, split).exists():
            jobs.extend((family, step, split, tol, narrow, j) for j in range(0, COUNT, CHUNK))
    blocks = pool.map(_block, jobs)
    results = []
    for (family, step), (tol, narrow) in cells.items():
        path = cell_path(out, family, step, split)
        if not path.exists():
            rows = [row for _ in range(COUNT//CHUNK) for row in next(blocks)]
            data = b"".join(canonical(r)+b"\n" for r in rows)
            temp = path.with_suffix(".partial")
            temp.write_bytes(gzip.compress(data, compresslevel=6, mtime=0))
            temp.replace(path)
        else:
            rows = read_rows(path)
        if [r["seed"] for r in rows] != [seed_at(family, step, split, i) for i in range(COUNT)]:
            raise RuntimeError(f"Missing or reordered draws in {path.name}")
        decision = decisions(step, rows)
        results.append(dict(family=family, step=step, split=split, tolerance=tol, narrowed=narrow,
                            file=path.name, sha256=digest(path.read_bytes()), **decision))
        print(f"{perf_counter()-began:6.1f}s {path.name} drop {decision['rejected']:4} "
              f"max hits {decision['most_hits']:4}", flush=True)
    return results


def followups(initial):
    tight = {r["family"] for r in initial if r["tighten"]}
    return {(r["family"], r["step"]): (1e-4, False) for r in initial if r["family"] in tight}


def narrowed_cells(initial, repeated):
    latest = {(r["family"], r["step"]): r for r in initial+repeated}
    need = {(r["family"], r["step"]) for r in initial+repeated if r["narrow"]}
    if need - {("F4", 7)}:
        raise RuntimeError(f"Specify a narrower physical range for {sorted(need)} before rerunning")
    return {key: (latest[key]["tolerance"], True) for key in sorted(need)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="evidence", help="New directory under design_checks")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--resume", action="store_true", help="Reuse complete cells of an unfinished run")
    args = parser.parse_args()
    out = (HERE/args.output).resolve()
    if HERE not in out.parents or args.workers < 1:
        parser.error("Expected a child directory and positive worker count")
    # Process-local only. No detached work, networking, or changes to global settings.
    for key in ("VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[key] = "1"
    metadata = dict(environment(), workers=args.workers, candidates_per_step=COUNT, threads=1)
    out.mkdir(parents=True, exist_ok=args.resume)
    source_info = out/"environment.json"
    if args.resume:
        if (out/"runs.json").exists() or json.loads(source_info.read_bytes()) != metadata:
            parser.error("Resume requires an unfinished run with unchanged sources and environment")
    else:
        source_info.write_text(json.dumps(metadata, indent=2, sort_keys=True)+"\n")
    began = perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        baseline = {key: (.01 if key[0] == "F0" else 1e-3, False) for key in CELLS}
        initial = measure_cells(pool, out, baseline, DEV, began)
        repeat = measure_cells(pool, out, followups(initial), "dev-recheck", began)
        narrowed = measure_cells(pool, out, narrowed_cells(initial, repeat), "dev-narrow", began)
    if environment()["sources"] != metadata["sources"]:
        raise RuntimeError("Numerical source changed during measurement")
    records = initial+repeat+narrowed
    (out/"runs.json").write_text(json.dumps(records, indent=2, sort_keys=True)+"\n")
    print(f"Completed {len(records)*COUNT:,} development draws in {perf_counter()-began:.1f}s.")


if __name__ == "__main__":
    main()
