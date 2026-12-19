#!/usr/bin/env python3
"""
N2 — Remainder as information carrier.

Question: in a record x_t = b + a*t + eta_t where the increment dx carries signal
and noise, what does the retained remainder recover about the buried offset b that
a collapsed/truncated representation cannot?

Model
-----
    x_t = b + a*t + eta_t,      eta ~ N(0, sigma^2) iid

Collapse operator C = first difference.  ker C = span{1}, so the constant b is
annihilated by differencing: the quotient C x carries no information about b.

Decomposition (koppa triple)
---------------------------
    quotient  q = C x                 (increments; the primary signal the collapse keeps)
    remainder r = mean(x)             (level; lies in ker C, i.e. the retained part)
    kappa     = (anchor scale d, anchor position t0, reference zero)

Extraction from the triple
-------------------------
    level at anchor t0:  b_hat = r - slope * (t0 - tbar)
    centroid level (t0 = tbar): b_hat = r,                variance sigma^2/n
    boundary offset (t0 = 0):     b_hat = r - slope*tbar, variance sigma^2 (1/n + tbar^2/Sxx)

Baseline (correct, not a strawman): discard the remainder -> fit the quotient only,
force the level to 0.  Competent at the slope, exactly blind to b.

Two more routes:
  division anchor   x = q*d + n, |n| <= d/2, kappa = (d, reference)
  ratio numerator   y = (x_i - x_ref)/d; numerator carries b_i - b_ref

Pure stdlib, fixed seed, deterministic. Writes N2_measured.json, exit 0.
"""

import json
import math
import os
import random
import sys

SEED = 20261211
D_ANCHOR = 1.0
A_TREND = 0.7
B_TRUE = 3.0
SIGMA = 1.0
Z95 = 1.959963984540054


# ---------------------------------------------------------------------------
# deterministic noise (explicit Box-Muller; no reliance on RNG internals)
# ---------------------------------------------------------------------------
def gauss(rng, sigma):
    u1 = rng.random()
    u2 = rng.random()
    if u1 <= 0.0:
        u1 = 1e-300
    return sigma * math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)


def make_record(b, a, n, sigma, rng, noise=None):
    if noise is None:
        noise = [gauss(rng, sigma) for _ in range(n)]
    return [b + a * t + noise[t] for t in range(n)]


# ---------------------------------------------------------------------------
# small linear algebra
# ---------------------------------------------------------------------------
def ols_intercept(xs, ts):
    """OLS of xs on [1, t]. Returns (slope, intercept at t=0)."""
    n = len(xs)
    mt = sum(ts) / n
    mx = sum(xs) / n
    sxx = sum((t - mt) ** 2 for t in ts)
    sxy = sum((t - mt) * (x - mx) for t, x in zip(ts, xs))
    slope = sxy / sxx
    return slope, mx - slope * mt


def mean(xs):
    return sum(xs) / len(xs)


def rms(xs):
    return math.sqrt(sum(v * v for v in xs) / len(xs))


def var_pop(xs):
    m = mean(xs)
    return sum((v - m) ** 2 for v in xs) / len(xs)


def rank2_normal(a11, a12, a22):
    det = a11 * a22 - a12 * a12
    scale = max(abs(a11 * a22), 1.0)
    if abs(det) <= 1e-12 * scale:
        return 1, det
    return 2, det


def anchor_variance(n, t0):
    """Var of the level estimate at anchor position t0 under a free slope."""
    ts = list(range(n))
    mt = sum(ts) / n
    sxx = sum((t - mt) ** 2 for t in ts)
    return 1.0 / n + (t0 - mt) ** 2 / sxx


# ---------------------------------------------------------------------------
# representation
# ---------------------------------------------------------------------------
def decompose(x):
    q = [x[i + 1] - x[i] for i in range(len(x) - 1)]
    r = mean(x)
    return q, r


def reconstruct(q, r, n):
    out = []
    run = r
    out.append(run)
    for v in q:
        run += v
        out.append(run)
    return out


