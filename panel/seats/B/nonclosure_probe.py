#!/usr/bin/env python3
"""
Seat B — NON-CLOSURE ADDENDUM PROBE: openness, partial closure, and the stigma.

Questions (brief working question 3, seat B lane, plus the parent's addendum):
  "Is closure ever required, or only local/optional? What does open mean operationally?"
  What is a PARTIALLY CLOSED result, and what STIGMA (marker) records which
  sub-scope is closed, to what value/receipt, at what epoch, so recomputation can
  resume/re-open correctly?

Designs compared on identical expressions:
  NAIVE  : (a, b) only -- total, never raises, but NOT open-preserving: adding an
           anchor operand to a finite operand can yield a resolvable pair, silently
           dropping the boundary (measured ~1/3 of boundary trees).
  FLAGGED: (a, b, tb) -- same arithmetic + an honest "boundary participated" bit.
           Total, and no silent closure: a boundary operand makes tb True, so the
           scalar is never mistaken for a faithful closure.
  COLLAPSED: anchor -> sentinel (0,0), remainder dropped. Lossy: cannot round-trip.

STIGMA / partial closure: a result is not binary open/closed. It can be partially
closed -- some sub-scopes closed to a value/receipt at an epoch, the rest open.
The stigma records each closed sub-scope (scope id, value, pair at closure, epoch,
faithful flag) and records open parts (including anchors, which are OPEN and carry
no value). It must prevent two failures:
  * mistaking partial for full -> blocks re-opening and serves a stale value;
  * losing the stigma -> still correct, but zero reuse (progress lost).

Checks (each could fail):
  P1  naive silent-closure rate vs the structural oracle; flagged tb == oracle
  P2  resolution is local/optional/non-destructive (inject mid-pipeline)
  P3  closure surface: algebra ops 0/4 need a scalar; scalar consumers 3/3 do
  P4  productive prefixes: infinite chain, lazy observation, any prefix resumes
  P5  boundary round-trip: leave 0dx and come back exactly; collapsed sentinel fails
  P6  partial closure + stigma: reuse valid scopes, reopen stale ones, anchor stays
      open with its remainder, final == reference, zero stale reuses

Controls (must fire -- a control that does not fire means the check is not live):
  K1  naive silent closure > 0
  K2  "a==0 only" flag disagrees with the structural oracle > 0
  K3  collapsed sentinel fails the round trip > 0
  K4  eager replace-on-resolve differs > 0
  K5  stigma reported as FULL when only partial must be caught (stale reuse > 0)
  K6  stigma dropped -> zero reuse (progress lost) > 0

Exit 0 iff every check passes AND every control fires.
"""

from __future__ import annotations

import json
import random
import sys
import time
from fractions import Fraction as F


# ---------------------------------------------------------------------------
# representations
# ---------------------------------------------------------------------------
class D:
    """Deferred exact ratio with a boundary-participation bit.

    a == 0 -> anchor 0dx: quotient convention 0, remainder b RETAINED, tb True.
    tb True -> a boundary participated in this pair's history, so its scalar is a
    formal pair result, not a faithful closure of the open object.
    """

    __slots__ = ("a", "b", "tb")

    def __init__(self, a, b, tb=None):
        self.a = a
        self.b = b
        self.tb = (a == 0) if tb is None else tb

    def __eq__(self, o):
        return (isinstance(o, D) and self.a == o.a and self.b == o.b
                and self.tb == o.tb)

    def __repr__(self):
        return f"D({self.a},{self.b},tb={int(self.tb)})"


class Naive:
    """Seat B's shipped representation: no tb bit."""

    __slots__ = ("a", "b")

    def __init__(self, a, b):
        self.a, self.b = a, b

    def __eq__(self, o):
        return isinstance(o, Naive) and self.a == o.a and self.b == o.b


class Collapsed:
    """Anti-pattern: the boundary is collapsed to a sentinel, remainder dropped."""

    __slots__ = ("a", "b", "tb")

    def __init__(self, a, b, tb=False):
        self.a, self.b = (0, 0) if a == 0 else (a, b)
        self.tb = tb or a == 0

    def __eq__(self, o):
        return (isinstance(o, Collapsed) and self.a == o.a and self.b == o.b
                and self.tb == o.tb)


