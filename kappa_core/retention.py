"""Retention vs collapse: the remainder is a retained object, not noise to minimize.

Exact core:
  * dx = q*d + r with r in [0,d); collapse C = q*d discards r. By construction the
    collapse error equals r (RMS) and q*d + r reproduces dx exactly.
  * Var(r) is NOT a noise meter: it saturates at d^2/12 (uniform sub-anchor) and is
    amplitude-blind, so a noise floor must be read by a differencing estimator
    (Var(dx[t+1]-dx[t])/2 for independent increment noise), which tracks the true
    increment variance across a wide range and cancels shared noise.
  * Cost of discarding r = MSE(q*d, target) - MSE(q*d+r, target).

Deterministic: own SplitMix64, fixed seeds, sorted output. Simulation only; no
hardware/throughput/wall-time claims.
"""
from __future__ import annotations

import math
from fractions import Fraction


MASK64 = (1 << 64) - 1


class SplitMix64:
    __slots__ = ("_s",)

    def __init__(self, seed):
        self._s = seed & MASK64

    def next_u64(self):
        self._s = (self._s + 0x9E3779B97F4A7C15) & MASK64
        z = self._s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return z ^ (z >> 31)

    def uniform(self):
        return (self.next_u64() >> 11) * 2.0 ** -53

    def gauss(self):
        u1 = self.uniform()
        while u1 == 0.0:
            u1 = self.uniform()
        u2 = self.uniform()
        radius = math.sqrt(-2.0 * math.log(u1))
        theta = 2.0 * math.pi * u2
        return radius * math.cos(theta)


def anchor_split(value, d):
    """(q, r, kappa_floor, kappa_ceil, tie) for value = q*d + r, r in [0, d).

    Uses Fraction for exactness; q is the floor quotient."""
    v = Fraction(value)
    dd = Fraction(d)
    q = math.floor(v / dd)
    r = v - q * dd
    return int(q), r, r, r - dd, (r == dd / 2)


def collapse_vs_anchor(values, d):
    """Collapse (q*d) vs anchored (q*d+r) reconstruction error vs the input."""
    coll, full, rs = [], [], []
    for v in values:
        q, r, _, _, _ = anchor_split(v, d)
        coll.append(Fraction(q) * Fraction(d))
        full.append(Fraction(q) * Fraction(d) + r)
        rs.append(r)
    return coll, full, rs


def rmse(a, b):
    n = min(len(a), len(b))
    return math.sqrt(math.fsum(float(a[i] - b[i]) ** 2 for i in range(n)) / n)


def variance(x):
    n = len(x)
    if n < 2:
        return 0.0
    m = math.fsum(x) / n
    return math.fsum((v - m) ** 2 for v in x) / (n - 1)


def first_difference_noise_var(dx):
    """White independent increment-noise estimator: Var(dx[t+1]-dx[t])/2.

    For independent per-sample increment noise this estimates the true increment
    variance; a shared/common component cancels in the differential."""
    diffs = [dx[t + 1] - dx[t] for t in range(len(dx) - 1)]
    return variance(diffs) / 2.0


def cost_of_discarding(values, target, d):
    """MSE(q*d, target) - MSE(q*d+r, target): what discarding r costs."""
    coll, full, _ = collapse_vs_anchor(values, d)
    mse_c = math.fsum((float(coll[t]) - target[t]) ** 2 for t in range(len(values))) / len(values)
    mse_f = math.fsum((float(full[t]) - target[t]) ** 2 for t in range(len(values))) / len(values)
    return mse_c - mse_f, mse_c, mse_f


def build_increment(T, seed, sigma_ind, dc=0.25, f=0.01):
    """Deterministic differential increment.

    Two channels carry the SAME slow signal (which cancels in the differential) and
    INDEPENDENT noise; dx = (s + n2) - (s + n1) = n2 - n1, so the increment noise
    has variance 2*sigma_ind^2 (two independent realizations). A first-difference
    estimator then tracks 2*sigma_ind^2; the remainder variance still saturates."""
    rng = SplitMix64(seed)
    out = []
    for _ in range(T):
        n1 = sigma_ind * rng.gauss()
        n2 = sigma_ind * rng.gauss()
        out.append(n2 - n1)
    return out


def saturation_demo(T=512, seed=7, sigmas=(0.02, 0.08, 0.5, 1.0), d=0.02):
    """Var(r)/d^2 saturates near 1/12 (amplitude-blind) while the first-difference
    estimator tracks the true increment variance 2*sigma^2 across sigmas."""
    rows = []
    for s in sigmas:
        dx = build_increment(T, seed + int(s * 1000), s)
        _, _, rs = collapse_vs_anchor(dx, d)
        # remainder variance over d^2 (float)
        var_r = variance([float(r) for r in rs])
        rows.append({
            "sigma_ind": s,
            "true_increment_variance": 2.0 * s * s,
            "first_difference_estimate": first_difference_noise_var(dx),
            "remainder_variance_over_d2": var_r / (d * d),
            "uniform_limit_1_over_12": 1.0 / 12.0,
        })
    return rows


def collapse_identity_demo(values, d):
    """collapse error == RMS(r), and anchored reconstruction is exact."""
    coll, full, rs = collapse_vs_anchor(values, d)
    coll_err = rmse(coll, values)
    rms_r = math.sqrt(math.fsum(float(r) ** 2 for r in rs) / len(rs))
    recon_err = rmse(full, values)
    return {
        "collapse_rms_error_vs_input": coll_err,
        "remainder_rms": rms_r,
        "collapse_error_equals_remainder_rms": abs(coll_err - rms_r) < 1e-9,
        "anchored_recon_rms_error_vs_input": recon_err,
        "anchored_reconstructs_exactly": recon_err < 1e-9,
    }


__all__ = [
    "SplitMix64", "anchor_split", "collapse_vs_anchor", "rmse", "variance",
    "first_difference_noise_var", "cost_of_discarding", "build_increment",
    "saturation_demo", "collapse_identity_demo",
]
