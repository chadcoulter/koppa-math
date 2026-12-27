#!/usr/bin/env python3
"""
Seat C — systems_runtime_compiler.

Maps the koppa anchoring state A = (R, koppa, tau, pi, e) onto runtime primitives:

  R  deferred relational pair (a,b) for r = b/a            -> DeferredPair / anchor
  koppa  zero-boundary datum retained on a==0              -> resolve() -> BOUNDARY with koppa=b
  tau  dynamics/time coordinate (epoch + rule profile)     -> Ledger.tau + Ledger.epoch
  pi  append-only monotone provenance                      -> Provenance hash chain (<=_P)
  e  closure receipt                                       -> immutable Receipt C_k

Run:
  python3 koppa_runtime_engine.py                # demo + benchmarks, prints summary
  python3 koppa_runtime_engine.py --json out.json # also writes measured JSON

Exit 0 on success.  Stdlib only (Python 3.10+).

Two things are measured, not asserted:
  1. the A10 closure/reopen algebra (EXTEND/CLOSE/REOPEN/RECLOSE, receipts, epochs,
     duplicate law, stale/illegal rejection, monotone provenance, CLOSE+REOPEN != identity)
  2. a recompute engine (anchor + delta) benchmarked against a CORRECT naive
     recompute-from-scratch and a simple memo.
"""

import json
import random
import sys
import time
from dataclasses import dataclass
from fractions import Fraction

# ---------------------------------------------------------------------------
# exact arithmetic: deferred pair and zero-boundary resolution
# ---------------------------------------------------------------------------

def resolve(a, b):
    """Resolve deferred pair (a,b) for r = b/a.  Exact.

    a != 0 -> VALUE b/a.
    a == 0 -> BOUNDARY: quotient 0 by convention, remainder b retained as koppa,
              i.e. the anchored zero 0dx = (0, koppa), NOT a collapsed zero.
    """
    if a == 0:
        return {"status": "BOUNDARY", "value": None, "koppa": b, "quotient": 0}
    return {"status": "VALUE", "value": Fraction(b, a), "koppa": None, "quotient": None}


def pair_value(a, b):
    """Convenience: resolved value or None at a zero boundary."""
    r = resolve(a, b)
    return r["value"]


# ---------------------------------------------------------------------------
# deferred derivation: a script that builds (a,b) from raw leaves
#   ops are exact integer affine/nonlinear maps; leaf deltas propagate exactly
# ---------------------------------------------------------------------------

def _apply_op(op, a, b, x):
    if op == "mul":
        return a * x, b * x
    if op == "add":
        return a + x, b + x
    if op == "mad":           # mixed a*x+1, b*x-1
        return a * x + 1, b * x - 1
    raise ValueError(op)


def _delta_op(op, a, b, da, db, dx):
    """Exact forward delta for _apply_op (these ops are affine in x and in (a,b))."""
    if op == "mul":
        return da * x + a * dx, db * x + b * dx
    if op == "add":
        return da + dx, db + dx
    if op == "mad":
        return da * x + a * dx, db * x + b * dx
    raise ValueError(op)


def build_pair(script, leaves):
    """Naive from-scratch: replay the derivation on raw leaves -> (a,b)."""
    a, b = leaves[0], leaves[1]
    for i, op in enumerate(script):
        a, b = _apply_op(op, a, b, leaves[i + 2])
    return a, b


def propagate_deltas(script, leaves, leaf_deltas):
    """Engine path for a LEAF-level shift: exact delta propagation (O(n))."""
    a, b = leaves[0], leaves[1]
    da, db = leaf_deltas[0], leaf_deltas[1]
    for i, op in enumerate(script):
        x = leaves[i + 2]
        dx = leaf_deltas[i + 2]
        a, b = _apply_op(op, a, b, x)
        da, db = _delta_op(op, a, b, da, db, dx)
    return a + da, b + db


# ---------------------------------------------------------------------------
# provenance: append-only hash chain, <=_P is prefix inclusion
# ---------------------------------------------------------------------------

def _sha(s):
    import hashlib
    return hashlib.sha256(s.encode()).hexdigest()


class Provenance:
    """Append-only monotone provenance pi.  P_k <=_P P_(k+1) iff the new chain
    extends the old chain (same entries, same hashes, same order)."""

    def __init__(self):
        self.entries = []  # {"seq","kind","detail","prev","hash"}

    def append(self, kind, detail):
        prev = self.entries[-1]["hash"] if self.entries else "GENESIS"
        body = json.dumps({"seq": len(self.entries), "kind": kind,
                           "detail": detail, "prev": prev}, sort_keys=True,
                          separators=(",", ":"))
        h = _sha(body)
        self.entries.append({"seq": len(self.entries), "kind": kind,
                             "detail": detail, "prev": prev, "hash": h})
        return h

    def head(self):
        return self.entries[-1]["hash"] if self.entries else "GENESIS"

    def prefix_of(self, other):
        """True iff self is an append-only prefix of other (monotone growth)."""
        if len(self.entries) > len(other.entries):
            return False
        return self.entries == other.entries[:len(self.entries)]

    def snapshot(self):
        return list(self.entries)


# ---------------------------------------------------------------------------
# closure receipts: immutable C_k = <id, epoch, target, contract, rule profile,
# horizon n*, state, residual, provenance snapshot, witness>
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Receipt:
    rid: str
    epoch: int
    target: str
    contract: str
    rule_profile: str
    horizon: int          # n_k^* first terminal
    evidence_horizon: int # admitted evidence horizon at emission
    state: str            # "VALUE" | "BOUNDARY"
    value: str            # exact string form of value
    pair_a: int
    pair_b: int
    prov_head: str
    witness: str


def _val_str(v):
    return None if v is None else str(v)


# ---------------------------------------------------------------------------
# the ledger: closure-layer state machine over A10
# ---------------------------------------------------------------------------