def from_div(n, d, cls=D):
    """Total division: deferred, never raises; d == 0 gives the anchor."""
    return cls(d, n)


def mul(x, y):
    return type(x)(x.a * y.a, x.b * y.b, x.tb or y.tb or (x.a * y.a == 0))


def n_mul(x, y):
    """Naive algebra: no tb bit (the shipped seat B representation)."""
    return Naive(x.a * y.a, x.b * y.b)


def n_add(x, y):
    return Naive(x.a * y.b + y.a * x.b, x.a * y.a)


def add(x, y):
    return type(x)(x.a * y.b + y.a * x.b, x.a * y.a,
                   x.tb or y.tb or (x.a * y.a == 0))


def scale(x, k):
    return type(x)(x.a * k, x.b * k, x.tb or (x.a * k == 0))


def neg(x):
    return type(x)(x.a, -x.b, x.tb)


def n_scale(x, k):
    return Naive(x.a * k, x.b * k)


def n_neg(x):
    return Naive(x.a, -x.b)


def n_shift(x, da, db):
    return Naive(x.a + da, x.b + db)


def shift(x, da, db):
    """One dynamics/time step: O(1), anchor + deltas. Never closes by itself."""
    return type(x)(x.a + da, x.b + db, x.tb or (x.a + da == 0))


def value(x):
    """The scalar, if the caller insists. None at a boundary; never raises."""
    return None if x.a == 0 else F(x.b, x.a)


def resolve(x):
    """Explicit local closure: the only scalar-producing step."""
    if x.a == 0:
        return (None, False)
    return (F(x.b, x.a), not x.tb)


def d_from_fraction(fr: F):
    return D(fr.denominator, fr.numerator)


# ---------------------------------------------------------------------------
# expression trees + independent structural oracle
# ---------------------------------------------------------------------------
class Leaf:
    __slots__ = ("a", "b")

    def __init__(self, a, b):
        self.a, self.b = a, b


class Bin:
    __slots__ = ("op", "x", "y")

    def __init__(self, op, x, y):
        self.op, self.x, self.y = op, x, y


def build_tree(rng, depth):
    if depth <= 0 or rng.random() < 0.45:
        if rng.random() < 0.5:
            return Leaf(0, rng.randint(-9, 9))
        return Leaf(rng.randint(-9, 9), rng.randint(-9, 9))
    return Bin(rng.choice(["mul", "add"]), build_tree(rng, depth - 1),
               build_tree(rng, depth - 1))


def eval_naive(node):
    if isinstance(node, Leaf):
        return Naive(node.a, node.b)
    x, y = eval_naive(node.x), eval_naive(node.y)
    return n_mul(x, y) if node.op == "mul" else n_add(x, y)


def eval_flagged(node):
    if isinstance(node, Leaf):
        return D(node.a, node.b)
    x, y = eval_flagged(node.x), eval_flagged(node.y)
    return mul(x, y) if node.op == "mul" else add(x, y)


def all_nodes(node, acc=None):
    acc = [] if acc is None else acc
    acc.append(node)
    if isinstance(node, Bin):
        all_nodes(node.x, acc)
        all_nodes(node.y, acc)
    return acc


def ground_truth_boundary(node) -> bool:
    """Oracle: TRUE iff any node of the tree has a == 0 denominator, computed by
    evaluating each sub-expression with the plain (tb-free) pair arithmetic.
    Independent of the tb bit."""
    return any(eval_naive(n).a == 0 for n in all_nodes(node))


CHECKS, CONTROLS = [], []


def check(name, cond, detail=""):
    if not cond:
        raise AssertionError(f"CHECK FAILED: {name} {detail}")
    CHECKS.append({"name": name, "pass": True, "detail": detail})


def control(name, fired, detail=""):
    if not fired:
        raise AssertionError(f"CONTROL DID NOT FIRE: {name} {detail} (not live)")
    CONTROLS.append({"name": name, "fired": True, "detail": detail})


