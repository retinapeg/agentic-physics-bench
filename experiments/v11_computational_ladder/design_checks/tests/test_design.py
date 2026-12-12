"""Integration tests from rendered task to decisions, with failing controls."""
import ast
import hashlib
import math
import unittest
from decimal import Decimal

from design_checks import dynamics, lindblad, wells
from design_checks.common import (
    DEV, HERE, SPLITS, Result, canonical, check_public, decimal4, modules,
    public_id, render, seed_at, stream,
)
from design_checks.run import CELLS, decisions, followups, narrowed_cells
from design_checks.trial import conditioning, failures, generate, measure, prepare


class PublicBoundary(unittest.TestCase):
    def test_development_only_and_disjoint(self):
        ranges = []
        for f, s in CELLS:
            for split in SPLITS:
                lo = seed_at(f, s, split, 0)
                ranges.append((lo, seed_at(f, s, split, 9999)))
        ordered = sorted(ranges)
        for (_, hi), (lo, _) in zip(ordered, ordered[1:]):
            self.assertLess(hi, lo)
        with self.assertRaises(ValueError):
            stream("F2", 2, "heldout", 0)
        for args in [("F0", 2, DEV, 1), ("F1", 0, DEV, 1), ("F1", 2, DEV, -1)]:
            with self.assertRaises(ValueError):
                stream(*args)
        self.assertEqual(len({stream(f, s, sp, 42).random() for f, s in CELLS for sp in SPLITS}),
                         len(CELLS)*len(SPLITS))

    def test_display_rounds_carries_and_suppresses_hidden_digits(self):
        self.assertEqual([decimal4(v) for v in (0., .00012001, 9.99995, -13.5795)],
                         ["0.000", "0.0001200", "10.00", "-13.58"])
        raw = dict(l=1.23404, theta=4.32122, g=9.80993)
        first = render("F4", 1, dynamics, raw)
        second = render("F4", 1, dynamics, dict(raw, theta=4.32109))
        self.assertEqual(first, second)
        self.assertEqual(first[1], dict(l=1.234, theta=4.321, g=9.81))
        self.assertIn("g = 9.810 m/s^2", first[0]["task"])

    def test_no_labels_and_b_reads_rendered_text_only(self):
        for f, s in CELLS:
            with self.subTest(family=f, step=s):
                seed = seed_at(f, s, "dev-test", 6304)
                public, p, units = prepare(f, s, stream(f, s, "dev-test", seed), seed, 1e-3)
                check_public(public)
                self.assertNotIn(str(seed), public["task"])
                self.assertEqual(public_id(public), hashlib.sha256(canonical(public)).hexdigest()[:12])
                if f == "F0":
                    continue
                a, b = modules(f)
                for field in public["task"].split("\nParameters\n")[1].splitlines():
                    name, val, label = field.replace(" = ", " ").split()
                    self.assertEqual(label, a.units(s)[name])
                    self.assertEqual(float(val), p[name])
                    if type(p[name]) is int:
                        self.assertNotIn(".", val)
                    elif p[name] != 0:
                        self.assertEqual(len(Decimal(val).as_tuple().digits), 4)
                        self.assertAlmostEqual(units[name], 10.**Decimal(val).as_tuple().exponent)
                with self.assertRaises(ValueError):
                    b.solve("Changed equation. "+public["task"])
        for label in ("F1", "L3", "S7", "dev", "split", "seed", "instance", "ID"):
            with self.assertRaises(ValueError):
                check_public(dict(task=label, accepted_units=["1"]))

    def test_independent_model_reconstruction(self):
        for file in HERE.glob("b_*.py"):
            tree = ast.parse(file.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.level > 0:
                    self.assertEqual(node.module, "b_prompt")
                if isinstance(node, ast.Import):
                    self.assertFalse(any("design_checks" in item.name for item in node.names))
        _, b = modules("F3")
        raw = dict(N=1, Omega=0., delta=0., b=0., J=0., gamma=.4, phi=0., t=.5)
        text = render("F3", 1, lindblad, raw)[0]["task"]
        self.assertAlmostEqual(b.solve(text.replace("0.4000", "0.8000")), math.exp(-.4), places=10)

    def test_repeatable_first_pass_advances_after_drop(self):
        # This fixed test draw violates both per-coordinate and total sensitivity.
        seed = 13468152
        args = ("F4", 6, "dev-test", seed)
        rng = stream(*args)
        _, bad, _ = measure("F4", 6, rng, seed)
        self.assertIn("C1_input", bad["reasons"])
        self.assertIn("C1_sum", bad["reasons"])
        public, key = generate(*args)
        self.assertGreater(key["attempt"], 1)
        self.assertEqual(key["rejected"][0]["id"], bad["id"])
        self.assertEqual(key["id"], public_id(public))
        self.assertFalse(key["reasons"])
        self.assertEqual(generate(*args), (public, key))
        self.assertNotIn("ns", key)
        canonical(key)


class Gates(unittest.TestCase):
    def test_boundaries_and_overlapping_reasons(self):
        cond = dict(max_tau=.1, sum_tau=.25, smooth=.1, changed=0, gap_tau=10)
        row = dict(a=0., b=.01, tau=1., diagnostics={}, shortcuts={}, conditioning=cond)
        self.assertEqual(failures(row), [])
        cond.update(max_tau=.101, sum_tau=.251, smooth=.101, changed=1, gap_tau=9.99)
        row.update(b=.01001, shortcuts={"close": 2., "far": 2.001})
        self.assertEqual(failures(row), ["disagreement", "C1_input", "C1_sum", "C2_derivative",
                                         "C2_object", "C3_gap", "shortcut/close"])

    def test_25_percent_within_tau_differs_from_half_within_twice_tau(self):
        def raw(value):
            return dict(a=0., tau=1., shortcuts={"x": value}, reasons=["x"] if value <= 2 else [])
        rows = [raw(x) for x in (1., 2., 3., 4.)]
        self.assertFalse(decisions(2, rows)["tighten"])
        self.assertTrue(decisions(5, rows)["tighten"])
        self.assertFalse(decisions(5, rows)["narrow"])
        rows[0] = rows[2] = raw(1.9)
        self.assertTrue(decisions(7, rows)["narrow"])
        self.assertFalse(decisions(7, rows)["tighten"])
        initial = [dict(family="F4", step=i, tolerance=.001, tighten=i==6, narrow=i==7)
                   for i in range(1, 10)]
        self.assertEqual(len(followups(initial)), 9)
        self.assertEqual(narrowed_cells(initial, []), {("F4", 7): (.001, True)})

    def test_discrete_identity_and_derivative_negative_controls(self):
        class Control:
            @staticmethod
            def solve(step, p):
                x = p["x"]-1
                return Result(1+x**3*1e14, gap=.2, target="first" if x < .0015 else "second")
        result = Control.solve(1, {"x": 1.})
        c, _ = conditioning(Control, 1, {"x": 1.}, {"x": .001}, result, .001)
        self.assertGreater(c["smooth"], .1)
        self.assertEqual(c["changed"], 1)
        self.assertEqual(c["relative_tests"], 4)
        self.assertEqual(c["display_tests"], 4)


class ReferenceTests(unittest.TestCase):
    def test_all_steps_references_and_nudges(self):
        for f, s in CELLS:
            with self.subTest(family=f, step=s):
                seed = seed_at(f, s, "dev-test", 4300)
                args = (f, s, "dev-test", seed)
                public, row, detail = measure(f, s, stream(*args), seed)
                self.assertLessEqual(abs(row["a"]-row["b"]), row["tau"]/100)
                if "c" in row:
                    self.assertLessEqual(abs(row["a"]-row["c"]), row["tau"]/100)
                if f == "F0":
                    self.assertFalse(row["conditioning"] or row["shortcuts"])
                    continue
                a, _ = modules(f)
                _, p, places = prepare(f, s, stream(*args), seed, 1e-3)
                self.assertEqual(set(places), set(detail))
                self.assertEqual(row["conditioning"]["relative_tests"], 4*len(places))
                for name in places:
                    # Cross-check one batch member per input with a stand-alone solve.
                    x = a.solve(s, dict(p, **{name: p[name]*(1+1e-6)}))
                    change = x.value-row["a"]
                    self.assertAlmostEqual(detail[name]["changes"][1], change, delta=row["tau"]/1e6)
                self.assertEqual(public_id(public), row["id"])

    def test_limits(self):
        for f in ("F3", "F4", "F5"):
            a, _ = modules(f)
            for s in range(1, 10):
                _, p, _ = prepare(f, s, stream(f, s, "dev-test", 9), 9, .001)
                for name, (v, expected) in a.limits(s, p).items():
                    with self.subTest(family=f, step=s, test=name):
                        self.assertLessEqual(abs(v-expected), 1e-8*max(1., abs(expected)))

    def test_orbit_rejects_barrier_and_f4_l1_approximation(self):
        with self.assertRaises(ValueError):
            dynamics.solve(7, dict(m=1., k=1., epsilon=.5, r_min=1., r_max=2.))
        for tol, amplitude in [(.001, 5.), (.0001, 2.2)]:
            exact = dynamics.solve(1, dict(g=9.81, l=1., theta=amplitude)).value
            self.assertLess(abs(exact-2*math.pi/math.sqrt(9.81)), tol*exact)

    def test_well_perturbation_and_pure_quartic_constants(self):
        from design_checks import b_wells
        cut = wells.shortcuts(5, dict(A=1., a=1., b=.01, d=0., n=0))
        self.assertAlmostEqual(cut["first_order"], 1+.75*.01)
        self.assertAlmostEqual(cut["second_order"], 1+.75*.01-21/16*.01**2)
        for n, energy in enumerate(wells.PURE):
            raw = dict(A=1., a=0., b=1., d=0., n=n)
            task = render("F5", 6, wells, raw)[0]["task"]
            self.assertAlmostEqual(energy, b_wells._spectrum(task, cells=4800)[0], delta=5e-9)

    def test_line_fit_closed_form(self):
        public, key = generate("F0", 1, "dev-test", 1)
        self.assertAlmostEqual(key["a"], key["b"], places=13)
        self.assertEqual(key["tau"], .01)
        self.assertNotIn("seed", public["task"])