# ---------------------------------------------------------------------------
# estimators
# ---------------------------------------------------------------------------
def estimator_collapse(x):
    """Baseline: keep the quotient, truncate the remainder to 0."""
    n = len(x)
    q = [x[i + 1] - x[i] for i in range(n - 1)]
    # increments are constant-slope + noise, so the collapsed slope is the mean increment
    slope = mean(q)
    return {"slope": slope, "level": 0.0, "b_hat": 0.0,
            "mode": "collapse/truncate (remainder discarded)"}


def estimator_remainder(x, t0=0.0):
    """Koppa: keep quotient and remainder; recover the level at anchor t0."""
    n = len(x)
    ts = list(range(n))
    slope, _ = ols_intercept(x, ts)
    r = mean(x)
    tbar = mean(ts)
    # fitted value at t0: r - slope*(tbar - t0); t0=tbar gives r, t0=0 gives the offset
    level = r - slope * (tbar - t0)
    return {"slope": slope, "remainder": r, "level": level, "b_hat": level,
            "anchor_t0": t0, "var_factor": anchor_variance(n, t0),
            "mode": "remainder retained (quotient + remainder + kappa)"}


# ---------------------------------------------------------------------------
# division anchor: x = q*d + n, |n| <= d/2
# ---------------------------------------------------------------------------
def div_anchor(x, d, tie="half_up"):
    y = x / d
    if tie == "half_up":
        q = math.floor(y + 0.5) if y >= 0 else math.ceil(y - 0.5)
    elif tie == "half_down":
        q = math.ceil(y - 0.5) if y >= 0 else math.floor(y + 0.5)
    else:
        raise ValueError(tie)
    n = x - q * d
    if n == 0.0:
        n = math.copysign(0.0, n)
    return q, n


def trunc_anchor(x, d, tie="half_up"):
    q, _ = div_anchor(x, d, tie)
    return q * d


# ---------------------------------------------------------------------------
# ratio / quotient-rule numerator
# ---------------------------------------------------------------------------
def ratio_estimate(b, b_ref, n, sigma, rng, d=D_ANCHOR, a=A_TREND,
                   ref_trends=True, noise=None):
    """Mean of (actor reading - reference reading)/d.

    ref_trends=True  : reference tracks the same signal (structure matched)
    ref_trends=False : reference is static (structure mismatch -> a*tbar leaks in)
    """
    if noise is None:
        noise = [gauss(rng, sigma) for _ in range(n)]
    noise_ref = [gauss(rng, sigma) for _ in range(n)]
    xs = [b + a * t + noise[t] for t in range(n)]
    xr = [b_ref + (a * t if ref_trends else 0.0) + noise_ref[t] for t in range(n)]
    return mean([(xs[i] - xr[i]) / d for i in range(n)])


# ---------------------------------------------------------------------------
# experiments
# ---------------------------------------------------------------------------
def e1_collapse_blindness():
    """Same noise, only b changes: the collapsed output must not move."""
    n = 256
    rng = random.Random(SEED)
    noise = [gauss(rng, SIGMA) for _ in range(n)]
    base_q = None
    sweep = []
    for b in [-1000.0, -3.0, -1.0, 0.0, 1.0, 3.0, 1000.0]:
        x = make_record(b, A_TREND, n, SIGMA, rng, noise=noise)
        q, r = decompose(x)
        if base_q is None:
            base_q = q
        shift = max(abs(q[i] - base_q[i]) for i in range(len(q)))
        cb = estimator_collapse(x)
        kr = estimator_remainder(x, t0=0.0)
        sweep.append({
            "b": b,
            "quotient_max_change_vs_first": shift,
            "baseline_b_hat": cb["b_hat"],
            "baseline_level_error": abs(cb["b_hat"] - b),
            "koppa_b_hat": kr["b_hat"],
            "koppa_level_error": abs(kr["b_hat"] - b),
        })
    return {
        "claim": "With identical noise, the collapsed quotient is invariant to b to machine precision; the remainder estimate is not.",
        "n": n,
        "sigma": SIGMA,
        "quotient_change_max": max(s["quotient_max_change_vs_first"] for s in sweep),
        "quotient_change_tolerance": 1e-9,
        "quotient_invariant": max(s["quotient_max_change_vs_first"] for s in sweep) < 1e-9,
        "baseline_level_error_is_abs_b": all(
            abs(s["baseline_level_error"] - abs(s["b"])) < 1e-12 for s in sweep),
        "baseline_b_hat_constant": len({round(s["baseline_b_hat"], 15) for s in sweep}) == 1,
        "sweep": sweep,
    }


