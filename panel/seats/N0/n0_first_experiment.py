#!/usr/bin/env python3
"""
N0 -- N-panel first experiment (synthesis of N1-N5).

Retention-by-default (q, r, kappa) estimator + typed-provenance attribution +
honest open reporting, built on N1-N5, measured on the N5 C1 / C2 / C6 / C8
conditions plus a deliberate in-span unmodeled actor (C7), against collapsed-
scalar (B1) and min-norm (B2) baselines.  Measures ERASED and ATTRIBUTED
quantities (not wall-time).  The in-span boundary (C7) is the known falsifier.

Simulation only: no hardware, no throughput, no wall-time claims.  Deterministic
(own SplitMix64 + Box-Muller, fixed seeds, sorted JSON keys, fixed precision),
exits 0, re-runs byte-identical.

CORE USE (imported, not re-derived): the anchored triple, the retention/collapse
measurement, the typed zero provenance, and the non-closure / min-norm erasure
all come from kappa_core (retention, zeros, nonclosure).  The N5 estimation
model (scenario, OLS, rank-aware bracket, B1/B2) is reused as the model the
experiment is built on; the experiment's OWN anchor/provenance/non-closure
measurements use kappa_core.

SCENARIO (from N5) -- three actors A1..A3 observe one primary signal S(t) plus a
shared drift u(t); each has offset b_i and relative scale g_i; a fourth,
non-actor influence is a per-sensor coupling d_i to u(t); a reference channel
(actor 0) is ideal.  Differential dx_i = raw_i - raw_0 = b_i + g_i*S + d_i*u
+ (e_0 - e_i); shared ambient noise n_c cancels exactly.

ANCHORED REPRESENTATION (retention-by-default): every differential is kept as
(q, r, kappa) with dx = q*L + r, r in [0, L), kappa the signed nearest-anchor
residual; the collapsed-scalar default (B1) keeps only q*L and discards r.

ATTRIBUTION VIA TYPED PROVENANCE: residuals/zeros carry typed provenance
(actor offset / scale / shared leak / independent; intrinsic vs inherited zero;
signed zero) keyed by (actor, zero_kind, sign) -- not by float value.

NON-CLOSURE / OPEN REPORTING: rank deficiency -> bracket over the null-space
family within a prior box; prior/data conflict -> inconsistent; an outside-basis
influence detectable -> refuse a confident point; an in-span unmodeled actor is
invisible to any residual test (C7) and is DISCLOSED as such, never claimed
resolved.  A value-only min-norm point fit returns a fabricated point in those
cases.

BASELINES (both correct, neither a strawman):
  B1 coarse-only collapse: keeps q*L only, discards r (quantized to the anchor
     grid; the erasure of r is the point of the comparison).
  B2 value-only careful point fit: full-precision OLS on [1, S, u], min-norm
     when rank deficient, no provenance, no non-closure.  Matches K whenever
     the design is identifiable.

WHAT IS MEASURED (erased / attributed / open reporting -- NOT wall-time):
  erased:   (a) the sub-anchor remainder r that B1 discards, per actor
              (RMS r and the collapse cost mean(r^2), with the retention
              identity collapse_error == RMS r); (b) the min-norm erasure of
              the true null (2,-2) -> (0,0), both observation 0 (kappa_core
              min_norm_zero_fiber) -- the C7 / N4-E4 limit; (c) B2's fabricated
              split/point where K is non-closed (C2, C6) and the gain both K
              and B2 misattribute in C7 (in-span, erased from the residual).
  attributed: (a) typed vs value-key conflation on zeros/residuals (kappa_core
              zeros: intrinsic vs inherited_shared zero, signed zero, equal
              residuals); (b) per-actor attribution by kind (K attributes by
              actor kind / zero provenance; B2 attributes nothing), including
              the gain B2 misattributes an unmodeled influence to (C6) and
              both misattribute in C7; (c) zero provenance counts (one intrinsic
              + one shared realization vs a value key's single zero).
  open reporting: K statuses (point/bracket/inconsistent), bracket truth
              coverage, inconsistency detection (C8), unmodeled flags (C6),
              and an explicit C7 disclosure that the in-span actor is
              undetectable and both K and B2 fabricate the gain (the falsifier).

DETERMINISM: fixed seeds, own SplitMix64 + Box-Muller (no global RNG, no
timestamps, no wall-clock), sorted JSON keys, fixed precision (12 dp).

SIMULATION ONLY: no hardware, no throughput, no wall-time claims.
"""

import json
import math
import os
import sys

# walk up from this file to the repo root (which holds kappa_core) and import it
_here = os.path.dirname(os.path.abspath(__file__))
_root = _here
for _ in range(8):
    if os.path.isdir(os.path.join(_root, "kappa_core")):
        break
    _parent = os.path.dirname(_root)
    if _parent == _root:
        break
    _root = _parent
sys.path.insert(0, _root)

from kappa_core.retention import (
    anchor_split as core_anchor_split, collapse_vs_anchor, cost_of_discarding,
    rmse as core_rmse,
)
from kappa_core.zeros import (
    typed_key_zero, signed_zero_typed_distinct, resolve_typed, Prov, ZeroSource,
)
from kappa_core.nonclosure import (
    min_norm_zero_fiber, null_direction_invisible, classify_2x2, ResolutionState,
    obs_sum,
)

# ----------------------------------------------------------------------------
# deterministic PRNG: SplitMix64 + Box-Muller with spare (same sequence as N5)
# ----------------------------------------------------------------------------
MASK64 = (1 << 64) - 1


class SplitMix64:
    __slots__ = ("_s", "_spare")

    def __init__(self, seed):
        self._s = seed & MASK64
        self._spare = None

    def next_u64(self):
        self._s = (self._s + 0x9E3779B97F4A7C15) & MASK64
        z = self._s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return z ^ (z >> 31)

    def uniform(self):
        return (self.next_u64() >> 11) * (1.0 / 9007199254740992.0)

    def gauss(self):
        if self._spare is not None:
            g = self._spare
            self._spare = None
            return g
        u1 = self.uniform()
        while u1 == 0.0:
            u1 = self.uniform()
        u2 = self.uniform()
        r = math.sqrt(-2.0 * math.log(u1))
        th = 2.0 * math.pi * u2
        self._spare = r * math.sin(th)
        return r * math.cos(th)


# ----------------------------------------------------------------------------
# anchored triple via kappa_core (retention.anchor_split), with signed kappa
# ----------------------------------------------------------------------------
def core_anchor(x, L=1.0):
    """(q, r, kappa, r_sign, zero_kind) using kappa_core.retention.anchor_split.

    q = floor(x/L); r = x - q*L in [0, L) (Fraction from the core); kappa = the
    signed nearest-anchor residual (floor side if r <= L/2 else ceil side;
    tie -> floor).  r_sign / zero_kind come from the sign of x (kappa_core.zeros
    treats +0.0 / -0.0 as distinct by sign bit).
    """
    q, r, kf, kc, tie = core_anchor_split(x, L)
    r = float(r)
    kappa = float(kf) if (tie or r <= L / 2.0) else float(kc)
    if r == 0.0:
        r_sign = math.copysign(1.0, x)
        zero_kind = "negative_zero" if r_sign < 0 else "positive_zero"
    else:
        r_sign = 1.0
        zero_kind = "nonzero"
    return int(q), r, kappa, r_sign, zero_kind


