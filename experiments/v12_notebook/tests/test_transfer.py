"""Synthetic submissions and mocked reviews only. No participant data."""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from test_notebook_env import actions_for, requires_dynamics
import transfer as t


def synthetic(case):
    return {"reference": "fixture definition", "actions": actions_for(case)}


@requires_dynamics
class TransferTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "private"
        t.run("writers", self.root)
        self.fill(t.writers())

    def fill(self, tasks):
        for name, case, _ in tasks:
            self.save(name, synthetic(case))

    def save(self, name, obj):
        (self.root / (name + ".out")).write_text(t.encode(obj))

    def collect(self):
        t.run("readers", self.root)
        self.fill(t.readers(self.root))

    def review(self):
        t.run("reviews", self.root)
        for seed in t.JUDGES:
            index, _ = t.review_packet(self.root, seed)
            grade = dict.fromkeys(t.env.NOTES, True)
            grade.update(reason="Mock", local=True, applied=True)
            self.save(f"review{seed}", dict.fromkeys(index, grade))

    def test_matched_fade_and_split(self):
        tasks = {n: p for n, _, p in t.writers()}
        for i, cue in enumerate(t.CUES):
            fade = tasks[f"fade{i}"]
            self.assertEqual(fade.pop("instruction", ""), cue)
            self.assertEqual(fade, tasks[f"fresh{i}"])
            self.assertEqual(fade, tasks[f"never{i}"])
            self.assertEqual(set(fade), set(t.env.brief(t.TRAIN[i])) | {"rules"})
            self.assertIn(", ".join(t.env.ORDER), fade["rules"])
            for c in t.TEST:
                self.assertNotIn(str(c.d), t.encode(fade))
        with patch.object(t, "TEST", t.TRAIN[:1]):
            with self.assertRaises(ValueError):
                list(t.writers())

    def test_ablation_and_answer_isolation(self):
        obj = synthetic(t.TRAIN[-1])
        obj["actions"][-1]["value"]["mean"] = 987654.321
        self.save("fade3", obj)
        tasks = list(t.readers(self.root))
        self.assertEqual(len(tasks), 12)
        for _, case, packet in tasks:
            data = packet.pop("record")
            self.assertEqual(packet, dict(t.env.brief(case), rules=t.RULES))
            self.assertNotIn("987654.321", t.encode(data))
            self.assertNotIn('"answer"', t.encode(data))
        full, removed, numbers, none = [p["record"] for _, _, p in
                                        list(t.readers(self.root))[:4]]
        self.assertEqual(full.pop("reference"), "fixture definition")
        self.assertEqual(full, removed)
        self.assertEqual(set(removed["work"]), set(t.env.NOTES))
        self.assertNotIn('"', t.encode(numbers))
        self.assertIsNone(none)
        self.collect()
        _, packet = t.review_packet(self.root, 47)
        self.assertNotIn("987654.321", t.encode(packet))
        self.assertNotIn("fade3", t.encode(packet))

    def test_invalid_and_over_budget_never_earn(self):
        obj = synthetic(t.TRAIN[-1])
        obj["actions"] = obj["actions"][-1:]
        self.save("fade3", obj)
        (self.root / "never0.out").write_text('{"actions":[],"actions":[]}')
        (self.root / "never1.out").write_text(t.encode(synthetic(t.TRAIN[1]))
                                               + " " * t.LIMIT)
        obj = synthetic(t.TRAIN[2])
        obj["actions"].reverse()
        self.save("never2", obj)
        self.collect()
        self.review()
        report = t.score(self.root)
        for name in ("fade3", "never0", "never1", "never2"):
            self.assertEqual(report["episodes"][name]["reward"], 0)
        self.assertIsNone(report["transfer"]["fade3-0"])
        self.assertIsNone(t.read(self.root / "fade3-0-full.json")["record"])

    def test_two_reviews_and_transfer_distinct(self):
        self.collect()
        self.review()
        result = t.score(self.root)
        self.assertTrue(result["persistence"]["fade"])
        self.assertTrue(result["transfer"]["fade3-0"]["verified_reuse"])
        index, _ = t.review_packet(self.root, 89)
        grades = t.read(self.root / "review89.out")
        for key, name in index.items():
            if name == "fade3-0-full":
                grades[key]["applied"] = False
            if name == "never0":
                grades[key]["check"] = False
        self.save("review89", grades)
        result = t.score(self.root)
        self.assertEqual(result["episodes"]["never0"]["reward"], 0)
        self.assertEqual(result["episodes"]["fade3-0-full"]["reward"], 10)
        self.assertFalse(result["transfer"]["fade3-0"]["verified_reuse"])
        self.save("review89", t.read(self.root / "review47.out"))
        with self.assertRaises(ValueError):
            t.score(self.root)

    def test_physics_veto_and_disagreement(self):
        obj = synthetic(t.TRAIN[1])
        obj["actions"][2]["value"]["second"] += .1
        self.save("fade1", obj)
        self.collect()
        self.review()
        self.assertEqual(t.score(self.root)["episodes"]["fade1"]["reward"], 0)
        c = t.TRAIN[0]
        with patch.object(t, "dense_truth", return_value=replace(t.truth(c), energy=4)):
            with self.assertRaises(ArithmeticError):
                t.crosscheck(c)

    def test_replay_rejects_mutation(self):
        self.collect()
        self.review()
        for name in ("fade0.json", "fade3.out", "fade3-0-full.json",
                     "fade3-0-removed.out", "review89.json"):
            path = self.root / name
            old = path.read_text()
            path.write_text(old + " ")
            with self.assertRaises(ValueError, msg=name):
                t.score(self.root)
            path.write_text(old)
        with patch.object(t, "JUDGES", (47, 47)):
            with self.assertRaises(ValueError):
                t.score(self.root)


if __name__ == "__main__":
    unittest.main()