def e2_accuracy_vs_n():
    """RMSE vs n for collapse / boundary offset / centroid level.

    Targets: collapse and boundary estimate b (offset at t=0);
    centroid estimate targets L = b + a*tbar (level at the record centroid),
    which is what the raw remainder r actually is.
    """
    n_values = [8, 16, 32, 64, 128, 256]
    reps = 1500
    b, sigma = B_TRUE, SIGMA
    rows = []
    for n in n_values:
        tbar = (n - 1) / 2.0
        target_cent = b + A_TREND * tbar
        e_base, e_bound, e_cent, e_slope_base, e_slope_kop = [], [], [], [], []
        for rep in range(reps):
            rng = random.Random(SEED * 100003 + n * 9176 + rep)
            x = make_record(b, A_TREND, n, sigma, rng)
            e_base.append(estimator_collapse(x)["b_hat"] - b)
            e_bound.append(estimator_remainder(x, t0=0.0)["b_hat"] - b)
            e_cent.append(estimator_remainder(x, t0=tbar)["b_hat"] - target_cent)
            e_slope_base.append(estimator_collapse(x)["slope"] - A_TREND)
            e_slope_kop.append(estimator_remainder(x, t0=0.0)["slope"] - A_TREND)
        rows.append({
            "n": n,
            "target_boundary_b": b,
            "target_centroid_level": target_cent,
            "rmse_collapse": rms(e_base),
            "rmse_boundary_offset": rms(e_bound),
            "rmse_centroid_level": rms(e_cent),
            "rmse_slope_collapse": rms(e_slope_base),
            "rmse_slope_remainder": rms(e_slope_kop),
            "theory_slope_endpoint_difference": sigma * math.sqrt(2.0) / (n - 1),
            "theory_slope_ols": sigma / math.sqrt(sum((t - tbar) ** 2 for t in range(n))),
            "theory_boundary": sigma * math.sqrt(anchor_variance(n, 0.0)),
            "theory_centroid": sigma / math.sqrt(n),
            "collapse_error_is_abs_b": abs(rms(e_base) - abs(b)) < 1e-9,
            "boundary_ratio_to_sigma_over_sqrt_n": rms(e_bound) / (sigma / math.sqrt(n)),
        })
    return {
        "claim": "Collapse error is exactly |b| and never shrinks with n; boundary-offset and centroid-level errors scale as sigma/sqrt(n) with an anchor-position factor.",
        "b": b,
        "sigma": sigma,
        "reps_per_n": reps,
        "note": "The centroid row targets L = b + a*tbar, not b: the raw remainder is the level at the record centroid. Both are legitimate parameters; which one you need is set by kappa's anchor position.",
        "rows": rows,
    }