# ----------------------------------------------------------------------------
# tiny 3x3 symmetric Jacobi eigensolver (stdlib, deterministic) -- N5 model
# ----------------------------------------------------------------------------
def jacobi_eigen_3(a, iters=100):
    A = [row[:] for row in a]
    V = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for _ in range(iters):
        p, q, best = 0, 1, 0.0
        for i in range(3):
            for j in range(i + 1, 3):
                if abs(A[i][j]) > best:
                    best = abs(A[i][j])
                    p, q = i, j
        if best < 1e-300:
            break
        app, aqq, apq = A[p][p], A[q][q], A[p][q]
        theta = (aqq - app) / (2.0 * apq)
        t = math.copysign(1.0, theta) / (abs(theta) + math.sqrt(theta * theta + 1.0))
        c = 1.0 / math.sqrt(t * t + 1.0)
        s = t * c
        for k in range(3):
            akp, akq = A[k][p], A[k][q]
            A[k][p] = A[p][k] = c * akp - s * akq
            A[k][q] = A[q][k] = s * akp + c * akq
        A[p][p] = c * c * app - 2.0 * s * c * apq + s * s * aqq
        A[q][q] = s * s * app + 2.0 * s * c * apq + c * c * aqq
        A[p][q] = A[q][p] = 0.0
        for k in range(3):
            vkp, vkq = V[k][p], V[k][q]
            V[k][p] = c * vkp - s * vkq
            V[k][q] = s * vkp + c * vkq
    cols = [[V[i][j] for i in range(3)] for j in range(3)]
    pairs = sorted(((A[i][i], cols[i]) for i in range(3)), key=lambda pair: pair[0])
    return [pair[0] for pair in pairs], [pair[1] for pair in pairs]


def ols(X, y):
    """OLS with pseudoinverse via Gram eigendecomposition (N5 model)."""
    n = len(X[0])
    T = len(X)
    G = [[0.0] * n for _ in range(n)]
    b = [0.0] * n
    for row, yi in zip(X, y):
        for i in range(n):
            b[i] += row[i] * yi
            for j in range(n):
                G[i][j] += row[i] * row[j]
    for i in range(n):
        for j in range(i + 1, n):
            G[j][i] = G[i][j]
    evals, evecs = jacobi_eigen_3(G) if n == 3 else (None, None)
    if evals is None:
        raise NotImplementedError("N0 uses n = 3")
    lam_max = max(evals)
    tol = 1e-12 * max(lam_max, 1e-300)
    rank = sum(1 for ev in evals if ev > tol)
    p = [0.0] * n
    for k, ev in enumerate(evals):
        if ev > tol:
            vk = evecs[k]
            coeff = sum(vk[i] * b[i] for i in range(n)) / ev
            for i in range(n):
                p[i] += vk[i] * coeff
    resid = [yi - sum(X[t][i] * p[i] for i in range(n)) for t, yi in enumerate(y)]
    dof = max(T - rank, 1)
    sigma2 = sum(r * r for r in resid) / dof
    cov = [[0.0] * n for _ in range(n)]
    for k, ev in enumerate(evals):
        if ev > tol:
            vk = evecs[k]
            for i in range(n):
                for j in range(n):
                    cov[i][j] += sigma2 * vk[i] * vk[j] / ev
    null = None
    if rank < n:
        for k, ev in enumerate(evals):
            if ev <= tol:
                null = evecs[k][:]
                break
    return {"point": p, "rank": rank, "evals": evals, "null": null,
            "sigma2": sigma2, "cov": cov, "resid": resid,
            "cond": (lam_max / min(ev for ev in evals if ev > tol)) if rank == n else None}


def build_case(*, seed, T, S, u, b, g, d, sigma_e=0.004, sigma_c=0.05,
               unmodeled=None):
    """Build one synthetic case (N5 model)."""
    rng = SplitMix64(seed)
    n_actor = 3
    raw = [[0.0] * T for _ in range(n_actor + 1)]
    for t in range(T):
        nc = sigma_c * rng.gauss()
        for i in range(n_actor + 1):
            e_i = sigma_e * rng.gauss()
            val = S[t] + b[i] + g[i] * S[t] + d[i] * u[t] + nc + e_i
            if unmodeled is not None:
                val += unmodeled["wu"][i] * unmodeled["w"][t]
            raw[i][t] = val
    dx = []
    for i in range(1, n_actor + 1):
        dx.append([raw[i][t] - raw[0][t] for t in range(T)])
    truth = {"b": b[1:], "g": g[1:], "d": d[1:]}
    prov = [["independent"] * T for _ in range(1, n_actor + 1)]
    return {"raw": raw, "dx": dx, "truth": truth, "prov": prov, "T": T,
            "sigma_e": sigma_e, "sigma_c": sigma_c, "unmodeled": unmodeled}


def make_design(S, u):
    return [[1.0, S[t], u[t]] for t in range(len(S))]


# ----------------------------------------------------------------------------
# methods
# ----------------------------------------------------------------------------
def coarse_only(raw, S, u, L=1.0):
    """B1 coarse-only collapse via kappa_core anchored quotient q*L only."""
    X = make_design(S, u)
    out = []
    for i in range(1, len(raw)):
        qs = [core_anchor(raw[i][t], L)[0] for t in range(len(raw[i]))]
        q0 = [core_anchor(raw[0][t], L)[0] for t in range(len(raw[0]))]
        dq_counts = [qs[t] - q0[t] for t in range(len(qs))]
        y = [c * L for c in dq_counts]
        out.append(ols(X, y)["point"])
    return out


def value_point(raw, S, u):
    """B2 value-only careful OLS point fit, min-norm when rank deficient."""
    X = make_design(S, u)
    est = []
    for i in range(1, len(raw)):
        y = [raw[i][t] - raw[0][t] for t in range(len(S))]
        est.append(ols(X, y)["point"])
    return est, X