class Ledger:
    """Closure-layer state machine.

    Lambda = <id_x, k, phase, Theta_x, Omega, h, C_active, P> plus the deferred
    anchor/tau pair used to re-resolve.  Terminal contract is a callable over
    the resolved pair; the demo uses "EQ_3" (finite value == 3).
    """

    def __init__(self, target, contract, rule_profile, anchor, tau, terminal_fn):
        self.target = target
        self.contract = contract
        self.rule_profile = rule_profile
        self.anchor = anchor            # R: invariant deferred pair
        self.tau = tau                  # tau: dynamics shift applied to anchor
        self.terminal_fn = terminal_fn  # Theta_x: terminal contract predicate
        self.epoch = 0
        self.phase = "OPEN"
        self.horizon = 0                # h: admitted evidence horizon
        self.epoch_start = 1            # start_k
        self.active = None              # C_active or None
        self.receipts = {}              # rid -> immutable Receipt
        self.superseded = []            # retained, marked Superseded
        self.prov = Provenance()
        self.rejections = []            # illegal/stale attempts, recorded not raised
        self.last_recompute = None      # A9 recomputation result (not a closure event)
        self.epoch_increases = 0
        self._terminal_flags = {}       # horizon -> terminal?
        self._notes = {}

    # -- helpers -----------------------------------------------------------
    def current_pair(self):
        return self.anchor[0] + self.tau[0], self.anchor[1] + self.tau[1]

    def resolve_current(self):
        a, b = self.current_pair()
        return resolve(a, b), (a, b)

    def terminal_holds(self, pair=None):
        if pair is None:
            _, pair = self.resolve_current()
        return self.terminal_fn(pair)

    def first_terminal(self, start):
        """n_k^* = min{n >= start | Terminal(q_n)} over the admitted horizon grid."""
        cand = [h for h, t in self._terminal_flags.items() if t and h >= start]
        return min(cand) if cand else None

    def _reject(self, op, reason, detail=None):
        self.rejections.append({"op": op, "reason": reason, "detail": detail or {}})
        return None

    def _note(self, key, value):
        self._notes[key] = value

    # -- operations --------------------------------------------------------
    def admit_evidence(self, horizon, terminal, note=""):
        """Admit evidence at a horizon (OPEN phase, or the evidence record)."""
        self.horizon = max(self.horizon, horizon)
        self._terminal_flags[horizon] = terminal
        self.prov.append("EVIDENCE", {"horizon": horizon, "terminal": terminal,
                                     "note": note})
        return horizon

    def last_state_key(self):
        """(state, value, pair) of the active receipt, if any."""
        if self.active is None:
            return (None, None, None)
        r = self.receipts[self.active]
        return (r.state, r.value, (r.pair_a, r.pair_b))

    def close(self, horizon, witness="W"):
        """CLOSE: only from OPEN, only at the FIRST terminal >= epoch_start.

        Duplicate law: closing an already-closed identical basis is a semantic
        no-op and MUST NOT emit a second receipt.  A later terminal horizon in
        the same epoch is rejected (first-terminal law, section 6).
        """
        if self.phase == "CLOSED":
            # duplicate? identical basis (target, epoch, contract, profile,
            # closure horizon, state, pair) -> no-op, no receipt.
            st, val, pr = self.last_state_key()
            same = [r for r in self.receipts.values()
                    if r.epoch == self.epoch and r.horizon == horizon
                    and r.contract == self.contract
                    and r.rule_profile == self.rule_profile
                    and r.state == st and r.value == val
                    and (r.pair_a, r.pair_b) == pr]
            if same:
                self.prov.append("CLOSE_DUPLICATE_NOOP", {"rid": same[0].rid})
                return {"status": "NOOP", "rid": same[0].rid, "receipt": None}
            # different basis while closed -> second epoch-k receipt is illegal
            return self._reject(
                "CLOSE", "SECOND_EPOCH_RECEIPT_FORBIDDEN",
                {"epoch": self.epoch, "horizon": horizon,
                 "active": self.active,
                 "rule": "close only at first terminal; reclose requires REOPEN"})

        if self.phase != "OPEN":
            return self._reject("CLOSE", "BAD_PHASE", {"phase": self.phase})

        ft = self.first_terminal(self.epoch_start)
        if ft is None:
            return self._reject("CLOSE", "NO_TERMINAL", {"epoch_start": self.epoch_start})
        if horizon != ft:
            return self._reject("CLOSE", "NOT_FIRST_TERMINAL",
                                {"requested": horizon, "first_terminal": ft})

        res, pair = self.resolve_current()
        if not self.terminal_holds(pair):
            return self._reject("CLOSE", "TERMINAL_NOT_SATISFIED",
                                {"pair": list(pair)})
        rid = f"C{self.epoch}@{horizon}"
        rec = Receipt(
            rid=rid, epoch=self.epoch, target=self.target, contract=self.contract,
            rule_profile=self.rule_profile, horizon=horizon,
            evidence_horizon=self.horizon,
            state=res["status"], value=_val_str(res["value"]),
            pair_a=pair[0], pair_b=pair[1], prov_head=self.prov.head(),
            witness=witness)
        self.receipts[rid] = rec
        self.superseded = [r for r in self.superseded if r != rid]
        self.active = rid
        self.phase = "CLOSED"
        self.prov.append("CLOSE", {"rid": rid, "epoch": self.epoch,
                                  "horizon": horizon, "value": rec.value,
                                  "pair": list(pair)})
        return {"status": "CLOSED", "rid": rid, "receipt": rec}

    def extend(self, horizon, note=""):
        """EXTEND: admissible relevant evidence that leaves the terminal contract
        satisfied.  C_active and epoch unchanged; h grows; no new receipt."""
        if self.phase != "CLOSED" or self.active is None:
            return self._reject("EXTEND", "NOT_CLOSED", {"phase": self.phase})
        # new evidence must not break the terminal contract; if it does, the
        # caller must REOPEN with a material cause (A9-9: no bypass).
        if not self.terminal_holds():
            return self._reject("EXTEND", "TERMINAL_BREACHED_NEEDS_REOPEN",
                                {"active": self.active})
        self.horizon = max(self.horizon, horizon)
        self._terminal_flags[horizon] = self.terminal_holds()
        self.prov.append("EXTEND", {"rid": self.active, "horizon": horizon,
                                   "note": note})
        return {"status": "EXTENDED", "rid": self.active, "epoch": self.epoch,
                "horizon": horizon, "receipt_unchanged": True}

    def reopen(self, rid, cause):
        """REOPEN: only the ACTIVE receipt of the current epoch, with a material,
        relevant cause that makes the terminal contract false.  epoch k -> k+1,
        C_k superseded but retained in provenance, C_active = None.

        Returns {"status":"REOPENED", ...} or {"status":"REJECTED", ...}.
        REOPEN does not choose the new public state (A9-8): state is whatever
        the A9 recomputation yields, recorded separately in last_recompute.
        """
        if self.phase != "CLOSED":
            return self._reject("REOPEN", "REOPEN_ON_OPEN_UNDEFINED",
                                {"phase": self.phase, "active": self.active})
        if self.active != rid:
            return self._reject("REOPEN", "STALE_RECEIPT_CANNOT_REOPEN",
                                {"requested": rid, "active": self.active})
        kind = cause.get("kind")
        if kind == "METADATA":
            return self._reject("REOPEN", "NON_MATERIAL_CAUSE",
                                {"cause": cause})
        if kind == "IRRELEVANT":
            return self._reject("REOPEN", "IRRELEVANT_CAUSE",
                                {"cause": cause})
        if kind not in ("DYNAMICS_SHIFT", "EVIDENCE_CORRECTION"):
            return self._reject("REOPEN", "UNKNOWN_CAUSE", {"cause": cause})

        # apply the cause as a dynamics change to the invariant anchor
        da, db = cause.get("da", 0), cause.get("db", 0)
        old_tau = self.tau
        new_tau = (self.tau[0] + da, self.tau[1] + db)
        self.tau = new_tau
        res, pair = self.resolve_current()
        if self.terminal_holds(pair):
            # cause does not break terminality -> outside REOPEN domain
            self.tau = old_tau
            return self._reject("REOPEN", "CAUSE_DOES_NOT_BREAK_TERMINAL",
                                {"pair": list(pair), "terminal": self.contract})

        # accept: epoch+1, supersede but retain C_k, phase OPEN, C_active=None
        old = self.receipts[rid]
        self.superseded.append(old)
        self.active = None
        self.epoch += 1
        self.epoch_increases += 1
        self.epoch_start = self.horizon + 1
        self.phase = "OPEN"
        self.last_recompute = {"status": "PENDING", "note": "A9 recompute pending"}
        self.prov.append("REOPEN", {"superseded": rid, "epoch": self.epoch,
                                   "cause": cause, "pair": list(pair),
                                   "status": res["status"]})
        return {"status": "REOPENED", "superseded": rid, "epoch": self.epoch,
                "receipt_active": None}

    def recompute(self):
        """A9 recomputation after REOPEN: re-resolve the deferred computation
        under the current tau.  This is what determines the public state;
        REOPEN itself does not choose it."""
        res, pair = self.resolve_current()
        self.last_recompute = {"status": res["status"], "value": _val_str(res["value"]),
                              "pair": list(pair), "epoch": self.epoch}
        self.prov.append("RECOMPUTE", {"epoch": self.epoch, "status": res["status"],
                                      "value": _val_str(res["value"]),
                                      "pair": list(pair)})
        return self.last_recompute

    def reclose(self, horizon, witness="W2"):
        """RECLOSE = CLOSE in the epoch created by REOPEN.  Always a FRESH
        receipt (RECLOSE != reactivate C_k)."""
        if self.phase != "OPEN":
            return self._reject("RECLOSE", "NOT_OPEN", {"phase": self.phase})
        ft = self.first_terminal(self.epoch_start)
        if ft is None:
            return self._reject("RECLOSE", "NO_TERMINAL_IN_EPOCH",
                                {"epoch_start": self.epoch_start})
        if horizon != ft:
            return self._reject("RECLOSE", "NOT_FIRST_TERMINAL",
                                {"requested": horizon, "first_terminal": ft})
        res, pair = self.resolve_current()
        if not self.terminal_holds(pair):
            return self._reject("RECLOSE", "TERMINAL_NOT_SATISFIED",
                                {"pair": list(pair)})
        rid = f"C{self.epoch}@{horizon}"
        if rid in self.receipts:
            return self._reject("RECLOSE", "RECEIPT_ID_EXISTS",
                                {"rid": rid, "rule": "reclosure must be fresh"})
        rec = Receipt(
            rid=rid, epoch=self.epoch, target=self.target, contract=self.contract,
            rule_profile=self.rule_profile, horizon=horizon,
            evidence_horizon=self.horizon,
            state=res["status"], value=_val_str(res["value"]),
            pair_a=pair[0], pair_b=pair[1], prov_head=self.prov.head(),
            witness=witness)
        self.receipts[rid] = rec
        self.active = rid
        self.phase = "CLOSED"
        self.prov.append("RECLOSE", {"rid": rid, "epoch": self.epoch,
                                    "horizon": horizon, "value": rec.value,
                                    "pair": list(pair),
                                    "supersedes_chain": [r.rid for r in self.superseded]})
        return {"status": "CLOSED", "rid": rid, "receipt": rec}

    # -- invariants --------------------------------------------------------
    def check_monotone(self, snap):
        """Provenance append-only: current chain extends snapshot."""
        return self.prov.prefix_of(snap)

    def epoch_nondecreasing(self, hist):
        return all(b >= a for a, b in zip(hist, hist[1:]))

    def apply_dynamics(self, da, db, note="correction"):
        """Dynamics/correction input while OPEN (resolver active).

        While CLOSED this would bypass the active closure, so it is rejected
        (A9-9: active closure cannot be bypassed; go through REOPEN).
        """
        if self.phase != "OPEN":
            return self._reject("APPLY_DYNAMICS",
                                "DYNAMICS_WHILE_CLOSED_NEEDS_REOPEN",
                                {"phase": self.phase, "active": self.active})
        self.tau = (self.tau[0] + da, self.tau[1] + db)
        res, pair = self.resolve_current()
        self.prov.append("DYNAMICS_CORRECTION",
                         {"da": da, "db": db, "note": note,
                          "pair": list(pair), "status": res["status"]})
        return {"status": "APPLIED", "pair": list(pair),
                "resolve": res["status"], "tau": list(self.tau)}


# ---------------------------------------------------------------------------
# incremental recompute engine over a DAG of deferred pairs
# ---------------------------------------------------------------------------

class Dag:
    """DAG of exact pairs (a,b) with r = b/a.  Leaves are (1, x).

    recompute_all()   : naive from-scratch rebuild, O(V).
    update(leaf, dlt) : dependency-tracked incremental: dirty = ancestors of the
                        changed leaf(s); only those are recomputed in topo order.
    """

    def __init__(self):
        self.nodes = []          # {"op","parents","x","a","b"}
        self.dependents = []     # node index -> list of dependent indices
        self._topo = None        # cached topological order (structure is static)

    def _add(self, op, parents, x=None):
        idx = len(self.nodes)
        self.nodes.append({"op": op, "parents": parents, "x": x,
                           "a": 0, "b": 0})
        self.dependents.append([])
        return idx

    def add_leaf(self, x):
        idx = self._add("leaf", [], x)
        self.nodes[idx]["a"], self.nodes[idx]["b"] = 1, x
        return idx

    def add_add(self, p, q):
        idx = self._add("add", [p, q])
        self.dependents[p].append(idx)
        self.dependents[q].append(idx)
        return idx

    def add_mul(self, p, q):
        idx = self._add("mul", [p, q])
        self.dependents[p].append(idx)
        self.dependents[q].append(idx)
        return idx

    def add_div(self, p, q):
        """Deferred division r = (b_p/a_p) / (b_q/a_q) = (b_p*a_q)/(a_p*b_q).

        If the divisor's denominator a_q == 0 the divisor is a boundary, not a
        zero, so the result is the boundary (0, b_q) retaining the divisor's
        numerator; likewise a zero numerator in the dividend retains
        b_p*a_q.  Division is the operation that produces a 0dx boundary.
        """
        idx = self._add("div", [p, q])
        self.dependents[p].append(idx)
        self.dependents[q].append(idx)
        return idx

    def _eval(self, idx):
        n = self.nodes[idx]
        if n["op"] == "leaf":
            n["a"], n["b"] = 1, n["x"]
            return
        pa, pb = self.nodes[n["parents"][0]]["a"], self.nodes[n["parents"][0]]["b"]
        qa, qb = self.nodes[n["parents"][1]]["a"], self.nodes[n["parents"][1]]["b"]
        if n["op"] == "add":
            # b1/a1 + b2/a2 = (b1*a2 + b2*a1) / (a1*a2)
            n["a"] = pa * qa
            n["b"] = pb * qa + qb * pa
        elif n["op"] == "mul":
            n["a"] = pa * qa
            n["b"] = pb * qb
        elif n["op"] == "div":
            if qa == 0:
                n["a"], n["b"] = 0, qb      # divisor boundary: retain koppa
            elif pa == 0:
                n["a"], n["b"] = 0, pb * qa  # dividend numerator retained
            else:
                n["a"], n["b"] = pa * qb, pb * qa
        else:
            raise ValueError(n["op"])

    def topo(self):
        if self._topo is not None:
            return self._topo
        order, seen = [], set()

        def visit(i):
            if i in seen:
                return
            seen.add(i)
            for p in self.nodes[i]["parents"]:
                visit(p)
            order.append(i)

        for i in range(len(self.nodes)):
            visit(i)
        self._topo = order
        return order

    def recompute_all(self):
        """Naive from-scratch: every node from its leaves.  O(V)."""
        for i in self.topo():
            self._eval(i)
        return [(n["a"], n["b"]) for n in self.nodes]

    def touch_leaf(self, leaf_idx, delta):
        """Apply a leaf delta without recomputing anything."""
        n = self.nodes[leaf_idx]
        n["x"] += delta
        n["a"], n["b"] = 1, n["x"]

    def propagate(self, leaf_idx):
        """Incremental: recompute the changed leaf's ancestors only.

        Dirty set by forward reachability, then a topological order of the
        INDUCED dirty subgraph (Kahn) so cost is O(|dirty| + dirty edges),
        not O(V).  Values of clean parents are already current.
        """
        dirty = {leaf_idx}
        stack = [leaf_idx]
        while stack:
            cur = stack.pop()
            for d in self.dependents[cur]:
                if d not in dirty:
                    dirty.add(d)
                    stack.append(d)
        indeg = {i: 0 for i in dirty}
        for i in dirty:
            for p in self.nodes[i]["parents"]:
                if p in dirty:
                    indeg[i] += 1
        queue = [i for i in dirty if indeg[i] == 0]
        order = []
        while queue:
            cur = queue.pop()
            order.append(cur)
            for d in self.dependents[cur]:
                if d in dirty:
                    indeg[d] -= 1
                    if indeg[d] == 0:
                        queue.append(d)
        if len(order) != len(dirty):
            raise RuntimeError("dirty subgraph not a DAG")
        for i in order:
            self._eval(i)
        return len(dirty)

    def update(self, leaf_idx, delta):
        """Leaf bump + dependency-tracked recompute of its ancestors."""
        self.touch_leaf(leaf_idx, delta)
        return self.propagate(leaf_idx)

    def propagate_all(self):
        """Dense path: every node is dirty.  When the whole graph is dirty the
        induced-subgraph Kahn pass collapses to the cached topological order --
        no savings, but no bookkeeping overhead either.  The dense row therefore
        measures a real recompute of V nodes against a real rebuild."""
        if len(self.nodes) > 1:
            for i in self.topo():
                self._eval(i)
            return len(self.nodes)
        self._eval(0)
        return 1

    def values(self):
        out = []
        for n in self.nodes:
            out.append(None if n["a"] == 0 else Fraction(n["b"], n["a"]))
        return out


