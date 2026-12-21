"""Offline checks for the notebook reward contract and spin-chain reference."""

import importlib.util
import json
import math
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import notebook_env as env
from spin_truth import Case, dense_truth, truth

requires_dynamics = unittest.skipUnless(
    all(importlib.util.find_spec(name) for name in ("numpy", "scipy")),
    "requires NumPy and SciPy",
)


def actions_for(case):
    """Synthetic values for testing the gates. Review decisions are mocked."""
    ref = truth(case)
    values = {
        "model": {"dimension": ref.dimension},
        "evolution": {"distribution": list(ref.distribution)},
        "moments": {"second": ref.variance + ref.mean**2},
        "sign": {"slope": ref.slope},
        "check": {"norm2": 1, "energy": ref.energy},
        "answer": {
            "mean": ref.mean,
            "variance": ref.variance,
            "identifiable": ref.identifiable,
        },
    }
    for section in env.NOTES:
        values[section]["explanation"] = f"Synthetic {section} fixture"
    return [{"section": k, "value": v} for k, v in values.items()]


@requires_dynamics
class NotebookTest(unittest.TestCase):
    def setUp(self):
        self.case = Case(5, 1.31, 0.64, "phase")
        self.actions = actions_for(self.case)
        self.pass_marks = dict.fromkeys(env.NOTES, True) | {"reason": "Fixture"}
        self.reviewers = tuple(
            Mock(return_value=self.pass_marks.copy()) for _ in range(2)
        )

    def assert_rejected_before_review(self, actions, status="invalid_notebook"):
        self.assertEqual(env.replay(self.case, actions, self.reviewers), (0, status))
        for review in self.reviewers:
            review.assert_not_called()

    def test_terminal_reward_and_blind_packet(self):
        self.assertEqual(
            env.replay(self.case, self.actions, self.reviewers), (10, "verified")
        )
        expected = {a["section"]: a["value"] for a in self.actions[:-1]}
        for review in self.reviewers:
            review.assert_called_once()
            packet = review.call_args.args[0]
            self.assertEqual(
                json.loads(packet.removeprefix(env.RUBRIC))["work"], expected
            )

    def test_partial_episode_and_mutation_after_step(self):
        runner = env.NotebookEnv(self.reviewers)
        observation, _ = runner.reset(case=self.case)
        for action in self.actions[:-1]:
            self.assertEqual(observation["next"], action["section"])
            observation, reward, done, truncated, info = runner.step(action)
            self.assertEqual((reward, done, truncated, info), (0, False, False, {}))
            if action["section"] == "evolution":
                action["value"]["distribution"].clear()
            action["value"].clear()
        for review in self.reviewers:
            review.assert_not_called()
        self.assertEqual(
            runner.step(self.actions[-1]), ({}, 10, True, False, {"status": "verified"})
        )
        with self.assertRaises(RuntimeError):
            runner.step(self.actions[-1])

    def test_correct_answer_without_notebook(self):
        answer = self.actions[-1]
        self.assert_rejected_before_review([answer])
        runner = env.NotebookEnv(self.reviewers)
        runner.reset(case=self.case)
        self.assertEqual(
            runner.step(answer), ({}, 0, True, False, {"status": "invalid_notebook"})
        )
        with self.assertRaises(RuntimeError):
            runner.step(self.actions[0])

    def test_order_truncation_and_extra_action(self):
        for length in range(len(self.actions)):
            with self.subTest(length=length):
                self.assert_rejected_before_review(self.actions[:length])
        self.assert_rejected_before_review(self.actions + [self.actions[-1]])
        self.actions[1], self.actions[2] = self.actions[2], self.actions[1]
        self.assert_rejected_before_review(self.actions)

    def test_malformed_values(self):
        for index, key, bad in [
            (0, "dimension", True),
            (0, "explanation", "   "),
            (0, "explanation", " " * 5000 + "x"),
            (1, "distribution", [math.nan] * 4),
            (1, "distribution", [0, 0, 1]),
            (2, "second", math.inf),
            (3, "slope", -math.inf),
            (4, "energy", math.nan),
            (5, "mean", math.nan),
            (5, "identifiable", 1),
        ]:
            with self.subTest(field=key, section=index):
                actions = deepcopy(self.actions)
                actions[index]["value"][key] = bad
                self.assert_rejected_before_review(actions)

    def test_wrong_final_value_cannot_be_approved(self):
        self.actions[-1]["value"]["variance"] += 0.001
        self.assert_rejected_before_review(self.actions, "physics_mismatch")

    def test_missing_or_duplicate_reviewers(self):
        reviewer = self.reviewers[0]
        for pair in [
            (),
            (reviewer,),
            (reviewer, reviewer),
            (reviewer.__call__, reviewer.__call__),
        ]:
            with self.subTest(pair=pair):
                self.assertEqual(
                    env.replay(self.case, self.actions, pair), (0, "review_unavailable")
                )

    def test_invalid_or_failed_review(self):
        second = self.reviewers[1]
        for bad in [None, {}, {"sign": 1}, {"reason": " "}, {"extra": True}]:
            with self.subTest(bad=bad):
                second.return_value = bad if not bad else self.pass_marks | bad
                self.assertEqual(
                    env.replay(self.case, self.actions, self.reviewers),
                    (0, "review_unavailable"),
                )
        second.side_effect = AttributeError("mock reviewer failed")
        self.assertEqual(
            env.replay(self.case, self.actions, self.reviewers),
            (0, "review_unavailable"),
        )

    def test_one_section_veto(self):
        self.reviewers[0].return_value["check"] = False
        self.assertEqual(
            env.replay(self.case, self.actions, self.reviewers),
            (0, "incomplete_explanation"),
        )

    def test_moment_preserving_distribution_attack(self):
        self.case = Case(14, 2.73, 1.07, "vacuum")
        actions = actions_for(self.case)
        weights = actions[1]["value"]["distribution"]
        original = weights.copy()
        # The fourth difference annihilates all polynomials of degree <= 3.
        epsilon = 1e-3
        for i, coefficient in enumerate([1, -4, 6, -4, 1], start=len(weights) - 5):
            weights[i] += epsilon * coefficient
        self.assertTrue(all(0 <= w <= 1 for w in weights))
        self.assertGreater(max(abs(a - b) for a, b in zip(weights, original)), 1e-7)
        for power in range(4):
            self.assertAlmostEqual(
                math.fsum(k**power * w for k, w in enumerate(weights)),
                math.fsum(k**power * w for k, w in enumerate(original)),
                places=12,
            )
        self.assert_rejected_before_review(actions, "physics_mismatch")


