"""An independent multinomial sum over all pairs of discordant counts."""
from math import comb, fsum
import unittest

from design_checks.power import enumerate_power, power


def multinomial(n, denominator, p, q):
    gain, loss = (1-p)*q, p*(1-q)
    def terms():
        for wins in range(n+1):
            for losses in range(n-wins+1):
                d = wins+losses
                small = min(wins, losses)
                if 2*denominator*sum(comb(d, i) for i in range(small+1)) <= 2**d:
                    yield (comb(n, wins)*comb(n-wins, losses)*gain**wins*loss**losses
                           * (1-gain-loss)**(n-d))
    return fsum(terms())


class ExactPower(unittest.TestCase):
    def test_joint_enumeration(self):
        for row in enumerate_power():
            if round(row["p_none"]*100) % 10 == 0:
                p = multinomial(row["pairs"], round(1/row["alpha"]),
                                row["p_none"], row["p_required_80"])
                self.assertAlmostEqual(p, .8, places=11)

    def test_boundaries_and_null(self):
        self.assertEqual(power(100, .05, 0., 0.), 0.)
        self.assertEqual(power(5, .05, 0., 1.), 0.)
        self.assertEqual(power(6, .05, 0., 1.), 1.)
        for r in enumerate_power():
            self.assertLessEqual(r["null_rejection"], r["alpha"])
            self.assertLess(power(r["pairs"], r["alpha"], r["p_none"], r["delta_80"]-.00001), .8)