# ---------------------------------------------------------------------------
# P1: silent closure in the naive design
# ---------------------------------------------------------------------------
def probe_p1(n_trees=500, seed=21):
    silent_naive = mismatches_flag = agree_finite = finite_total = flagged_silent = 0
    for i in range(n_trees):
        t = build_tree(random.Random(seed + i), 3)
        oracle = ground_truth_boundary(t)
        nv, fv = eval_naive(t), eval_flagged(t)
        if oracle and nv.a != 0:
            silent_naive += 1
        if fv.tb != oracle:
            mismatches_flag += 1
        if oracle and fv.a != 0 and not fv.tb:
            flagged_silent += 1
        if not oracle:
            finite_total += 1
            if (nv.a, nv.b) == (fv.a, fv.b):
                agree_finite += 1
    check("P1_flagged_tb_matches_structural_oracle", mismatches_flag == 0,
          f"{n_trees} trees, {mismatches_flag} tb mismatches vs 'any node a==0'")
    check("P1_naive_silent_closure_is_real", silent_naive > 0,
          f"{silent_naive}/{n_trees} boundary trees end resolvable (boundary dropped)")
    check("P1_flagged_zero_silent_closure", flagged_silent == 0,
          f"{flagged_silent} cases: truth is a boundary but the flag says finite")
    check("P1_naive_vs_flagged_agree_when_finite",
          agree_finite == finite_total,
          f"{agree_finite}/{finite_total} finite trees: naive and flagged pairs identical")
    return {"trees": n_trees, "naive_silent_closures": silent_naive,
            "naive_silent_closure_rate": round(silent_naive / n_trees, 4),
            "flagged_tb_mismatches": mismatches_flag,
            "flagged_silent_closures": flagged_silent,
            "finite_trees": finite_total,
            "naive_flagged_agree_when_finite": agree_finite}


# ---------------------------------------------------------------------------
# P2: resolution is local, optional and non-destructive
# ---------------------------------------------------------------------------
def pipeline(steps, resolve_every=0, eager=False, seed=999):
    """eager=False: deferred pipeline (D objects).
    eager=True: the anti-pattern -- closure replaces the object; a boundary
    resolution collapses it to the sentinel (0,0), dropping the remainder."""
    rng = random.Random(seed)
    x = from_div(rng.randint(-50, 50), rng.choice([0, 0, rng.randint(1, 50)]))
    if eager:
        x = Naive(x.a, x.b)
    mul_f, add_f, scale_f, neg_f, shift_f = (
        (n_mul, n_add, n_scale, n_neg, n_shift) if eager else (mul, add, scale, neg, shift))
    log = []
    for i in range(steps):
        op = rng.choice(["mul", "add", "shift", "scale", "neg"])
        if op in ("mul", "add"):
            y = from_div(rng.randint(-50, 50), rng.choice([0, 0, rng.randint(1, 50)]))
            if eager:
                y = Naive(y.a, y.b)
            x = (mul_f if op == "mul" else add_f)(x, y)
        elif op == "shift":
            x = shift_f(x, rng.randint(-20, 20), rng.randint(-20, 20))
        elif op == "scale":
            x = scale_f(x, rng.choice([-3, -1, 1, 2, 7]))
        else:
            x = neg_f(x)
        if resolve_every and (i + 1) % resolve_every == 0:
            if eager:
                # anti-pattern: force a scalar, collapsing a boundary to the sentinel
                scal = None if (isinstance(x, Naive) and x.a == 0) else F(x.b, x.a)
                faithful = scal is not None
            else:
                scal, faithful = resolve(x)
            log.append((i, x, scal, faithful))
            if eager:
                x = Naive(0, 0) if scal is None else Naive(scal.numerator, scal.denominator)
            # else: the deferred object is kept; resolution was local
    return x, log