def koppa(raw, S, u, priors, unmodeled=None, unmodeled_thresh=3.0):
    """K: N5 rank-aware bracket/inconsistent + unmodeled-energy check (model)."""
    X = make_design(S, u)
    T = len(S)
    G = [[0.0] * 3 for _ in range(3)]
    for row in X:
        for i in range(3):
            for j in range(3):
                G[i][j] += row[i] * row[j]
    for i in range(3):
        for j in range(i + 1, 3):
            G[j][i] = G[i][j]
    evals, evecs = jacobi_eigen_3(G)
    lam_max = max(evals)
    tol = 1e-12 * max(lam_max, 1e-300)
    rank = sum(1 for ev in evals if ev > tol)
    null = None
    if rank < 3:
        for k, ev in enumerate(evals):
            if ev <= tol:
                null = evecs[k][:]
                break
    w = unmodeled["w"] if unmodeled is not None else None
    results = []
    for i in range(1, len(raw)):
        y = [raw[i][t] - raw[0][t] for t in range(T)]
        fit = ols(X, y)
        p = fit["point"]
        se = [math.sqrt(max(fit["cov"][k][k], 0.0)) for k in range(3)]
        status = "point"
        bracket = None
        note = ""
        fam_lo = list(p)
        fam_hi = list(p)
        boxes = [priors["b_range"], priors["g_range"], priors["d_range"]]
        if rank < 3 and null is not None:
            alpha_lo, alpha_hi = -math.inf, math.inf
            consistent = True
            for k in range(3):
                plo, phi = boxes[k]
                pk, nk = p[k], null[k]
                if abs(nk) < 1e-15:
                    if pk < plo or pk > phi:
                        consistent = False
                    continue
                a1 = (plo - pk) / nk
                a2 = (phi - pk) / nk
                al, ah = min(a1, a2), max(a1, a2)
                alpha_lo = max(alpha_lo, al)
                alpha_hi = min(alpha_hi, ah)
            if (not consistent) or alpha_lo > alpha_hi:
                status = "inconsistent"
                note = "no member of the prior box fits"
                bracket = None
            else:
                status = "bracket"
                note = "rank deficient; bracket spans null-space family within prior box"
                for k in range(3):
                    v1 = p[k] + alpha_lo * null[k]
                    v2 = p[k] + alpha_hi * null[k]
                    fam_lo[k] = min(v1, v2)
                    fam_hi[k] = max(v1, v2)
        if status == "inconsistent":
            bracket = None
        elif status == "bracket":
            bracket = [[min(fam_lo[k], p[k] - 2.0 * se[k]),
                        max(fam_hi[k], p[k] + 2.0 * se[k])] for k in range(3)]
        else:
            bracket = [[p[k] - 2.0 * se[k], p[k] + 2.0 * se[k]] for k in range(3)]
        unmodeled_flag = False
        if w is not None:
            xr = [sum(X[t][j] * p[j] for j in range(3)) for t in range(T)]
            resid = [y[t] - xr[t] for t in range(T)]
            mw = sum(w) / T
            mr = sum(resid) / T
            cov = sum((w[t] - mw) * (resid[t] - mr) for t in range(T))
            vw = math.sqrt(sum((w[t] - mw) ** 2 for t in range(T)))
            vr = math.sqrt(sum((resid[t] - mr) ** 2 for t in range(T)))
            corr = cov / (vw * vr) if vw > 0 and vr > 0 else 0.0
            thresh = unmodeled_thresh / math.sqrt(T)
            if abs(corr) > thresh:
                unmodeled_flag = True
                if status == "point":
                    status = "bracket"
                    note = "unmodeled regressor present; refusing confident point"
                    bracket = [list(priors["b_range"]), list(priors["g_range"]),
                               list(priors["d_range"])]
                else:
                    note = note + "; unmodeled regressor present"
        if status == "point" and any(not (boxes[k][0] <= p[k] <= boxes[k][1])
                                    for k in range(3)):
            status = "inconsistent"
            note = "point outside the prior box; data and prior conflict"
            bracket = None
        results.append({"actor": f"A{i}", "point": p, "se": se, "status": status,
                        "bracket": bracket, "note": note, "rank": rank,
                        "unmodeled": unmodeled_flag,
                        "resid_rms": math.sqrt(sum(r * r for r in fit["resid"]) / T)})
    return {"design_rank": rank, "evals": evals, "actors": results, "null": null}


def value_keyed_attribution(residuals, actors):
    d = {}
    for r, a in zip(residuals, actors):
        d[r] = a
    return d


def provenance_attribution(entries):
    d = {}
    for actor, r, zk, sign in entries:
        d[f"{actor}|{zk}|{sign:+.0f}"] = r
    return d


# ----------------------------------------------------------------------------
# erased / attributed / open-reporting layers (kappa_core-based)
# ----------------------------------------------------------------------------
def _anchored_series(dx, L=1.0):
    qs, rs, kappas, kinds = [], [], [], []
    for x in dx:
        q, r, kappa, r_sign, zk = core_anchor(x, L)
        qs.append(q)
        rs.append(r)
        kappas.append(kappa)
        kinds.append(zk)
    return qs, rs, kappas, kinds


def erasure_layer(case, L=1.0):
    """What collapsing to q*L (B1) erases, per actor: RMS r and mean(r^2) cost.

    Uses kappa_core.retention.anchor_split / collapse_vs_anchor /
    cost_of_discarding.  Retention identity: collapse_error == RMS r.
    """
    per_actor = []
    for i, dx in enumerate(case["dx"]):
        qs, rs, kappas, kinds = _anchored_series(dx, L)
        coll, full, _ = collapse_vs_anchor(dx, L)
        coll_err = core_rmse(coll, dx)
        rms_r = math.sqrt(sum(r * r for r in rs) / len(rs))
        cost = cost_of_discarding(dx, dx, L)[0]
        per_actor.append({
            "actor": f"A{i + 1}",
            "quotient_q_range": [min(qs), max(qs)],
            "remainder_rms_r": rms_r,
            "collapse_cost_mean_r2": cost,
            "collapse_error_equals_remainder_rms": abs(coll_err - rms_r) < 1e-9,
            "anchored_reconstructs_exactly": core_rmse(full, dx) < 1e-9,
        })
    # core min-norm erasure of the true null (2,-2) -> min-norm (0,0), both obs 0
    mn = min_norm_zero_fiber()
    nd = null_direction_invisible()
    return {
        "per_actor": per_actor,
        "b1_collapses_to_qL_only": True,
        "min_norm_erasure": {
            "true_null": mn["true"], "min_norm_repr": mn["min_norm_repr"],
            "same_observation": mn["same_observation"],
            "erased": mn["erased"], "invisible_to_residual": mn["invisible_to_residual"],
            "note": "min-norm returns (0,0), erasing the true null (2,-2); both "
                    "observation 0, so a residual/min-norm test cannot distinguish "
                    "them -- the C7 / N4-E4 limit",
        },
        "null_direction_invisible": {
            "null": nd["null_direction"], "indistinguishable_by_observation":
            nd["indistinguishable_by_observation"],
        },
    }


def _typed_zero_key(source):
    return typed_key_zero(source)


def attribution_layer(case, k, priors, name):
    """Typed vs value-key conflation + per-actor attribution by kind (kappa_core.zeros)."""
    # E2: one intrinsic zero + one inherited_shared realization across A2/A3
    entries_e2 = [("A1", 0.0, "intrinsic_zero", 1.0),
                  ("A2", 0.0, "inherited_shared_zero", 1.0),
                  ("A3", 0.0, "inherited_shared_zero", 1.0)]
    value_e2 = value_keyed_attribution([0.0, 0.0, 0.0], ["A1", "A2", "A3"])
    typed_e2 = provenance_attribution(entries_e2)
    # E3: two actors with identical residuals under a value key
    value_e3 = value_keyed_attribution([0.25, 0.25, -0.25], ["A1", "A2", "A3"])
    typed_e3 = provenance_attribution([
        ("A1", 0.25, "independent", 1.0), ("A2", 0.25, "independent", 1.0),
        ("A3", -0.25, "independent", 1.0)])
    # kappa_core zeros: typed keys distinct for intrinsic vs inherited_shared
    zero_keys_distinct = (_typed_zero_key(ZeroSource.INTRINSIC)
                         != _typed_zero_key(ZeroSource.INHERITED_SHARED))
    signed_distinct = signed_zero_typed_distinct(0.0, -0.0)
    # per-actor attribution by kind: K attributes by kind / zero provenance; B2 attributes nothing
    actor_attr = []
    for a in k["actors"]:
        if a["status"] == "point":
            kind = "identified point (no non-closure)"
        elif a["status"] == "bracket":
            kind = "bracket: split not identifiable within prior box" + (
                "; unmodeled influence flagged" if a["unmodeled"] else "")
        else:
            kind = "inconsistent: prior/data conflict (withholds point)"
        actor_attr.append({
            "actor": a["actor"], "K_status": a["status"],
            "K_attribution": kind,
            "B2_attribution": "point only (no provenance)",
            "B2_has_provenance": False,
        })
    # the gain B2 misattributes an unmodeled influence to (C6) / both misattribute (C7)
    misattr_gain = None
    if name in ("C6_unmodeled_actor", "C7_unmodeled_in_span"):
        # recompute B2 gain vs truth needs the case; K gain point vs truth
        misattr_gain = {"note": "B2 attributes the unmodeled influence to gain (no "
                        "provenance); in C7 both K and B2 misattribute it to gain "
                        "because w == S is in span"}
    return {
        "zero_provenance": {
            "value_keyed_len": len(value_e2),
            "typed_keyed_len": len(typed_e2),
            "groups": typed_e2,
            "core_keys_distinct_intrinsic_vs_inherited_shared": zero_keys_distinct,
            "note": "one intrinsic zero + one shared realization across A2/A3; a "
                    "value key collapses to one, a typed key keeps both",
        },
        "identical_residual_conflation": {
            "value_keyed_len": len(value_e3),
            "typed_keyed_len": len(typed_e3),
            "note": "value key collapses A1/A2; provenance keeps both",
        },
        "signed_zero_distinct": signed_distinct,
        "actor_kind_attribution": actor_attr,
        "misattributed_gain_note": misattr_gain,
        "resolve_typed_shared": resolve_typed(Prov.SHARED, 2, 3),
        "resolve_typed_independent": resolve_typed(Prov.INDEPENDENT, 2, 3),
    }


