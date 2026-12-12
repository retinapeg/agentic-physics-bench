"""Acceptance checks for the published Step 1 tables and vector figures."""
import csv
import json
import unittest
from xml.etree import ElementTree

from design_checks.common import HERE


def table(name):
    with (HERE/"tables"/(name+".csv")).open(newline="") as source:
        return list(csv.DictReader(source))


def svg(name):
    return ElementTree.parse(HERE/"figures"/(name+".svg")).getroot()


class PublishedChecks(unittest.TestCase):
    def test_selected_ladder_and_denominators(self):
        rows = table("steps")
        self.assertEqual(len(rows), 56)
        self.assertEqual(sum(int(r["n"]) for r in rows), 112000)
        for r in rows:
            self.assertEqual(int(r["n"]), 2000)
            self.assertEqual(int(r["accepted"])+int(r["rejected"]), 2000)
            self.assertLessEqual(float(r["max_ab_tau"]), .01)
            if r["max_ac_tau"]:
                self.assertLessEqual(float(r["max_ac_tau"]), .01)
        final = [r for r in rows if r["selected"] == "1"]
        self.assertEqual(len(final), 46)
        self.assertEqual(sum(int(r["accepted"]) for r in final if r["family"] != "F0"), 86579)
        ladder = json.loads((HERE/"tables"/"ladder.json").read_bytes())
        self.assertEqual(ladder["output_tokens"], 64000)
        self.assertEqual(ladder["level_steps"], [1, 2, 5, 6, 7])
        self.assertEqual({(r["family"], int(r["step"])) for r in final},
                         {(r["family"], r["step"]) for r in ladder["steps"]})
        for row in final:
            self.assertLessEqual(int(row["rejected"]), 1000)
            if row["role"] in ("L3", "L4", "L5"):
                self.assertLess(int(row["most_hits"]), 500)
        self.assertEqual(sum(int(r["first_count"]) for r in table("drops") if r["selected"] == "1"),
                         3421)

    def test_conditioning_and_limiting_cases(self):
        limits = table("limits")
        self.assertEqual(sum(int(r["n"]) for r in limits), 2816)
        self.assertTrue(all(float(r["max_scaled_error"]) <= 1e-8 for r in limits))
        groups = table("stability")
        drawn = [r for r in groups if r["population"] == "drawn"]
        self.assertEqual(sum(int(r["relative_nudges"]) for r in drawn), 2040000)
        self.assertEqual(sum(int(r["display_nudges"]) for r in drawn), 736000)
        for r in groups:
            self.assertEqual(int(r["changed_objects"]), 0)
            if r["population"] == "accepted":
                self.assertLessEqual(float(r["max_input_tau"]), .1)
                self.assertLessEqual(float(r["max_sum_tau"]), .25)
                self.assertLessEqual(float(r["max_derivative_error"]), .1)
                if r["min_gap_tau"]:
                    self.assertGreaterEqual(float(r["min_gap_tau"]), 10)

    def test_plots_show_selected_steps_and_raw_orbits(self):
        ns = "{http://www.w3.org/2000/svg}"
        points = [e.text for e in svg("ladder").iter(ns+"title") if e.text.endswith(" ms")]
        expected = [f"{r['family']} S{r['step']} · {r['operation'].upper()} · {float(r['median_ms']):.4g} ms"
                    for r in table("times") if r["operation"] in ("a", "b")
                    and r["family"] != "F0" and r["selected"] == "1"]
        self.assertEqual(len(expected), 90)
        self.assertCountEqual(points, expected)
        by_cell = sorted((r for r in table("steps") if r["family"] != "F0" and r["selected"] == "1"),
                         key=lambda r: (r["family"], r["step"]))
        percentages = [float(t.text) for t in svg("gates").iter(ns+"text") if t.text.replace(".", "", 1).isdigit()]
        expected = [round(100*float(r[k]), 2) for k in ("rejection_rate", "max_pass_rate") for r in by_cell]
        self.assertEqual(percentages, expected)
        cloud = [e for e in svg("orbit").iter(ns+"circle") if not e.get("stroke")]
        self.assertEqual(len(cloud), 2000)
        self.assertEqual(sorted(sum(e.get("fill") == c for e in cloud)
                                for c in {e.get("fill") for e in cloud}), [243, 502, 1255])