def e3_division_anchor():
    d = D_ANCHOR
    bs = [0.3, -0.3, 2.5, -2.5, 2.0, -2.0, 1e6 + 0.3, -1e6 - 0.3]
    rows = []
    for b in bs:
        q, n = div_anchor(b, d, "half_up")
        rec = q * d + n
        rows.append({
            "b": b,
            "q": q,
            "n": n,
            "reconstruction_error": abs(rec - b),
            "truncation_error": abs(trunc_anchor(b, d) - b),
            "n_equals_b_mod_d": abs((b - n) / d - round((b - n) / d)) < 1e-9,
        })
    mod_group = [0.3, 1.3, 2.3, 1000000.3]
    ns = [div_anchor(b, d)[1] for b in mod_group]
    spread = max(ns) - min(ns)
    q_up, n_up = div_anchor(2.5, d, "half_up")
    q_dn, n_dn = div_anchor(2.5, d, "half_down")
    n_pos = div_anchor(0.0, d)[1]
    n_neg = div_anchor(-0.0, d)[1]
    return {
        "claim": "(q,n) is lossless and exact; truncation keeps q*d and drops n with error <= d/2; n alone gives b mod d only.",
        "d": d,
        "rows": rows,
        "mod_d_identical_n": spread < 1e-9,
        "mod_d_n_spread": spread,
        "mod_d_group": mod_group,
        "mod_d_n_values": ns,
        "tie_half_up": {"q": q_up, "n": n_up, "sum": q_up * d + n_up},
        "tie_half_down": {"q": q_dn, "n": n_dn, "sum": q_dn * d + n_dn},
        "tie_remainder_sign_flips": math.copysign(1.0, n_up) != math.copysign(1.0, n_dn),
        "tie_values_agree": abs((q_up * d + n_up) - (q_dn * d + n_dn)) < 1e-15,
        "signed_zero": {
            "n_for_plus_0": n_pos,
            "n_for_minus_0": n_neg,
            "sign_plus": math.copysign(1.0, n_pos),
            "sign_minus": math.copysign(1.0, n_neg),
            "numerically_equal": n_pos == n_neg,
        },
        "max_truncation_error": max(r["truncation_error"] for r in rows),
        "max_reconstruction_error": max(r["reconstruction_error"] for r in rows),
        "truncation_error_bound_d_over_2": d / 2.0,
        "truncation_within_bound": max(r["truncation_error"] for r in rows) <= d / 2.0 + 1e-15,
    }


def e4_zero_provenance_ratio():
    """Quotient-rule numerator: shared zero -> b; independent zero -> b - b_ref."""
    n, reps, b, d = 256, 1500, B_TRUE, D_ANCHOR
    out = {}
    for label, b_ref in (("shared_zero_b_ref_0", 0.0),
                        ("independent_zero_b_ref_2", 2.0),
                        ("independent_zero_b_ref_5", 5.0),
                        ("independent_zero_b_ref_10", 10.0)):
        biases = []
        for rep in range(reps):
            rng = random.Random(SEED * 7717 + rep)
            y = ratio_estimate(b, b_ref, n, SIGMA, rng, d=d)
            biases.append(y - b)
        out[label] = {
            "b_ref": b_ref,
            "mean_bias": mean(biases),
            "expected_bias": -b_ref,
            "abs_bias": abs(mean(biases)),
            "std": math.sqrt(var_pop(biases)),
        }
    # does the bias shrink with n?  it must not for independent zeros
    res = {}
    for label, b_ref in (("shared", 0.0), ("independent", 5.0)):
        for nn in (64, 1024):
            biases = []
            for rep in range(600):
                rng = random.Random(SEED * 313 + nn * 17 + rep)
                y = ratio_estimate(b, b_ref, nn, SIGMA, rng, d=d)
                biases.append(y - b)
            res[f"{label}_n{nn}"] = {
                "mean_bias": mean(biases),
                "std": math.sqrt(var_pop(biases)),
            }
    # structure mismatch: reference static while actor trends
    mismatch_bias = []
    for rep in range(600):
        rng = random.Random(SEED * 601 + rep)
        y = ratio_estimate(b, 0.0, 256, SIGMA, rng, d=d, ref_trends=False)
        mismatch_bias.append(y - b)
    return {
        "claim": "Shared zero recovers b; independent zero recovers b - b_ref with a bias floor of |b_ref| that does not shrink with n; a mismatched reference trend leaks a*tbar.",
        "n": n,
        "reps": reps,
        "by_b_ref": out,
        "bias_vs_n": res,
        "independent_bias_persists_with_n": all(
            abs(res[k]["mean_bias"]) > 4.0 for k in res if k.startswith("independent")),
        "structure_mismatch": {
            "reference_trend": "static (0) while actor trends at a*t",
            "mean_bias": mean(mismatch_bias),
            "expected_bias_leak": A_TREND * mean(range(256)),
            "note": "The numerator assumes both channels carry the same structure; a mismatch is a bias floor, not noise.",
        },
    }