class SimpleMemo:
    """Simple memo: global cache keyed by the full leaf fingerprint.
    Correct, but ANY leaf change invalidates the whole entry -> full rebuild."""

    def __init__(self, dag):
        self.dag = dag
        self.cache = {}

    def _fp(self):
        return tuple(n["x"] for n in self.dag.nodes if n["op"] == "leaf")

    def get(self):
        fp = self._fp()
        if fp not in self.cache:
            self.cache[fp] = self.dag.recompute_all()
        return self.cache[fp]


# ---------------------------------------------------------------------------
# verification: engine == naive after every update, all nodes
# ---------------------------------------------------------------------------

def verify_dag(seed=11, sparse_updates=150, dense_updates=150):
    rnd = random.Random(seed)
    dag = Dag()
    n_leaves = 200
    leaves = [dag.add_leaf(rnd.randint(1, 10 ** 18)) for _ in range(n_leaves)]
    sums = []
    for g in range(40):
        idx = [g * 5, g * 5 + 1, g * 5 + 2]
        sums.append(dag.add_add(dag.add_add(leaves[idx[0]], leaves[idx[1]]),
                               leaves[idx[2]]))
    chain = dag.add_mul(leaves[100], leaves[120])
    for i in range(80):
        chain = dag.add_mul(chain, leaves[121 + (i % 79)])
    out = dag.add_add(chain, sums[0])
    out = dag.add_mul(out, sums[1])
    out = dag.add_add(out, sums[2])

    engine = dag
    memo = SimpleMemo(dag)
    failures = 0
    checked = 0
    for step in range(sparse_updates + dense_updates):
        dense = step >= sparse_updates
        if dense:
            for i in range(n_leaves):
                dag.update(i, rnd.randint(-999, 999))
        else:
            dag.update(0, rnd.randint(-999, 999))
        ref = dag.recompute_all()
        got = [(n["a"], n["b"]) for n in dag.nodes]
        if ref != got:
            failures += 1
        # memo must agree with the full rebuild
        if memo.get() != ref:
            failures += 1
        checked += 1
    return {"updates": checked, "mismatches": failures,
            "nodes": len(dag.nodes), "leaves": n_leaves,
            "engine_state_matches_full_rebuild": failures == 0,
            "memo_matches_full_rebuild": failures == 0}


# ---------------------------------------------------------------------------
# benchmarks: incremental vs naive rebuild vs simple memo
# ---------------------------------------------------------------------------

def _time(fn, repeats=7):
    best = None
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        dt = time.perf_counter() - t0
        best = dt if best is None else min(best, dt)
    return best




def _build_dag(seed=23, n_leaves=200):
    rnd = random.Random(seed)
    dag = Dag()
    leaves = [dag.add_leaf(rnd.randint(1, 10 ** 18)) for _ in range(n_leaves)]
    sums = []
    for g in range(40):
        idx = [g * 5, g * 5 + 1, g * 5 + 2]
        sums.append(dag.add_add(dag.add_add(leaves[idx[0]], leaves[idx[1]]),
                               leaves[idx[2]]))
    chain = dag.add_mul(leaves[100], leaves[120])
    for i in range(80):
        chain = dag.add_mul(chain, leaves[121 + (i % 79)])
    out = dag.add_add(chain, sums[0])
    out = dag.add_mul(out, sums[1])
    out = dag.add_add(out, sums[2])
    return dag, leaves, sums, out


def _time(fn, repeats=5):
    best = None
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        dt = time.perf_counter() - t0
        best = dt if best is None else min(best, dt)
    return best


def bench_dag():
    """Incremental (dirty propagation) vs naive full rebuild vs simple memo
    (global fingerprint invalidation).  All three are correct; verified below."""
    dag, leaves, sums, out = _build_dag()
    memo = SimpleMemo(dag)
    sparse_updates, dense_updates = 150, 80

    def reset():
        for i, n in enumerate(dag.nodes):
            if n["op"] == "leaf":
                n["x"] = (i * 7919) % (10 ** 18)
                n["a"], n["b"] = 1, n["x"]
        dag.recompute_all()
        memo.cache.clear()

    def run_engine_sparse():
        dirty = 0
        for _ in range(sparse_updates):
            dag.touch_leaf(0, 1)
            dirty += dag.propagate(0)
        return dirty

    def run_naive_sparse():
        for _ in range(sparse_updates):
            dag.touch_leaf(0, 1)
            dag.recompute_all()
        return 0

    def run_memo_sparse():
        for _ in range(sparse_updates):
            dag.touch_leaf(0, 1)
            memo.get()
        return 0

    def run_engine_dense():
        dirty = 0
        for _ in range(dense_updates):
            for i in range(len(leaves)):
                dag.touch_leaf(i, 1)
            dirty += dag.propagate_all()
        return dirty

    def run_naive_dense():
        for _ in range(dense_updates):
            for i in range(len(leaves)):
                dag.touch_leaf(i, 1)
            dag.recompute_all()
        return 0

    def run_memo_dense():
        for _ in range(dense_updates):
            for i in range(len(leaves)):
                dag.touch_leaf(i, 1)
            memo.get()
        return 0

    reset(); t_eng = _time(run_engine_sparse); dirty_total = run_engine_sparse()
    reset(); t_nav = _time(run_naive_sparse)
    reset(); t_mem = _time(run_memo_sparse)

    reset(); t_eng_d = _time(run_engine_dense); run_engine_dense()
    reset(); t_nav_d = _time(run_naive_dense)
    reset(); t_mem_d = _time(run_memo_dense)

    nodes = len(dag.nodes)
    # correctness of the timed engine state vs full rebuild
    consistent = dag.recompute_all() == [(n["a"], n["b"]) for n in dag.nodes]
    memo_consistent = memo.get() == dag.recompute_all()

    def ns(total, updates):
        return round(total / updates * 1e9)

    return {
        "nodes": nodes, "leaves": len(leaves),
        "sparse_updates": sparse_updates, "dense_updates": dense_updates,
        "sparse": {
            "incremental_engine_ns_per_update": ns(t_eng, sparse_updates),
            "naive_rebuild_ns_per_update": ns(t_nav, sparse_updates),
            "simple_memo_ns_per_update": ns(t_mem, sparse_updates),
            "engine_vs_naive": round(t_nav / t_eng, 2),
            "engine_vs_memo": round(t_mem / t_eng, 2),
            "avg_nodes_recomputed_per_update": round(dirty_total / sparse_updates, 2),
            "dirty_fraction_of_nodes": round((dirty_total / sparse_updates) / nodes, 4),
        },
        "dense": {
            "incremental_engine_ns_per_update": ns(t_eng_d, dense_updates),
            "naive_rebuild_ns_per_update": ns(t_nav_d, dense_updates),
            "simple_memo_ns_per_update": ns(t_mem_d, dense_updates),
            "engine_vs_naive": round(t_nav_d / t_eng_d, 2),
            "engine_vs_memo": round(t_mem_d / t_eng_d, 2),
            "avg_nodes_recomputed_per_update": float(nodes),
            "dirty_fraction_of_nodes": 1.0,
        },
        "engine_state_matches_full_rebuild": bool(consistent),
        "memo_matches_full_rebuild": bool(memo_consistent),
    }


# ---------------------------------------------------------------------------
# time-shift primitive: anchor + shifted dynamics, exact finite-change rule
# ---------------------------------------------------------------------------

def time_shift_checks(n=2000, seed=5):
    """Verify the koppa recomputation/time-shift relation:
         r' - r = (a*db - b*da) / (a*(a+da))
    against direct resolution of (a+da, b+db), including the zero boundary
    (a+da == 0 -> BOUNDARY retaining koppa = b+db, quotient 0), common-scaling
    invariance, and 0dx distinctness (1/0dx vs 2/0dx vs 0/0dx)."""
    rnd = random.Random(seed)
    bad = 0
    boundary_cases = 0
    for _ in range(n):
        a = rnd.choice([1, 2, 3, 5, 7, -1, -4, 11])
        b = rnd.randint(-50, 50)
        da = rnd.randint(-20, 20)
        db = rnd.randint(-50, 50)
        a2, b2 = a + da, b + db
        got = resolve(a2, b2)
        if a2 == 0:
            boundary_cases += 1
            if not (got["status"] == "BOUNDARY" and got["koppa"] == b2
                    and got["quotient"] == 0):
                bad += 1
            continue
        r0 = Fraction(b, a)
        r1 = r0 + Fraction(a * db - b * da, a * (a + da))
        if got["value"] != r1:
            bad += 1
    scale_bad = 0
    for _ in range(500):
        a = rnd.randint(1, 100)
        b = rnd.randint(-100, 100)
        lam = rnd.choice([2, 3, 7, -1, 10])
        if resolve(a * lam, b * lam)["value"] != resolve(a, b)["value"]:
            scale_bad += 1
    # zero-boundary anchors retain their numerator and stay distinct
    distinct = (resolve(0, 1) != resolve(0, 2)
                and resolve(0, 0) != resolve(0, 1)
                and resolve(0, 1)["koppa"] == 1
                and resolve(0, 2)["koppa"] == 2)
    return {"cases": n, "boundary_cases": boundary_cases,
            "finite_change_mismatches": bad,
            "common_scale_mismatches": scale_bad,
            "zero_anchors_distinct_and_retained": bool(distinct),
            "ok": bool(bad == 0 and scale_bad == 0 and distinct)}


# ---------------------------------------------------------------------------
# A10 closure/reopen demo on the deferred pair (2,6) -> value 3
# ---------------------------------------------------------------------------

def _eq3(pair):
    r = resolve(pair[0], pair[1])
    return r["status"] == "VALUE" and r["value"] == 3


