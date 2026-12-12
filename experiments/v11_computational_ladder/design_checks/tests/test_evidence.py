"""Negative controls for the saved development draws and §4.5 revisions."""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest

from design_checks import analyze, ladder
from design_checks.common import DEV, HERE, canonical, seed_at


EVIDENCE = HERE / "evidence"


class SavedDraws(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        records = json.loads((EVIDENCE / "runs.json").read_bytes())
        cls.record = next(r for r in records if r["file"] == "dev-design-F4-s7.jsonl.gz")
        cls.rows = analyze.validated(EVIDENCE, cls.record)

    def test_checksum_and_decision_summary(self):
        for change, error in [({"sha256": "0" * 64}, "Corrupt evidence"),
                              ({"most_hits": self.record["most_hits"] - 1}, "Incorrect decision summary")]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, error):
                analyze.validated(EVIDENCE, {**self.record, **change})

    def assert_rejected_after_rehash(self, rows, error):
        scratch = HERE / ".scratch"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            data = gzip.compress(b"".join(canonical(r) + b"\n" for r in rows), compresslevel=1, mtime=0)
            (Path(tmp) / self.record["file"]).write_bytes(data)
            record = dict(self.record, sha256=hashlib.sha256(data).hexdigest())
            with self.assertRaisesRegex(ValueError, error):
                analyze.validated(Path(tmp), record)

    def test_reordered_seeds(self):
        rows = self.rows.copy()
        rows[0], rows[1] = rows[1], rows[0]
        self.assert_rejected_after_rehash(rows, "Incorrect seed range")

    def test_changed_threshold_or_reason_with_unchanged_drop_count(self):
        index = next(i for i, r in enumerate(self.rows) if r["reasons"] == ["shortcut/circular"])
        original = self.rows[index]
        for change in ({"tau": math.nextafter(original["tau"], math.inf)},
                       {"reasons": ["disagreement"]}):
            with self.subTest(change=change):
                rows = self.rows.copy()
                rows[index] = {**original, **change}
                self.assert_rejected_after_rehash(rows, f"Incorrect threshold or exclusion for {original['seed']}")


class Revisions(unittest.TestCase):
    def test_every_tightened_cell_and_narrowed_orbit_are_mandatory(self):
        records = json.loads((EVIDENCE / "runs.json").read_bytes())
        analyze._design_plan(records)
        repeats = [r for r in records if r["split"] != DEV]
        self.assertEqual([(r["family"], r["step"], r["split"]) for r in repeats],
                         [("F4", s, "dev-recheck") for s in range(1, 10)] + [("F4", 7, "dev-narrow")])
        # S7 no longer exceeds the drop threshold on recheck. Its original trigger still applies.
        for missing in repeats:
            with self.subTest(file=missing["file"]), self.assertRaisesRegex(ValueError, "Incomplete"):
                analyze._design_plan([r for r in records if r is not missing])

    def test_only_final_pass_selected(self):
        with (HERE / "tables" / "steps.csv").open(newline="") as f:
            selected = [(int(r["step"]), r["split"]) for r in csv.DictReader(f)
                        if r["family"] == "F4" and r["selected"] == "1"]
        self.assertCountEqual(selected, [(s, "dev-narrow" if s == 7 else "dev-recheck") for s in range(1, 10)])

    def test_generator_uses_tighter_family_and_revised_ranges(self):
        # These development draws would give 4.807 degrees and r_max/r_min < 1.5 before revision.
        for step in range(1, 10):
            with self.subTest(step=step):
                seed = seed_at("F4", step, "dev-test", 6300)
                public, key = ladder.generate("F4", step, "dev-test", seed)
                self.assertIn("within 0.01% of the exact value", public["task"])
                self.assertEqual(key["tau"], 1e-4 * abs(key["reference"]))
                self.assertEqual((key["scale"], key["tolerance"], key["narrowed"]),
                                 ("relative", 1e-4, step == 7))
                fields = public["task"].split("\nParameters\n")[1].splitlines()
                p = {name: float(value) for name, _, value, unit in map(str.split, fields)}
                if step == 1:
                    self.assertTrue(1 <= p["theta"] <= 2.2)
                if step == 7:
                    self.assertTrue(1.70 <= p["r_max"] / p["r_min"] <= 1.85)
                    self.assertTrue(.06 <= p["epsilon"] / (p["k"] * p["r_min"]**2) <= .07)
