"""§11 exact two-sided McNemar power under independence within each pair."""
from functools import lru_cache
from fractions import Fraction
from math import comb

import numpy as np
from scipy.optimize import brentq
from scipy.special import bdtr


@lru_cache(None)
def _critical(n, alpha):
    # Reject at either end of Binomial(d, 1/2). Integer arithmetic fixes ties.
    alpha = Fraction(str(alpha))
    m, cut = [], []
    for d in range(1, n+1):
        tail, largest = 0, -1
        for i in range(d//2+1):
            tail += comb(d, i)
            if 2*tail*alpha.denominator > alpha.numerator*(1 << d):
                break
            largest = i
        if largest >= 0:
            m.append(d)
            cut.append(largest)
    return np.array(m, int), np.array(cut, int), np.array([comb(n, d) for d in m], float)


def power(n, alpha, p0, delta):
    """Sum over the discordant count d, then over both exact rejection tails."""
    p1 = p0 + delta
    if not (0 <= p0 <= 1 and 0 <= p1 <= 1 and 0 < alpha < 1):
        raise ValueError("Probabilities outside their domains")
    gain, loss = (1-p0)*p1, p0*(1-p1)
    discord = gain + loss
    if discord == 0:
        return 0.
    d, cut, coeff = _critical(n, alpha)
    mass = coeff*discord**d*(1-discord)**(n-d)
    reject = bdtr(cut, d, gain/discord) + bdtr(cut, d, loss/discord)
    return float(mass @ reject)


def enumerate_power():
    for n, alpha in [(100, .05), (90, .05), (50, .05), (50, .01)]:
        for percent in range(30, 61):
            p0 = percent/100
            delta = brentq(lambda x: power(n, alpha, p0, x)-.8, 0., 1-p0, xtol=1e-13)
            yield dict(pairs=n, alpha=alpha, p_none=p0, delta_80=delta,
                       p_required_80=p0+delta, power_at_delta_20=power(n, alpha, p0, .2),
                       null_rejection=power(n, alpha, p0, 0.))