@requires_dynamics
class SpinTruthTest(unittest.TestCase):
    def test_independent_dense_and_sparse_dynamics(self):
        import numpy as np

        for n, dimension in [(3, 5), (6, 21), (9, 89)]:
            for prep in ("vacuum", "phase"):
                with self.subTest(n=n, prep=prep):
                    case = Case(n, 2.73, 1.07, prep)
                    sparse, dense = truth(case), dense_truth(case)
                    self.assertEqual(
                        (sparse.dimension, dense.dimension), (dimension,) * 2
                    )
                    np.testing.assert_allclose(
                        sparse.distribution, dense.distribution, atol=1e-12, rtol=0
                    )
                    self.assertAlmostEqual(sparse.mean, dense.mean, places=11)
                    self.assertAlmostEqual(sparse.variance, dense.variance, places=11)
                    self.assertAlmostEqual(
                        sparse.energy, -case.d / 2 if prep == "phase" else 0, places=11
                    )

    def test_sign_from_explicit_three_site_chain(self):
        import numpy as np
        from scipy.linalg import expm

        # Basis 000, 001, 010, 100, 101. Independent of either basis generator.
        d, t = 1.8, 0.77
        flips = np.array(
            [
                [0, 1, 1, 1, 0],
                [1, 0, 0, 0, 1],
                [1, 0, 0, 0, 0],
                [1, 0, 0, 0, 1],
                [0, 1, 0, 1, 0],
            ]
        )
        diagonal = np.diag([0, -d, -d, -d, 0.43 - 2 * d])
        parity = np.diag([1, -1, -1, -1, 1])
        np.testing.assert_array_equal(
            parity @ (diagonal + flips) @ parity, diagonal - flips
        )

        def probabilities(initial, sign, time):
            return abs(expm(-1j * time * (diagonal + sign * flips)) @ initial) ** 2

        for prep in ("vacuum", "phase"):
            ref = truth(Case(3, d, t, prep))
            initial = np.array([1, 0, 0, 1j if prep == "phase" else 0, 0])
            initial = initial / np.linalg.norm(initial)

            step = 1e-6
            for sign in (1, -1):
                slope = (
                    probabilities(initial, sign, step)[0]
                    - probabilities(initial, sign, -step)[0]
                ) / (2 * step)
                self.assertAlmostEqual(slope, sign * ref.slope, places=8)
            positive = probabilities(initial, 1, t)
            negative = probabilities(initial, -1, t)
            self.assertIs(ref.identifiable, prep == "phase")
            self.assertEqual(
                ref.identifiable,
                not np.allclose(positive, negative, atol=1e-12, rtol=0),
            )
            np.testing.assert_allclose(
                ref.distribution,
                [positive[0], positive[1:4].sum(), positive[4]],
                atol=1e-12,
                rtol=0,
            )


if __name__ == "__main__":
    unittest.main()