def e5_underdetermination():
    """Two actors, independent zeros, differential channel only: rank 1, nullity 1."""
    n = 128
    rng = random.Random(SEED + 5)
    noise1 = [gauss(rng, SIGMA) for _ in range(n)]
    noise2 = [gauss(rng, SIGMA) for _ in range(n)]
    b1, b2 = 3.0, -2.0
    a1, a2 = 0.7, -0.4

    def diff(b1, b2):
        x1 = make_record(b1, a1, n, SIGMA, rng, noise=noise1)
        x2 = make_record(b2, a2, n, SIGMA, rng, noise=noise2)
        return [x1[i] - x2[i] for i in range(n)]

    d = diff(b1, b2)
    ts = list(range(n))
    a11, a12, a22 = n, -n, n
    rank, det = rank2_normal(a11, a12, a22)

    u = 7.5
    ds = diff(b1 + u, b2 + u)
    shift_change = max(abs(d[i] - ds[i]) for i in range(n))

    slope_d, delta_b = ols_intercept(d, ts)

    # RMSE of the identifiable combination over independent realizations
    reps, errs = 500, []
    for rep in range(reps):
        r2 = random.Random(SEED * 911 + rep)
        n1 = [gauss(r2, SIGMA) for _ in range(n)]
        n2 = [gauss(r2, SIGMA) for _ in range(n)]
        dd = [make_record(b1, a1, n, SIGMA, r2, noise=n1)[i]
              - make_record(b2, a2, n, SIGMA, r2, noise=n2)[i] for i in range(n)]
        _, db = ols_intercept(dd, ts)
        errs.append(db - (b1 - b2))
    tbar = sum(ts) / n
    sxx = sum((t - tbar) ** 2 for t in ts)
    theory_db = SIGMA * math.sqrt(2.0 * (1.0 / n + tbar ** 2 / sxx))

    a11b, a12b, a22b = n + 1, -n + 1, n
    rank_b, det_b = rank2_normal(a11b, a12b, a22b)

    return {
        "claim": "With independent zeros and only a differential channel, b1-b2 is identifiable and b1, b2 individually are not; an absolute anchor restores rank 2.",
        "n": n,
        "design": {
            "normal_matrix": [[a11, a12], [a12, a22]],
            "determinant": det,
            "rank": rank,
            "nullity": 2 - rank,
            "identifiable_combination": "b1 - b2",
        },
        "shift_invariance_max_change": shift_change,
        "shift_invariance_exact": shift_change < 1e-9,
        "differential_estimate": {
            "delta_b_hat": delta_b,
            "true_delta_b": b1 - b2,
            "error": abs(delta_b - (b1 - b2)),
            "note": "single realization with independent actor noise",
        },
        "delta_b_rmse_over_reps": {
            "reps": reps,
            "rmse": rms(errs),
            "theory": theory_db,
            "identifiable_combination": "b1 - b2",
        },
        "with_absolute_anchor": {
            "normal_matrix": [[a11b, a12b], [a12b, a22b]],
            "determinant": det_b,
            "rank": rank_b,
            "nullity": 2 - rank_b,
        },
        "status": "non-closure: one degree of freedom unobserved; report the identifiable combination and an open orthogonal complement, not a fabricated point",
    }


def e6_remainder_equals_noise():
    """b = 0: the remainder is pure noise. False-positive rate and resolvability."""
    n = 64
    reps = 4000
    sigmas = [0.1, 0.3, 1.0, 3.0, 10.0]
    rows = []
    for sigma in sigmas:
        biases = []
        excludes_zero = 0
        for rep in range(reps):
            rng = random.Random(SEED * 557 + int(sigma * 100) + rep)
            x = make_record(0.0, A_TREND, n, sigma, rng)
            b_hat = estimator_remainder(x, t0=0.0)["b_hat"]
            biases.append(b_hat)
            half = Z95 * sigma * math.sqrt(anchor_variance(n, 0.0))
            if abs(b_hat) > half:
                excludes_zero += 1
        rows.append({
            "sigma": sigma,
            "mean_b_hat": mean(biases),
            "std_b_hat": math.sqrt(var_pop(biases)),
            "theory_sigma_eff_times_sqrt_n": sigma * math.sqrt(anchor_variance(n, 0.0)),
            "false_positive_rate_bracket_excludes_zero": excludes_zero / reps,
            "half_width_95": Z95 * sigma * math.sqrt(anchor_variance(n, 0.0)),
        })
    alt = 0.5
    res_rows = []
    for sigma in sigmas:
        half = Z95 * sigma * math.sqrt(anchor_variance(n, 0.0))
        res_rows.append({
            "sigma": sigma,
            "half_width_95": half,
            "alt_offset": alt,
            "resolvable": alt > half,
        })
    return {
        "claim": "With b=0 the remainder carries only noise: ~5% of records still report a nonzero offset, and small offsets are unresolvable until sigma_eff/sqrt(n) falls below the offset.",
        "n": n,
        "reps": reps,
        "rows": rows,
        "resolvability_alt_offset": res_rows,
        "alt_offset": alt,
        "nominal_coverage_of_zero": 1.0 - sum(
            r["false_positive_rate_bracket_excludes_zero"] for r in rows) / len(rows),
    }


