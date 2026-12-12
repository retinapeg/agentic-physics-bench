"""Rebuild the reported tables from the development measurements and analytical checks."""
from __future__ import annotations

import argparse
import csv
import io
import json
import statistics
from collections import Counter, defaultdict
from math import ceil

from .common import BUDGET, COUNT, DEV, HERE, LEVELS, modules, seed_at
from .limits import REPLICATES, evaluate
from .power import enumerate_power
from .run import CELLS, decisions, digest, environment, followups, narrowed_cells, read_rows
from .trial import failures


def csv_text(records):
    obj = io.StringIO()
    writer = csv.DictWriter(obj, fieldnames=records[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return obj.getvalue()


def _design_plan(records):
    initial = [r for r in records if r["split"] == DEV]
    repeated = [r for r in records if r["split"] == "dev-recheck"]
    plan = [(f, s, DEV, .01 if f == "F0" else .001, False) for f, s in CELLS]
    for split, cells in [("dev-recheck", followups(initial)),
                         ("dev-narrow", narrowed_cells(initial, repeated))]:
        plan.extend((f, s, split, tol, narrow) for (f, s), (tol, narrow) in cells.items())
    actual = [(r["family"], r["step"], r["split"], r["tolerance"], r["narrowed"]) for r in records]
    if actual != plan:
        raise ValueError("Incomplete or unexpected development ladder")


def validated(evidence, record):
    path = evidence/record["file"]
    if digest(path.read_bytes()) != record["sha256"]:
        raise ValueError(f"Corrupt evidence {path.name}")
    rows = read_rows(path)
    family, step, split = record["family"], record["step"], record["split"]
    seeds = [seed_at(family, step, split, i) for i in range(COUNT)]
    if [r["seed"] for r in rows] != seeds:
        raise ValueError(f"Incorrect seed range {path.name}")
    if any(record[k] != v for k, v in decisions(step, rows).items()):
        raise ValueError("Incorrect decision summary")
    for r in rows:
        expected = record["tolerance"]
        if family in ("F1", "F4", "F5"):
            expected *= abs(r["a"])
        if r["tau"] != expected or failures(r) != r["reasons"]:
            raise ValueError(f"Incorrect threshold or exclusion for {r['seed']}")
    return rows


def _agreement(rows, name):
    if name not in rows[0]:
        return None, None, None
    errors = [(abs(r["a"]-r[name]), r["tau"], r["seed"]) for r in rows]
    worst, seed = max((err/t, s) for err, t, s in errors)
    return max(err for err, _, _ in errors), worst, seed


def _quantile(values, probability):
    return sorted(values)[ceil(len(values)*probability)-1]


def tables(evidence):
    measurement = json.loads((evidence/"environment.json").read_bytes())
    current = environment()
    for k in ("sources", "protocol_sha256", "handover", "packages"):
        if current[k] != measurement[k]:
            raise ValueError(f"Different measurement input: {k}")
    records = json.loads((evidence/"runs.json").read_bytes())
    _design_plan(records)
    latest = {(r["family"], r["step"]): r for r in records}
    output = defaultdict(list)
    steps = []
    for rec in records:
        family, step, split = rec["family"], rec["step"], rec["split"]
        final = rec is latest[family, step]
        role = f"L{LEVELS[step]}" if step in LEVELS else "bridge" if step < 5 else "reserve"
        title = "Velocity slope" if family == "F0" else modules(family)[0].STEPS[step-1]
        if (family, step, rec["tolerance"]) == ("F4", 1, 1e-4):
            title = "Pendulum 1–2.2°"
        if rec["narrowed"]:
            title += " (narrowed)"
        info = dict(family=family, step=step, role=role, split=split, selected=int(final))
        rows = validated(evidence, rec)
        n = len(rows)
        good = [r for r in rows if not r["reasons"]]
        ab, ab_tau, ab_seed = _agreement(rows, "b")
        ac, ac_tau, ac_seed = _agreement(rows, "c")
        first = Counter(r["reasons"][0] for r in rows if r["reasons"])
        all_reasons = Counter(name for r in rows for name in r["reasons"])
        names = sorted(rows[0]["shortcuts"])
        if not all(sorted(r["shortcuts"]) == names for r in rows):
            raise ValueError("Changing shortcut list within a step")
        possible = ["disagreement"]
        if ac is not None:
            possible.append("quadrature")
        if family == "F5":
            possible.extend(["grid_relative", "box_relative"])
        if family != "F0":
            possible.extend(["C1_input", "C1_sum", "C2_derivative", "C2_object", "C3_gap"])
        possible.extend("shortcut/"+s for s in names)
        if set(all_reasons) - set(possible):
            raise ValueError("Unreported exclusion")
        for name in possible:
            output["drops"].append(dict(**info, reason=name, candidates=n, any_count=all_reasons[name],
                                        first_count=first[name], any_rate=all_reasons[name]/n,
                                        first_rate=first[name]/n))
        for name in names:
            errs = [abs(r["a"]-r["shortcuts"][name])/r["tau"] for r in rows]
            hits = sum(abs(r["a"]-r["shortcuts"][name]) <= r["tau"] for r in rows)
            excluded = all_reasons["shortcut/"+name]
            output["shortcuts"].append(dict(**info, shortcut=name, candidates=n, pass_count=hits,
                                            pass_rate=hits/n, within_2tau=excluded, exclusion_rate=excluded/n,
                                            nearest_tau=min(errs), median_tau=statistics.median(errs)))
        output["steps"].append(dict(
            **info, description=title, tolerance=rec["tolerance"],
            scale="absolute" if family in ("F0", "F2", "F3") else "relative",
            n=n, unique_public=len(set(r["id"] for r in rows)), accepted=len(good), rejected=n-len(good),
            rejection_rate=(n-len(good))/n, disagreements=all_reasons["disagreement"],
            max_ab=ab, max_ab_tau=ab_tau, worst_ab_seed=ab_seed, max_ac=ac, max_ac_tau=ac_tau,
            worst_ac_seed=ac_seed, most_hits=rec["most_hits"], max_pass_rate=rec["most_hits"]/n,
            tighten=int(rec["tighten"]), narrow=int(rec["narrow"]), narrowed=int(rec["narrowed"])))
        if family != "F0":
            for population, group in [("drawn", rows), ("accepted", good)]:
                if not group:
                    continue
                c = [r["conditioning"] for r in group]
                gaps = [x["gap_tau"] for x in c if x["gap_tau"] is not None]
                output["stability"].append(dict(
                    **info, population=population, n=len(group),
                    relative_nudges=sum(x["relative_tests"] for x in c),
                    display_nudges=sum(x["display_tests"] for x in c),
                    max_input_tau=max(x["max_tau"] for x in c), max_sum_tau=max(x["sum_tau"] for x in c),
                    tested_derivatives=sum(x["smooth_tests"] for x in c),
                    max_derivative_error=max(x["smooth"] for x in c),
                    changed_objects=sum(x["changed"] for x in c), min_gap_tau=min(gaps, default=None)))
        for name in sorted(rows[0]["diagnostics"]):
            vals = [r["diagnostics"][name] for r in rows]
            output["diagnostics"].append(dict(**info, diagnostic=name, minimum=min(vals),
                                               median=statistics.median(vals), maximum=max(vals)))
        for name in sorted(rows[0]["ns"]):
            durations = [r["ns"][name]/1e6 for r in rows]
            output["times"].append(dict(**info, operation=name, n=n, median_ms=statistics.median(durations),
                                        p95_ms=_quantile(durations, .95), mean_ms=statistics.mean(durations),
                                        sum_seconds=sum(durations)/1000))
        offset = {DEV: 0, "dev-recheck": REPLICATES, "dev-narrow": 2*REPLICATES}[split]
        for check in evaluate(family, step, rec["tolerance"], rec["narrowed"], offset):
            output["limits"].append(dict(**info, **check))
        if final:
            steps.append(dict(family=family, step=step, role=role, name=title,
                              scale=output["steps"][-1]["scale"], tolerance=rec["tolerance"],
                              narrow=rec["narrowed"], shortcuts=names, evidence=rec["file"]))
    output["power"] = list(enumerate_power())
    ladder = dict(status="offline design for review", output_tokens=BUDGET,
                  level_steps=[1, 2, 5, 6, 7], steps=sorted(steps, key=lambda r: (r["family"], r["step"])))
    return {**{k+".csv": csv_text(v) for k, v in output.items()},
            "ladder.json": json.dumps(ladder, indent=2, ensure_ascii=False)+"\n"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", default="evidence")
    parser.add_argument("--output", default="tables")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    out = (HERE/args.output).resolve()
    if HERE not in out.parents:
        parser.error("Expected a child directory")
    files = tables(HERE/args.evidence)
    if not args.check:
        out.mkdir(exist_ok=True, parents=True)
    for name, content in files.items():
        if args.check:
            if (out/name).read_text() != content:
                raise ValueError(f"Stale table {name}")
        else:
            (out/name).write_text(content)
    print(f"{'Verified' if args.check else 'Wrote'} {len(files)} derived files.")


if __name__ == "__main__":
    main()