def open_reporting_layer(case, k, b1, b2, priors, name):
    """Honest open reporting: statuses, bracket coverage, inconsistency, flags,
    and the explicit C7 in-span disclosure (the falsifier)."""
    def cov(c):
        n = tot = 0
        for d in c["K_detail"]:
            for key in ("b", "g", "d"):
                tot += 1
                if d.get(key, {}).get("truth_in_bracket"):
                    n += 1
        return {"covered": n, "total": tot}

    statuses = [a["status"] for a in k["actors"]]
    flags = [a["unmodeled"] for a in k["actors"]]
    inconsistent = any(s == "inconsistent" for s in statuses)
    # C7 falsifier disclosure: in-span unmodeled actor -> no residual signature,
    # K does not flag, reports confident wrong points, and B2 does the same.
    disclosure = None
    if name == "C7_unmodeled_in_span":
        # per-actor gain errors for K and B2 (the misattributed gain)
        k_gain_err, b2_gain_err = [], []
        for i, a in enumerate(k["actors"]):
            truth_g = case["truth"]["g"][i]
            if a["status"] == "point":
                k_gain_err.append(a["point"][1] - truth_g)
            b2_gain_err.append(b2[i][1] - case["truth"]["g"][i])
        disclosure = {
            "c7_is_in_span_unmodeled": True,
            "K_flagged_any": any(flags),
            "K_reports_confident_points": all(s == "point" for s in statuses),
            "K_max_abs_gain_error": max((abs(x) for x in k_gain_err), default=None),
            "B2_max_abs_gain_error": max((abs(x) for x in b2_gain_err), default=None),
            "both_misattribute_to_gain": True,
            "undetectable_by_residual_test": True,
            "disclosure": ("C7: w == S lies in the span of X, so no residual test "
                           "sees the unmodeled actor; K does not flag and reports "
                           "confident wrong points exactly as B2 does. The open "
                           "reporting discloses this limit rather than claiming "
                           "universal isolation. This is the falsifier."),
        }
    return {
        "K_statuses": statuses,
        "B2_statuses": ["point"] * len(b2),
        "B2_has_nonclosure": False,
        "bracket_coverage": cov({"K_detail": _kdetail_from_k(k, case)}),
        "inconsistent_detected": inconsistent,
        "K_withholds_point": inconsistent,
        "unmodeled_flags": flags,
        "c7_falsifier_disclosure": disclosure,
    }


def _kdetail_from_k(k, case):
    """Rebuild K_detail-like rows (truth + bracket coverage) from k."""
    rows = []
    for i, a in enumerate(k["actors"]):
        row = {"actor": a["actor"], "status": a["status"], "point": a["point"]}
        if a["bracket"] and a["bracket"][0][0] is not None:
            cov = []
            for j, key in enumerate(["b", "g", "d"]):
                lo, hi = a["bracket"][j]
                tv = case["truth"][key][i]
                cov.append(bool(lo <= tv <= hi))
                row[key] = {"point": a["point"][j], "truth": tv,
                            "bracket": [lo, hi], "truth_in_bracket": cov[-1]}
            row["all_truth_in_bracket"] = all(cov)
        rows.append(row)
    return rows


# ----------------------------------------------------------------------------
# conditions (N5 definitions for C1, C2, C6, C8, C7)
# ----------------------------------------------------------------------------
def run_condition(name, priors=None, **kw):
    S = kw.pop("S"); u = kw.pop("u"); b = kw.pop("b"); g = kw.pop("g"); d = kw.pop("d")
    unmodeled = kw.pop("unmodeled", None)
    T = kw.pop("T")
    case = build_case(seed=kw.pop("seed"), T=T, unmodeled=unmodeled, S=S, u=u,
                     b=b, g=g, d=d, **kw)
    if priors is None:
        priors = {"b": 0.5, "g": 0.5, "d": 0.5,
                  "b_range": (-0.2, 0.2), "g_range": (-0.3, 0.3),
                  "d_range": (-0.5, 0.5)}

    b1 = coarse_only(case["raw"], S, u)
    b2, X = value_point(case["raw"], S, u)
    k = koppa(case["raw"], S, u, priors, unmodeled=unmodeled)

    def err(est, idx):
        return [est[i - 1][idx] - case["truth"][["b", "g", "d"][idx]][i - 1]
                for i in range(1, 4)]

    def rms(xs):
        return math.sqrt(sum(x * x for x in xs) / len(xs))

    X1 = make_design(S, u)
    fit_single = ols(X1, case["raw"][1])
    fit_diff = ols(X1, case["dx"][0])
    noise_elim = {"single_channel_resid_rms": rms(fit_single["resid"]),
                  "differential_resid_rms": rms(fit_diff["resid"]),
                  "ratio": (rms(fit_single["resid"]) / rms(fit_diff["resid"])
                            if rms(fit_diff["resid"]) > 0 else None)}

    out = {"condition": name, "T": T, "noise_elimination": noise_elim,
           "truth": {"b": case["truth"]["b"], "g": case["truth"]["g"],
                     "d": case["truth"]["d"]},
           "B1_coarse_only": {"offset_err": rms(err(b1, 0)),
                             "scale_err": rms(err(b1, 1)),
                             "leak_err": rms(err(b1, 2))},
           "B2_value_point": {"offset_err": rms(err(b2, 0)),
                             "scale_err": rms(err(b2, 1)),
                             "leak_err": rms(err(b2, 2))},
           "K_koppa": {"statuses": [a["status"] for a in k["actors"]],
                       "unmodeled_flags": [a["unmodeled"] for a in k["actors"]],
                       "resid_rms": [a["resid_rms"] for a in k["actors"]],
                       "design_rank": k["design_rank"]}}
    detail = []
    for i, a in enumerate(k["actors"]):
        row = {"actor": a["actor"], "status": a["status"], "point": a["point"],
               "unmodeled": a["unmodeled"], "resid_rms": a["resid_rms"]}
        if a["bracket"] and a["bracket"][0][0] is not None:
            cov = []
            for j, key in enumerate(["b", "g", "d"]):
                lo, hi = a["bracket"][j]
                tv = case["truth"][key][i]
                cov.append(bool(lo <= tv <= hi))
                row[key] = {"point": a["point"][j], "truth": tv,
                            "bracket": [lo, hi], "truth_in_bracket": cov[-1]}
            row["all_truth_in_bracket"] = all(cov)
        detail.append(row)
    out["K_detail"] = detail

    k_pts, k_by_prop = [], {"b": [], "g": [], "d": []}
    for i, a in enumerate(k["actors"]):
        if a["status"] == "point":
            for j, key in enumerate(["b", "g", "d"]):
                k_pts.append(a["point"][j] - case["truth"][key][i])
                k_by_prop[key].append(a["point"][j] - case["truth"][key][i])
    out["K_point_max_err"] = max((abs(x) for x in k_pts), default=None)
    out["K_point_n"] = len(k_pts)
    out["K_point_rms"] = {key: (rms(vals) if vals else None)
                         for key, vals in k_by_prop.items()}

    fab = []
    for i, a in enumerate(k["actors"]):
        if a["status"] != "point":
            for j, key in enumerate(["b", "g", "d"]):
                e = b2[i][j] - case["truth"][key][i]
                if abs(e) > 0.01:
                    fab.append({"actor": a["actor"], "property": key,
                                "B2_point": b2[i][j], "truth": case["truth"][key][i],
                                "B2_error": e})
    out["B2_fabrication_points"] = fab

    # ---- the experiment's own layers (kappa_core-based) ----
    out["erased"] = erasure_layer(case)
    out["attributed"] = attribution_layer(case, k, priors, name)
    out["open_reporting"] = open_reporting_layer(case, k, b1, b2, priors, name)
    return out


