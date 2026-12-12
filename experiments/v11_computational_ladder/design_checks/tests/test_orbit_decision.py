"""Independent F4 L5 decision check on the three recorded S7 design samples."""
import gzip
import json
import unittest

from mpmath import mp
from scipy.special import betaincinv

from design_checks import dynamics
from design_checks.common import HERE, public_id, render, seed_at, stream


def circular_error(ctx, m, k, epsilon, r_min, r_max):
    """Relative error in the advance, with both angles measured in turns.

    For u = 1/r, energy conservation gives
    (du/dθ)² = 2m(E + ku + εu³)/L² − u² = (u−a)(b−u)(c−u)/(a+b+c).
    The linear coefficient gives ab + ac + bc = k/ε. Substituting
    u = a + (b−a)sin²(t) in the round trip gives a complete elliptic
    integral. Its arithmetic-geometric mean form gives the turns below.
    For a circular orbit at p, Ω² = V'(p)/(mp) and κ² = V''(p)/m + 3Ω².
    """
    a, b = 1/r_max, 1/r_min
    c = (k/epsilon - a*b)/(a+b)
    if not 0 < a < b < c:
        raise ValueError("Expected two distinct outer turning points")
    turns = ctx.sqrt(a+b+c) / ctx.agm(ctx.sqrt(c-a), ctx.sqrt(c-b))
    p = 2/(a+b)
    omega2 = (k/p**3 + 3*epsilon/p**5)/m
    kappa2 = (-2*k/p**3 - 12*epsilon/p**5)/m + 3*omega2
    circular = ctx.sqrt(omega2/kappa2) - 1
    return abs(circular/(turns-1) - 1)


def exact_interval(hits, n):
    """Two-sided 95% Clopper–Pearson limits by inversion of binomial tails."""
    return (betaincinv(hits, n-hits+1, .025) if hits else 0.,
            betaincinv(hits+1, n-hits, .975) if hits < n else 1.)


class OrbitDecision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx = mp.clone()
        ctx.dps = 40
        cls.samples = {}
        for split, scale in (("dev-design", 1000), ("dev-recheck", 10000), ("dev-narrow", 10000)):
            sample = []
            with gzip.open(HERE/"evidence"/f"{split}-F4-s7.jsonl.gz") as records:
                for i, line in zip(range(2000), records, strict=True):
                    # Use only the recorded identity. Neither reference values nor
                    # shortcut values, margins or decisions enter this calculation.
                    row = json.loads(line)
                    seed = seed_at("F4", 7, split, i)
                    rng = stream("F4", 7, split, seed)
                    raw = dynamics.draw(7, rng, narrow=split == "dev-narrow", tight=scale == 10000)
                    public, _, _ = render("F4", 7, dynamics, raw, 1/scale)
                    if (seed, public_id(public)) != (row["seed"], row["id"]):
                        raise AssertionError(f"Changed S7 draw at {split} seed {seed}")
                    lines = public["task"].split("\nParameters\n")[1].splitlines()
                    shown = {k: ctx.mpf(v) for k, _, v, _ in (line.split() for line in lines)}
                    sample.append((scale*circular_error(ctx, **shown), seed))
            cls.samples[split] = sorted(sample)

    def test_original_and_rechecks(self):
        for split, sample in self.samples.items():
            with self.subTest(split=split):
                hits = sum(error <= 1 for error, _ in sample)
                exclusions = sum(error <= 2 for error, _ in sample)
                if split == "dev-design":
                    self.assertEqual((hits, exclusions), (502, 1757))
                    low, high = exact_interval(hits, len(sample))
                    self.assertAlmostEqual(low, .23212364303327, places=12)
                    self.assertAlmostEqual(high, .27060900179732, places=12)
                    self.assertLess(low, .25)
                    self.assertGreater(high, .25)
                    self.assertGreater(exact_interval(exclusions, len(sample))[0], .5)
                else:
                    self.assertEqual((hits, exclusions), (0, 0))
                    self.assertAlmostEqual(exact_interval(hits, len(sample))[1],
                                           .00184273979341, places=12)

    def test_original_boundary(self):
        original = self.samples["dev-design"]
        for rank, seed, margin in [(500, 11470121, .998073451833),
                                   (502, 11470885, .999297258897),
                                   (503, 11471330, 1.000474207473),
                                   (1757, 11471424, 1.999761383154),
                                   (1758, 11471381, 2.002011950234)]:
            error, actual_seed = original[rank-1]
            self.assertEqual(actual_seed, seed)
            self.assertAlmostEqual(error, margin, places=11)

    def test_tolerance_and_sample_sensitivity(self):
        # Diagnostic only. Hold the original draws fixed when tightening, then
        # hold the original tolerance fixed when changing only the seed block.
        original = self.samples["dev-design"]
        self.assertEqual(sum(10*error <= 2 for error, _ in original), 0)
        fresh = self.samples["dev-recheck"]
        self.assertEqual(sum(error <= 10 for error, _ in fresh), 461)
        self.assertEqual(sum(error <= 20 for error, _ in fresh), 1729)