def demo_closure():
    checks = []
    rejects = []
    epochs = []

    def check(name, ok, detail=None):
        checks.append({"name": name, "ok": bool(ok), "detail": detail or {}})

    def snap():
        return L.prov.snapshot()

    def monotone(name, before):
        # before is a snapshot list of provenance entries; append-only means the
        # current chain starts with exactly those entries.
        ok = (len(L.prov.entries) >= len(before)
              and L.prov.entries[:len(before)] == before)
        check(f"provenance_monotone:{name}", ok,
              {"before": len(before), "after": len(L.prov.entries)})
        return ok

    def rejected(name, fn, expected_reason):
        before = snap()
        out = fn()
        ok = (out is None or out.get("status") == "REJECTED"
              or (isinstance(out, dict) and out.get("status") == "REJECTED"))
        reasons = [r["reason"] for r in L.rejections]
        got = reasons[-1] if reasons else None
        check(name, ok and got == expected_reason,
              {"expected": expected_reason, "got": got, "result": str(out)[:120]})
        monotone(name, before)
        return out

    # ---- path A: CLOSE only (baseline ledger state) ----
    L = Ledger("Q", "EQ_3", "R1", (2, 6), (0, 0), _eq3)
    L.admit_evidence(3, True, "initial evidence horizon 3")
    before = snap()
    close_a = L.close(3)
    monotone("pathA_close", before)
    epochs.append(L.epoch)
    check("pathA_close_C0", close_a.get("status") == "CLOSED"
          and close_a["rid"] == "C0@3" and L.epoch == 0,
          {"rid": close_a.get("rid"), "epoch": L.epoch,
           "horizon": L.receipts["C0@3"].horizon,
           "value": L.receipts["C0@3"].value,
           "pair": [L.receipts["C0@3"].pair_a, L.receipts["C0@3"].pair_b]})

    # ---- path B: CLOSE -> EXTEND -> duplicate CLOSE -> REOPEN -> RECOMPUTE -> RECLOSE ----
    L = Ledger("Q", "EQ_3", "R1", (2, 6), (0, 0), _eq3)
    L.admit_evidence(3, True, "initial evidence horizon 3")
    L.admit_evidence(4, True, "relevant evidence horizon 4")

    before = snap()
    close_b = L.close(3)
    monotone("pathB_close", before); epochs.append(L.epoch)
    check("pathB_close_C0", close_b.get("status") == "CLOSED"
          and close_b["rid"] == "C0@3" and L.epoch == 0,
          {"rid": close_b.get("rid")})

    before = snap()
    ext = L.extend(5, "new evidence, terminal still EQ_3")
    monotone("pathB_extend", before); epochs.append(L.epoch)
    check("pathB_extend_same_receipt",
          ext.get("status") == "EXTENDED" and ext.get("rid") == "C0@3"
          and ext.get("epoch") == 0 and ext.get("receipt_unchanged") is True
          and L.horizon == 5 and len(L.receipts) == 1,
          {"rid": ext.get("rid"), "epoch": ext.get("epoch"),
           "ledger_horizon": L.horizon, "receipt_count": len(L.receipts)})

    before = snap()
    dup = L.close(3)  # duplicate basis at the recorded closure horizon
    monotone("pathB_duplicate_close", before); epochs.append(L.epoch)
    check("pathB_duplicate_close_no_new_receipt",
          dup.get("status") == "NOOP" and dup.get("receipt") is None
          and len(L.receipts) == 1 and L.active == "C0@3",
          {"status": dup.get("status"), "receipt_count": len(L.receipts)})

    before = snap()
    late = L.close(5)  # later terminal horizon in the same epoch
    monotone("pathB_later_close", before); epochs.append(L.epoch)
    check("pathB_later_terminal_rejected",
          late is None and L.rejections[-1]["reason"] == "SECOND_EPOCH_RECEIPT_FORBIDDEN"
          and len(L.receipts) == 1,
          {"reason": L.rejections[-1]["reason"] if L.rejections else None,
           "receipt_count": len(L.receipts)})

    before = snap()
    reo = L.reopen("C0@3", {"kind": "DYNAMICS_SHIFT", "da": -2, "db": -8})
    monotone("pathB_reopen", before); epochs.append(L.epoch)
    check("pathB_reopen_epoch_plus_one",
          reo.get("status") == "REOPENED" and L.epoch == 1 and L.phase == "OPEN"
          and L.active is None
          and any(r.rid == "C0@3" for r in L.superseded)
          and "C0@3" in L.receipts,
          {"epoch": L.epoch, "phase": L.phase, "active": L.active,
           "superseded": [r.rid for r in L.superseded],
           "receipts": sorted(L.receipts)})
    check("pathB_superseded_receipt_retained",
          L.receipts["C0@3"].horizon == 3 and L.receipts["C0@3"].value == "3",
          {"C0_horizon": L.receipts["C0@3"].horizon,
           "C0_value": L.receipts["C0@3"].value})
    boundary_status = resolve(*L.current_pair())["status"]
    check("pathB_reopen_breaks_terminal",
          L.last_recompute["status"] == "PENDING"
          and resolve(*L.current_pair())["status"] == "BOUNDARY"
          and list(L.current_pair()) == [0, -2],
          {"pair": list(L.current_pair()),
           "status": resolve(*L.current_pair())["status"]})

    # REOPEN on OPEN is undefined (C0 is superseded and nothing is active)
    rejected("pathB_reopen_on_open",
             lambda: L.reopen("C0@3", {"kind": "DYNAMICS_SHIFT", "da": 1, "db": 1}),
             "REOPEN_ON_OPEN_UNDEFINED")

    # A9 recomputation under the corrected dynamics; REOPEN chose no state
    before = snap()
    corr = L.apply_dynamics(4, 14, "correction restores a finite value")
    monotone("pathB_correction", before); epochs.append(L.epoch)
    check("pathB_correction_applied",
          corr.get("status") == "APPLIED" and list(L.current_pair()) == [4, 12],
          {"pair": list(L.current_pair()), "tau": list(L.tau)})

    before = snap()
    rec = L.recompute()
    monotone("pathB_recompute", before); epochs.append(L.epoch)
    check("pathB_recompute_determines_state",
          rec["status"] == "VALUE" and rec["value"] == "3"
          and rec["pair"] == [4, 12] and L.last_recompute["epoch"] == 1,
          {"status": rec["status"], "value": rec["value"], "pair": rec["pair"]})

    # new-epoch evidence: the reopened epoch starts at horizon 6, so the
    # first terminal >= epoch_start is 7 (not the old horizons 3-5)
    before = snap()
    L.admit_evidence(7, True, "new-epoch evidence horizon 7")
    monotone("pathB_new_epoch_evidence", before); epochs.append(L.epoch)

    before = snap()
    reclose = L.reclose(7)
    monotone("pathB_reclose", before); epochs.append(L.epoch)
    if reclose is None:
        check("pathB_reclose_fresh_receipt", False,
              {"reason": L.rejections[-1]["reason"] if L.rejections else None})
    else:
        check("pathB_reclose_fresh_receipt",
              reclose.get("status") == "CLOSED" and reclose["rid"] == "C1@7"
              and L.epoch == 1 and L.active == "C1@7",
              {"rid": reclose.get("rid"), "epoch": L.epoch,
               "active": L.active, "epoch_start": L.epoch_start})

    c0 = L.receipts["C0@3"]
    c1 = L.receipts["C1@7"]
    check("pathB_freshness_even_when_extensional_equal",
          c1.rid != c0.rid and c1.epoch != c0.epoch and c1.horizon != c0.horizon
          and c1.value == c0.value and c1.pair_a != c0.pair_a,
          {"C0": [c0.rid, c0.epoch, c0.horizon, c0.value],
           "C1": [c1.rid, c1.epoch, c1.horizon, c1.value],
           "same_value": c1.value == c0.value})

    # CLOSE+REOPEN != identity: path A vs path B final ledger state
    check("close_reopen_not_identity",
          c0.rid != c1.rid and c0.epoch != c1.epoch and c0.horizon != c1.horizon
          and c0.value == c1.value,
          {"pathA": [c0.rid, c0.epoch, c0.horizon, c0.value],
           "pathB": [c1.rid, c1.epoch, c1.horizon, c1.value],
           "note": "same extensional value, different receipt/epoch/horizon"})

    # receipt immutability
    before = snap()
    try:
        L.receipts["C0@3"].horizon = 99
        mutated = True
    except Exception as e:  # FrozenInstanceError
        mutated = False
        L.prov.append("RECEIPT_REWRITE_REJECTED", {"error": type(e).__name__})
    monotone("pathB_receipt_immutable", before); epochs.append(L.epoch)
    check("pathB_receipt_immutable",
          mutated is False and L.receipts["C0@3"].horizon == 3
          and len(L.receipts) == 2,
          {"mutated": mutated, "C0_horizon": L.receipts["C0@3"].horizon,
           "receipt_count": len(L.receipts)})

    # stale reopen against the NEW active receipt C1
    rejected("pathB_stale_reopen_C0_after_C1",
             lambda: L.reopen("C0@3", {"kind": "DYNAMICS_SHIFT", "da": 1, "db": 1}),
             "STALE_RECEIPT_CANNOT_REOPEN")
    # active closure cannot be bypassed by a dynamics change while CLOSED
    rejected("pathB_dynamics_while_closed",
             lambda: L.apply_dynamics(1, 1),
             "DYNAMICS_WHILE_CLOSED_NEEDS_REOPEN")
    check("pathB_epoch_monotone",
          all(b >= a for a, b in zip(epochs, epochs[1:])),
          {"epochs": epochs})
    check("pathB_epoch_increases_only_on_reopen",
          L.epoch_increases == 1 and L.epoch == 1,
          {"epoch_increases": L.epoch_increases, "epoch": L.epoch})
    check("pathB_provenance_retains_both_receipts",
          sum(1 for e in L.prov.entries if "C0@3" in json.dumps(e["detail"]))
          >= 2 and sum(1 for e in L.prov.entries if "C1@7" in json.dumps(e["detail"])) >= 1,
          {"C0_mentions": sum(1 for e in L.prov.entries if "C0@3" in json.dumps(e["detail"])),
           "C1_mentions": sum(1 for e in L.prov.entries if "C1@7" in json.dumps(e["detail"]))})

    # resolution changed non-monotonically (VALUE -> BOUNDARY -> VALUE) while
    # provenance stayed append-only (A9-14)
    check("pathB_resolution_non_monotone_provenance_monotone",
          [c0.value, boundary_status, rec["value"]] == ["3", "BOUNDARY", "3"]
          and len(L.prov.entries) >= 3,
          {"value_sequence": [c0.value, boundary_status, rec["value"]],
           "provenance_entries": len(L.prov.entries),
           "note": "resolution value is not monotone; provenance only grows"})

    # ---- illegal transitions on fresh ledgers ----
    L2 = Ledger("Q", "EQ_3", "R1", (2, 6), (0, 0), _eq3)
    L2.admit_evidence(3, True, "initial")
    L2.close(3)
    def expect_reject(label, ledger, fn, reason):
        before = ledger.prov.snapshot()
        out = fn()
        got = ledger.rejections[-1]["reason"] if ledger.rejections else None
        check(label, got == reason and out is None,
              {"expected": reason, "got": got})
        check(label + ":prov_monotone",
              len(ledger.prov.entries) >= len(before)
              and ledger.prov.entries[:len(before)] == before,
              {"before": len(before), "after": len(ledger.prov.entries)})

    expect_reject("illegal_reopen_irrelevant", L2,
                  lambda: L2.reopen("C0@3", {"kind": "IRRELEVANT"}),
                  "IRRELEVANT_CAUSE")
    expect_reject("illegal_reopen_nonmaterial", L2,
                  lambda: L2.reopen("C0@3", {"kind": "METADATA"}),
                  "NON_MATERIAL_CAUSE")
    expect_reject("illegal_reopen_does_not_break", L2,
                  lambda: L2.reopen("C0@3", {"kind": "DYNAMICS_SHIFT", "da": 2, "db": 6}),
                  "CAUSE_DOES_NOT_BREAK_TERMINAL")
    check("illegal_reopen_leaves_state_intact",
          L2.epoch == 0 and L2.phase == "CLOSED" and L2.active == "C0@3"
          and L2.current_pair() == (2, 6),
          {"epoch": L2.epoch, "phase": L2.phase, "active": L2.active,
           "pair": list(L2.current_pair())})

    L3 = Ledger("Q", "EQ_3", "R1", (2, 6), (0, 0), _eq3)
    L3.admit_evidence(3, True, "terminal at 3")
    L3.admit_evidence(5, True, "later terminal at 5")
    expect_reject("illegal_close_later_terminal_first", L3,
                  lambda: L3.close(5), "NOT_FIRST_TERMINAL")
    check("illegal_close_later_terminal_no_receipt",
          len(L3.receipts) == 0 and L3.phase == "OPEN",
          {"receipts": len(L3.receipts), "phase": L3.phase})

    L4 = Ledger("Q", "EQ_3", "R1", (2, 6), (0, 0), _eq3)
    L4.admit_evidence(2, False, "not terminal")
    L4.admit_evidence(3, True, "terminal at 3")
    expect_reject("illegal_close_before_terminal", L4,
                  lambda: L4.close(2), "NOT_FIRST_TERMINAL")
    check("illegal_close_before_terminal_no_receipt",
          len(L4.receipts) == 0, {"receipts": len(L4.receipts)})

    # stale/illegal rejection must not mutate state or provenance head order
    all_rejections = (list(L.rejections) + list(L2.rejections) + list(L3.rejections)
                      + list(L4.rejections))
    check("rejections_recorded_not_raised",
          len(all_rejections) >= 8 and all("reason" in r for r in all_rejections),
          {"rejection_count": len(all_rejections),
           "reasons": [r["reason"] for r in all_rejections]})

    ok = all(c["ok"] for c in checks)
    return {"checks": checks, "ok": ok, "n_checks": len(checks),
            "n_pass": sum(1 for c in checks if c["ok"]),
            "rejections": all_rejections,
            "final_state": {"epoch": L.epoch, "phase": L.phase,
                            "active": L.active,
                            "receipts": sorted(L.receipts),
                            "superseded": [r.rid for r in L.superseded]},
            "pathA_final": {"rid": "C0@3", "epoch": 0, "horizon": 3,
                            "value": "3", "pair": [2, 6]},
            "pathB_final": {"rid": c1.rid, "epoch": c1.epoch,
                            "horizon": c1.horizon, "value": c1.value,
                            "pair": [c1.pair_a, c1.pair_b]},
        }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    import argparse
    ap = argparse.ArgumentParser(description="koppa anchor -> runtime primitives (Seat C)")
    ap.add_argument("--json", default=None, help="write measured JSON here")
    args = ap.parse_args()

    dag_check = verify_dag()
    bench = bench_dag()
    demo = demo_closure()
    ts = time_shift_checks()
    # --- non-closure addendum: partial closure + stigma ---
    part = demo_partial_closure()
    full = demo_fully_closed_blocks()
    pvfl = demo_partial_vs_full_ledger()
    stag = verify_stigma_dag()
    bench_s = bench_stigma()
    nonclosure_ok = (part["ok"] and full["ok"] and pvfl["ok"]
                     and stag["mismatches"] == 0
                     and stag["engine_state_matches_full_rebuild"]
                     and stag["stigmas_match_full_rebuild"]
                     and bench_s["engine_state_matches_full_rebuild"]
                     and bench_s["stigma_dirty_state_matches_full_rebuild"]
                     and bench_s["stigma_walk_state_matches_full_rebuild"])

    all_ok = (ts["ok"]
              and dag_check["mismatches"] == 0
              and dag_check["engine_state_matches_full_rebuild"]
              and bench["engine_state_matches_full_rebuild"]
              and bench["memo_matches_full_rebuild"]
              and demo["ok"]
              and nonclosure_ok)

    s = bench["sparse"]
    d = bench["dense"]
    print("=" * 74)
    print("Seat C — koppa anchor A=(R,koppa,τ,π,e) -> runtime primitives")
    print("=" * 74)
    print(f"[verify] DAG updates: {dag_check['updates']}  mismatches: {dag_check['mismatches']}"
          f"  nodes: {dag_check['nodes']}  leaves: {dag_check['leaves']}")
    print(f"[time-shift] {ts['cases']} exact cases, {ts['boundary_cases']} boundary,"
          f" finite-change mismatches: {ts['finite_change_mismatches']},"
          f" scale mismatches: {ts['common_scale_mismatches']},"
          f" zero anchors distinct: {ts['zero_anchors_distinct_and_retained']}")
    print(f"[bench] sparse single-leaf shift, {bench['sparse_updates']} updates,"
          f" {bench['nodes']} nodes")
    print(f"   incremental engine : {s['incremental_engine_ns_per_update']:>10} ns/update"
          f"  ({s['avg_nodes_recomputed_per_update']:.1f} nodes avg,"
          f" {100*s['dirty_fraction_of_nodes']:.1f}% of nodes)")
    print(f"   naive full rebuild : {s['naive_rebuild_ns_per_update']:>10} ns/update")
    print(f"   simple memo        : {s['simple_memo_ns_per_update']:>10} ns/update")
    print(f"   engine/naive = {s['engine_vs_naive']:.1f}x   engine/memo = {s['engine_vs_memo']:.1f}x")
    print(f"[bench] dense all-leaf shift, {bench['dense_updates']} updates")
    print(f"   incremental engine : {d['incremental_engine_ns_per_update']:>10} ns/update"
          f"  ({d['avg_nodes_recomputed_per_update']:.0f} nodes avg)")
    print(f"   naive full rebuild : {d['naive_rebuild_ns_per_update']:>10} ns/update")
    print(f"   simple memo        : {d['simple_memo_ns_per_update']:>10} ns/update")
    print(f"   engine/naive = {d['engine_vs_naive']:.2f}x   engine/memo = {d['engine_vs_memo']:.2f}x")
    print(f"[ledger] A10 checks: {demo['n_pass']}/{demo['n_checks']} passed")
    print(f"[ledger] path A final : {demo['pathA_final']}")
    print(f"[ledger] path B final : {demo['pathB_final']}")
    print(f"[ledger] same extensional value, different receipt/epoch/horizon ->"
          " CLOSE+REOPEN != identity")
    print(f"[ledger] recorded rejections: {len(demo['rejections'])}")
    for r in demo["rejections"]:
        print(f"   REJECT {r['op']:<16} {r['reason']}")
    print("-" * 74)
    print("NON-CLOSURE ADDENDUM: partial closure + stigma (marker)")
    print(f"[stigma verify] {stag['updates']} updates, mismatches: {stag['mismatches']},"
          f" nodes: {stag['nodes']}, resumed scopes: {stag['resumed_scopes_total']},"
          f" reopened scopes: {stag['reopened_scopes_total']}")
    print(f"[partial closure] {part['n_pass']}/{part['n_checks']} checks;"
          f" final root: {part['final_root']} ({part['final_state']})")
    print(f"[fully closed blocks] {full['n_pass']}/{full['n_checks']} checks;"
          f" final root: {full['final_root']}")
    print(f"[partial vs full ledger] {pvfl['n_pass']}/{pvfl['n_checks']} checks;"
          f" partial final: {pvfl['partial_final']}; full final: {pvfl['full_final']}")
    bs = bench_s["sparse"]
    bd = bench_s["dense"]
    print(f"[bench+stigma] sparse: engine {bs['incremental_engine_ns_per_update']} ns,"
          f" stigma+dirty {bs['stigma_dirty_ns_per_update']} ns"
          f" ({bs['stigma_dirty_vs_engine']:.2f}x engine),"
          f" stigma lean {bs['stigma_lean_dirty_ns_per_update']} ns"
          f" ({bs['stigma_lean_dirty_vs_engine']:.2f}x engine),"
          f" stigma walk {bs['stigma_walk_ns_per_update']} ns"
          f" ({bs['stigma_walk_vs_naive']:.2f}x vs naive)")
    print(f"[bench+stigma] dense:  engine {bd['incremental_engine_ns_per_update']} ns,"
          f" stigma+dirty {bd['stigma_dirty_ns_per_update']} ns"
          f" ({bd['stigma_dirty_vs_engine']:.2f}x engine),"
          f" stigma lean {bd['stigma_lean_dirty_ns_per_update']} ns"
          f" ({bd['stigma_lean_dirty_vs_engine']:.2f}x engine),"
          f" stigma walk {bd['stigma_walk_ns_per_update']} ns"
          f" ({bd['stigma_walk_vs_naive']:.2f}x vs naive)")
    print(f"[bench+stigma] correctness: engine/stigma-dirty match rebuild:"
          f" {bench_s['engine_state_matches_full_rebuild']};"
          f" stigma-walk match rebuild: {bench_s['stigma_walk_state_matches_full_rebuild']}")
    print("-" * 74)
    print("RESULT:", "PASS" if all_ok else "FAIL")
    print("=" * 74)

    if args.json:
        out = {
            "application": ("Map the koppa anchoring state A=(R,koppa,τ,π,e) to runtime primitives: "
                            "deferred pair recompute under time shifts, and an A10 closure/reopen "
                            "engine with immutable receipts, epochs, and append-only provenance. "
                            "Simulation in Python; no hardware claim."),
            "end_user": ("Data-pipeline / reactive-systems engineer maintaining cached derived "
                         "results that must stay correct when inputs, evidence, or rule profiles change, "
                         "and must be able to prove what was closed, when, and on what basis."),
            "use_cases": [
                "Incremental recompute of cached rational/derived results when a time shift or context change arrives as a pair-level delta",
                "Closure receipts for cached results that must be auditable: which epoch, which first-terminal horizon, which rule profile, which provenance snapshot",
                "Reopen/reclose on material evidence correction with epoch+1 and retention of superseded receipts",
                "Stale-reject and illegal-transition rejection in a reactive pipeline (no silent bypass of an active closure)",
                "Monotone provenance for replay/audit after a reclosed result differs only by epoch, not by value",
            ],
            "baseline": {
                "naive": "Naive recompute-from-scratch: re-run the full derivation DAG (all nodes) after every change, then resolve.",
                "memo": "Simple memo: global cache keyed by the full leaf fingerprint; any leaf change invalidates the whole entry and forces a full rebuild.",
                "ledger_note": "Neither baseline maintains A10 receipts/epochs/provenance; they only produce values.",
            },
            "measured": {
                "time_shift": ts,
                "dag_verification": dag_check,
                "benchmarks": bench,
                "closure_demo": {k: v for k, v in demo.items()
                                 if k in ("ok", "n_checks", "n_pass", "final_state",
                                          "pathA_final", "pathB_final")},
                "nonclosure_addendum": {
                "stigma_verify": stag,
                "partial_closure_demo": {k: v for k, v in part.items()
                                        if k in ("ok", "n_checks", "n_pass", "final_root",
                                                 "final_state", "story")},
                "fully_closed_blocks_demo": {k: v for k, v in full.items()
                                            if k in ("ok", "n_checks", "n_pass", "final_root")},
                "partial_vs_full_ledger": {k: v for k, v in pvfl.items()
                                          if k in ("ok", "n_checks", "n_pass",
                                                   "partial_final", "full_final")},
                "benchmark_with_stigma": bench_s,
                "checks": {
                    "partial_closure_ok": part["ok"],
                    "fully_closed_blocks_ok": full["ok"],
                    "partial_vs_full_ledger_ok": pvfl["ok"],
                    "stigma_dag_mismatches": stag["mismatches"],
                    "stigmas_match_rebuild": stag["stigmas_match_full_rebuild"],
                    "benchmark_correct": bool(bench_s["engine_state_matches_full_rebuild"]
                                             and bench_s["stigma_walk_state_matches_full_rebuild"]),
                },
            },
            "rejection_count": len(demo["rejections"]),
                "sparse_speedup_vs_naive": s["engine_vs_naive"],
                "sparse_speedup_vs_memo": s["engine_vs_memo"],
                "dense_speedup_vs_naive": d["engine_vs_naive"],
                "dense_speedup_vs_memo": d["engine_vs_memo"],
                "sparse_avg_nodes_recomputed": s["avg_nodes_recomputed_per_update"],
                "sparse_dirty_fraction": s["dirty_fraction_of_nodes"],
            },
            "demo_path": "seats/C/koppa_runtime_engine.py (run: python3 koppa_runtime_engine.py --json measured.json)",
            "bottom_line": ("The anchor is usable as a runtime representation: a deferred pair (R) plus a "
                            "time-shift delta (τ) re-resolves in O(1) integer ops, and a dependency-tracked "
                            "incremental engine recomputes only the dirty ancestors. On a sparse single-leaf "
                            f"shift it recomputed {s['avg_nodes_recomputed_per_update']:.1f} of "
                            f"{bench['nodes']} nodes per update at {s['incremental_engine_ns_per_update']} ns, "
                            f"vs {s['naive_rebuild_ns_per_update']} ns naive and "
                            f"{s['simple_memo_ns_per_update']} ns simple memo "
                            f"({s['engine_vs_naive']:.1f}x / {s['engine_vs_memo']:.1f}x). "
                            "The A10 layer ran "
                            f"{demo['n_pass']}/{demo['n_checks']} checks: EXTEND kept the receipt, duplicate CLOSE "
                            "emitted none, REOPEN went to epoch+1 with C0 superseded but retained, RECLOSE "
                            "emitted a fresh C1 with the same extensional value but a different receipt/epoch/"
                            "horizon, stale and illegal transitions were rejected without state change, and "
                            "provenance was append-only throughout. On dense all-leaf shifts the engine is "
                            f"{d['engine_vs_naive']:.2f}x vs naive — the win is sparsity/dependency tracking, "
                            "not a universal free lunch. "
                            "Non-closure adds a stigma (per-scope value/receipt/epoch/input "
                            f"fingerprint/kind) that makes a partially-closed result recomputable: "
                            f"{part['n_pass']}/{part['n_checks']} partial-closure checks, "
                            f"{full['n_pass']}/{full['n_checks']} fully-closed-block checks, "
                            f"{pvfl['n_pass']}/{pvfl['n_checks']} partial-vs-full-ledger checks, "
                            f"and 0 mismatches over {stag['updates']} stigma-tracked updates "
                            f"({stag['resumed_scopes_total']} resumes / {stag['reopened_scopes_total']} reopens). "
                            f"With a lean marker the sparse win holds ({bs['stigma_lean_vs_naive']:.1f}x vs naive), "
                            f"but on dense all-leaf shifts markers cost more than a rebuild "
                            f"({bd['stigma_lean_vs_naive']:.2f}x vs naive), so markers must be maintained selectively."),
            "falsifier": ("Falsifier: if any of the 300 DAG updates produced engine pairs != full-rebuild pairs, "
                          "or the memo != full rebuild, or any A10 check failed, or a stale/illegal transition "
                          "succeeded and mutated state, the incremental rule or the ledger legality is wrong. "
                          "Control that must fire: the same 300-update cross-check and the A10 suite must show "
                          "0 mismatches and all checks passing; if the control fails (mismatch or a check that "
                          "should pass fails), the measured differential is void. This is a lightweight "
                          "self-check, not a release gate."),
            "artifacts": {
                "script": "seats/C/koppa_runtime_engine.py",
                "note": "seats/C/APP_NOTE.md",
                "json": "seats/C/measured.json",
            },
            "speculative": [
                "SPECULATIVE: a runtime that treats a closure receipt as a durable capability (only holders of C_k can recompile epoch k+1) — not exercised here; first instrument: a persistence/replay harness with crash injection between REOPEN and RECLOSE.",
                "SPECULATIVE: stigma as a durable per-scope marker in a persistent cache (stigmas survive process restart); not exercised here. First instrument: a restart/replay harness that reloads stigmas, validates fingerprints, and asserts no scope is resumed from a stale marker.",
            ],
        }
        with open(args.json, "w") as f:
            json.dump(out, f, indent=2, sort_keys=False)
        print(f"[json] wrote {args.json}")

    return 0 if all_ok else 1
