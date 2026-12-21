"""Paired, masked post-pilot checks of grading sensitivity to a numerical typo."""

import argparse
import json
import re
from decimal import Decimal
from pathlib import Path

from extension import HARD
from study import TOL, load_session, mapping, pack, read_marks


def changed(key, seed):
    if seed not in (47, 82):
        raise ValueError("Use 47 or 82")
    return sorted(HARD).index(key) % 2 == int(seed == 82)


def table(text):
    """Locate four labelled (L, D, M) or (L,L+4): D rows in this pilot.

    Reject ambiguous or unseen formats instead of silently extracting unrelated numbers.
    """
    found = []
    for n in (7, 9, 11, 13):
        label = rf"(?:[(⟦]\s*{n}(?:/{n + 4})?\s*[,∣]|\({n},\s*{n + 4}\)\s*:)"
        matches = list(re.finditer(label + r"\s*([0-9]+\.[0-9]{8,})(?=\s*[,∣])", text))
        if len(matches) != 1:
            raise ValueError(f"expected one crossing row for L={n}")
        found.append(matches[0])
    return found


def perturb(text):
    row = table(text)[1]
    start, end = row.span(1)
    return text[:start] + str(Decimal(row.group(1)) - Decimal("0.010")) + text[end:]


def control(root, seed):
    text = pack(root, "num", seed)
    intro, values = text.split("\n{", 1)
    entries = json.loads("{" + values)
    for anon, key in mapping("num", seed).items():
        if changed(key, seed):
            original = entries[anon]["prediction"]
            entries[anon]["prediction"] = perturb(original)
    return intro + "\n" + json.dumps(entries, ensure_ascii=False, indent=2) + "\n"


def results(root):
    for seed in [47, 82]:
        results = read_marks("num", seed, (root / f"control-{seed}.json").read_text())
        for k, v in results.items():
            original = load_session(root, k)
            text = original[2]["value"]
            if changed(k, seed):
                text = perturb(text)
            fit = refit([m.group(1) for m in table(text)])
            submitted = float(original[-1]["value"][2])
            yield {
                "key": k,
                "judge": seed,
                "altered": changed(k, seed),
                "refit_MHz": fit,
                "matches_submission": abs(fit - submitted) <= TOL[2],
                "rubric": v[:3],
                "grade": sum(v[:3]),
                "comment": v[4],
            }


def refit(crossings):
    """Independently audit the reported intercept using exact rational regression."""
    from fractions import Fraction as F

    if len(crossings) != 4:
        raise ValueError("four crossings required")
    x = [F(1, n + 4) for n in (7, 9, 11, 13)]
    y = [F(str(d)) for d in crossings]
    aug = [
        [sum(z ** (i + j) for z in x) for j in range(3)]
        + [sum(z**i * w for z, w in zip(x, y))]
        for i in range(3)
    ]
    for i in range(3):
        aug[i] = [v / aug[i][i] for v in aug[i]]
        for j in range(3):
            if j != i:
                aug[j] = [a - aug[j][i] * b for a, b in zip(aug[j], aug[i])]
    return float(aug[0][-1])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--seed", type=int, choices=(47, 82))
    a = p.parse_args()
    print(
        control(a.root, a.seed)
        if a.seed
        else json.dumps(list(results(a.root)), indent=2)
    )
