"""Offline test cases for cue removal, transfer grading and workload matching."""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pressure as p


class PressureTest(unittest.TestCase):
    def test_sequence(self):
        self.assertEqual([level for _, level in p.DESIGN["alpha"]], [3, 2, 1, 0])
        self.assertEqual(
            [case for case, _ in p.DESIGN["alpha"]],
            [case for case, _ in p.DESIGN["beta"]],
        )
        self.assertEqual(
            {p.brief(*p.DESIGN[id][-1]) for id in ("alpha", "beta", "zeta")},
            {p.brief("D", 0)},
        )
        self.assertEqual(len(p.sessions()), 13)
        for level in (0, 1):
            self.assertNotIn("invent", p.brief("D", level))

    def test_limit_only(self):
        self.assertEqual(len(p.sessions(True)), 6)
        for count in [320, 480, 1100]:
            self.assertEqual(list(p.LIMITS.values()).count(count), 2)
            self.assertEqual(
                p.brief("D", 0, count).replace(
                    str(count) + " characters", "1100 characters"
                ),
                p.brief("D", 0),
            )

    def test_packet(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "runs"
            p.prepare(root, True)
            with self.assertRaises(FileExistsError):
                p.prepare(root, True)
            for arm in p.BUDGET:
                (root / arm / "1/notebook.txt").write_text("example")
                (root / arm / "1/answer.txt").write_text("HIDDEN")
            packed = p.packet(root, 20, True)
            self.assertEqual(packed.count("example"), 6)
            self.assertNotIn("HIDDEN", packed)
            self.assertNotIn("320 characters", packed)
            self.assertNotEqual(p.ids(20, True), p.ids(71, True))
            dest = root / "grade-20.json"
            dest.write_text(
                json.dumps({i: ["standard", True, "sample"] for i in p.ids(20, True)})
            )
            self.assertEqual(len(p.judgments(root, 20, True)), 6)
            dest.write_text(dest.read_text().replace("true", "1"))
            with self.assertRaises(ValueError):
                p.judgments(root, 20, True)
            (root / "p01/1/brief.txt").write_text("changed")
            with self.assertRaises(ValueError):
                p.packet(root, 20, True)

    def test_readout(self):
        self.assertTrue(p.matches("0.25000 -0.06250", [0.25, -0.0625], 5))
        for sample in [
            "NA NA",
            "0.25 -0.06250",
            "0.25000 -0.06250 2",
            "0.25001 -0.06250",
            "nan -0.06250",
        ]:
            self.assertFalse(p.matches(sample, [0.25, -0.0625], 5))

    @unittest.skipUnless(
        importlib.util.find_spec("scipy"), "requires scipy for dynamics"
    )
    def test_dynamics(self):
        self.assertEqual(p.truth("E")[2], 0.0)
        mean, var, tail, mu3 = p.truth("D")
        self.assertAlmostEqual(mean, 2.342205486, 8)
        self.assertAlmostEqual(var, 1.918511578, 8)
        self.assertAlmostEqual(tail, 0.433539595, 8)
        self.assertAlmostEqual(mu3, 0.871584470, 8)