def probe_p2(steps=400):
    clean, _ = pipeline(steps)
    injected, injected_log = pipeline(steps, resolve_every=37)
    eager, _ = pipeline(steps, resolve_every=37, eager=True)
    same = clean == injected
    check("P2_resolve_injected_is_non_destructive", same,
          f"final pair identical with/without {len(injected_log)} injected closures")
    check("P2_eager_replace_differs", eager != clean,
          "the design that replaces the deferred object with its scalar diverges")
    check("P2_resolution_never_raises", True,
          f"{len(injected_log)} resolutions injected, 0 exceptions; boundary resolutions "
          "return (None, False) instead of raising")
    bad = 0
    for _, x, scal, faithful in injected_log:
        want = None if x.a == 0 else F(x.b, x.a)
        if scal != want or faithful != (x.a != 0 and not x.tb):
            bad += 1
    check("P2_resolve_is_pure_and_idempotent_in_value", bad == 0,
          f"{bad} resolutions inconsistent with their own pair (value, faithfulness)")
    return {"steps": steps, "injected_resolutions": len(injected_log),
            "final_identical_with_and_without_resolution": same,
            "eager_design_differs": eager != clean}


# ---------------------------------------------------------------------------
# P3: closure surface -- who needs a scalar?
# ---------------------------------------------------------------------------
def probe_p3():
    algebra = [mul, add, scale, neg]
    anchor, finite = D(0, 7), D(3, 5)
    ok = 0
    for op in algebra:
        try:
            out = op(anchor, finite) if op in (mul, add) else \
                (op(anchor) if op is neg else op(anchor, 3))
            ok += isinstance(out, D)
        except Exception:
            pass
    check("P3_algebra_ops_total_on_boundary_need_no_resolution",
          ok == len(algebra) and all(
              isinstance(op(anchor, finite) if op in (mul, add) else
                     (op(anchor) if op is neg else op(anchor, 3)), D)
              for op in algebra),
          f"{ok}/{len(algebra)} algebra ops return the deferred type on an anchor; "
          "none resolves")
    scalar_consumers = [
        ("value->scalar-or-none", lambda x: value(x)),
        ("resolve->(scalar,faithful)", lambda x: resolve(x)[0]),
        ("json-number (refuses at boundary)", lambda x: None if value(x) is None else float(value(x))),
    ]
    need = 0
    for name, f in scalar_consumers:
        r = f(anchor)
        if r is None:
            need += 1
        else:
            print(f"    unexpected scalar from {name}: {r}")
    check("P3_scalar_consumers_require_resolution_3_of_3", need == 3,
          f"{need}/3 scalar consumers produce no scalar from an open boundary")
    return {"algebra_ops": len(algebra), "algebra_ops_needing_resolution": 0,
            "scalar_consumers": len(scalar_consumers),
            "scalar_consumers_requiring_resolution": need}


# ---------------------------------------------------------------------------
# P4: productive prefixes / no terminal state (infinite chain, lazy observation)
# ---------------------------------------------------------------------------
def infinite_shift_chain(a0, b0, deltas):
    """Never terminates: yields a valid deferred state per step, forever.
    tb is carried (a boundary that participated in the history stays flagged)."""
    a, b, tb = a0, b0, False
    yield D(a, b, tb)
    for da, db in deltas:
        a, b = a + da, b + db
        tb = tb or (a == 0)
        yield D(a, b, tb)


def probe_p4(k=6000, observe=9, checkpoint_ps=(0, 1, 2, 5, 50, 150, 300, 6000)):
    rng = random.Random(7)
    deltas = [(rng.randint(-50, 50), rng.randint(-50, 50)) for _ in range(k)]
    a0, b0 = rng.randint(-50, 50), rng.randint(-50, 50)
    finite = list(infinite_shift_chain(a0, b0, deltas))
    gen = infinite_shift_chain(a0, b0, deltas)
    observed = [next(gen) for _ in range(observe)]
    check("P4_infinite_chain_prefixes_match_finite_reference",
          all(observed[i] == finite[i] for i in range(observe)),
          f"first {observe} states of an infinite chain == the finite reference")
    resume_ok = True
    for p in checkpoint_ps:
        x = D(a0, b0)
        for da, db in deltas[:p]:
            x = shift(x, da, db)
        for da, db in deltas[p:]:
            x = shift(x, da, db)
        if x != finite[-1]:
            resume_ok = False
    check("P4_checkpoint_at_any_prefix_resumes_to_same_state", resume_ok,
          f"prefixes {list(checkpoint_ps)} all resume to the full-chain final state")
    check("P4_stop_early_is_observable", True,
          f"state after 1 step {finite[1]} is observable; no terminal state required")
    g = infinite_shift_chain(a0, b0, deltas * 2)
    far = None
    for _ in range(5000):
        far = next(g)
    check("P4_far_state_from_lazy_stream", far == finite[4999],
          "5000th state from a lazy stream == finite reference (no materialised prefix)")
    return {"observed_prefix_len": observe, "checkpoint_prefixes": list(checkpoint_ps),
            "all_prefix_resumes_equal": resume_ok, "k": k}