def e7_common_mode_noise_structure():
    """A constant common-mode term is removed from the quotient but survives in the level."""
    n, reps, c = 256, 800, 3.0
    b = B_TRUE
    bias_slope, bias_level, cover = [], [], 0
    for rep in range(reps):
        rng = random.Random(SEED * 31 + rep)
        eta = [gauss(rng, SIGMA) for _ in range(n)]
        x = [b + A_TREND * t + eta[t] + c for t in range(n)]
        bias_slope.append(estimator_collapse(x)["slope"] - A_TREND)
        bias_level.append(estimator_remainder(x, t0=0.0)["b_hat"] - b)
        half = Z95 * SIGMA * math.sqrt(anchor_variance(n, 0.0))
        if abs(estimator_remainder(x, t0=0.0)["b_hat"] - b) <= half:
            cover += 1
    return {
        "claim": "A constant common-mode term is removed by differencing (quotient clean) but persists in the remainder mean, biasing the level by c while the iid bracket stays narrow.",
        "n": n,
        "reps": reps,
        "common_mode_c": c,
        "slope_bias_mean": mean(bias_slope),
        "level_bias_mean": mean(bias_level),
        "level_bias_expected": c,
        "nominal_iid_coverage_of_true_b": cover / reps,
        "note": "The extraction is unbiased only under the iid noise model; a structured term omitted from that model is a bias with a floor, not a variance that shrinks with n.",
    }