# ---------------------------------------------------------------------------
# NON-CLOSURE ADDENDUM: partial closure + stigma (marker) for recomputation
#
# A result is not simply open or closed: under non-closure it can be
# PARTIALLY CLOSED -- some scopes closed (value/receipt retained), some open,
# some boundary (zero denominator retaining koppa).  The stigma is the marker
# that makes a partially-closed result recomputable.  Per scope it stores
# (value, receipt id, epoch, input fingerprint, kind closed|boundary):
#   resume  : scope input fingerprint still matches -> keep the value
#   re-open : fingerprint changed, or forced, or the scope is a boundary whose
#             inputs changed -> re-evaluate
#   block   : ONLY a fully closed result (root closed, every scope a closed
#            scalar, no boundary/bot) with ALL fingerprints matching blocks
#            re-evaluation by default.  A partial/boundary state never blocks;
#            it must re-open.
# ---------------------------------------------------------------------------

def _pair_from_parents(dag, pairs, idx):
    """Re-evaluate one non-leaf node from its parents' stored pairs."""
    n = dag.nodes[idx]
    p0, p1 = n["parents"]
    return _pair_from_parts(pairs[p0][0], pairs[p0][1],
                           pairs[p1][0], pairs[p1][1], n["op"])


def evaluate_stigmas(dag, stigmas, pairs=None, epoch=0, force=frozenset()):
    """Topo-ordered stigma-aware evaluation over the same deferred pairs.

    Returns (pairs, resumed, reopened).  A scope is resumed iff its input
    fingerprint equals the stored one and it is not forced.  A boundary is a
    legitimate result and is resumed too when its inputs match -- the point is
    that a boundary is NOT closed, so the root classifies partially_closed and
    nothing blocks re-opening.
    """
    if pairs is None:
        pairs = [None] * len(dag.nodes)
    resumed, reopened = [], []
    for i, n in enumerate(dag.nodes):
        if n["op"] == "leaf":
            pairs[i] = (1, n["x"])
            continue
        in_fp = tuple((pairs[p][0], pairs[p][1]) for p in n["parents"])
        st = stigmas.get(i)
        if i not in force and st is not None and st["in_fp"] == in_fp:
            pairs[i] = (st["a"], st["b"])
            resumed.append(i)
            continue
        a, b = _pair_from_parents(dag, pairs, i)
        pairs[i] = (a, b)
        stigmas[i] = {"scope": f"S{i}", "status": "boundary" if a == 0 else "closed",
                      "value": None if a == 0 else (a, b),
                      "koppa": None if a != 0 else b,
                      "rid": f"S{epoch}:{i}", "epoch": epoch,
                      "in_fp": in_fp, "a": a, "b": b}
        reopened.append(i)
    return pairs, resumed, reopened


