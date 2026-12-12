"""Checks for the spin references, conditioning targets and shortcut formulae."""

import math
import unittest

import numpy as np

from design_checks import ising, quench
from design_checks.common import modules, render, stream


class TransferChecks(unittest.TestCase):
    def test_two_variable_integer_density(self):
        # Enumerate bitmaps directly as a check on the row transfer recurrence.
        for x, y, periodic in [(4, 1, False), (2, 3, False), (2, 4, False),
                               (3, 3, False), (3, 3, True), (4, 4, True)]:
            with self.subTest(x=x, y=y, periodic=periodic):
                states = np.arange(1 << (x * y), dtype=np.uint32)
                bits = (states[:, None] >> np.arange(x * y, dtype=np.uint32)) & 1
                lattice = bits.reshape(-1, y, x)
                horizontal = lattice != np.roll(lattice, 1, axis=2)
                vertical = lattice != np.roll(lattice, 1, axis=1)
                if not periodic:
                    horizontal[:, :, 0] = False
                    vertical[:, 0, :] = False
                h, v, counts = ising._density(x, y, periodic)
                expected = np.zeros((x * y + 1, x * y + 1), dtype=np.int64)
                np.add.at(expected, (horizontal.sum((1, 2)), vertical.sum((1, 2))), 1)
                self.assertEqual(np.count_nonzero(expected), len(counts))
                np.testing.assert_array_equal(expected[h, v], counts)
                self.assertEqual(counts.dtype, np.int64)
        with self.assertRaises(ValueError):
            ising._density(2, 3, True)

    def test_contour_below_between_and_above_zeros(self):
        for y in [4, 5, 6]:
            h, v, counts = ising._density(4, y, True)
            for ratio in [0.7, 0.9999, 1.0, 1.35]:
                with self.subTest(y=y, ratio=ratio):
                    p = {"Lx": 4, "Ly": y, "Jx": 1.0, "R": ratio}
                    result = ising.solve(y + 3, p)
                    self.assertGreater(result.gap, 0.01 * result.value)
                    e = 2 * (h + ratio * v)
                    self.assertEqual(ising._winding(e, counts, result.value / 2), 0)
                    between = result.value + result.gap / 2
                    self.assertEqual(ising._winding(e, counts, between), 1)
                    self.assertEqual(result.diagnostics["winding"], 2)
                    unit = 0.001 if ratio >= 1 else 0.0001
                    for d in [-2, -1, 1, 2]:
                        q = {**p, "R": ratio + d * unit}
                        self.assertTrue(ising.same_target(y + 3, p, q, result))
                    far = {**p, "R": 1.35 if ratio < 1 else 0.7}
                    self.assertFalse(ising.same_target(y + 3, p, far, result))

    def test_heat_is_temperature_derivative(self):
        for temp in [1.7, 2.6, 4.3]:
            for source in [
                lambda t, q: ising._onsager(0.95, 1.13, t, q),
                lambda t, q: ising._mean_field(3.2, t, q),
                lambda t, q: ising._thermal(4, 4, True, q, 0.95, 1.13, t),
            ]:
                dt = 1e-5
                slope = (source(temp + dt, "u") - source(temp - dt, "u")) / (2 * dt)
                self.assertAlmostEqual(source(temp, "c"), slope, delta=1e-8)
        self.assertAlmostEqual(ising._onsager(1, 1, 2 / math.asinh(1), "u"),
                               -math.sqrt(2), delta=1e-10)


class SectorChecks(unittest.TestCase):
    def test_sector_dimensions_and_neel_state(self):
        for n in (2, 3, 4, 6, 8, 9, 10):
            h, zz, sz, imbalance, initial = quench._sector(n)
            self.assertEqual(len(zz), math.comb(n, n // 2))
            np.testing.assert_array_equal(h, h.T)
            np.testing.assert_array_equal(sz.sum(axis=1), (n % 2) / 2)
            self.assertEqual(zz[initial], -(n - 1) / 4)
            self.assertEqual(imbalance[initial], 1)
            self.assertEqual(h[initial].sum(), (n - 1) / 2)

    def test_two_sites_arbitrary_fields_and_anisotropy(self):
        fields = np.array([1.2, -0.4])
        j, t = 0.91, 1.37
        frequency = math.hypot(j, fields[0] - fields[1])
        expected = 1 - 2 * (j * math.sin(frequency * t / 2) / frequency)**2
        for delta in [-1.5, 0, 2.3]:
            self.assertAlmostEqual(quench._imbalance(j, delta, fields, t), expected, places=13)

    def test_short_time_coefficient(self):
        for step in range(3, 10):
            p = quench.draw(step, stream("F2", step, "dev-test", 189))
            p["t"] = 0.0005
            expected = quench.shortcuts(step, p)["short_time"]
            self.assertAlmostEqual(quench.solve(step, p).value, expected, delta=2e-12)


class InterfaceChecks(unittest.TestCase):
    def test_displayed_draws_and_limits(self):
        for family in ["F1", "F2"]:
            a, b = modules(family)
            for step in range(1, 10):
                with self.subTest(family=family, step=step):
                    raw = a.draw(step, stream(family, step, "dev-test", 541))
                    public, p, _ = render(family, step, a, raw)
                    answer = a.solve(step, p).value
                    self.assertAlmostEqual(answer, b.solve(public["task"]), delta=1e-10)
                    for name, (actual, expected) in a.limits(step, p).items():
                        self.assertAlmostEqual(actual, expected, delta=1e-10, msg=name)
                    cuts = a.shortcuts(step, p)
                    self.assertTrue(all(math.isfinite(value) for value in cuts.values()))
                    if step <= 2:
                        self.assertLessEqual(set(cuts), {"initial", "ground", "zero", "one"})
                    if family == "F1" and step >= 7:
                        self.assertNotIn("kBT", public["task"])

    def test_low_level_approximations(self):
        for family in ["F1", "F2"]:
            a, _ = modules(family)
            for seed in range(30):
                raw = a.draw(1, stream(family, 1, "dev-test", seed))
                _, p, _ = render(family, 1, a, raw)
                ref = a.solve(1, p).value
                if family == "F1":
                    approx = -0.75 * p["Jx"]**2 / p["kBT"]
                    self.assertLess(abs(ref - approx), 1e-3 * abs(ref))
                else:
                    approx = 1 - (p["J"] * p["t"])**2 / 2
                    self.assertLess(abs(ref - approx), 1e-3)
