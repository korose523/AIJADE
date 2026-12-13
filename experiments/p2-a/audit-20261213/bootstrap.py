"""Reproduce the seeded task resampling and BCa interpolation used in RqcModels.

Historical AIJADE implementation shared with the December 12 private recount.
"""
import math

class NetRandom:
    """System.Random(int seed), the seeded (Net5Compat) generator, Next(maxValue) only."""

    MBIG = 2147483647
    MSEED = 161803398

    def __init__(self, seed):
        s = [0] * 56
        subtraction = self.MBIG if seed == -2147483648 else abs(seed)
        mj = self.MSEED - subtraction
        s[55] = mj
        mk = 1
        for i in range(1, 55):
            ii = (21 * i) % 55
            s[ii] = mk
            mk = mj - mk
            if mk < 0:
                mk += self.MBIG
            mj = s[ii]
        for _ in range(1, 5):
            for i in range(1, 56):
                s[i] -= s[1 + (i + 30) % 55]
                if s[i] < 0:
                    s[i] += self.MBIG
        self.s, self.inext, self.inextp = s, 0, 21

    def _internal(self):
        a = self.inext + 1
        if a >= 56:
            a = 1
        b = self.inextp + 1
        if b >= 56:
            b = 1
        r = self.s[a] - self.s[b]
        if r == self.MBIG:
            r -= 1
        if r < 0:
            r += self.MBIG
        self.s[a] = r
        self.inext, self.inextp = a, b
        return r

    def next(self, max_value):
        return int(self._internal() * (1.0 / self.MBIG) * max_value)


def horner(c, x):
    r = c[0]
    for v in c[1:]:
        r = r * x + v
    return r


def erf(x):
    sign = -1 if x < 0 else 1
    ax = abs(x)
    t = 1 / (1 + 0.3275911 * ax)
    y = 1 - horner([1.061405429, -1.453152027, 1.421413741, -0.284496736, 0.254829592], t) * t * math.exp(-ax * ax)
    return sign * y


def ncdf(x):
    return 0.5 * (1 + erf(x / math.sqrt(2)))


def nquant(p):
    if p <= 0:
        return -math.inf
    if p >= 1:
        return math.inf
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    plow = 0.02425
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return horner(c, q) / (horner(d, q) * q + 1)
    if p <= 1 - plow:
        q = p - 0.5
        r = q * q
        return horner(a, r) * q / (horner(b, r) * r + 1)
    q = math.sqrt(-2 * math.log(1 - p))
    return -horner(c, q) / (horner(d, q) * q + 1)


def bca(sorted_b, est, jack, level=0.95):
    if len(sorted_b) < 100 or len(jack) < 3 or not math.isfinite(est):
        return None
    n = len(sorted_b)
    below = (sum(1 for x in sorted_b if x < est) + 0.5 * sum(1 for x in sorted_b if x == est)) / n
    z0 = nquant(min(max(below, 0.5 / n), 1 - 0.5 / n))
    mean = sum(jack) / len(jack)
    num = sum((mean - j) ** 3 for j in jack)
    den = sum((mean - j) ** 2 for j in jack)
    acc = num / (6 * den ** 1.5) if den > 0 else 0

    def at(alpha):
        z = nquant(alpha)
        q = ncdf(z0 + (z0 + z) / (1 - acc * (z0 + z)))
        pos = min(max(q, 0), 1) * (n - 1)
        lo = int(math.floor(pos))
        hi = min(n - 1, lo + 1)
        return sorted_b[lo] + (sorted_b[hi] - sorted_b[lo]) * (pos - lo)

    return [at((1 - level) / 2), at((1 + level) / 2)]