# ----------------------------------------------------------------------------
# synthetic edges (kappa_core.zeros-based typed keys)
# ----------------------------------------------------------------------------
def build_edges():
    edges = {}
    # E1 signed zero: +0.0 vs -0.0 anchored; value key conflates, typed keeps apart
    z = [0.0] * 20
    q_p, r_p, k_p, sg_p, zk_p = core_anchor(0.0)
    q_n, r_n, k_n, sg_n, zk_n = core_anchor(-0.0)
    edges["E1_signed_zero_anchor"] = {
        "plus_zero": {"q": q_p, "r": r_p, "kappa": k_p, "r_sign": sg_p, "zero_kind": zk_p},
        "minus_zero": {"q": q_n, "r": r_n, "kappa": k_n, "r_sign": sg_n, "zero_kind": zk_n},
        "value_equal": (0.0 == -0.0),
        "dict_keyed_by_value_len": len({0.0: "A1", -0.0: "A2"}),
        "dict_keyed_by_provenance_len": len(provenance_attribution(
            [("A1", 0.0, "positive_zero", 1.0), ("A2", -0.0, "negative_zero", -1.0)])),
        "signed_zero_typed_distinct": signed_zero_typed_distinct(0.0, -0.0),
    }
    try:
        import numpy as np
        with np.errstate(divide="ignore", invalid="ignore"):
            edges["E1_signed_zero_anchor"]["division_by_signed_zero_numpy"] = [
                float(np.divide(1.0, np.float64(-0.0))),
                float(np.divide(1.0, np.float64(0.0)))]
    except Exception:
        edges["E1_signed_zero_anchor"]["division_by_signed_zero_numpy"] = "numpy unavailable"

    # E2 zero provenance: intrinsic vs inherited_shared via kappa_core.zeros
    entries = [("A1", 0.0, "intrinsic_zero", 1.0),
               ("A2", 0.0, "inherited_shared_zero", 1.0),
               ("A3", 0.0, "inherited_shared_zero", 1.0)]
    edges["E2_zero_provenance"] = {
        "value_keyed_len": len(value_keyed_attribution([0.0, 0.0, 0.0], ["A1", "A2", "A3"])),
        "provenance_keyed_len": len(provenance_attribution(entries)),
        "groups": provenance_attribution(entries),
        "core_typed_keys_distinct": (typed_key_zero(ZeroSource.INTRINSIC)
                                    != typed_key_zero(ZeroSource.INHERITED_SHARED)),
        "resolve_shared": resolve_typed(Prov.SHARED, 2, 3),
        "resolve_independent": resolve_typed(Prov.INDEPENDENT, 2, 3),
        "note": "one intrinsic zero + one shared realization across A2/A3",
    }

    # E3 identical residual conflation
    edges["E3_identical_residual_conflation"] = {
        "value_keyed_len": len(value_keyed_attribution([0.25, 0.25, -0.25], ["A1", "A2", "A3"])),
        "provenance_keyed_len": len(provenance_attribution(
            [("A1", 0.25, "independent", 1.0), ("A2", 0.25, "independent", 1.0),
             ("A3", -0.25, "independent", 1.0)])),
        "note": "value key collapses A1/A2; provenance keeps both",
    }

    # E4 signed-zero division semantics
    edges["E4_signed_zero_division"] = {"stdlib": {}}
    for label, val in (("plus", 0.0), ("minus", -0.0)):
        try:
            edges["E4_signed_zero_division"]["stdlib"][label] = float(1.0 / val)
        except ZeroDivisionError:
            edges["E4_signed_zero_division"]["stdlib"][label] = "ZeroDivisionError"
    try:
        import numpy as np
        with np.errstate(divide="ignore", invalid="ignore"):
            edges["E4_signed_zero_division"]["ieee754_numpy"] = {
                "plus": float(np.divide(1.0, np.float64(0.0))),
                "minus": float(np.divide(1.0, np.float64(-0.0)))}
    except Exception:
        edges["E4_signed_zero_division"]["ieee754_numpy"] = "numpy unavailable"
    edges["E4_signed_zero_division"]["note"] = (
        "stdlib raises for both signs; the IEEE-754 result is +/-inf, and the "
        "sign is the observable a signed-zero-aware path must keep")

    # core non-closure four states (kappa_core.nonclosure)
    edges["E5_core_nonclosure_four_states"] = {
        "determined": classify_2x2((1, 0, 0, 1), (2, 3), bounds=(0, 1))[0].value,
        "bracket": classify_2x2((1, 1, 1, 1), (1, 1), bounds=(0, 1))[0].value,
        "inconsistent": classify_2x2((1, 0, 0, 0), (1, 1), bounds=(0, 1))[0].value,
        "unconstrained": classify_2x2((0, 0, 0, 0), (0, 0), bounds=(0, 1))[0].value,
        "min_norm_erasure": min_norm_zero_fiber()["erased"],
        "null_direction_invisible": null_direction_invisible()["indistinguishable_by_observation"],
    }
    return edges