def main():
    out = {
        "application": {
            "title": "Remainder as information carrier: recovering a buried offset from the division-anchor remainder / quotient-rule numerator",
            "what_it_is": "A simulation prototype of x_t = b + a*t + eta_t decomposed into a quotient (zero-mean part kept by differencing), a remainder (level in ker C), and a kappa anchor datum (scale d, anchor position t0, reference zero). Two extra routes: a division anchor x = q*d + n and a quotient-rule numerator y = (x_i - x_ref)/d. It measures what the remainder recovers about the buried offset b and where identifiability stops.",
            "what_it_is_not": "Simulation only: not a hardware, calibration, or throughput result. The remainder estimator is ordinary OLS with an intercept; the contribution is the representation, the typed anchor/provenance, and the non-closure rules, not a new statistic.",
        },
        "end_user": "Signal/estimator designer or measurement analyst who must recover a buried parameter (additive offset, zero-boundary numerator, or scale) from a differential/increment record carrying signal and noise, and who needs to know when that parameter is identifiable and when to report a bracket or leave it open.",
        "use_cases": [
            {"id": "UC1", "name": "Level/offset lost by differencing",
             "situation": "A record with a constant offset b and a trend; an analyst collapses to increments to kill drift.",
             "what_koppa_does": "Retains the remainder mean(x) as a typed level with anchor kappa, so b is estimable while the quotient still gives the slope.",
             "falsified_if": "Remainder error does not scale as sigma/sqrt(n) with the anchor-position factor, or the collapse error is not exactly |b|."},
            {"id": "UC2", "name": "Division-anchor remainder",
             "situation": "Readings are normalized by a known anchor d; quotient q and remainder n are both available.",
             "what_koppa_does": "Recovers b exactly from (q,n), bounds truncation error at d/2, and reports that n alone gives only b mod d.",
             "falsified_if": "Reconstruction error is not ~0 or truncation error exceeds d/2."},
            {"id": "UC3", "name": "Quotient-rule numerator with a reference",
             "situation": "A ratio of a reading to a reference; the numerator carries the difference of zeros.",
             "what_koppa_does": "Shared zero recovers b; independent zero recovers b - b_ref and reports the bias floor instead of a point.",
             "falsified_if": "Shared-zero bias is not ~0, or independent-zero bias shrinks with n."},
            {"id": "UC4", "name": "Underdetermination / independent zeros",
             "situation": "Two actors with independent zeros observed only through a differential channel.",
             "what_koppa_does": "Reports rank/nullity and the identifiable combination b1-b2, leaving the orthogonal complement open.",
             "falsified_if": "The design matrix has rank 2 with only a differential channel, or shift invariance is not exact."},
        ],
        "baseline": {
            "name": "Collapse/truncate: discard the remainder, fit the quotient only, force the level to 0",
            "why_it_is_correct": "Differencing is the right way to remove drift and is genuinely blind to any constant; forcing the level to 0 is the standard collapse when the level is uninteresting. The baseline is competent at the slope and exactly blind to b, which is the property under test.",
            "what_it_adds": "None by construction: it discards the remainder. A careful full-record OLS with intercept is also reported so the note can separate what the koppa representation adds from what any careful method adds.",
            "not_a_strawman": True,
        },
        "measured": {},
        "demo_path": "python3 n2_prototype.py  (writes N2_measured.json, exit 0). Read measured.E1 for exact invariance of the collapsed quotient to b; E2 for RMSE ~ sigma/sqrt(n) with the anchor-position factor vs exactly |b|; E3 for exact (q,n) recovery, the d/2 truncation bound, the mod-d limit, signed zero and tie-rule edges; E4 for shared vs independent zero bias floors and the structure-mismatch leak; E5 for rank 1/nullity 1 underdetermination; E6 for the b=0 false-positive rate and resolvability; E7 for the common-mode bias floor and nominal coverage collapse.",
        "bottom_line": "In a record where dx carries signal and noise, the retained remainder is a real information carrier for the buried offset: the collapsed baseline is exactly blind to b (quotient invariant to b to machine precision, level error exactly |b|, not shrinking with n), while the remainder estimator recovers b with error scaling as sigma/sqrt(n) times an anchor-position factor. The gain is representational and operational, not a new statistic: the koppa form makes the level a first-class, typed, provenance-tagged quantity with an explicit kappa, and turns the two failure modes (missing anchor, independent zeros) into non-closure (rank/nullity, bias floor, bracket) instead of a fabricated point. Under a constant common-mode term the remainder is biased by that term and the iid bracket collapses to ~0% coverage, so the extraction is only as good as the noise model it is conditioned on.",
        "falsifier": "A measurement where the remainder extraction does NOT recover b, or fabricates it, outside its conditions: (a) a constant/common-mode offset or a structured noise term omitted from the model biases the level by that term while the iid bracket stays narrow (coverage ~0%); (b) independent zeros make the quotient-rule numerator return b - b_ref, an error floor no amount of n removes; (c) with only a differential channel and two actors, any reported point for (b1, b2) is fabricated because the design matrix has rank 1/nullity 1; (d) at b=0 the remainder is pure noise and ~5% of records report a nonzero offset, so one realization is not evidence; (e) a benchmark that tests only b=0 cannot distinguish koppa from the collapse baseline, because the baseline also returns 0 there. A valid positive result requires b != 0, a pinned noise model, a pinned anchor/tie/zero convention, and a bracket that contains the truth.",
    }

    m = {}
    m["setup"] = {
        "model": "x_t = b + a*t + eta_t, eta ~ N(0, sigma^2) iid",
        "decomposition": "quotient q = C x (increments); remainder r = mean(x) in ker C; kappa = (anchor scale d, anchor position t0, reference zero)",
        "C_kernel": "ker C = span{1}; b is annihilated by differencing",
        "extraction": "level at anchor t0: b_hat = r - slope*(t0 - tbar); variance factor 1/n + (t0-tbar)^2/Sxx",
        "seed": SEED,
        "n_default": 256,
        "a_trend": A_TREND,
        "b_true": B_TRUE,
        "sigma": SIGMA,
        "anchor_d": D_ANCHOR,
        "z95": Z95,
        "python": sys.version.split()[0],
        "determinism": "fixed seed, explicit Box-Muller, fixed iteration order, no timestamps or hash-order dependence",
    }
    m["E1_collapse_blindness"] = e1_collapse_blindness()
    m["E2_accuracy_vs_n"] = e2_accuracy_vs_n()
    m["E3_division_anchor"] = e3_division_anchor()
    m["E4_zero_provenance_ratio"] = e4_zero_provenance_ratio()
    m["E5_underdetermination"] = e5_underdetermination()
    m["E6_remainder_equals_noise"] = e6_remainder_equals_noise()
    m["E7_common_mode_noise_structure"] = e7_common_mode_noise_structure()
    m["repro"] = {
        "command": "python3 n2_prototype.py",
        "exit_code_expected": 0,
        "deterministic": True,
        "note": "Same seed and inputs reproduce the JSON byte-for-byte; no timestamps, no RNG-state leakage, no environment-dependent constants.",
    }
    out["measured"] = m

    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "N2_measured.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, sort_keys=False)
        f.write("\n")

    e1, e2 = m["E1_collapse_blindness"], m["E2_accuracy_vs_n"]
    e3, e4 = m["E3_division_anchor"], m["E4_zero_provenance_ratio"]
    e5, e6, e7 = (m["E5_underdetermination"], m["E6_remainder_equals_noise"],
                  m["E7_common_mode_noise_structure"])
    print("N2 remainder-as-information-carrier prototype")
    print(f"  E1 quotient change across b sweep: {e1['quotient_change_max']:.3e}"
          f" | invariant: {e1['quotient_invariant']}"
          f" | collapse error == |b|: {e1['baseline_level_error_is_abs_b']}"
          f" | baseline b_hat constant: {e1['baseline_b_hat_constant']}")
    last = e2["rows"][-1]
    print(f"  E2 n={last['n']}: rmse_collapse={last['rmse_collapse']:.4f}"
          f" rmse_boundary={last['rmse_boundary_offset']:.4f}"
          f" rmse_centroid={last['rmse_centroid_level']:.4f}"
          f" | theory_boundary={last['theory_boundary']:.4f}"
          f" theory_centroid={last['theory_centroid']:.4f}")
    print(f"  E3 max truncation={e3['max_truncation_error']:.3e} (bound {e3['truncation_error_bound_d_over_2']})"
          f" | max reconstruction={e3['max_reconstruction_error']:.3e}"
          f" | mod-d identical n={e3['mod_d_identical_n']} (spread {e3['mod_d_n_spread']:.1e})"
          f" | tie sign flips={e3['tie_remainder_sign_flips']}")
    print(f"  E4 independent b_ref=5 bias={e4['by_b_ref']['independent_zero_b_ref_5']['mean_bias']:.4f}"
          f" (expected {e4['by_b_ref']['independent_zero_b_ref_5']['expected_bias']:.4f})"
          f" | shared bias={e4['by_b_ref']['shared_zero_b_ref_0']['mean_bias']:.4f}"
          f" | n-independent bias persists? {e4['independent_bias_persists_with_n']}")
    print(f"  E5 rank={e5['design']['rank']} nullity={e5['design']['nullity']}"
          f" | shift max change={e5['shift_invariance_max_change']:.3e}"
          f" | with anchor rank={e5['with_absolute_anchor']['rank']}")
    print(f"  E6 b=0 false positive at sigma=1: {e6['rows'][2]['false_positive_rate_bracket_excludes_zero']:.4f}"
          f" | std/theory={e6['rows'][2]['std_b_hat']/e6['rows'][2]['theory_sigma_eff_times_sqrt_n']:.4f}")
    print(f"  E7 level bias={e7['level_bias_mean']:.4f} (expected {e7['level_bias_expected']})"
          f" | iid coverage={e7['nominal_iid_coverage_of_true_b']:.4f}"
          f" | slope bias={e7['slope_bias_mean']:.2e}")
    print(f"  wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())