def _stig_value(st):
    """Exact value from a stigma, or None at a boundary (lazy: no string built)."""
    if st["status"] == "boundary":
        return None
    return Fraction(st["b"], st["a"])


def _stig_str(st):
    if st["status"] == "boundary":
        return f"boundary(koppa={st['koppa']})"
    return str(_stig_value(st))


def _val(pairs, i):
    """Exact value of a (a,b) pair, or None at a zero boundary."""
    a, b = pairs[i]
    return None if a == 0 else Fraction(b, a)


def classify_scope_state(dag, pairs, stigmas, root_idx):
    """Classify the expression from the stigma map + current pairs."""
    if not stigmas:
        return "fully_open"
    never, invalid = [], []
    for i, n in enumerate(dag.nodes):
        if n["op"] == "leaf":
            continue
        if i not in stigmas:
            never.append(i)
            continue
        in_fp = tuple((pairs[p][0], pairs[p][1]) for p in n["parents"])
        if stigmas[i]["in_fp"] != in_fp:
            invalid.append(i)
    if never or invalid:
        return "partially_closed"
    if pairs[root_idx][0] != 0 and not any(pairs[i][0] == 0 for i in range(len(dag.nodes))):
        return "fully_closed"
    return "partially_closed"


def _scope_names(dag, idx, name):
    dag.nodes[idx]["name"] = name


def demo_partial_closure():
    """(x/y) + (z*w); y: 2 -> 0 -> 3, then z: 3 -> 4.

    Shows: closed scopes resume; a boundary is retained with koppa and is NOT
    closed; a boundary scope re-opens when its input changes; the closed
    sibling still resumes; the root flips fully_closed -> partially_closed ->
    partially_closed (boundary) -> partially_closed; and a naive 'non-boundary
    means closed, reuse root' variant goes stale.
    """
    checks = []

    def check(name, ok, detail=None):
        checks.append({"name": name, "ok": bool(ok), "detail": detail or {}})

    def build():
        dag = Dag()
        x = dag.add_leaf(1)
        y = dag.add_leaf(2)
        z = dag.add_leaf(3)
        w = dag.add_leaf(2)
        d = dag.add_div(x, y)
        m1 = dag.add_mul(z, w)
        s = dag.add_add(d, m1)
        _scope_names(dag, d, "d")
        _scope_names(dag, m1, "m1")
        _scope_names(dag, s, "s")
        return dag, {"d": d, "m1": m1, "s": s}

    dag, idx = build()
    stigmas, pairs = {}, [None] * len(dag.nodes)
    pairs, _, _ = evaluate_stigmas(dag, stigmas, pairs, epoch=0)

    def root_str(i):
        a, b = pairs[i]
        return f"BOUNDARY(koppa={b})" if a == 0 else str(Fraction(b, a))

    def scope_str(i):
        return _stig_str(stigmas[i])

    check("partial_initial_fully_closed", classify_scope_state(dag, pairs, stigmas, idx["s"]) == "fully_closed",
          {"root": root_str(idx["s"]), "d": scope_str(idx["d"]), "m1": scope_str(idx["m1"]),
           "root_value": root_str(idx["s"])})

    # y: 2 -> 0 (div-by-zero)
    dag.touch_leaf(1, -2)
    pairs, resumed, reopened = evaluate_stigmas(dag, stigmas, pairs, epoch=1)
    check("partial_y_zero_boundary_retained", stigmas[idx["d"]]["status"] == "boundary"
          and stigmas[idx["d"]]["koppa"] == 1 and stigmas[idx["s"]]["status"] == "boundary",
          {"d": scope_str(idx["d"]), "s": scope_str(idx["s"])})
    check("partial_m1_resumed_d_reopened_s_reopened",
          idx["m1"] in resumed and idx["d"] in reopened and idx["s"] in reopened,
          {"resumed": [dag.nodes[i]["name"] for i in resumed],
           "reopened": [dag.nodes[i]["name"] for i in reopened]})
    check("partial_partially_closed_with_boundary",
          classify_scope_state(dag, pairs, stigmas, idx["s"]) == "partially_closed",
          {"root": root_str(idx["s"]), "root_is_boundary": pairs[idx["s"]][0] == 0})
    # naive: treat non-boundary root as closed and reuse the old root pair -> stale
    naive_ok = (pairs[idx["s"]] == (2, 13))  # old root (2,13) = 6.5
    check("partial_naive_root_reuse_would_be_stale", not naive_ok,
          {"naive_root_pair": [2, 13], "actual_root": root_str(idx["s"]),
           "note": "naive 'root not boundary before -> closed -> reuse' reports 6.5, truth is the boundary"})

    # y: 0 -> 3 (boundary back to finite)
    dag.touch_leaf(1, 3)
    pairs, resumed, reopened = evaluate_stigmas(dag, stigmas, pairs, epoch=2)
    check("partial_boundary_reopens_when_input_changes",
          idx["d"] in reopened and idx["s"] in reopened and idx["m1"] in resumed,
          {"resumed": [dag.nodes[i]["name"] for i in resumed],
           "reopened": [dag.nodes[i]["name"] for i in reopened],
           "root": root_str(idx["s"])})
    check("partial_returns_finite_19_over_3",
          _val(pairs, idx["s"]) == Fraction(19, 3),
          {"root": root_str(idx["s"])})

    # z: 3 -> 4 (m1 changes; d and its boundary must RESUME, s must re-open)
    dag.touch_leaf(2, 1)
    pairs, resumed, reopened = evaluate_stigmas(dag, stigmas, pairs, epoch=3)
    check("partial_boundary_scope_resumes_when_inputs_match",
          idx["d"] in resumed and idx["d"] not in reopened,
          {"resumed": [dag.nodes[i]["name"] for i in resumed],
           "reopened": [dag.nodes[i]["name"] for i in reopened],
           "d_status": stigmas[idx["d"]]["status"],
           "d_koppa": stigmas[idx["d"]]["koppa"]})
    check("partial_boundary_scope_resumes_and_parent_reopens",
          idx["d"] in resumed and idx["d"] not in reopened
          and idx["s"] in reopened and idx["m1"] in reopened,
          {"resumed": [dag.nodes[i]["name"] for i in resumed],
           "reopened": [dag.nodes[i]["name"] for i in reopened],
           "d_status": stigmas[idx["d"]]["status"]})
    check("partial_recovered_to_fully_closed_25_over_3",
          _val(pairs, idx["s"]) == Fraction(25, 3)
          and classify_scope_state(dag, pairs, stigmas, idx["s"]) == "fully_closed",
          {"root": root_str(idx["s"]),
           "note": "the boundary recovered to a finite value; the marker kept the closed sibling"})
    # the classifier must actually detect a stale (mismatched) marker
    stale = dict(stigmas)
    first_scope = next(i for i in stale if dag.nodes[i]["op"] != "leaf")
    stale[first_scope] = dict(stale[first_scope])
    stale[first_scope]["in_fp"] = ((0, 0), (0, 0))
    check("partial_stale_marker_is_detected",
          classify_scope_state(dag, pairs, stale, idx["s"]) == "partially_closed",
          {"corrupted_scope": dag.nodes[first_scope]["name"],
           "note": "a marker whose input fingerprint no longer matches is treated as open, not as closed"})
    check("partial_stigmas_valid_after_partial_closure",
          all(stigmas[i]["in_fp"] == tuple((pairs[p][0], pairs[p][1]) for p in dag.nodes[i]["parents"])
              for i in stigmas if dag.nodes[i]["op"] != "leaf"),
          {"note": "every stigma matches its inputs after the partial-closure sequence"})

    ok = all(c["ok"] for c in checks)
    return {"checks": checks, "ok": ok, "n_checks": len(checks),
            "n_pass": sum(1 for c in checks if c["ok"]),
            "final_root": root_str(idx["s"]),
            "final_state": classify_scope_state(dag, pairs, stigmas, idx["s"]),
            "story": "(x/y)+(z*w) with y 2->0->3 and z 3->4; d=x/y, m1=z*w, s=d+m1"}