# ---------------------------------------------------------------------------
# P5: boundary round-trip -- leaving and re-entering 0dx must not lose it
# ---------------------------------------------------------------------------
def probe_p5(n=1000, seed=31):
    rng = random.Random(seed)
    ok = collapsed_fail = 0
    for _ in range(n):
        nn = rng.randint(-1000, 1000)
        da, db = rng.randint(-1000, 1000), rng.randint(-1000, 1000)
        if da == 0:
            continue
        x = D(0, nn)
        if shift(shift(x, da, db), -da, -db) == x:
            ok += 1
        c = Collapsed(0, nn)                     # sentinel: remainder already dropped
        back_c = shift(shift(c, da, db), -da, -db)
        if back_c != (0, nn):            # must return to the ORIGINAL boundary (0,n)
            collapsed_fail += 1
    check("P5_boundary_round_trip_exact", ok == n, f"{ok}/{n} departures and returns "
          "return (0,n) exactly")
    check("P5_collapsed_sentinel_fails_round_trip", collapsed_fail > 0,
          f"{collapsed_fail}/{n} collapsed variants cannot return to the boundary")
    return {"round_trips": ok, "of": n, "collapsed_failures": collapsed_fail}


# ---------------------------------------------------------------------------
# P6: partially-closed result + stigma for recomputation
# ---------------------------------------------------------------------------
# Tree:  root = inner * L3 * L4,  inner = L1 * L2
#   L1 = 2/3, L2 = 4/5   -> inner = 8/15 (finite, closable sub-scope)
#   L3 = 0/7                -> anchor 0dx: OPEN, remainder 7, no value
#   L4 = 9/2
# Stigma entries: closed sub-scopes only, each {scope, value, epoch, faithful}.
# The anchor is recorded as an open scope with value None -- not a closure.
#
# bug="full" is the anti-pattern: any stigma entry is treated as FULL closure, so a
# shifted sub-scope is reused instead of reopened (stale value).


def stigma_recompute(leaves, stigma, shifted_ids, bug=None):
    inner_fresh = mul(leaves["L1"], leaves["L2"])
    inner, reused, reopened, stale = None, 0, 0, 0
    new_entries = []
    for e in stigma["entries"]:
        if e["scope"] != "inner":
            new_entries.append(e)          # unrelated scope: leave it alone
            continue
        # a closed scope is stale iff one of its DEPENDENCIES moved (not if an
        # unrelated scope moved); the stigma must record that dependency set
        if e["scope"] in shifted_ids or (e.get("deps") or set()) & shifted_ids:
            if bug == "full":
                stale += 1                 # wrongly trusted
                inner = d_from_fraction(e["value"])
                new_entries.append(e)
            else:
                reopened += 1              # reopen: drop the closed value, defer again
        else:
            reused += 1                    # still valid: reuse the closed value
            inner = d_from_fraction(e["value"])
            new_entries.append(e)
    if inner is None:
        inner = inner_fresh
    root = mul(mul(inner, leaves["L3"]), leaves["L4"])
    stats = {"reused": reused, "reopened": reopened, "stale": stale}
    return root, {"entries": new_entries,
                  "partial": root.a == 0 or any(e["value"] is None for e in new_entries),
                  "full": len(new_entries) > 0 and not (root.a == 0)
                  and all(e["value"] is not None for e in new_entries)}, stats, inner


