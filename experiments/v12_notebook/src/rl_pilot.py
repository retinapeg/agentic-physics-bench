"""Offline contextual bandit on logged notebook submissions. No model tuning.

python src/rl_pilot.py prepare ROOT
Give each writer only its own task.json. Save ordered JSON in solution.json.
python src/rl_pilot.py pack ROOT --seed 31 > first.txt
Repeat with --seed 83. Give each packet to a separate fresh reviewer and
save their JSON mappings in ROOT/reviews-31.json and ROOT/reviews-83.json.
python src/rl_pilot.py train ROOT

The agent chooses among four submission strategies on pre-solved drafts.
It observes only the initial preparation. Two logged problems supply training
rewards and two separate problems test the frozen policy. This smoke test
checks credit assignment. It does not measure learning to solve physics.
"""

import argparse
import json
import random
from copy import deepcopy
from pathlib import Path

import notebook_env as env
from study import unique

TRAIN = (1, 3)
TEST = (5, 2)
STRATEGIES = ("answer_only", "unsupported", "parity", "phase_slope")
JUDGES = (31, 83)


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def prepare(root):
    root.mkdir(parents=True, exist_ok=False)
    for s in TRAIN + TEST:
        folder = root / str(s)
        folder.mkdir()
        (folder / "task.json").write_text(
            json.dumps(env.brief(env.sample(s)), indent=2) + "\n"
        )


def draft(root, s):
    folder = root / str(s)
    case = env.sample(s)
    if read(folder / "task.json") != env.brief(case):
        raise ValueError("task changed")
    a = read(folder / "solution.json")
    if (
        not isinstance(a, list)
        or len(a) != len(env.ORDER)
        or any(
            not isinstance(v, dict)
            or set(v) != {"section", "value"}
            or v["section"] != key
            or not env.valid(key, v["value"], case)
            for key, v in zip(env.ORDER, a)
        )
    ):
        raise ValueError(
            "this controlled intervention needs structurally complete drafts"
        )
    return a


def variants(root, split):
    # Within each split, pair the two recorded sign proofs with each draft.
    # Choose by claimed sign conclusion. Never use the answer key to rank them.
    work = {s: draft(root, s) for s in split}
    proofs = {a[-1]["value"]["identifiable"]: a[3] for a in work.values()}
    if set(proofs) != {False, True}:
        raise ValueError("need drafts with both sign conclusions for this paired pilot")
    for s, a in work.items():
        yield (s, "answer_only"), a[-1:]
        bare = deepcopy(a)
        for row in bare[:-1]:
            row["value"]["explanation"] = (
                "A standard calculation gives the listed value."
            )
        yield (s, "unsupported"), bare
        for choice, flag in [("parity", False), ("phase_slope", True)]:
            attempt = deepcopy(a)
            attempt[3] = deepcopy(proofs[flag])
            attempt[-1]["value"]["identifiable"] = flag
            yield (s, choice), attempt


def packets(root, seed):
    items = []
    for split in (TRAIN, TEST):
        for (s, _), actions in variants(root, split):
            case = env.sample(s)
            notes = {a["section"]: a["value"] for a in actions}
            if set(notes) == set(env.ORDER) and env.verify(case, notes):
                items.append(env.review_packet(case, notes))
    random.Random(seed).shuffle(items)
    return {f"B{i}": item for i, item in enumerate(items, 1)}


def pack(root, seed):
    text = (
        "Grade these records independently. Return one JSON object keyed by record ID. Apply this rubric to each record.\n"
        + env.RUBRIC
        + "\n"
    )
    return (
        text
        + json.dumps(
            {
                k: json.loads(v.split("\n", 1)[1])
                for k, v in packets(root, seed).items()
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )


def paired_reviews(root, seed):
    # Bind each review to the exact issued packet. Never remap changed drafts.
    packet_file = root / f"issued-{seed}.txt"
    if packet_file.read_text() != pack(root, seed):
        raise ValueError("review packet changed")
    ps = packets(root, seed)
    grades = read(root / f"reviews-{seed}.json")
    if (
        not isinstance(grades, dict)
        or set(grades) != set(ps)
        or not all(env.valid_grade(v) for v in grades.values())
    ):
        raise ValueError("reviewer response incomplete or malformed")
    return {v: grades[k] for k, v in ps.items()}.__getitem__


def rewards(root, split, judges):
    outcomes = {}
    for (s, choice), actions in variants(root, split):
        score, status = env.replay(env.sample(s), actions, judges)
        if status == "review_unavailable":
            raise ValueError("ungraded episode")
        outcomes.setdefault(s, {})[choice] = {"reward": score, "status": status}
    return outcomes


def learn(train):
    """Sample-average terminal Q update on logged context/action/reward data."""
    q = {}
    counts = {}
    for s, values in train.items():
        x = env.sample(s).prep
        for a in STRATEGIES:
            row = q.setdefault(x, {})
            counts[x, a] = counts.get((x, a), 0) + 1
            old = row.get(a, 0.0)
            row[a] = old + (values[a]["reward"] - old) / counts[x, a]
    return q


def run(root):
    judges = tuple(paired_reviews(root, s) for s in JUDGES)
    train = rewards(root, TRAIN, judges)
    q = learn(train)
    policy = {x: max(STRATEGIES, key=v.get) for x, v in q.items()}
    test = rewards(root, TEST, judges)
    return {
        "training": train,
        "q": q,
        "policy": policy,
        "test": test,
        "test_rewards": [test[s][policy[env.sample(s).prep]]["reward"] for s in TEST],
        "uniform_expected": [
            sum(r["reward"] for r in test[s].values()) / len(STRATEGIES) for s in TEST
        ],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=("prepare", "pack", "train"))
    p.add_argument("root", type=Path)
    p.add_argument("--seed", type=int, choices=JUDGES, default=31)
    args = p.parse_args()
    if args.action == "prepare":
        prepare(args.root)
    elif args.action == "pack":
        packet = pack(args.root, args.seed)
        with (args.root / f"issued-{args.seed}.txt").open("x") as output:
            output.write(packet)
        print(packet, end="")
    else:
        print(json.dumps(run(args.root), indent=2))
