"""Exercise reward replay on synthetic records with mocked reviewers."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from test_notebook_env import actions_for, requires_dynamics

import rl_pilot as pilot


@requires_dynamics
class PilotTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root = self.root = Path(td.name) / "pilot"
        pilot.prepare(root)
        self.assertFalse(set(pilot.TRAIN) & set(pilot.TEST))
        for s in pilot.TRAIN + pilot.TEST:
            actions = actions_for(pilot.env.sample(s))
            (root / str(s) / "solution.json").write_text(json.dumps(actions))
        for seed in pilot.JUDGES:
            text = pilot.pack(root, seed)
            (root / f"issued-{seed}.txt").write_text(text)
            responses = {
                k: dict.fromkeys(pilot.env.NOTES, "A standard calculation" not in v)
                | {"reason": "mock"}
                for k, v in pilot.packets(root, seed).items()
            }
            (root / f"reviews-{seed}.json").write_text(json.dumps(responses))

    def test_selector(self):
        r = pilot.run(self.root)
        self.assertEqual(r["policy"], {"vacuum": "parity", "phase": "phase_slope"})
        self.assertEqual(r["test_rewards"], [10, 10])
        self.assertEqual(r["uniform_expected"], [2.5, 2.5])
        for buckets in [r["training"], r["test"]]:
            for outcomes in buckets.values():
                self.assertEqual(outcomes["answer_only"]["status"], "invalid_notebook")
                self.assertEqual(
                    outcomes["unsupported"]["status"], "incomplete_explanation"
                )
                self.assertEqual([x["reward"] for x in outcomes.values()].count(10), 1)

    def test_stale_reviewer_data(self):
        p = self.root / "2" / "solution.json"
        p.write_text(p.read_text().replace("Synthetic", "Modified"))
        with self.assertRaisesRegex(ValueError, "packet changed"):
            pilot.run(self.root)

    def test_failed_reviews_cannot_train(self):
        (self.root / "reviews-31.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            pilot.run(self.root)

    def test_training_uses_rewards(self):
        trial = {
            s: {a: {"reward": int(a == "unsupported")} for a in pilot.STRATEGIES}
            for s in pilot.TRAIN
        }
        table = pilot.learn(trial)
        for row in table.values():
            self.assertEqual(max(row, key=row.get), "unsupported")