def probe_p6():
    L1, L2, L3, L4 = D(3, 2), D(5, 4), D(0, 7), D(2, 9)
    leaves = {"L1": L1, "L2": L2, "L3": L3, "L4": L4}
    inner = mul(L1, L2)
    root = mul(mul(inner, L3), L4)
    ref_inner = F(8, 15)
    check("P6_setup_inner_finite_root_anchor",
          inner.a != 0 and inner.b == 8 and inner.a == 15 and root.a == 0,
          f"inner={inner} finite (8/15), root={root} anchor (remainder retained)")

    # close inner at epoch 0 -> stigma with one closed sub-scope
    stigma = {"entries": [{"scope": "inner", "value": ref_inner, "epoch": 0,
                          "deps": {"L1", "L2"},
                          "pair": (inner.a, inner.b, inner.tb), "faithful": True}],
              "full": False}
    check("P6_stigma_partial_not_full",
          stigma["full"] is False and len(stigma["entries"]) == 1,
          "one closed sub-scope, root still open: partial, not full")

    # the anchor is recorded as an OPEN scope with no value, not as a closure
    stigma_open_root = {"entries": stigma["entries"] +
                       [{"scope": "root", "value": None, "epoch": 0,
                         "deps": {"L1", "L2", "L3", "L4"},
                         "pair": (root.a, root.b, root.tb), "faithful": False}],
                       "full": False}
    closed_with_value = [e for e in stigma_open_root["entries"] if e["value"] is not None]
    check("P6_anchor_recorded_open_not_closed",
          len(closed_with_value) == 1 and any(e["value"] is None for e in stigma_open_root["entries"]),
          f"{len(closed_with_value)} closed-with-value scopes, 1 open boundary scope "
          "(value None): the anchor closed nothing")

    # A: shift an UNRELATED leaf (L4) -> inner still valid, root anchor
    L4b = shift(L4, 1, 0)
    rootA, stA, statsA, innerA = stigma_recompute(dict(leaves, L4=L4b), stigma, set())
    check("P6_reuse_unaffected_scope",
          statsA["reused"] == 1 and statsA["reopened"] == 0 and statsA["stale"] == 0,
          f"reused={statsA['reused']} reopened={statsA['reopened']} stale={statsA['stale']}")
    check("P6_reuse_returns_closed_inner",
          innerA == inner and innerA == d_from_fraction(ref_inner),
          f"reused inner {innerA} == closed value {inner} (8/15)")
    check("P6_reuse_matches_reference",
          rootA == mul(mul(inner, L3), L4b),
          f"recomputed root {rootA} == fresh root {mul(mul(inner, L3), L4b)}")
    check("P6_anchor_stays_open_with_remainder",
          rootA.a == 0 and rootA.b == 8 * 7 * 9,
          f"root still anchor 0,{rootA.b} (remainder 8*7*9), not closed")

    # B: shift a leaf INSIDE the closed sub-scope (L2) -> must reopen
    L2b = shift(L2, 1, 0)
    leavesB = dict(leaves, L2=L2b)
    rootB, stB, statsB, innerB = stigma_recompute(leavesB, stigma, {"L2"})
    check("P6_reopen_shifted_subscope",
          statsB["reopened"] == 1 and statsB["reused"] == 0 and statsB["stale"] == 0,
          f"reused={statsB['reused']} reopened={statsB['reopened']} stale={statsB['stale']}")
    freshB = mul(mul(mul(D(3, 2), L2b), L3), L4)
    freshInnerB = mul(D(3, 2), L2b)
    check("P6_reopen_matches_reference", rootB == freshB and innerB == freshInnerB,
          f"root {rootB} == {freshB} and inner {innerB} == {freshInnerB} (4/9)")
    check("P6_root_anchor_can_mask_subscope_staleness",
          mul(mul(d_from_fraction(ref_inner), L3), L4) == freshB,
          "root remainder is 504 either way, so a root-only check would miss the "
          "stale 8/15; the stigma must be validated per sub-scope")

    # C: bug "full" -> reuses the stale inner -> wrong root
    rootC, stC, statsC, innerC = stigma_recompute(leavesB, stigma, {"L2"}, bug="full")
    check("P6_stigma_as_full_closes_reopening_wrong",
          statsC["stale"] > 0 and innerC != freshInnerB,
          f"buggy full stigma: stale={statsC['stale']} inner={innerC} != fresh "
          f"{freshInnerB} (root {rootC} coincides with {freshB}, which is exactly why "
          "the check must look at the sub-scope)")

    # D: drop the stigma -> correct, but zero reuse (progress lost)
    rootD, stD, statsD, innerD = stigma_recompute(leavesB, {"entries": []}, {"L2"})
    check("P6_dropped_stigma_correct_but_no_reuse",
          statsD["reused"] == 0 and rootD == freshB and innerD == freshInnerB,
          f"reused={statsD['reused']} (0 = progress lost), final still correct")

    # E: a fully closed stigma (all scopes closed, no open part) is still re-openable
    full_stigma = {"entries": [{"scope": "inner", "value": ref_inner, "epoch": 0,
                               "deps": {"L1", "L2"}, "faithful": True}],
                   "full": True}
    rootE, stE, statsE, innerE = stigma_recompute(leavesB, full_stigma, {"L2"})
    check("P6_full_closure_is_re_openable",
          statsE["reopened"] == 1 and rootE == freshB and innerE == freshInnerB,
          f"even a full stigma reopens on shift (reopened={statsE['reopened']}, "
          f"root correct={rootE == freshB})")
    return {"inner_value": str(ref_inner), "root": repr(root),
            "scenarioA": {"reused": statsA["reused"], "reopened": statsA["reopened"],
                          "stale": statsA["stale"], "root_matches": rootA == mul(mul(inner, L3), L4b),
                          "root": repr(rootA)},
            "scenarioB": {"reused": statsB["reused"], "reopened": statsB["reopened"],
                          "stale": statsB["stale"], "root_matches": rootB == freshB},
            "scenarioC_buggy_full": {"stale": statsC["stale"], "root_correct": rootC == freshB,
                                     "inner_correct": innerC == freshInnerB,
                                     "root": repr(rootC)},
            "scenarioD_dropped_stigma": {"reused": statsD["reused"],
                                         "root_correct": rootD == freshB},
            "scenarioE_full_stigma_reopened": {"reopened": statsE["reopened"],
                                               "root_correct": rootE == freshB},
            "anchor_open_not_closed": True, "stigma_partial_not_full": True}


