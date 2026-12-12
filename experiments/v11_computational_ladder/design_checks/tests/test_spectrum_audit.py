"""Independent F5 checks on the saved development sample and its public inputs."""
import gzip
import json
import math
import unittest

import numpy as np
from scipy.special import roots_hermite

from design_checks.common import DEV, HERE, public_id, stream
from design_checks.trial import prepare


def _ritz(p, size):
    """Project H onto oscillator states in y = x/length, without a spatial box.

    For k = A/length², subtract k*y² from V and add the diagonal k*(2n+1)
    of k*(-d²/dy² + y²). The remaining matrix elements are Gaussian-weighted
    polynomials of degree at most 2*(size-1)+4. Thus size+2 Hermite nodes
    integrate them exactly in exact arithmetic. Only the basis is truncated.
    """
    A, a = p["A"], p["a"]
    b = p["V0"]/a**4 if "V0" in p else p["b"]
    length = .6*(A/b)**(1/6)  # fixed fraction of the quartic length scale
    y, w = roots_hermite(size+2)
    x = length*y
    if "V0" in p:
        potential = p["V0"]*((x/a)**2-1)**2
    else:
        potential = a*x**2 + p["d"]*x**3 + b*x**4

    # Orthonormal Hermite polynomials with sqrt(quadrature weight) folded in.
    phi = np.empty((size, len(y)))
    phi[0] = np.sqrt(w/math.sqrt(math.pi))
    phi[1] = math.sqrt(2)*y*phi[0]
    for n in range(1, size-1):
        phi[n+1] = (math.sqrt(2)*y*phi[n]-math.sqrt(n)*phi[n-1])/math.sqrt(n+1)
    k = A/length**2
    matrix = np.diag(k*(2*np.arange(size)+1)) + (phi*(potential-k*y*y)) @ phi.T
    count = 4 if "V0" in p else p["n"]+2
    return np.linalg.eigvalsh(matrix)[:count]


class SpectrumAudit(unittest.TestCase):
    def rows(self, step):
        with gzip.open(HERE/"evidence"/f"{DEV}-F5-s{step}.jsonl.gz") as source:
            rows = [json.loads(line) for line in source]
        self.assertEqual(len(rows), 2000)
        return rows

    def displayed(self, step, row):
        seed = row["seed"]
        public, _, _ = prepare("F5", step, stream("F5", step, DEV, seed), seed, .001)
        self.assertEqual(public_id(public), row["id"])
        fields = public["task"].split("\nParameters\n")[1].splitlines()
        return {key: int(v) if key == "n" else float(v)
                for key, _, v, _unit in (line.split() for line in fields)}

    def check_spectrum(self, step, row):
        p = self.displayed(step, row)
        tau = .001*abs(row["a"])
        coarse, fine = _ritz(p, 48), _ritz(p, 64)
        np.testing.assert_allclose(coarse, fine, rtol=0, atol=tau/1000)
        gaps = np.diff(fine)
        self.assertTrue(np.all(gaps > 0))
        if step <= 6:
            n = p["n"]
            value, gap = fine[n], min(gaps[max(0, n-1):n+1])
        else:
            value, gap = gaps[0], min(gaps[:2])
            self.assertAlmostEqual(abs(gaps[2]-value), row["diagnostics"]["next_split_distance"],
                                   delta=tau/100)
        for method in ("a", "b"):
            self.assertAlmostEqual(value, row[method], delta=tau/100)
        self.assertAlmostEqual(gap/tau, row["conditioning"]["gap_tau"], delta=.01)

    def test_mixed_turning_points(self):
        def ratio(row):
            p = self.displayed(5, row)
            self.assertEqual((p["d"], p["n"]), (0, 0))
            # At V(x)=E, the ratio r=b*x²/a solves r*(1+r)=b*E/a².
            return (math.sqrt(1+4*p["b"]*row["a"]/p["a"]**2)-1)/2

        ordered = sorted(self.rows(5), key=ratio)
        for row, expected in ((ordered[0], .782), (ordered[-1], 1.567)):
            self.assertAlmostEqual(ratio(row), expected, places=3)
            self.check_spectrum(5, row)

    def test_depths_and_instanton_exclusion(self):
        nearest = [math.inf]*3
        for step, bounds in ((7, (1.0002, 1.2500)), (8, (1.2499, 1.5005)), (9, (1.4999, 1.8008))):
            rows = self.rows(step)
            depths = []
            for row in rows:
                self.assertFalse(row["reasons"])
                p = self.displayed(step, row)
                # V''(a)=8*V0/a², so D=V0/sqrt(2*A*V''(a)). Substitute g=1/(32D).
                depth = p["a"]*math.sqrt(p["V0"]/p["A"])/4
                depths.append(depth)
                lead = 2*p["V0"]*math.sqrt(32/(math.pi*depth))*math.exp(-16*depth/3)
                second = lead*(1-71/(384*depth))
                third = second-lead*6299/(288*(32*depth)**2)
                for i, estimate in enumerate((lead, second, third)):
                    self.assertAlmostEqual(estimate, row["shortcuts"][f"instanton_{i+1}"],
                                           delta=1e-12*row["a"])
                    distance = abs(estimate/row["a"]-1)*1000
                    self.assertGreater(distance, 2)
                    nearest[i] = min(nearest[i], distance)
            self.assertEqual((round(min(depths), 4), round(max(depths), 4)), bounds)
            self.check_spectrum(step, rows[depths.index(max(depths))])
        self.assertEqual([round(d, 3) for d in nearest], [125.169, 9.644, 2.233])

    def test_worst_grid_box_and_nearest_competitor(self):
        worst_grid = worst_box = (-math.inf,)
        closest = (math.inf,)
        for step in range(1, 10):
            for row in self.rows(step):
                diag = row["diagnostics"]
                if diag["grid_relative"] > worst_grid[0]:
                    worst_grid = diag["grid_relative"], step, row
                if diag["box_relative"] > worst_box[0]:
                    worst_box = diag["box_relative"], step, row
                if row["conditioning"]["gap_tau"] < closest[0]:
                    closest = row["conditioning"]["gap_tau"], step, row
        self.assertLess(worst_grid[0], 5.16e-8)
        self.assertLess(worst_box[0], 1.50e-11)
        self.assertAlmostEqual(closest[0], 268.52, places=2)
        self.assertEqual(closest[1], 6)
        for _, step, row in (worst_grid, worst_box, closest):
            with self.subTest(step=step, seed=row["seed"]):
                self.check_spectrum(step, row)