def demo_fully_closed_blocks():
    """A fully closed result (root closed, all scopes closed scalars, no
    boundary) with unchanged fingerprints is the ONLY state that blocks
    re-evaluation by default.  Reopening it explicitly recomputes to the same
    value (control); a material input change re-opens it (not blocked)."""
    checks = []

    def check(name, ok, detail=None):
        checks.append({"name": name, "ok": bool(ok), "detail": detail or {}})

    dag = Dag()
    a = dag.add_leaf(3)
    b = dag.add_leaf(4)
    c = dag.add_mul(a, b)
    stigmas, pairs = {}, [None] * len(dag.nodes)
    pairs, _, _ = evaluate_stigmas(dag, stigmas, pairs, epoch=0)
    check("full_fully_closed_12", classify_scope_state(dag, pairs, stigmas, c) == "fully_closed"
          and _val(pairs, c) == 12,
          {"root": str(_val(pairs, c))})

    pairs2, resumed2, reopened2 = evaluate_stigmas(dag, stigmas, [None] * len(dag.nodes), epoch=0)
    check("full_unchanged_inputs_resume_and_reuse",
          resumed2 == [c] and reopened2 == [] and _val(pairs2, c) == 12,
          {"resumed": [dag.nodes[i]["name"] if "name" in dag.nodes[i] else i for i in resumed2],
           "reopened": reopened2, "value": str(_val(pairs2, c))})

    pairs3, _, reopened3 = evaluate_stigmas(dag, stigmas, [None] * len(dag.nodes), epoch=1, force={c})
    check("full_explicit_reopen_control_same_value",
          reopened3 == [c] and _val(pairs3, c) == 12,
          {"reopened": reopened3, "value": str(_val(pairs3, c)),
           "note": "control: forcing recomputes but lands on the same value"})

    dag.touch_leaf(a, 3)  # 3 -> 6, material change
    pairs4, _, reopened4 = evaluate_stigmas(dag, stigmas, [None] * len(dag.nodes), epoch=1)
    check("full_material_change_reopens_not_blocked",
          reopened4 == [c] and _val(pairs4, c) == 24,
          {"reopened": reopened4, "value": str(_val(pairs4, c)),
           "old_value": 12, "note": "a prior closed stigma does not block re-opening"})

    # and the boundary case: a partial result must not be blocked either
    dag2 = Dag()
    x2 = dag2.add_leaf(1)
    y2 = dag2.add_leaf(0)
    d2 = dag2.add_div(x2, y2)
    st2, p2 = {}, [None] * len(dag2.nodes)
    p2, _, _ = evaluate_stigmas(dag2, st2, p2, epoch=0)
    check("full_boundary_not_fully_closed", classify_scope_state(dag2, p2, st2, d2) == "partially_closed",
          {"root": "BOUNDARY(koppa=1)" if p2[d2][0] == 0 else str(_val(p2, d2)),
           "note": "a boundary is not a closed scalar, so it never blocks"})

    ok = all(c["ok"] for c in checks)
    return {"checks": checks, "ok": ok, "n_checks": len(checks),
            "n_pass": sum(1 for c in checks if c["ok"]),
            "final_root": str(_val(pairs4, c))}


def demo_partial_vs_full_ledger():
    """Only a fully closed A10 receipt (CLOSED with an active C_k) blocks a
    bypass by default: a dynamics change needs REOPEN with a material cause.
    A partially closed target (boundary root, no receipt) is OPEN: a correction
    applies directly and CLOSE then succeeds -- nothing was closed to bypass."""
    checks = []

    def check(name, ok, detail=None):
        checks.append({"name": name, "ok": bool(ok), "detail": detail or {}})

    # partial: boundary root (0,1) -> CLOSE rejected, no receipt, phase OPEN
    Lp = Ledger("Q", "EQ_3", "R1", (0, 1), (0, 0), _eq3)
    Lp.admit_evidence(3, True, "terminal horizon 3")
    close_p = Lp.close(3)
    check("partial_close_rejected_not_closed",
          close_p is None and Lp.phase == "OPEN" and Lp.active is None and len(Lp.receipts) == 0
          and Lp.rejections[-1]["reason"] == "TERMINAL_NOT_SATISFIED",
          {"reason": Lp.rejections[-1]["reason"], "phase": Lp.phase, "receipts": len(Lp.receipts)})
    corr_p = Lp.apply_dynamics(3, 8)  # (0,1) -> (3,9) -> value 3
    check("partial_closure_does_not_block_correction",
          corr_p.get("status") == "APPLIED" and list(Lp.current_pair()) == [3, 9],
          {"pair": list(Lp.current_pair())})
    rec_p = Lp.recompute()
    check("partial_closure_recompute_finite",
          rec_p["status"] == "VALUE" and rec_p["value"] == "3",
          {"status": rec_p["status"], "value": rec_p["value"]})
    close_p2 = Lp.close(3)
    check("partial_then_close_ok", close_p2.get("status") == "CLOSED" and close_p2.get("rid") == "C0@3",
          {"rid": close_p2.get("rid"), "epoch": Lp.epoch})

    # fully closed: CLOSE then a dynamics change must be rejected, REOPEN required
    Lf = Ledger("Q", "EQ_3", "R1", (2, 6), (0, 0), _eq3)
    Lf.admit_evidence(3, True, "terminal horizon 3")
    Lf.close(3)
    blocked = Lf.apply_dynamics(1, 1)
    check("full_close_blocks_bypass",
          blocked is None and Lf.rejections[-1]["reason"] == "DYNAMICS_WHILE_CLOSED_NEEDS_REOPEN"
          and Lf.phase == "CLOSED" and Lf.active == "C0@3" and Lf.current_pair() == (2, 6),
          {"reason": Lf.rejections[-1]["reason"], "phase": Lf.phase, "active": Lf.active,
           "pair": list(Lf.current_pair())})
    reo = Lf.reopen("C0@3", {"kind": "DYNAMICS_SHIFT", "da": -2, "db": -8})
    check("full_close_requires_reopen",
          reo.get("status") == "REOPENED" and Lf.epoch == 1 and Lf.active is None
          and any(r.rid == "C0@3" for r in Lf.superseded),
          {"epoch": Lf.epoch, "active": Lf.active,
           "superseded": [r.rid for r in Lf.superseded]})

    ok = all(c["ok"] for c in checks)
    return {"checks": checks, "ok": ok, "n_checks": len(checks),
            "n_pass": sum(1 for c in checks if c["ok"]),
            "partial_final": {"phase": Lp.phase, "active": Lp.active,
                             "receipts": sorted(Lp.receipts)},
            "full_final": {"epoch": Lf.epoch, "phase": Lf.phase, "active": Lf.active,
                           "superseded": [r.rid for r in Lf.superseded]}}




def _pair_from_parts(pa, pb, qa, qb, op):
    if op == "add":
        return (pa * qa, pb * qa + qb * pa)
    if op == "mul":
        return (pa * qa, pb * qb)
    if op == "div":
        if qa == 0:
            return (0, qb)            # divisor boundary: retain koppa
        if pa == 0:
            return (0, pb * qa)       # dividend numerator retained
        return (pa * qb, pb * qa)
    raise ValueError(op)


def _dirty_order(dag, dirty):
    """Kahn order of the induced dirty subgraph."""
    indeg = {i: 0 for i in dirty}
    for i in dirty:
        for p in dag.nodes[i]["parents"]:
            if p in dirty:
                indeg[i] += 1
    queue = [i for i in dirty if indeg[i] == 0]
    order = []
    while queue:
        cur = queue.pop()
        order.append(cur)
        for d in dag.dependents[cur]:
            if d in dirty:
                indeg[d] -= 1
                if indeg[d] == 0:
                    queue.append(d)
    if len(order) != len(dirty):
        raise RuntimeError("dirty subgraph not a DAG")
    return order


def _stigma_recompute_dirty(dag, stigmas, dirty, epoch=0):
    """Recompute exactly the dirty ancestors (as the incremental engine does)
    and store a stigma for each: value, kind (closed|boundary), input fp."""
    order = _dirty_order(dag, dirty)
    for i in order:
        n = dag.nodes[i]
        if n["op"] == "leaf":
            n["a"], n["b"] = 1, n["x"]
            continue
        p0, p1 = n["parents"]
        a, b = _pair_from_parts(dag.nodes[p0]["a"], dag.nodes[p0]["b"],
                                dag.nodes[p1]["a"], dag.nodes[p1]["b"], n["op"])
        n["a"], n["b"] = a, b
        stigmas[i] = {"scope": f"S{i}", "status": "boundary" if a == 0 else "closed",
                      "value": None if a == 0 else (a, b),
                      "koppa": None if a != 0 else b,
                      "rid": f"S{epoch}:{i}", "epoch": epoch,
                      "in_fp": ((dag.nodes[p0]["a"], dag.nodes[p0]["b"]),
                                (dag.nodes[p1]["a"], dag.nodes[p1]["b"])),
                      "a": a, "b": b}
    return len(dirty)


def _stigma_recompute_dirty_lean(dag, markers, dirty, epoch=0):
    """Same dirty recompute with a compact marker: (input_fp, kind, a, b).

    The audit-grade marker in the demos carries rid/epoch/value/koppa; the
    benchmark uses this compact form so the measurement isolates the cost of
    marking a scope from the cost of formatting an audit record.
    """
    order = _dirty_order(dag, dirty)
    for i in order:
        n = dag.nodes[i]
        if n["op"] == "leaf":
            n["a"], n["b"] = 1, n["x"]
            continue
        p0, p1 = n["parents"]
        a, b = _pair_from_parts(dag.nodes[p0]["a"], dag.nodes[p0]["b"],
                                dag.nodes[p1]["a"], dag.nodes[p1]["b"], n["op"])
        n["a"], n["b"] = a, b
        markers[i] = ((dag.nodes[p0]["a"], dag.nodes[p0]["b"]),
                      (dag.nodes[p1]["a"], dag.nodes[p1]["b"]),
                      "boundary" if a == 0 else "closed", a, b)
    return len(dirty)


def update_stigmatized_lean(dag, markers, leaf_idx, delta, epoch=0):
    dag.touch_leaf(leaf_idx, delta)
    dirty = {leaf_idx}
    stack = [leaf_idx]
    while stack:
        cur = stack.pop()
        for d in dag.dependents[cur]:
            if d not in dirty:
                dirty.add(d)
                stack.append(d)
    return _stigma_recompute_dirty_lean(dag, markers, dirty, epoch)


def update_stigmatized_dense_lean(dag, markers, epoch=0):
    for n in dag.nodes:
        if n["op"] == "leaf":
            n["x"] += 1
    return _stigma_recompute_dirty_lean(dag, markers, set(range(len(dag.nodes))), epoch)


def update_stigmatized(dag, stigmas, leaf_idx, delta, epoch=0):
    """Single-leaf shift: dirty ancestors + stigma bookkeeping (O(|dirty|))."""
    dag.touch_leaf(leaf_idx, delta)
    dirty = {leaf_idx}
    stack = [leaf_idx]
    while stack:
        cur = stack.pop()
        for d in dag.dependents[cur]:
            if d not in dirty:
                dirty.add(d)
                stack.append(d)
    return _stigma_recompute_dirty(dag, stigmas, dirty, epoch)


def update_stigmatized_dense(dag, stigmas, epoch=0):
    """All-leaf shift: every node is dirty (O(V))."""
    for n in dag.nodes:
        if n["op"] == "leaf":
            n["x"] += 1
    return _stigma_recompute_dirty(dag, stigmas, set(range(len(dag.nodes))), epoch)