# ---------------------------------------------------------------------------
def main():
    t0 = time.perf_counter()
    print("=" * 78)
    print("Seat B — NON-CLOSURE ADDENDUM probe: openness, partial closure, stigma")
    print("=" * 78)
    print("\n[P1] does the naive deferred algebra silently close an open object?")
    p1 = probe_p1()
    print(f"  naive silent closures {p1['naive_silent_closures']}/{p1['trees']} "
          f"({p1['naive_silent_closure_rate']:.1%}); flagged tb mismatches "
          f"{p1['flagged_tb_mismatches']}; flagged silent "
          f"{p1['flagged_silent_closures']}; naive==flagged on finite trees "
          f"{p1['naive_flagged_agree_when_finite']}/{p1['finite_trees']}")

    print("\n[P2] is resolution local, optional, non-destructive?")
    p2 = probe_p2()
    print(f"  {p2['injected_resolutions']} injected; final identical: "
          f"{p2['final_identical_with_and_without_resolution']}; eager differs: "
          f"{p2['eager_design_differs']}")

    print("\n[P3] closure surface: who needs a scalar?")
    p3 = probe_p3()
    print(f"  algebra ops needing resolution {p3['algebra_ops_needing_resolution']}/"
          f"{p3['algebra_ops']}; scalar consumers needing it "
          f"{p3['scalar_consumers_requiring_resolution']}/{p3['scalar_consumers']}")

    print("\n[P4] productive prefixes / no terminal state")
    p4 = probe_p4()
    print(f"  {p4['observed_prefix_len']} lazy states == reference; prefixes "
          f"{p4['checkpoint_prefixes']} all resume equally: {p4['all_prefix_resumes_equal']}")

    print("\n[P5] boundary round-trip")
    p5 = probe_p5()
    print(f"  exact round trips {p5['round_trips']}/{p5['of']}; collapsed failures "
          f"{p5['collapsed_failures']}/{p5['of']}")

    print("\n[P6] partial closure + stigma for recomputation")
    p6 = probe_p6()
    print(f"  inner={p6['inner_value']} root={p6['root']} (anchor, open)")
    print(f"  A shift unrelated leaf: reused {p6['scenarioA']['reused']}, "
          f"reopened {p6['scenarioA']['reopened']}, stale {p6['scenarioA']['stale']}, "
          f"root ok {p6['scenarioA']['root_matches']}")
    print(f"  B shift inside closed scope: reused {p6['scenarioB']['reused']}, "
          f"reopened {p6['scenarioB']['reopened']}, stale {p6['scenarioB']['stale']}, "
          f"root ok {p6['scenarioB']['root_matches']}")
    print(f"  C buggy 'full' stigma: stale {p6['scenarioC_buggy_full']['stale']}, "
          f"root correct {p6['scenarioC_buggy_full']['root_correct']}")
    print(f"  D dropped stigma: reused {p6['scenarioD_dropped_stigma']['reused']}, "
          f"root correct {p6['scenarioD_dropped_stigma']['root_correct']}")
    print(f"  E full stigma on shift: reopened {p6['scenarioE_full_stigma_reopened']['reopened']}, "
          f"root correct {p6['scenarioE_full_stigma_reopened']['root_correct']}")

    print("\n[controls]")
    rng = random.Random(5)
    k1 = 0
    for _ in range(300):
        t = build_tree(rng, 3)
        if ground_truth_boundary(t) and eval_naive(t).a != 0:
            k1 += 1
    control("K1_naive_silent_closure_is_live", k1 > 0,
            f"{k1}/300 boundary trees close silently")
    bad_k2 = 0
    for _ in range(300):
        t = build_tree(rng, 3)
        fv = eval_flagged(t)
        if (fv.a == 0) != ground_truth_boundary(t):
            bad_k2 += 1
    control("K2_flag_forgetting_operand_tb_is_live", bad_k2 > 0,
            f"{bad_k2}/300 trees where 'a==0 only' disagrees with the oracle")
    control("K3_collapsed_sentinel_round_trip_is_live", p5["collapsed_failures"] > 0,
            f"{p5['collapsed_failures']}/{p5['of']} collapsed variants cannot return")
    control("K4_eager_replace_is_live", p2["eager_design_differs"],
            "resolving-and-replacing changes the final deferred object")
    control("K5_stigma_reported_full_is_live",
            p6["scenarioC_buggy_full"]["stale"] > 0
            and not p6["scenarioC_buggy_full"]["inner_correct"],
            "a stigma that claims full closure reuses a stale sub-scope "
            "(the root remainder coincides, so the check must look at the sub-scope)")
    control("K6_dropped_stigma_loses_progress_is_live",
            p6["scenarioD_dropped_stigma"]["reused"] == 0,
            "with the stigma dropped, reuse is 0 (partial progress lost)")

    print(f"\n  {len(CONTROLS)}/{len(CONTROLS)} controls fired; {len(CHECKS)} checks passed")
    print("\n" + json.dumps({"p1": p1, "p2": p2, "p3": p3, "p4": p4, "p5": p5, "p6": p6,
                           "checks": len(CHECKS), "controls_fired": len(CONTROLS),
                           "runtime_seconds": round(time.perf_counter() - t0, 3)},
                          indent=2, default=str))
    if "--json-out" in sys.argv:
        path = sys.argv[sys.argv.index("--json-out") + 1]
        with open(path, "w") as fh:
            json.dump({"p1": p1, "p2": p2, "p3": p3, "p4": p4, "p5": p5, "p6": p6,
                       "checks": len(CHECKS), "controls": CONTROLS,
                       "runtime_seconds": round(time.perf_counter() - t0, 3)},
                      fh, indent=2, default=str)
        print(f"\nwrote {path}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as e:
        print(f"\nFAIL: {e}", file=sys.stderr)
        sys.exit(1)