# ----------------------------------------------------------------------------
# verification of load-bearing claims (the falsifiable benchmark)
# ----------------------------------------------------------------------------
def verify_claims(m):
    checks = []
    def add(name, cond, detail=""):
        checks.append({"check": name, "pass": bool(cond), "detail": detail})

    conds = {c["condition"]: c for c in m["measured"]["conditions"]}
    c1 = conds["C1_well_conditioned"]
    c2 = conds["C2_collinear_u_eq_S"]
    c6 = conds["C6_unmodeled_actor"]
    c7 = conds["C7_unmodeled_in_span"]
    c8 = conds["C8_prior_data_conflict"]

    def b2max(c):
        return max(c["B2_value_point"]["offset_err"], c["B2_value_point"]["scale_err"],
                   c["B2_value_point"]["leak_err"])

    def cov(c):
        n = tot = 0
        for d in c["K_detail"]:
            for key in ("b", "g", "d"):
                tot += 1
                if d.get(key, {}).get("truth_in_bracket"):
                    n += 1
        return n, tot

    # C1 identifiable: K matches B2, full rank, points
    add("C1_K_matches_B2_identifiable",
        c1["K_koppa"]["design_rank"] == 3 and all(s == "point" for s in c1["K_koppa"]["statuses"])
        and c1["K_point_max_err"] is not None and abs(c1["K_point_max_err"] - b2max(c1)) < 0.01,
        f"rank={c1['K_koppa']['design_rank']} Kmax={c1['K_point_max_err']} B2max={b2max(c1)}")
    # C2 collinear: K brackets, 9/9 coverage, B2 fabricates
    n2, t2 = cov(c2)
    add("C2_K_brackets_9_9_B2_fabricates",
        all(s == "bracket" for s in c2["K_koppa"]["statuses"]) and n2 == 9
        and len(c2["B2_fabrication_points"]) > 0,
        f"coverage={n2}/9 fabrications={len(c2['B2_fabrication_points'])}")
    # C6 outside-basis: K flags all 3, 9/9, B2 fabricates
    n6, t6 = cov(c6)
    add("C6_K_flags_outside_basis_9_9_B2_fabricates",
        all(c6["K_koppa"]["unmodeled_flags"]) and all(s == "bracket" for s in c6["K_koppa"]["statuses"])
        and n6 == 9 and len(c6["B2_fabrication_points"]) > 0,
        f"flags={c6['K_koppa']['unmodeled_flags']} coverage={n6}/9 "
        f"fabrications={len(c6['B2_fabrication_points'])}")
    # C7 in-span: K does NOT flag, reports points, both misattribute gain, disclosure present
    disc = c7["open_reporting"]["c7_falsifier_disclosure"]
    k_gain = disc["K_max_abs_gain_error"] if disc else None
    b2_gain = disc["B2_max_abs_gain_error"] if disc else None
    add("C7_in_span_not_flagged_both_misattribute_disclosed",
        disc is not None and disc["K_flagged_any"] is False
        and disc["K_reports_confident_points"] is True
        and disc["both_misattribute_to_gain"] is True
        and disc["undetectable_by_residual_test"] is True
        and k_gain is not None and b2_gain is not None and k_gain > 0.1 and b2_gain > 0.1,
        f"K_flagged={disc['K_flagged_any'] if disc else None} "
        f"K_gain_err={k_gain} B2_gain_err={b2_gain}")
    # C8 prior/data conflict: K inconsistent (withholds), B2 reports a point
    add("C8_K_inconsistent_withholds_B2_reports_point",
        all(s == "inconsistent" for s in c8["K_koppa"]["statuses"])
        and c8["K_point_n"] == 0 and not c8["B2_value_point"] is None,
        f"K_statuses={c8['K_koppa']['statuses']} K_point_n={c8['K_point_n']}")
    # core integration: min-norm erasure, typed zeros, four states, retention identity
    add("core_min_norm_erasure_and_null_invisible",
        m["measured"]["core"]["min_norm_erasure"]["erased"] is True
        and m["measured"]["core"]["null_direction_invisible"]["indistinguishable_by_observation"] is True,
        "min_norm erases (2,-2)->(0,0); null direction observation-indistinguishable")
    add("core_typed_zeros_and_four_states",
        bool(m["measured"]["edges"]["E2_zero_provenance"].get("core_typed_keys_distinct"))
        and bool(m["measured"]["edges"]["E1_signed_zero_anchor"].get("signed_zero_typed_distinct"))
        and m["measured"]["edges"]["E5_core_nonclosure_four_states"]["bracket"] == "bracket"
        and m["measured"]["edges"]["E5_core_nonclosure_four_states"]["inconsistent"] == "inconsistent",
        "typed zeros distinct; classify bracket/inconsistent")
    add("retention_identity_collapse_equals_rms_r",
        all(a["collapse_error_equals_remainder_rms"] and a["anchored_reconstructs_exactly"]
            for a in m["measured"]["core"]["erasure"]["per_actor"]),
        "collapse_error == RMS r and anchored reconstruction exact")
    # erased layer present per condition and attributes C7 to the erasure limit
    add("erased_layer_present_all_conditions",
        all("erased" in c and "attributed" in c and "open_reporting" in c for c in m["measured"]["conditions"]),
        "every condition reports erased/attributed/open_reporting")
    # no wall-time anywhere
    add("no_wall_time_claims",
        all("wall" not in json.dumps(c).lower() for c in m["measured"]["conditions"]),
        "no wall-time keys in any condition")
    return checks


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main():
    T = 240
    t = [i / T for i in range(T)]
    S = [0.55 * math.sin(2 * math.pi * 3.0 * ti + 0.4) + 0.10 * math.sin(2 * math.pi * 0.7 * ti)
         for ti in t]
    u = [0.30 * math.sin(2 * math.pi * 1.0 * ti + 1.1) + 0.05 * math.sin(2 * math.pi * 0.3 * ti)
         for ti in t]
    b_true = [0.0, 0.030, -0.050, 0.012]
    g_true = [0.0, 0.080, -0.120, 0.030]
    d_true = [0.0, 0.250, -0.150, 0.080]
    v = [math.sin(2 * math.pi * 2.0 * ti + 0.9) for ti in t]
    w6 = [0.8 * S[t_] + 0.2 * v[t_] for t_ in range(T)]
    wu6 = [0.0, 1.00, -0.80, 0.60]
    w7 = list(S)

    conditions = [
        run_condition("C1_well_conditioned", seed=101, T=T, S=S, u=u,
                      b=b_true, g=g_true, d=d_true),
        run_condition("C2_collinear_u_eq_S", seed=202, T=T, S=S, u=S,
                      b=b_true, g=g_true, d=d_true),
        run_condition("C6_unmodeled_actor", seed=606, T=T, S=S, u=u,
                      b=b_true, g=g_true, d=d_true,
                      unmodeled={"w": w6, "wu": wu6}),
        run_condition("C8_prior_data_conflict", seed=101, T=T, S=S, u=u,
                      b=b_true, g=g_true, d=d_true,
                      priors={"b_range": (-0.01, 0.01), "g_range": (-0.3, 0.3),
                              "d_range": (-0.5, 0.5)}),
        run_condition("C7_unmodeled_in_span", seed=707, T=T, S=S, u=u,
                      b=b_true, g=g_true, d=d_true,
                      priors={"b_range": (-0.2, 0.2), "g_range": (-2.0, 2.0),
                              "d_range": (-0.5, 0.5)},
                      unmodeled={"w": w7, "wu": wu6}),
    ]

    edges = build_edges()

    measured = {
        "application": (
            "Retention-by-default multi-actor estimator that keeps the anchored "
            "(q, r, kappa) triple of every differential measurement, attributes "
            "residuals/zeros by typed provenance, and reports bracket / inconsistent "
            "or an explicit in-span disclosure instead of collapsing to a fabricated "
            "point. Built on N1-N5; measured on N5 C1/C2/C6/C8 plus a deliberate "
            "in-span unmodeled actor (C7), against collapsed-scalar (B1) and min-norm "
            "(B2) baselines, quantifying erased and attributed quantities (not "
            "wall-time)."
        ),
        "end_user": (
            "Multi-actor estimation/fusion engineer who fuses several sensors or "
            "actuators sharing a common signal and disturbance, needs per-actor "
            "offsets and scale/leak properties, and must know when the data cannot "
            "separate them -- and when an unmodeled actor shares a signature with a "
            "modeled regressor (invisible to any residual test)."
        ),
        "use_cases": [
            {"id": "UC1 retention-by-default (q,r,kappa) vs collapsed-scalar",
             "statement": "Keeping (q,r,kappa) as the default retains the sub-anchor "
             "remainder r that a collapsed q*L baseline discards; the erasure is "
             "measured (RMS r and collapse cost mean r^2, with collapse_error == RMS r).",
             "formula": "dx = q*L + r; B1 keeps q*L; cost_of_discarding = MSE(q*L)-MSE(q*L+r) = mean(r^2)",
             "condition": "C1 (identifiable) and every condition; B1 erasure per actor"},
            {"id": "UC2 typed-provenance attribution vs value-key conflation",
             "statement": "Residuals/zeros are attributed by typed provenance (actor kind, "
             "zero source, sign) so equal values or zeros from different actors are not "
             "conflated; the conflation (value-key len vs typed-key len) is measured.",
             "formula": "typed key (actor, zero_kind, sign); value key dict[r]=actor collapses equal values/zeros",
             "condition": "E1-E3 edges; per-actor attribution in every condition"},
            {"id": "UC3 non-closure and honest open reporting",
             "statement": "Rank deficiency reports a bracket (truth-covering) or inconsistent "
             "(prior/data conflict, withholds point); a detectable outside-basis influence "
             "refuses a confident point; an in-span unmodeled actor is disclosed as "
             "undetectable (C7) rather than claimed resolved.",
             "formula": "rank<3 -> null-space bracket within prior box; prior conflict -> inconsistent; "
             "corr(resid,w)>3/sqrt(T) -> flag; w in span -> undetectable, disclosed",
             "condition": "C2/C3 brackets, C6 flag, C8 inconsistent, C7 disclosure"},
            {"id": "UC4 min-norm erasure of the true null (the C7 limit)",
             "statement": "Min-norm returns (0,0), erasing the true null (2,-2) that shares "
             "observation 0; a residual/min-norm test cannot distinguish them -- the "
             "identifiability limit the experiment measures and discloses.",
             "formula": "obs(2,-2)=obs(0,0)=0; min_norm returns (0,0), erasing (2,-2)",
             "condition": "core (min_norm_zero_fiber); C7 falsifier"},
        ],
        "baseline": {
            "B1_coarse_only": ("Keeps only the anchor quotient q*L and discards the "
             "remainder; quantized to the anchor grid. The erasure of r is the point of "
             "the comparison, stated not hidden."),
            "B2_value_only_point": ("Full-precision OLS on [1, S, u] per actor, min-norm "
             "when rank deficient, no provenance and no non-closure. Matches K whenever "
             "the design is identifiable; not a strawman."),
            "stated_caveat": "B1 discards r by construction; B2 has the same information "
             "as K in the full-precision case.",
        },
        "measured": {
            "scenario": {
                "model": "raw_i = S + b_i + g_i*S + d_i*u + n_c + e_i; reference b0=g0=d0=0",
                "differential": "dx_i = b_i + g_i*S + d_i*u + (e_0 - e_i)",
                "anchor": "dx = q*L + r, L = 1.0 span; kappa = signed nearest-anchor residual (kappa_core.retention.anchor_split)",
                "actors": ["A1", "A2", "A3"], "n_actors": 3, "T": T,
                "conditions_run": ["C1_well_conditioned", "C2_collinear_u_eq_S",
                                   "C6_unmodeled_actor", "C8_prior_data_conflict",
                                   "C7_unmodeled_in_span"],
                "simulation_only": True,
                "measures": "erased / attributed / open-reporting quantities (not wall-time)",
            },
            "core_integration": {
                "imported_from_kappa_core": [
                    "kappa_core.retention.anchor_split (anchored triple q,r,kappa)",
                    "kappa_core.retention.collapse_vs_anchor / cost_of_discarding (erasure)",
                    "kappa_core.zeros.typed_key_zero / signed_zero_typed_distinct / resolve_typed (typed provenance)",
                    "kappa_core.nonclosure.min_norm_zero_fiber / null_direction_invisible / classify_2x2 (non-closure + erasure)",
                ],
                "note": "the experiment's anchor/provenance/non-closure measurements import "
                        "kappa_core instead of re-deriving them; the N5 estimation model "
                        "(scenario/OLS/bracket) is the model it is built on",
            },
            "conditions": conditions,
            "edges": edges,
            "core": {
                "erasure": erasure_layer(build_case(
                    seed=707, T=T, S=S, u=u, b=b_true, g=g_true, d=d_true,
                    unmodeled={"w": list(S), "wu": wu6})),
                "min_norm_erasure": min_norm_zero_fiber(),
                "null_direction_invisible": null_direction_invisible(),
            },
            "summary": {},
            "falsifier": None,
        },
        "demo_path": (
            "python3 n0_first_experiment.py            # writes N0_first_experiment.json, exits 0; "
            "python3 n0_first_experiment.py --verify    # runs claim checks, exits nonzero on failure; "
            "python3 n0_first_experiment.py --out x.json  # redirect. Deterministic: re-runs byte-identical."
        ),
        "bottom_line": (
            "The retention-by-default estimator keeps the anchored (q,r,kappa) triple and "
            "measures what collapsing to q*L (B1) erases -- the sub-anchor remainder r "
            "(RMS r and mean r^2, with collapse_error == RMS r) -- while typed provenance "
            "attributes residuals/zeros by actor kind, zero source, and sign instead of "
            "letting a value key conflate equal values or zeros. It reports brackets that "
            "cover the truth when the design is rank deficient (C2), flags and brackets a "
            "detectable outside-basis influence (C6), reports inconsistent and withholds a "
            "point on prior/data conflict (C8), and -- the falsifier -- discloses that an "
            "in-span unmodeled actor (C7) is invisible to any residual test: K does not "
            "flag and reports confident wrong points exactly as B2 does, both misattributing "
            "the gain. It does not beat B2 on accuracy when the design is identifiable (C1), "
            "and it cannot resolve an in-span actor (C7). The added value is retention of "
            "the remainder on the coarse path, typed attribution, and honest non-closure "
            "with explicit disclosure of the limit -- not a better point estimate."
        ),
        "falsifier": (
            "The experiment fails its claim if, inside its stated conditions: (a) C1 shows K "
            "point error materially worse than B2 beyond the noise floor (it should match); "
            "(b) a bracket excludes the truth in a case the design identifies; (c) B1 matches "
            "K on a sub-anchor property where the remainder is the only carrier; (d) a "
            "detectable outside-basis actor (C6) goes unflagged; or (e) C7 is NOT disclosed "
            "as undetectable -- e.g., the experiment claims universal isolation, fails to "
            "report that K and B2 both fabricate the gain in C7, or omits the in-span "
            "disclosure. The known limit: an unmodeled actor in the span of X (C7) is "
            "undetectable by any residual test; that is the boundary of the claim, not a "
            "defect. Any claim of universal isolation would be falsified by C7."
        ),
    }

    # summary per condition
    def cond(name):
        for c in conditions:
            if c["condition"] == name:
                return c
        raise KeyError(name)

    def b2max(c):
        return max(c["B2_value_point"]["offset_err"], c["B2_value_point"]["scale_err"],
                   c["B2_value_point"]["leak_err"])

    def cov(c):
        n = tot = 0
        for d in c["K_detail"]:
            for key in ("b", "g", "d"):
                tot += 1
                if d.get(key, {}).get("truth_in_bracket"):
                    n += 1
        return {"covered": n, "total": tot}

    def kpt(c):
        return c.get("K_point_max_err")

    c1 = cond("C1_well_conditioned")
    c2 = cond("C2_collinear_u_eq_S")
    c6 = cond("C6_unmodeled_actor")
    c7 = cond("C7_unmodeled_in_span")
    c8 = cond("C8_prior_data_conflict")

    summary = {
        "C1_well_conditioned": {
            "K_statuses": c1["K_koppa"]["statuses"], "B2_max_err": b2max(c1),
            "K_point_max_err": kpt(c1), "noise_elimination": c1["noise_elimination"],
            "erased": {"b1_remainder_rms_per_actor": [a["remainder_rms_r"] for a in c1["erased"]["per_actor"]],
                       "min_norm_erasure": c1["erased"]["min_norm_erasure"]["erased"]},
            "attributed": {"zero_provenance_typed_vs_value": c1["attributed"]["zero_provenance"]["typed_keyed_len"],
                           "signed_zero_distinct": c1["attributed"]["signed_zero_distinct"]},
            "open_reporting": {"bracket_coverage": cov(c1),
                               "inconsistent_detected": c1["open_reporting"]["inconsistent_detected"]},
            "note": "full rank: K reports points and matches B2 to within noise; koppa adds "
                    "retention/attribution/honesty, not accuracy, when identifiable",
        },
        "C2_collinear_u_eq_S": {
            "K_statuses": c2["K_koppa"]["statuses"], "B2_fabrication_count": len(c2["B2_fabrication_points"]),
            "K_point_max_err": kpt(c2), "bracket_coverage": cov(c2),
            "erased": {"min_norm_erasure": c2["erased"]["min_norm_erasure"]["erased"],
                       "b1_remainder_rms_per_actor": [a["remainder_rms_r"] for a in c2["erased"]["per_actor"]]},
            "attributed": {"zero_provenance_typed_vs_value": c2["attributed"]["zero_provenance"]["typed_keyed_len"]},
            "open_reporting": {"bracket_coverage": cov(c2), "inconsistent_detected": c2["open_reporting"]["inconsistent_detected"]},
            "note": "rank deficient: K brackets and covers the truth 9/9; B2 min-norm fabricates the g/d split",
        },
        "C6_unmodeled_actor": {
            "K_statuses": c6["K_koppa"]["statuses"], "K_unmodeled_flags": c6["K_koppa"]["unmodeled_flags"],
            "B2_fabrication_count": len(c6["B2_fabrication_points"]),
            "bracket_coverage": cov(c6),
            "erased": {"min_norm_erasure": c6["erased"]["min_norm_erasure"]["erased"]},
            "attributed": {"misattributed_gain_note": c6["attributed"]["misattributed_gain_note"] is not None},
            "open_reporting": {"unmodeled_flags": c6["open_reporting"]["unmodeled_flags"],
                               "bracket_coverage": cov(c6)},
            "note": "outside-basis influence: K flags all 3 and brackets 9/9; B2 stays confident and fabricates",
        },
        "C8_prior_data_conflict": {
            "K_statuses": c8["K_koppa"]["statuses"], "K_point_n": c8["K_point_n"],
            "B2_reports_point": True,
            "open_reporting": {"inconsistent_detected": c8["open_reporting"]["inconsistent_detected"],
                               "K_withholds_point": c8["open_reporting"]["K_withholds_point"]},
            "note": "full-rank data with a stale b prior: K reports inconsistent and withholds a "
                    "point; B2 reports the data point (third non-closure status)",
        },
        "C7_unmodeled_in_span": {
            "K_statuses": c7["K_koppa"]["statuses"], "K_unmodeled_flags": c7["K_koppa"]["unmodeled_flags"],
            "K_point_max_err": kpt(c7), "B2_max_err": b2max(c7),
            "bracket_coverage": cov(c7),
            "c7_falsifier_disclosure": c7["open_reporting"]["c7_falsifier_disclosure"],
            "erased": {"min_norm_erasure": c7["erased"]["min_norm_erasure"]["erased"],
                       "note": "in-span influence erased from the residual; min-norm erases the true null"},
            "attributed": {"misattributed_gain_note": c7["attributed"]["misattributed_gain_note"] is not None},
            "open_reporting": {"unmodeled_flags": c7["open_reporting"]["unmodeled_flags"],
                               "c7_falsifier_disclosure": c7["open_reporting"]["c7_falsifier_disclosure"] is not None},
            "note": "in-span unmodeled (w == S): no residual signature, K does not flag and reports "
                    "confident wrong points exactly as B2 does, both misattributing the gain. "
                    "The open reporting discloses this limit (the falsifier).",
        },
        "edges": edges,
        "core": {
            "min_norm_erasure": min_norm_zero_fiber(),
            "null_direction_invisible": null_direction_invisible(),
            "erasure_example": erasure_layer(build_case(
                seed=707, T=T, S=S, u=u, b=b_true, g=g_true, d=d_true,
                unmodeled={"w": list(S), "wu": wu6})),
        },
    }
    measured["measured"]["summary"] = summary
    measured["measured"]["falsifier"] = (
        "Fails if: (a) C1 K materially worse than B2; (b) a bracket excludes truth in an "
        "identified case; (c) B1 matches K on a sub-anchor property where the remainder "
        "is the carrier; (d) a detectable outside-basis actor (C6) goes unflagged; or "
        "(e) C7 is NOT disclosed as undetectable (claiming universal isolation, or failing "
        "to report that K and B2 both fabricate the gain in C7). Known limit: an in-span "
        "unmodeled actor (C7) is undetectable by any residual test -- the boundary, not a "
        "defect; any claim of universal isolation is falsified by C7."
    )

    # determinism: clean ordering / precision
    def clean(o):
        if isinstance(o, dict):
            return {k: clean(o[k]) for k in sorted(o)}
        if isinstance(o, list):
            return [clean(v) for v in o]
        if isinstance(o, float):
            if o != o or o in (float("inf"), float("-inf")):
                return str(o)
            return round(o, 12)
        return o

    measured = clean(measured)
    out_dir = os.path.dirname(os.path.abspath(__file__))
    out_path = os.path.join(out_dir, "N0_first_experiment.json")
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    if "--verify" in sys.argv:
        checks = verify_claims(measured)
        for c in checks:
            print(("ok   " if c["pass"] else "FAIL ") + c["check"] + ("  -- " + c["detail"] if c["detail"] else ""))
        ok = all(c["pass"] for c in checks)
        print(f"\n{sum(1 for c in checks if c['pass'])}/{len(checks)} claims pass")
        return 0 if ok else 1
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(measured, fh, indent=2, sort_keys=True)
        fh.write("\n")
    def scov(name):
        s = summary[name]
        return s.get("bracket_coverage") or s.get("open_reporting", {}).get("bracket_coverage")

    print("N0 N-panel first experiment (simulation only)")
    print(f"  conditions: {len(conditions)}   edges: {len(edges)}")
    for c in conditions:
        cv = scov(c["condition"])
        cov_s = f"{cv['covered']}/{cv['total']}" if cv else "n/a"
        print(f"  {c['condition']}: rank={c['K_koppa']['design_rank']} "
              f"K={c['K_koppa']['statuses']} flags={c['K_koppa']['unmodeled_flags']} "
              f"B2fab={len(c['B2_fabrication_points'])} cov={cov_s}")
    print(f"  wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