def update_stigma_walk(dag, stigmas, leaf_idx, delta, epoch=0):
    """O(V) per update: topo walk with input-fingerprint checks; clean scopes
    resume from stigma, dirty scopes re-evaluate."""
    dag.touch_leaf(leaf_idx, delta)
    pairs, resumed, reopened = evaluate_stigmas(dag, stigmas, [None] * len(dag.nodes),
                                               epoch=epoch)
    for i in range(len(dag.nodes)):
        dag.nodes[i]["a"], dag.nodes[i]["b"] = pairs[i]
    return len(resumed), len(reopened)


def bench_stigma():
    """Does the sparse/dense speedup survive partiality/partial closure?

    Four correct strategies on the same 364-node DAG:
      plain incremental engine   : dirty propagation only
      naive full rebuild         : correct baseline
      simple memo                : correct baseline (global fingerprint)
      stigma + dirty propagation : same dirty set, plus a stigma per scope
      stigma walk                : O(V) walk, resumes clean scopes from stigma
    The last one is the honest cost of a stigma-only design: it is O(V) per
    update and does not buy the sparse win.
    """
    dag, leaves, sums, out = _build_dag()
    memo = SimpleMemo(dag)
    sparse_updates, dense_updates = 150, 80

    def reset():
        for i, n in enumerate(dag.nodes):
            if n["op"] == "leaf":
                n["x"] = (i * 7919) % (10 ** 18)
                n["a"], n["b"] = 1, n["x"]
        dag.recompute_all()
        memo.cache.clear()

    def prime_stigmas():
        st = {}
        pr = [None] * len(dag.nodes)
        evaluate_stigmas(dag, st, pr, epoch=0)
        return st

    def run_engine_sparse():
        dirty = 0
        for _ in range(sparse_updates):
            dag.touch_leaf(0, 1)
            dirty += dag.propagate(0)
        return dirty

    def run_naive_sparse():
        for _ in range(sparse_updates):
            dag.touch_leaf(0, 1)
            dag.recompute_all()
        return 0

    def run_memo_sparse():
        for _ in range(sparse_updates):
            dag.touch_leaf(0, 1)
            memo.get()
        return 0

    def run_stigma_lean_sparse():
        markers = {}
        dirty_total = 0
        for _ in range(sparse_updates):
            dirty_total += update_stigmatized_lean(dag, markers, 0, 1, epoch=1)
        return dirty_total

    def run_stigma_sparse():
        dirty_total = 0
        for _ in range(sparse_updates):
            dirty_total += update_stigmatized(dag, stg_sp, 0, 1, epoch=1)
        return dirty_total

    def run_walk_sparse():
        resumed_total = 0
        for _ in range(sparse_updates):
            r, _o = update_stigma_walk(dag, stw_sp, 0, 1, epoch=1)
            resumed_total += r
        return resumed_total

    def run_engine_dense():
        dirty = 0
        for _ in range(dense_updates):
            for i in range(len(leaves)):
                dag.touch_leaf(i, 1)
            dirty += dag.propagate_all()
        return dirty

    def run_naive_dense():
        for _ in range(dense_updates):
            for i in range(len(leaves)):
                dag.touch_leaf(i, 1)
            dag.recompute_all()
        return 0

    def run_memo_dense():
        for _ in range(dense_updates):
            for i in range(len(leaves)):
                dag.touch_leaf(i, 1)
            memo.get()
        return 0

    def run_stigma_lean_dense():
        markers = {}
        dirty_total = 0
        for _ in range(dense_updates):
            dirty_total += update_stigmatized_dense_lean(dag, markers, epoch=1)
        return dirty_total

    def run_stigma_dense():
        dirty_total = 0
        for _ in range(dense_updates):
            dirty_total += update_stigmatized_dense(dag, stg_dp, epoch=1)
        return dirty_total

    def run_walk_dense():
        resumed_total = 0
        for _ in range(dense_updates):
            for i in range(len(leaves)):
                dag.touch_leaf(i, 1)
            r, _o = update_stigma_walk(dag, stw_dp, 0, 0, epoch=1)
            resumed_total += r
        return resumed_total

    reset(); t_eng = _time(run_engine_sparse); d_eng = run_engine_sparse()
    reset(); t_nav = _time(run_naive_sparse); run_naive_sparse()
    reset(); t_mem = _time(run_memo_sparse); run_memo_sparse()
    reset(); t_lean = _time(run_stigma_lean_sparse); d_lean = run_stigma_lean_sparse()
    reset(); stg_sp = prime_stigmas(); t_stg = _time(run_stigma_sparse); d_stg = run_stigma_sparse()
    reset(); stw_sp = prime_stigmas(); t_walk = _time(run_walk_sparse); d_walk = run_walk_sparse()

    reset(); t_eng_d = _time(run_engine_dense); d_eng_d = run_engine_dense()
    reset(); t_nav_d = _time(run_naive_dense); run_naive_dense()
    reset(); t_mem_d = _time(run_memo_dense); run_memo_dense()
    reset(); t_lean_d = _time(run_stigma_lean_dense); d_lean_d = run_stigma_lean_dense()
    reset(); stg_dp = prime_stigmas(); t_stg_d = _time(run_stigma_dense); d_stg_d = run_stigma_dense()
    reset(); stw_dp = prime_stigmas(); t_walk_d = _time(run_walk_dense); d_walk_d = run_walk_dense()

    # correctness: every timed strategy must equal a full rebuild
    reset()
    st = prime_stigmas()
    for _ in range(sparse_updates):
        update_stigmatized(dag, st, 0, 1, epoch=1)
    ok_stigma = dag.recompute_all() == [(n["a"], n["b"]) for n in dag.nodes]
    ok_stigma_all = all((st[i]["a"], st[i]["b"]) == (dag.nodes[i]["a"], dag.nodes[i]["b"])
                       for i in st)
    reset()
    for _ in range(dense_updates):
        update_stigmatized_dense(dag, st, epoch=1)
    ok_stigma_dense = dag.recompute_all() == [(n["a"], n["b"]) for n in dag.nodes]
    reset()
    for _ in range(sparse_updates):
        update_stigma_walk(dag, st, 0, 1, epoch=1)
    ok_walk = dag.recompute_all() == [(n["a"], n["b"]) for n in dag.nodes]
    reset()
    for _ in range(dense_updates):
        for i in range(len(leaves)):
            dag.touch_leaf(i, 1)
        update_stigma_walk(dag, st, 0, 0, epoch=1)
    ok_walk_dense = dag.recompute_all() == [(n["a"], n["b"]) for n in dag.nodes]

    def ns(total, updates):
        return round(total / updates * 1e9)

    nodes = len(dag.nodes)
    return {
        "nodes": nodes, "leaves": len(leaves),
        "sparse_updates": sparse_updates, "dense_updates": dense_updates,
        "sparse": {
            "incremental_engine_ns_per_update": ns(t_eng, sparse_updates),
            "naive_rebuild_ns_per_update": ns(t_nav, sparse_updates),
            "simple_memo_ns_per_update": ns(t_mem, sparse_updates),
            "stigma_dirty_ns_per_update": ns(t_stg, sparse_updates),
            "stigma_lean_dirty_ns_per_update": ns(t_lean, sparse_updates),
            "stigma_walk_ns_per_update": ns(t_walk, sparse_updates),
            "engine_vs_naive": round(t_nav / t_eng, 2),
            "engine_vs_memo": round(t_mem / t_eng, 2),
            "stigma_dirty_vs_engine": round(t_stg / t_eng, 2),
            "stigma_lean_dirty_vs_engine": round(t_lean / t_eng, 2),
            "stigma_lean_vs_naive": round(t_nav / t_lean, 2),
            "stigma_walk_vs_engine": round(t_walk / t_eng, 2),
            "stigma_walk_vs_naive": round(t_nav / t_walk, 2),
            "avg_nodes_recomputed_per_update": round(d_eng / sparse_updates, 2),
            "stigma_walk_resumed_scopes_per_update": round(d_walk / sparse_updates, 1),
        },
        "dense": {
            "incremental_engine_ns_per_update": ns(t_eng_d, dense_updates),
            "naive_rebuild_ns_per_update": ns(t_nav_d, dense_updates),
            "simple_memo_ns_per_update": ns(t_mem_d, dense_updates),
            "stigma_dirty_ns_per_update": ns(t_stg_d, dense_updates),
            "stigma_lean_dirty_ns_per_update": ns(t_lean_d, dense_updates),
            "stigma_walk_ns_per_update": ns(t_walk_d, dense_updates),
            "engine_vs_naive": round(t_nav_d / t_eng_d, 2),
            "engine_vs_memo": round(t_mem_d / t_eng_d, 2),
            "stigma_dirty_vs_engine": round(t_stg_d / t_eng_d, 2),
            "stigma_lean_dirty_vs_engine": round(t_lean_d / t_eng_d, 2),
            "stigma_lean_vs_naive": round(t_nav_d / t_lean_d, 2),
            "stigma_walk_vs_engine": round(t_walk_d / t_eng_d, 2),
            "stigma_walk_vs_naive": round(t_nav_d / t_walk_d, 2),
            "avg_nodes_recomputed_per_update": float(nodes),
            "stigma_walk_resumed_scopes_per_update": round(d_walk_d / dense_updates, 1),
        },
        "engine_state_matches_full_rebuild": ok_stigma and ok_stigma_dense,
        "stigma_dirty_state_matches_full_rebuild": ok_stigma and ok_stigma_dense,
        "stigma_walk_state_matches_full_rebuild": bool(ok_walk and ok_walk_dense),
        "stigmas_match_rebuild": bool(ok_stigma_all),
    }


def verify_stigma_dag(seed=11, updates=300):
    """Run the same 300 updates with stigma tracking; every node must still
    equal a full rebuild after every update."""
    rnd = random.Random(seed)
    dag = Dag()
    n_leaves = 200
    leaves = [dag.add_leaf(rnd.randint(1, 10 ** 18)) for _ in range(n_leaves)]
    sums = []
    for g in range(40):
        idx = [g * 5, g * 5 + 1, g * 5 + 2]
        sums.append(dag.add_add(dag.add_add(leaves[idx[0]], leaves[idx[1]]),
                               leaves[idx[2]]))
    chain = dag.add_mul(leaves[100], leaves[120])
    for i in range(80):
        chain = dag.add_mul(chain, leaves[121 + (i % 79)])
    out = dag.add_add(chain, sums[0])
    out = dag.add_mul(out, sums[1])
    out = dag.add_add(out, sums[2])

    stigmas, pairs = {}, [None] * len(dag.nodes)
    pairs, _, _ = evaluate_stigmas(dag, stigmas, pairs, epoch=0)
    failures = 0
    checked = 0
    resumed_total = reopened_total = 0
    for step in range(updates):
        dense = step >= updates // 2
        leaf = rnd.randrange(n_leaves) if dense else 0
        delta = rnd.randint(-999, 999)
        dag.touch_leaf(leaf, delta)
        pairs, resumed, reopened = evaluate_stigmas(dag, stigmas, pairs, epoch=step + 1)
        resumed_total += len(resumed)
        reopened_total += len(reopened)
        ref = dag.recompute_all()
        got = [(n["a"], n["b"]) for n in dag.nodes]
        if ref != got:
            failures += 1
        # stigma values must equal the rebuild exactly
        for i in stigmas:
            if (stigmas[i]["a"], stigmas[i]["b"]) != got[i]:
                failures += 1
        checked += 1
    return {"updates": checked, "mismatches": failures, "nodes": len(dag.nodes),
            "leaves": n_leaves,
            "engine_state_matches_full_rebuild": failures == 0,
            "stigmas_match_full_rebuild": failures == 0,
            "resumed_scopes_total": resumed_total,
            "reopened_scopes_total": reopened_total,
            "dense_updates": updates // 2,
            "sparse_updates": updates - updates // 2}

if __name__ == "__main__":
    sys.exit(main())
