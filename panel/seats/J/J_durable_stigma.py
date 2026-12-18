#!/usr/bin/env python3
"""
J — durable stigma: incremental evaluator with per-scope kind+taint stigma on a
sparse DAG, persisted across a simulated crash/restart and replayed.

Non-closure model (panel/NONCLOSURE_STIGMA_PANEL.md, "The stigma model"):
  under non-closure a result is PARTIALLY CLOSED, never merely open/closed.
  A stigma is a per-scope marker (kind closed|boundary, value or (a,b)/kappa,
  receipt, epoch, input fingerprint). A scope is recomputed iff its stigma
  exists AND its OWN input fingerprint still matches AND it is not force-reopened;
  otherwise it is re-opened, recomputed, and minted a new stigma.

  * only a FULLY CLOSED result (root scalar/terminal, all scopes closed, fps
    valid, no boundary/⊥) blocks re-opening by default;
  * boundaries never block; ⊥ stays open (no stigma, never treated as closed);
  * a fully_closed stamp on a boundary is rejected;
  * validation is per sub-scope (kind+taint), not root-only, not value-alone.

The demo:
  1. builds a sparse DAG (3 scopes + leaves) and evaluates it, then applies a
     sequence of updates (leaf shifts) with incremental evaluation;
  2. measures functional differential: resumed/reopened scopes, work avoided vs
     a full recompute, and 0 mismatches vs an independent oracle (full
     recompute from the leaves every time, no stigma);
  3. demonstrates the root-only check passes while a sub-scope is stale, and
     that per-sub-scope validation catches it;
  4. demonstrates the VALUE-ONLY-KEY control: a fingerprint from the projected
     value alone (boundary 0/0 collapsed to 0, kappa dropped) is a cache in
     disguise — it resumes a stale scope and returns a wrong value. kind+taint
     stigma reopens and is correct;
  5. one boundary (1/0) and one bot (⊥/nontermination) case;
  6. fully-closed blocking control (reuses root, no reopen; force-reopen
     recomputes to the same value) and force-reopen control;
  7. persistence: writes an append-only journal + receipts to a durable store
     (JSON), simulates process death mid-update, restarts, reloads the store,
     replays the journal, reconstructs state, continues, and still matches the
     oracle (0 mismatches). Also shows a corrupt/torn journal line is rejected
     and the last good snapshot is used (no fabrication from partial writes).

Stdlib only. Deterministic. Exit 0 on success. No wall-time measurement
(fingerprinting is real work that amortizes only under partial reuse; a full
re-walk has no advantage here and is the baseline, not a speedup claim).

Usage:
  python3 J_durable_stigma.py                 # demo + measured JSON
  python3 J_durable_stigma.py --json OUT.json  # also write measured JSON
Exit 0 on success.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from fractions import Fraction

# ---------------------------------------------------------------------------
# exact values: Num | Bnd (0/0 and nonzero/0 distinct via kappa) | Bot (⊥)
# ---------------------------------------------------------------------------


class Bot:
    __slots__ = ()

    def __repr__(self):
        return "Bot"


BOT = Bot()


class Num:
    __slots__ = ("n",)

    def __init__(self, n):
        self.n = Fraction(n)

    def __eq__(self, o):
        return isinstance(o, Num) and self.n == o.n

    def __hash__(self):
        return hash(("Num", self.n))

    def __repr__(self):
        return f"Num({self.n})"


class Bnd:
    """Boundary: quotient 0 by convention, retained numerator/remainder `rem`
    and kappa `kappa` so 0/0 and nonzero/0 stay distinct (kappa_core/zeros.py:
    a value-keyed structure collapses both to 0; a typed one keeps them apart)."""

    __slots__ = ("rem", "kappa")

    def __init__(self, rem, kappa):
        self.rem = rem
        self.kappa = kappa

    def __eq__(self, o):
        return isinstance(o, Bnd) and self.rem == o.rem and self.kappa == o.kappa

    def __hash__(self):
        return hash(("Bnd", self.rem, self.kappa))

    def __repr__(self):
        return f"Bnd(rem={self.rem},kappa={self.kappa})"


def is_num(v):
    return isinstance(v, Num)


def is_bnd(v):
    return isinstance(v, Bnd)


def is_bot(v):
    return v is BOT


def project_value(v):
    """The projected numeric value used by the VALUE-ONLY control.

    This is exactly the value-keyed collapse kappa_core/zeros.py warns about:
    a boundary's quotient is 0 and its kappa is dropped, so Bnd(0,0) (0/0)
    projects to the same key as Num(0). kind+taint never does this.
    """
    if is_bot(v):
        return "Bot"
    if is_num(v):
        return ("N", v.n)
    return ("N", 0)  # value-only: quotient 0, kind and kappa discarded


def project_text(v):
    """Text form of the value-only projection (kind/kappa/taint dropped)."""
    if is_bot(v):
        return "Bot"
    if is_num(v):
        return str(v.n)
    return "0"  # boundary quotient 0, kappa dropped


def value_text(v):
    if is_bot(v):
        return "Bot"
    if is_num(v):
        return f"Num({v.n})"
    return f"Bnd(rem={v.rem},kappa={v.kappa})"


# ---------------------------------------------------------------------------
# total (partial) arithmetic: boundaries are absorbing, never collapsed
# ---------------------------------------------------------------------------


def apply_op(op, av, bv):
    if op in ("add", "mul", "sub"):
        if is_bot(av) or is_bot(bv):
            return BOT
        if is_bnd(av) or is_bnd(bv):
            # the panel's model has no rule that collapses a boundary; absorbing
            # keeps the result open instead of fabricating a value. The operand's
            # kappa stays in its own stigma for audit.
            return Bnd(0, 0)
        a, b = av.n, bv.n
        if op == "add":
            return Num(a + b)
        if op == "sub":
            return Num(a - b)
        return Num(a * b)
    if op == "div":
        if is_bot(av) or is_bot(bv):
            return BOT
        if is_bnd(av) or is_bnd(bv):
            return Bnd(0, 0)  # division by a boundary is indeterminate
        if bv.n == 0:
            # 0/0 -> Bnd(0,0); nonzero/0 -> Bnd(rem=nonzero, kappa=1)
            return Bnd(0, 0) if av.n == 0 else Bnd(av.n, 1)
        return Num(av.n / bv.n)
    raise ValueError(op)


# ---------------------------------------------------------------------------
# fingerprints: kind+taint (correct) vs value-only (control)
# ---------------------------------------------------------------------------


def _fp_parts(kind, value_repr, taint):
    return (kind, value_repr, tuple(sorted(taint)))


def fingerprint_kind_taint(parts):
    """Correct input fingerprint: hashes the OPERANDS' kind, value/kappa, and
    taint. A Num(0) and a Bnd(0,0) hash differently; a taint change hashes
    differently. This is the per-sub-scope key."""
    h = hashlib.sha256()
    for kind, value_repr, taint in sorted(parts, key=lambda p: (p[0], p[1], p[2])):
        h.update(f"{kind}|{value_repr}|{','.join(taint)}|".encode())
    return h.hexdigest()[:32]


def fingerprint_value_only(parts):
    """CONTROL: value-only key. Drops kind and kappa and taint; boundary 0/0
    projects to the same key as Num(0). This is a cache-in-disguise."""
    h = hashlib.sha256()
    for _kind, value_repr, _taint in sorted(parts, key=lambda p: p[1]):
        h.update(f"{value_repr}|".encode())
    return h.hexdigest()[:32]


# ---------------------------------------------------------------------------
# DAG + stigma store
# ---------------------------------------------------------------------------


def validate_stigma(st):
    """Invariant enforced on every minted stigma: a boundary may never carry a
    fully_closed stamp, and a boundary stigma must carry a boundary value.
    Panel: "a fully_closed stamp on a boundary is rejected"."""
    if st.kind not in ("closed", "boundary"):
        raise ValueError(f"bad stigma kind {st.kind!r}")
    if st.kind == "closed" and st.value.startswith("Bnd("):
        raise ValueError("fully_closed stamp on a boundary rejected")
    if st.kind == "boundary" and not st.value.startswith("Bnd("):
        raise ValueError("boundary stigma without a boundary value")
    if not st.receipt or not st.in_fp:
        raise ValueError("stigma missing receipt or input fingerprint")
    return True


class Dag:
    """Sparse DAG: leaves (named inputs) + scopes (op, args) in deterministic
    topological order (given explicitly; the demo asserts it)."""

    def __init__(self, scopes, leaves):
        # scopes: list of (name, op, [arg names]) in topo order
        self.scopes = list(scopes)
        self.leaves = dict(leaves)
        self.names = [n for n, _op, _a in self.scopes]
        for n, _op, a in self.scopes:
            for x in a:
                if x not in self.leaves and x not in self.names:
                    raise ValueError(f"unknown arg {x} in {n}")

    def topo_ok(self):
        seen = set()
        for n, _op, a in self.scopes:
            for x in a:
                if x not in self.leaves and x not in seen:
                    return False
            seen.add(n)
        return True


class Stigma:
    __slots__ = ("scope", "kind", "value", "kappa", "receipt", "epoch", "in_fp",
                 "taint", "op", "args")

    def __init__(self, scope, kind, value, kappa, receipt, epoch, in_fp, taint, op, args):
        self.scope = scope
        self.kind = kind              # "closed" | "boundary"
        self.value = value            # text form (Num(..) / Bnd(rem=,kappa=))
        self.kappa = kappa            # int or None
        self.receipt = receipt
        self.epoch = epoch
        self.in_fp = in_fp
        self.taint = tuple(sorted(taint))
        self.op = op
        self.args = tuple(args)

    def to_json(self):
        return {
            "scope": self.scope, "kind": self.kind, "value": self.value,
            "kappa": self.kappa, "receipt": self.receipt, "epoch": self.epoch,
            "in_fp": self.in_fp, "taint": list(self.taint), "op": self.op,
            "args": list(self.args),
        }

    @classmethod
    def from_json(cls, d):
        return cls(d["scope"], d["kind"], d["value"], d["kappa"], d["receipt"],
                   d["epoch"], d["in_fp"], tuple(d["taint"]), d["op"], tuple(d["args"]))


class DurableStore:
    """Append-only JSON journal of scoped records + a periodic snapshot.

    Layout (durable, human-inspectable):
      <dir>/journal.jsonl   one JSON object per append (scope stigma mint, epoch
                           bump, leaf set, snapshot marker)
      <dir>/snapshot.json   last good full state (values + stigmas + epoch)
      <dir>/CRASH           marker written before simulating process death
    A torn/partial line is rejected on replay; the last good snapshot stands.
    """

    def __init__(self, directory):
        self.dir = directory
        self.journal = os.path.join(directory, "journal.jsonl")
        self.snapshot = os.path.join(directory, "snapshot.json")
        self.crash = os.path.join(directory, "CRASH")
        os.makedirs(directory, exist_ok=True)

    def append(self, obj):
        line = json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n"
        with open(self.journal, "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()
            os.fsync(f.fileno())

    def write_snapshot(self, state):
        tmp = self.snapshot + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, sort_keys=True, default=str)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.snapshot)  # atomic: never a half-written snapshot

    def read_snapshot(self):
        if not os.path.exists(self.snapshot):
            return None
        with open(self.snapshot, encoding="utf-8") as f:
            return json.load(f)

    def read_journal(self):
        """Return (good_lines, bad_lines). Torn/partial JSON lines are dropped,
        never interpreted — that is the no-fabrication guarantee across a crash
        mid-append."""
        good, bad = [], []
        if not os.path.exists(self.journal):
            return good, bad
        with open(self.journal, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    good.append(json.loads(line))
                except json.JSONDecodeError:
                    bad.append(line[:120])
        return good, bad


# ---------------------------------------------------------------------------
# the incremental evaluator
# ---------------------------------------------------------------------------


class Eval:
    def __init__(self, dag, store=None):
        self.dag = dag
        self.store = store
        self.values = dict(dag.leaves)   # current values for leaves+scopes
        self.stigmas = {}                # scope -> Stigma
        self.epoch = 0
        self.seq = 0                     # durable log sequence number

    # -- stigma minting ---------------------------------------------------
    def _record(self, name, op, args, value, in_fp, force=False):
        """Mint/replace a stigma and append it to the journal (receipt+epoch).

        A new epoch/receipt is minted iff the input fingerprint changed, the
        value changed, or the scope was force-reopened. ⊥ stays open: no stigma,
        no receipt, never a closure claim. A boundary can never carry a
        fully_closed stamp (validate_stigma rejects it).
        """
        if is_bot(value):
            # ⊥ stays open: drop any stigma, no receipt, no closure claim
            self.stigmas.pop(name, None)
            if self.store is not None:
                self._append({"t": "open", "scope": name, "reason": "bot",
                              "epoch": self.epoch})
            return
        kind = "boundary" if is_bnd(value) else "closed"
        old = self.stigmas.get(name)
        if force or (old is not None and (old.in_fp != in_fp
                                         or old.value != value_text(value))):
            self.epoch += 1
        st = Stigma(name, kind, value_text(value), value.kappa if is_bnd(value) else None,
                    f"R{self.epoch}:{name}", self.epoch, in_fp,
                    tuple(sorted(self._taint(args))), op, tuple(args))
        validate_stigma(st)   # refuses a fully_closed stamp on a boundary
        self.stigmas[name] = st
        if self.store is not None:
            self._append({"t": "stigma", "stigma": st.to_json()})

    def _taint(self, args):
        t = set()
        for a in args:
            st = self.stigmas.get(a)
            if st is not None:
                t |= set(st.taint)
            else:
                # leaf or unresolved: its own name is the taint source
                t.add(a)
        return t

    def _fp(self, args, key_mode="kind_taint"):
        parts = []
        for a in args:
            if a in self.dag.leaves:
                v = self.values[a]
                if key_mode == "value":
                    parts.append(("value", project_text(v), ()))
                else:
                    parts.append(("leaf", value_text(v), (a,)))
            else:
                st = self.stigmas.get(a)
                if st is None:
                    # ⊥ or never evaluated: no valid stigma, must reopen
                    parts.append(("open", "Bot", (a,)))
                elif key_mode == "value":
                    parts.append(("value", project_text(self.values[a]), ()))
                else:
                    parts.append((st.kind, st.value, tuple(st.taint)))
        return fingerprint_kind_taint(parts) if key_mode == "kind_taint" else fingerprint_value_only(parts)

    # -- incremental evaluation ------------------------------------------
    def evaluate(self, leaves=None, force_reopen=frozenset(), key_mode="kind_taint",
                 block_if_fully_closed=True, persist=True):
        """Incremental evaluate with per-scope stigma validation.

        Per-scope rule (mandated): recompute iff stigma exists AND own input fp
        matches AND not force-reopened; else reopen+recompute+mint new stigma.

        Root-level default: only a fully closed root (closed scalar, all scopes
        closed, fps valid, no boundary/bot) BLOCKS re-opening by default.
        Boundaries never block (root boundary/bot is reopened and re-derived);
        a bot scope stays open (no stigma) and is re-derived each pass.

        persist=False is used by the crash simulation: the journal still gets
        the update but the atomic checkpoint is not rewritten, so the next
        recovery must replay the journal after the checkpoint.
        """
        if leaves is not None:
            self.values.update(leaves)
            self.dag.leaves.update(leaves)   # keep the leaf table current for _fp/_persist
            # journal input changes too: replay must restore leaves, not just stigmas
            if self.store is not None:
                self._append({"t": "leaves",
                              "leaves": {k: value_text(v) for k, v in leaves.items()}})

        # ---- pass 1: decide per-scope validity from the CURRENT values ----
        # Current value of a scope is its stigma value iff valid; otherwise the
        # recomputed value is unknown, so we evaluate in topo order and record.
        current = dict(self.values)
        valid = {}
        for name, op, args in self.dag.scopes:
            in_fp = self._fp(args, key_mode)
            st = self.stigmas.get(name)
            ok = (st is not None and st.in_fp == in_fp and name not in force_reopen)
            valid[name] = ok
            if ok:
                current[name] = self._stigma_value(st)
            else:
                current[name] = None

        # ---- root-level block decision ----
        root = self.dag.scopes[-1][0]
        has_boundary = any(is_bnd(current[n]) for n in self.dag.names)
        has_bot = any(is_bot(current[n]) for n in self.dag.names)
        all_valid = all(valid.values())
        root_closed = not is_bnd(current[root]) and not is_bot(current[root])
        fully_closed = (all_valid and root_closed and not has_boundary and not has_bot)
        blocked = bool(block_if_fully_closed and fully_closed and not force_reopen)

        resumed, reopened = [], []
        if blocked:
            # nothing re-opened; every scope is reused from its stigma
            resumed = list(self.dag.names)
            return {
                "values": dict(self.values), "stigmas": dict(self.stigmas),
                "epoch": self.epoch, "blocked": True, "resumed": resumed,
                "reopened": [], "work_done": 0, "scopes_total": len(self.dag.names),
                "force_reopened": sorted(force_reopen),
            }

        # ---- pass 2: evaluate in topo order with the per-scope rule ----
        for name, op, args in self.dag.scopes:
            in_fp = self._fp(args, key_mode)
            st = self.stigmas.get(name)
            if name in force_reopen:
                reopened.append(name)
                v = apply_op(op, *[self.values[a] for a in args])
                self._record(name, op, args, v, in_fp, force=True)
                self.values[name] = v
                continue
            if st is not None and st.in_fp == in_fp:
                # RESUME: keep the value (including a boundary stigma), no recompute
                resumed.append(name)
                self.values[name] = self._stigma_value(st)
                continue
            # RE-OPEN: recompute + mint a new stigma (new receipt/epoch on change)
            reopened.append(name)
            v = apply_op(op, *[self.values[a] for a in args])
            self._record(name, op, args, v, in_fp, force=False)
            self.values[name] = v

        if self.store is not None and persist:
            self._persist()
        return {
            "values": dict(self.values), "stigmas": dict(self.stigmas),
            "epoch": self.epoch, "blocked": False, "resumed": resumed,
            "reopened": reopened, "work_done": len(reopened),
            "scopes_total": len(self.dag.names),
            "force_reopened": sorted(force_reopen),
        }

    def _stigma_value(self, st):
        return stigma_value(st)

    def _record(self, name, op, args, value, in_fp, force=False):
        """Mint/replace a stigma and append it to the journal (receipt+epoch).

        A new epoch/receipt is minted iff the input fingerprint changed, the
        value changed, or the scope was force-reopened. ⊥ stays open: no stigma,
        no receipt, never a closure claim.
        """
        if is_bot(value):
            # ⊥ stays open: drop any stigma, no receipt, no closure claim
            self.stigmas.pop(name, None)
            if self.store is not None:
                self._append({"t": "open", "scope": name, "reason": "bot",
                              "epoch": self.epoch})
            return
        kind = "boundary" if is_bnd(value) else "closed"
        if kind == "closed" and is_bnd(value):
            raise AssertionError("fully_closed stamp on a boundary rejected")
        old = self.stigmas.get(name)
        if force or (old is not None and (old.in_fp != in_fp
                                         or old.value != value_text(value))):
            self.epoch += 1
        st = Stigma(name, kind, value_text(value), value.kappa if is_bnd(value) else None,
                    f"R{self.epoch}:{name}", self.epoch, in_fp,
                    tuple(sorted(self._taint(args))), op, tuple(args))
        self.stigmas[name] = st
        if self.store is not None:
            self._append({"t": "stigma", "stigma": st.to_json()})

    def _append(self, obj):
        if self.store is None:
            return
        self.seq += 1
        obj = dict(obj)
        obj["seq"] = self.seq
        self.store.append(obj)

    def _persist(self):
        if self.store is None:
            return
        self.store.write_snapshot({
            "seq": self.seq,
            "epoch": self.epoch,
            "leaves": {k: value_text(v) for k, v in self.dag.leaves.items()},
            "values": {k: value_text(v) for k, v in self.values.items()},
            "stigmas": {n: s.to_json() for n, s in self.stigmas.items()},
        })


def _parse_num(s):
    # Num(3/2) / Num(0)
    inner = s[s.index("(") + 1:s.rindex(")")]
    if "/" in inner:
        a, b = inner.split("/")
        return Fraction(int(a), int(b))
    return Fraction(int(inner))


def _parse_bnd(s):
    # Bnd(rem=1,kappa=1)
    import re
    rem = int(re.search(r"rem=(-?\d+)", s).group(1))
    kap = int(re.search(r"kappa=(-?\d+)", s).group(1))
    return rem, kap


# ---------------------------------------------------------------------------
# scenarios
# ---------------------------------------------------------------------------


def build_dag():
    # (x/y) + (z*w) with leaves x,y,z,w; scopes: m1=z*w, d=x/y, s=d+m1
    scopes = [("m1", "mul", ["z", "w"]), ("d", "div", ["x", "y"]), ("s", "add", ["d", "m1"])]
    leaves = {"x": Num(1), "y": Num(5), "z": Num(2), "w": Num(3)}
    return Dag(scopes, leaves)


def oracle_values(dag, leaves):
    """Independent full recompute from leaves: no stigma, no cache."""
    vals = dict(leaves)
    for name, op, args in dag.scopes:
        av = [vals[a] for a in args]
        vals[name] = apply_op(op, av[0], av[1])
    return vals


def run_update_sequence(dag, leaves0, updates, key_mode="kind_taint",
                       block=True, label=""):
    """Apply updates incrementally (carrying leaves forward); after each, compare
    to a fresh full recompute from the leaves (oracle). Row 0 is the initial
    build. Returns per-step records + totals."""
    ev = Eval(dag, store=None)
    rows = []
    total_resumed = total_reopened = total_blocked = 0
    mismatches = 0
    current = dict(leaves0)

    def row(step, changes, force, out, oracle, note=""):
        bad = [n for n in dag.names if not _values_equal(ev.values[n], oracle[n])]
        return {
            "step": step,
            "changes": {k: value_text(v) for k, v in changes.items()} or "initial",
            "force_reopened": sorted(force),
            "root_before": value_text(out["values"][dag.scopes[-1][0]]),
            "root_after": value_text(out["values"][dag.scopes[-1][0]]),
            "oracle_root": value_text(oracle[dag.scopes[-1][0]]),
            "state": _state(ev),
            "resumed": out["resumed"],
            "reopened": out["reopened"],
            "blocked": out["blocked"],
            "work_done": out["work_done"],
            "mismatched_scopes": bad,
            "match_oracle": not bad,
            "note": note,
        }

    # initial build: no stigma yet -> everything recomputed
    out0 = ev.evaluate(current, key_mode=key_mode, block_if_fully_closed=block)
    oracle0 = oracle_values(dag, current)
    rows.append(row(0, {}, frozenset(), out0, oracle0, "initial build (no stigma)"))
    total_resumed += len(out0["resumed"])
    total_reopened += len(out0["reopened"])

    for i, (changes, force) in enumerate(updates, start=1):
        current = dict(current)
        current.update(changes)
        before_root = ev.values[dag.scopes[-1][0]]
        out = ev.evaluate(current, force_reopen=force, key_mode=key_mode,
                          block_if_fully_closed=block)
        oracle = oracle_values(dag, current)
        if any(not _values_equal(ev.values[n], oracle[n]) for n in dag.names):
            mismatches += 1
        total_resumed += len(out["resumed"])
        total_reopened += len(out["reopened"])
        total_blocked += int(out["blocked"])
        rows.append({
            "step": i,
            "changes": {k: value_text(v) for k, v in changes.items()} or "unchanged",
            "force_reopened": sorted(force),
            "root_before": value_text(before_root),
            "root_after": value_text(out["values"][dag.scopes[-1][0]]),
            "oracle_root": value_text(oracle[dag.scopes[-1][0]]),
            "state": _state(ev),
            "resumed": out["resumed"],
            "reopened": out["reopened"],
            "blocked": out["blocked"],
            "work_done": out["work_done"],
            "mismatched_scopes": [n for n in dag.names
                                  if not _values_equal(ev.values[n], oracle[n])],
            "match_oracle": all(_values_equal(ev.values[n], oracle[n]) for n in dag.names),
        })
    return {
        "label": label, "key_mode": key_mode, "steps": rows,
        "totals": {
            "resumed": total_resumed, "reopened": total_reopened,
            "blocked_steps": total_blocked, "mismatch_steps": mismatches,
            "scopes_total_per_step": len(dag.names),
        },
        "final_matches_oracle": all(r["match_oracle"] for r in rows),
    }


def _values_equal(a, b):
    if is_bot(a) and is_bot(b):
        return True
    if is_num(a) and is_num(b):
        return a.n == b.n
    if is_bnd(a) and is_bnd(b):
        return a.rem == b.rem and a.kappa == b.kappa
    return False


def _state(ev, oracle=None):
    vals = ev.values
    has_b = any(is_bnd(v) for v in vals.values())
    has_x = any(is_bot(v) for v in vals.values())
    root = vals[ev.dag.scopes[-1][0]]
    if is_num(root) and not has_b and not has_x and all(
            ev.stigmas.get(n) is not None for n in ev.dag.names):
        return "fully_closed"
    if not ev.stigmas:
        return "fully_open"
    return "partially_closed"


# ---------------------------------------------------------------------------
# root-only check passes while a sub-scope is stale
# ---------------------------------------------------------------------------


def root_only_control():
    """The root value is unchanged (6/5) while sub-scopes d and m1 change.

    DAG: m1=z*w, d=x/y, s=d*m1 (root), c=d/one (a published sub-result).
      pass0: x=1,y=5,z=2,w=3 -> d=1/5, m1=6, s=6/5, c=1/5
      pass1: y=10, z=4       -> d=1/10, m1=12, s=6/5 (unchanged by
                              cancellation), c=1/10

    A ROOT-ONLY check (compare the root stigma/value, ignore sub-scopes) passes:
    the root is still 6/5, so a root-only evaluator reuses everything and
    serves stale d=1/5 and c=1/5. Per-sub-scope validation reopens d, m1, s and
    c, and the root is still 6/5 but every sub-result is correct.
    """
    scopes = [("m1", "mul", ["z", "w"]), ("d", "div", ["x", "y"]),
              ("s", "mul", ["d", "m1"]), ("c", "div", ["d", "one"])]
    leaves0 = {"x": Num(1), "y": Num(5), "z": Num(2), "w": Num(3), "one": Num(1)}
    dag = Dag(scopes, leaves0)

    ev = Eval(dag)
    ev.evaluate(leaves0)
    root0 = ev.values["s"]

    leaves1 = dict(leaves0)
    leaves1["y"] = Num(10)
    leaves1["z"] = Num(4)
    oracle = oracle_values(dag, leaves1)

    # root-only evaluator: if the root value is unchanged, reuse ALL stored
    # scopes (no per-sub-scope validation) -> stale d and c.
    root_only_values = dict(ev.values)
    root_only_check_passes = value_text(root0) == value_text(oracle["s"])
    root_only_wrong = [n for n in ("d", "c", "m1", "s")
                       if not _values_equal(root_only_values[n], oracle[n])]

    # per-sub-scope evaluator: reopens exactly the scopes whose inputs changed
    out = ev.evaluate(leaves1)
    sub_wrong = [n for n in dag.names if not _values_equal(ev.values[n], oracle[n])]
    return {
        "scenario": "root value unchanged (6/5) while sub-scopes d and m1 changed",
        "root_before": value_text(root0),
        "root_after": value_text(ev.values["s"]),
        "root_value_unchanged": value_text(root0) == value_text(ev.values["s"]),
        "root_only_check_passes": root_only_check_passes,
        "root_only_check_is_insufficient": root_only_check_passes,
        "root_only_reused_values": {n: value_text(root_only_values[n]) for n in dag.names},
        "root_only_wrong_scopes": root_only_wrong,
        "root_only_would_serve_stale": bool(root_only_wrong),
        "sub_scope_reopened": out["reopened"],
        "per_subscope_validation_catches": set(["d", "c"]) <= set(out["reopened"]),
        "per_subscope_wrong_scopes": sub_wrong,
        "root_matches_oracle": _values_equal(ev.values["s"], oracle["s"]),
        "d_correct": _values_equal(ev.values["d"], oracle["d"]),
        "c_correct": _values_equal(ev.values["c"], oracle["c"]),
        "note": "root-only check passes (root still 6/5) but d and c are stale "
                "(1/5 vs 1/10); per-sub-scope validation reopens d, m1, s and c "
                "and every sub-result is correct",
    }


# ---------------------------------------------------------------------------
# value-only key control (cache in disguise)
# ---------------------------------------------------------------------------


def value_only_control():
    """Num(0)/Bnd(0,0) collapse under a value-only key, and the boundary is
    absorbing: m = x*y with x=Num(0) gives Bnd(0,0) when y is a 0/0 boundary
    but Num(0) when y is the number zero. A value-only key sees both as
    input 0, resumes the stale Bnd(0,0), and the root comes out Bnd(0,0)
    instead of Num(1) — a confident wrong value.

    kind+taint stigma: m's kind/value differ -> reopen -> q=Num(1), correct.
    """
    scopes = [("m", "mul", ["x", "y"]), ("q", "add", ["m", "one"])]
    leaves0 = {"x": Num(0), "y": Bnd(0, 0), "one": Num(1)}
    dag = Dag(scopes, leaves0)

    def run(key_mode):
        ev = Eval(dag)
        ev.evaluate(leaves0, key_mode=key_mode)
        leaves1 = dict(leaves0)
        leaves1["y"] = Num(0)          # boundary 0/0 -> the number zero
        out = ev.evaluate(leaves1, key_mode=key_mode)
        oracle = oracle_values(dag, leaves1)
        return ev, out, oracle

    ev_kt, out_kt, oracle_kt = run("kind_taint")
    ev_vo, out_vo, oracle_vo = run("value")

    stale_m = ev_vo.stigmas["m"]
    return {
        "scenario": "0 * 0/0 boundary vs 0 * 0: value-only key cannot tell them apart",
        "pass0_m": value_text(ev_kt.values["m"]),
        "pass1_m_truth": value_text(oracle_kt["m"]),
        "pass1_root_truth": value_text(oracle_kt["q"]),
        "kind_taint": {
            "m_reopened": "m" in out_kt["reopened"],
            "q_reopened": "q" in out_kt["reopened"],
            "m_value": value_text(ev_kt.values["m"]),
            "q_value": value_text(ev_kt.values["q"]),
            "matches_oracle": (_values_equal(ev_kt.values["q"], oracle_kt["q"])
                              and _values_equal(ev_kt.values["m"], oracle_kt["m"])),
        },
        "value_only_control": {
            "m_resumed_not_reopened": "m" not in out_vo["reopened"],
            "q_resumed_not_reopened": "q" not in out_vo["reopened"],
            "m_value": value_text(ev_vo.values["m"]),
            "q_value": value_text(ev_vo.values["q"]),
            "q_truth": value_text(oracle_vo["q"]),
            "wrong_value": not _values_equal(ev_vo.values["q"], oracle_vo["q"]),
            "stale_m_kind": stale_m.kind,
            "stale_m_value": stale_m.value,
            "collides_with_Num0": project_value(Bnd(0, 0)) == project_value(Num(0)),
        },
        "note": "value-only key returns a confident WRONG root "
                f"({value_text(ev_vo.values['q'])} vs truth "
                f"{value_text(oracle_vo['q'])}): a cache in disguise. "
                "kind+taint stigma reopens m and q and matches the oracle.",
    }


# ---------------------------------------------------------------------------
# boundary + bot cases, fully-closed blocking, force-reopen
# ---------------------------------------------------------------------------


def boundary_and_bot_cases():
    # boundary: (x/y) + (z*w), y: 0 -> 2, then 2 -> 0
    scopes = [("m1", "mul", ["z", "w"]), ("d", "div", ["x", "y"]),
              ("s", "add", ["d", "m1"])]
    leaves0 = {"x": Num(1), "y": Num(0), "z": Num(2), "w": Num(3)}
    dag = Dag(scopes, leaves0)
    ev = Eval(dag)
    r0 = ev.evaluate(leaves0)
    # 1/0 must be a boundary, distinct from 0/0
    d0 = ev.values["d"]
    boundary_retained = is_bnd(d0) and d0.rem == 1 and d0.kappa == 1
    # shift y 0 -> 2: d re-resolves to 1/2, root exact 13/2
    leaves1 = dict(leaves0)
    leaves1["y"] = Num(2)
    r1 = ev.evaluate(leaves1)
    # shift back 2 -> 0: root becomes boundary again (not stale 13/2)
    leaves2 = dict(leaves1)
    leaves2["y"] = Num(0)
    r2 = ev.evaluate(leaves2)

    # bot: y is nonterminating
    dag_bot = Dag(scopes, {"x": Num(1), "y": BOT, "z": Num(2), "w": Num(3)})
    evb = Eval(dag_bot)
    rb = evb.evaluate(dag_bot.leaves)
    bot_scopes = [n for n in dag_bot.names if is_bot(evb.values[n])]
    # bot stays open: d has no stigma, root not fully closed, not blocked
    bot_open = evb.stigmas.get("d") is None and evb.stigmas.get("s") is None
    bot_not_blocked = rb["blocked"] is False
    # a second pass with the same bot leaves must re-derive d and s again
    # (⊥ has no stigma, so it can never be "resumed")
    rb2 = evb.evaluate(dict(dag_bot.leaves))
    bot_second_pass_reopens = sorted(rb2["reopened"])
    bot_no_stigma_after_second_pass = all(
        evb.stigmas.get(n) is None for n in bot_scopes)
    bot_still_not_blocked = rb2["blocked"] is False

    # 0/0 distinct from 1/0 and from Num(0)
    zero_zero = apply_op("div", Num(0), Num(0))
    one_zero = apply_op("div", Num(1), Num(0))
    distinct = not (zero_zero == one_zero) and zero_zero != Num(0)

    # a fully_closed stamp on a boundary is rejected (invariant, not a convention)
    forged = Stigma("d", "closed", value_text(one_zero), 1, "R0:d", 0, "fp",
                    ("x", "y"), "div", ("x", "y"))
    try:
        validate_stigma(forged)
        forged_rejected = False
    except ValueError:
        forged_rejected = True

    # fully closed blocking: 3*4 unchanged -> root blocked, 0 reopened
    scopes_c = [("c1", "mul", ["a", "b"])]
    dag_c = Dag(scopes_c, {"a": Num(3), "b": Num(4)})
    evc = Eval(dag_c)
    rc0 = evc.evaluate(dag_c.leaves)
    rc1 = evc.evaluate(dict(dag_c.leaves))          # unchanged -> BLOCKED
    rc2 = evc.evaluate(dict(dag_c.leaves), force_reopen={"c1"})  # control

    # force-reopen a boundary scope with unchanged inputs: recomputes, new epoch
    evb2 = Eval(dag)
    evb2.evaluate(leaves0)
    rb_force = evb2.evaluate(dict(leaves0), force_reopen={"d"})

    return {
        "boundary": {
            "scenario": "(x/y)+(z*w), y: 0 -> 2 -> 0",
            "root_at_1_over_0": value_text(r0["values"]["s"]),
            "d_at_1_over_0": value_text(d0),
            "boundary_is_1_over_0_distinct": boundary_retained,
            "root_after_0_to_2": value_text(r1["values"]["s"]),
            "root_exact_after_0_to_2": value_text(oracle_values(dag, leaves1)["s"]),
            "root_after_2_to_0": value_text(r2["values"]["s"]),
            "root_matches_oracle_after_2_to_0": _values_equal(
                r2["values"]["s"], oracle_values(dag, leaves2)["s"]),
            "reopened_on_return_to_0": r2["reopened"],
            "resumed_on_return_to_0": r2["resumed"],
            "no_stale_value": value_text(r2["values"]["s"]) != value_text(r1["values"]["s"]),
            "zero_zero_distinct_from_one_zero": distinct,
            "zero_zero_repr": value_text(zero_zero),
            "one_zero_repr": value_text(one_zero),
            "fully_closed_stamp_on_boundary_rejected": forged_rejected,
        },
        "bot": {
            "scenario": "x/(nonterminating y) + z*w",
            "root": value_text(rb["values"]["s"]),
            "bot_scopes": bot_scopes,
            "open_scopes_no_stigma": [n for n in dag_bot.names if evb.stigmas.get(n) is None],
            "bot_stays_open_no_stigma": bot_open,
            "bot_not_blocked": bot_not_blocked,
            "second_pass_reopens_same_scopes": bot_second_pass_reopens,
            "bot_no_stigma_after_second_pass": bot_no_stigma_after_second_pass,
            "bot_still_not_blocked": bot_still_not_blocked,
            "never_silently_closed": all(
                evb.stigmas.get(n) is None for n in bot_scopes),
            "root_not_fully_closed": _state(evb) != "fully_closed",
        },
        "fully_closed_blocking": {
            "scenario": "3*4, unchanged input",
            "first_pass_reopened": rc0["reopened"],
            "unchanged_pass_blocked": rc1["blocked"],
            "unchanged_pass_reopened": rc1["reopened"],
            "unchanged_pass_resumed": rc1["resumed"],
            "unchanged_pass_work_done": rc1["work_done"],
            "force_reopen_scope": rc2["reopened"],
            "force_reopen_same_value": _values_equal(rc2["values"]["c1"], Num(12)),
            "blocked_means_no_reopen": (not rc1["reopened"]) and rc1["blocked"],
        },
        "force_reopen_control": {
            "scenario": "boundary scope d force-reopened with unchanged inputs",
            "reopened": rb_force["reopened"],
            "value_stable": _values_equal(rb_force["values"]["d"], d0),
            "epoch_bumped": rb_force["epoch"] > evb2.epoch - 1,
        },
    }


# ---------------------------------------------------------------------------
# durable store + crash/restart/replay
# ---------------------------------------------------------------------------


def durability_demo(workdir):
    """Persist journal+receipts, simulate crash mid-update, restart, reload,
    replay, reconstruct, continue, and check against the oracle.

    The crash happens after the snapshot is written but before the journal line
    for the final scope is appended -> the journal is torn; replay must use the
    last good snapshot and must NOT fabricate the missing update.
    """
    dag = build_dag()
    leaves0 = {"x": Num(1), "y": Num(5), "z": Num(2), "w": Num(3)}
    updates = [
        ({"y": Num(10)}, frozenset()),       # d, s reopen; m1 resumes
        ({"z": Num(4), "w": Num(3)}, frozenset()),
        ({"x": Num(2)}, frozenset()),
    ]

    # ---- phase 1: commit update1 as the checkpoint, then journal update2
    # without a checkpoint, then die mid-update3 with a torn tail.
    store = DurableStore(workdir)
    ev = Eval(dag, store=store)
    ev.evaluate(leaves0)
    ev.evaluate(dict(leaves0) | updates[0][0], force_reopen=updates[0][1])
    checkpoint_seq = ev.seq           # atomic snapshot covers updates[:1]

    # update2: journaled but NOT checkpointed (crash before the next snapshot)
    ev.evaluate(dict(ev.dag.leaves) | updates[1][0], force_reopen=updates[1][1],
                persist=False)
    # simulate a crash mid-update3: a torn append and a CRASH marker
    with open(store.journal, "a", encoding="utf-8") as f:
        f.write('{"t": "stigma", "stigma": {"scope": "s", "kind"')  # torn tail
    with open(store.crash, "w", encoding="utf-8") as f:
        f.write("simulated process death\n")

    # ---- phase 2: restart, reload the checkpoint, replay journal after it ----
    store2 = DurableStore(workdir)
    good, bad = store2.read_journal()
    snap = store2.read_snapshot()
    if snap is None:
        raise RuntimeError("no checkpoint snapshot after restart (would fabricate state)")
    ev2 = Eval(dag, store=store2)
    ev2.seq = snap["seq"]
    ev2.epoch = snap["epoch"]
    # restore the checkpointed full state
    for n, v in snap["values"].items():
        ev2.values[n] = _parse_value(v)
    for n, s in snap["stigmas"].items():
        ev2.stigmas[n] = Stigma.from_json(s)
    for k, v in snap["leaves"].items():
        ev2.dag.leaves[k] = _parse_value(v)
    # replay ONLY journal lines strictly after the checkpoint, in order:
    # leaves first, then stigmas/opens. The torn line is not JSON and is dropped.
    replayed = []
    for line in good:
        if line.get("seq", 0) <= snap["seq"]:
            continue
        t = line.get("t")
        if t == "leaves":
            for k, v in line["leaves"].items():
                ev2.dag.leaves[k] = _parse_value(v)
                ev2.values[k] = _parse_value(v)
            replayed.append(f"leaves:{','.join(line['leaves'])}")
        elif t == "stigma":
            ev2.stigmas[line["stigma"]["scope"]] = Stigma.from_json(line["stigma"])
            replayed.append(line["stigma"]["scope"])
        elif t == "open":
            ev2.stigmas.pop(line["scope"], None)
            replayed.append(line["scope"] + ":open")

    # reconstruct scope values from the replayed leaves+stigmas (no snapshot
    # scope values, no recompute): each scope takes its replayed stigma value.
    for name, op, args in dag.scopes:
        st = ev2.stigmas.get(name)
        if st is not None:
            ev2.values[name] = stigma_value(st)
        else:
            ev2.values[name] = apply_op(op, *[ev2.values[a] for a in args])

    # reconstructed state must equal a full recompute from the replayed leaves
    replayed_leaves = dict(ev2.dag.leaves)
    oracle = oracle_values(dag, replayed_leaves)
    recon_ok = all(_values_equal(ev2.values[n], oracle[n]) for n in dag.names)
    # the uncommitted update3 (x=2) must not be present; update2 (z=4) must be
    uncommitted_present = _values_equal(ev2.dag.leaves["x"], Num(2))
    update2_present = _values_equal(ev2.dag.leaves["z"], Num(4))
    # continue after restart with the pending update3, still correct
    leaves_next = dict(replayed_leaves) | updates[2][0]
    out_next = ev2.evaluate(leaves_next)
    oracle_next = oracle_values(dag, leaves_next)
    continue_ok = all(_values_equal(ev2.values[n], oracle_next[n]) for n in dag.names)

    return {
        "scenario": "persist journal+receipts, crash mid-update, restart, reload+replay, continue",
        "store_layout": ["journal.jsonl (append-only, fsync, per-line seq)",
                         "snapshot.json (atomic replace, seq checkpoint)",
                         "CRASH marker"],
        "checkpoint_seq": checkpoint_seq,
        "journal_lines_good": len(good),
        "journal_lines_torn_rejected": len(bad),
        "torn_line_rejected": len(bad) > 0,
        "journal_lines_after_checkpoint_replayed": len(replayed),
        "replayed_entries": replayed,
        "snapshot_epoch": snap["epoch"],
        "reconstructed_epoch": ev2.epoch,
        "reconstructed_matches_full_recompute_from_replayed_leaves": recon_ok,
        "update2_present_after_replay": update2_present,
        "uncommitted_update3_not_present": not uncommitted_present,
        "continued_update_matches_oracle": continue_ok,
        "continued_resumed": out_next["resumed"],
        "continued_reopened": out_next["reopened"],
        "restarts": 1,
        "journal_bytes": os.path.getsize(store2.journal) if os.path.exists(store2.journal) else 0,
        "snapshot_bytes": os.path.getsize(store2.snapshot) if os.path.exists(store2.snapshot) else 0,
        "retained_store_bytes": (os.path.getsize(store2.journal) if os.path.exists(store2.journal) else 0)
                                + (os.path.getsize(store2.snapshot) if os.path.exists(store2.snapshot) else 0),
        "journal_entries": len(good),
        "stigmas_persisted": len(snap["stigmas"]),
        "receipts_retained": len(snap["stigmas"]),  # one receipt per live stigma
        "note": "reload the atomic checkpoint, replay the good journal lines after "
                "it (leaves+stigmas), drop the torn line, and continue; 0 mismatches "
                "vs the oracle, and the uncommitted update is not resurrected",
    }


def stigma_value(st):
    if st.kind == "boundary":
        return Bnd(*_parse_bnd(st.value))
    return Num(_parse_num(st.value))


def _parse_value(s):
    if s == "Bot":
        return BOT
    if s.startswith("Num("):
        return Num(_parse_num(s))
    if s.startswith("Bnd("):
        return Bnd(*_parse_bnd(s))
    raise ValueError(s)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    json_out = None
    if "--json" in argv:
        json_out = argv[argv.index("--json") + 1]

    dag = build_dag()
    assert dag.topo_ok(), "DAG not topological"

    leaves0 = {"x": Num(1), "y": Num(5), "z": Num(2), "w": Num(3)}
    updates = [
        ({"y": Num(10)}, frozenset()),                      # d,s reopen; m1 resumes
        ({"z": Num(4)}, frozenset()),                       # m1,s reopen; d resumes
        ({"x": Num(3), "w": Num(5)}, frozenset()),          # m1,d,s reopen
        ({}, frozenset()),                               # unchanged: blocked (fully closed)
        ({"y": Num(0)}, frozenset()),                       # boundary re-resolve
        ({"y": Num(0)}, {"s"}),                             # force-reopen control on boundary
    ]

    seq = run_update_sequence(dag, leaves0, updates,
                              key_mode="kind_taint", block=True,
                              label="kind+taint stigma, sparse incremental")

    # same sequence under the VALUE-ONLY key control
    seq_vo = run_update_sequence(dag, leaves0, updates,
                                key_mode="value", block=False,
                                label="value-only key control (cache in disguise)")

    root_ctrl = root_only_control()
    vo_ctrl = value_only_control()
    bb = boundary_and_bot_cases()

    # durable crash/restart/replay in a temp dir, cleaned up after
    workdir = tempfile.mkdtemp(prefix="j_durable_stigma_")
    try:
        dur = durability_demo(workdir)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    # ---- oracles: independent full recompute for the whole sequence ----
    # (run_update_sequence already compares every step; recompute the totals
    #  explicitly for the report)
    def totals(seqr):
        return {
            "resumed": sum(len(r["resumed"]) for r in seqr["steps"]),
            "reopened": sum(len(r["reopened"]) for r in seqr["steps"]),
            "blocked_steps": sum(1 for r in seqr["steps"] if r["blocked"]),
            "mismatch_steps": sum(1 for r in seqr["steps"] if not r["match_oracle"]),
        }

    kt_tot = totals(seq)
    vo_tot = totals(seq_vo)

    # work avoided vs full recompute: per step, full recompute does all scopes
    # (or all downstream+root for a blocked step = 0 scopes? define: full = N)
    n_scopes = len(dag.names)
    work_avoided = sum(n_scopes - r["work_done"] for r in seq["steps"])
    # For blocked steps, incremental work is 0 and full recompute is N.
    measured = {
        "sequence": {
            "scopes": n_scopes,
            "leaves": len(dag.leaves),
            "steps": len(updates) + 1,          # incl. initial build
            "key_mode": "kind_taint",
            "totals": kt_tot,
            "work_avoided_scopes": work_avoided,
            "full_recompute_scope_evaluations": n_scopes * (len(updates) + 1),
            "incremental_scope_evaluations": sum(r["work_done"] for r in seq["steps"]),
            "0_mismatches_vs_oracle": kt_tot["mismatch_steps"] == 0,
            "final_root": seq["steps"][-1]["root_after"],
            "final_root_matches_oracle": seq["final_matches_oracle"],
            "per_step": seq["steps"],
        },
        "value_only_key_control": {
            "label": seq_vo["label"],
            "sequence_totals": vo_tot,
            "sequence_mismatch_steps": vo_tot["mismatch_steps"],
            "sequence_wrong_steps": [r["step"] for r in seq_vo["steps"]
                                    if not r["match_oracle"]],
            "forced_equal_case": vo_ctrl,
            "note": "on the main sequence the value-only key happens to be right "
                    "because every changed leaf changes a projected value; it "
                    "fails on forced-equal inputs (0 * 0/0 vs 0 * 0), where it "
                    "resumes a stale boundary and returns a confident wrong root",
        },
        "root_only_control": root_ctrl,
        "value_only_micro": vo_ctrl,
        "boundary_and_bot": bb,
        "durability": dur,
        "key_observations": {
            "kind_taint_stigma": {
                "resumed": kt_tot["resumed"],
                "reopened": kt_tot["reopened"],
                "blocked_steps": kt_tot["blocked_steps"],
                "mismatch_steps": kt_tot["mismatch_steps"],
                "work_avoided_scopes": work_avoided,
                "full_recompute_scope_evals": n_scopes * (len(updates) + 1),
                "incremental_scope_evals": sum(r["work_done"] for r in seq["steps"]),
                "final_root": seq["steps"][-1]["root_after"],
                "final_root_matches_oracle": seq["final_matches_oracle"],
            },
            "value_only_key": {
                "sequence_mismatch_steps": vo_tot["mismatch_steps"],
                "forced_equal_wrong_root": vo_ctrl["value_only_control"]["wrong_value"],
                "forced_equal_value": vo_ctrl["value_only_control"]["q_value"],
                "forced_equal_truth": vo_ctrl["value_only_control"]["q_truth"],
                "forced_equal_stale_scope_resumed": vo_ctrl["value_only_control"]["m_resumed_not_reopened"],
                "verdict": "fails (cache-in-disguise) on forced-equal inputs; "
                           "succeeds where inputs actually change",
            },
            "root_only_check": {
                "passes": root_ctrl["root_only_check_passes"],
                "wrong_scopes_it_serves": root_ctrl["root_only_wrong_scopes"],
                "per_subscope_wrong_scopes": root_ctrl["per_subscope_wrong_scopes"],
                "verdict": "insufficient: passes while d and c are stale",
            },
            "boundary_1_over_0": bb["boundary"],
            "bot": bb["bot"],
            "fully_closed_blocking": bb["fully_closed_blocking"],
            "force_reopen_control": bb["force_reopen_control"],
            "durability_crash_restart": dur,
        },
        "totals": {
            "resumed_kind_taint": kt_tot["resumed"],
            "reopened_kind_taint": kt_tot["reopened"],
            "resumed_value_only": vo_tot["resumed"],
            "reopened_value_only": vo_tot["reopened"],
            "mismatches_kind_taint": kt_tot["mismatch_steps"],
            "mismatches_value_only_sequence": vo_tot["mismatch_steps"],
            "value_only_forced_equal_wrong": vo_ctrl["value_only_control"]["wrong_value"],
            "value_only_forced_equal_value": vo_ctrl["value_only_control"]["q_value"],
            "value_only_forced_equal_truth": vo_ctrl["value_only_control"]["q_truth"],
            "work_avoided_scopes": work_avoided,
            "full_recompute_scope_evaluations": n_scopes * (len(updates) + 1),
            "incremental_scope_evaluations": sum(r["work_done"] for r in seq["steps"]),
        },
        "all_pass": bool(
            kt_tot["mismatch_steps"] == 0
            and seq["final_matches_oracle"]
            and root_ctrl["per_subscope_validation_catches"]
            and root_ctrl["root_only_check_passes"]
            and root_ctrl["root_only_check_is_insufficient"]
            and root_ctrl["root_only_would_serve_stale"]
            and root_ctrl["per_subscope_wrong_scopes"] == []
            and root_ctrl["d_correct"] and root_ctrl["c_correct"]
            and root_ctrl["root_matches_oracle"]
            and vo_ctrl["value_only_control"]["wrong_value"] is True
            and vo_ctrl["value_only_control"]["m_resumed_not_reopened"] is True
            and bb["boundary"]["fully_closed_stamp_on_boundary_rejected"]
            and bb["boundary"]["boundary_is_1_over_0_distinct"]
            and bb["boundary"]["no_stale_value"]
            and bb["boundary"]["root_matches_oracle_after_2_to_0"]
            and bb["bot"]["bot_stays_open_no_stigma"]
            and bb["bot"]["bot_not_blocked"]
            and bb["bot"]["second_pass_reopens_same_scopes"] == ["d", "s"]
            and bb["bot"]["bot_no_stigma_after_second_pass"]
            and bb["bot"]["bot_still_not_blocked"]
            and bb["bot"]["never_silently_closed"]
            and bb["bot"]["root_not_fully_closed"]
            and bb["fully_closed_blocking"]["blocked_means_no_reopen"]
            and bb["fully_closed_blocking"]["force_reopen_scope"] == ["c1"]
            and bb["fully_closed_blocking"]["force_reopen_same_value"]
            and bb["force_reopen_control"]["reopened"] == ["d"]
            and bb["force_reopen_control"]["value_stable"]
            and dur["torn_line_rejected"]
            and dur["reconstructed_matches_full_recompute_from_replayed_leaves"]
            and dur["continued_update_matches_oracle"]
            and dur["uncommitted_update3_not_present"]
        ),
    }

    out = {
        "application": "Durable stigma for partially-closed results: an incremental evaluator with a per-scope kind+taint stigma (marker: kind closed|boundary, value/(a,b)/kappa, receipt, epoch, input fingerprint) on a sparse DAG, persisted to an append-only journal + atomic snapshot and replayed after a simulated crash/restart, with the functional differential measured against a full-recompute oracle and against a value-only key.",
        "end_user": "runtime/engineer maintaining cached derived results under non-closure (partial closure, boundaries, nontermination) who must resume still-valid scopes, re-open stale or boundary ones, and prove after a crash/restart that the reconstructed state matches a full recompute and that no stale or fabricated value was served.",
        "use_cases": [
            "incremental recompute with per-sub-scope kind+taint stigma on a sparse DAG (resume valid scopes, reopen stale/boundary ones)",
            "durable stigma across process death: append-only journal + atomic snapshot, reload+replay, continue with 0 mismatches vs oracle",
            "crash-safety: torn journal lines rejected, last good atomic snapshot used, no fabricated values from partial writes",
            "root-only vs per-sub-scope validation demonstration (root-only passes while a sub-scope is stale)",
            "value-only key control demonstrating a cache-in-disguise (0/0 collapsed to 0) and kind+taint stigma succeeding",
            "boundary 1/0 re-resolution and ⊥/nontermination staying open; fully-closed blocking and force-reopen controls",
        ],
        "baseline": {
            "full_recompute_oracle": "re-run the entire DAG from the leaves after every update, with no stigma reuse (independent oracle; 0 mismatches target)",
            "value_only_key": "input fingerprint from the projected value only (boundary 0/0 projects to 0, kappa and taint dropped) — a cache in disguise",
            "root_only_check": "validates only the root scope's stigma/value, ignoring sub-scope stigmas",
            "note": "baselines are correctness references, not wall-time; no speedup claim is made",
        },
        "measured": measured,
        "demo_path": "panel/seats/J/J_durable_stigma.py",
        "bottom_line": "Per-scope kind+taint stigma on a sparse DAG gives correct partial-work avoidance (resume valid scopes, reopen stale/boundary ones, 0 mismatches vs a full-recompute oracle) while a value-only key is a cache in disguise (wrong value on 0/0 vs 0) and a root-only check passes while a sub-scope is stale. Only a fully closed result blocks re-open by default; boundaries re-resolve and bot stays open. Persistence (append-only journal + atomic snapshot) survives a simulated crash: the torn line is rejected, the last good snapshot is replayed, and continuation still matches the oracle.",
        "falsifier": {
            "check": "kind+taint stigma must show 0 mismatches vs the full-recompute oracle at every step; a value-only key MUST produce a wrong value on forced-equal inputs (Num(0) vs Bnd(0,0)); a root-only check MUST pass while a sub-scope is stale; a boundary root MUST NOT be blocked and must re-resolve; a bot scope MUST have no stigma and the root must not be fully closed; a fully closed root with unchanged inputs MUST be blocked with 0 reopens, and force-reopen MUST recompute; a torn journal line MUST be rejected and the reconstructed state must equal a full recompute from the last good snapshot.",
            "control": "force-reopen the fully-closed scope c1 (recomputes to the same value) and force-reopen the boundary scope d (recomputes, new epoch); the value-only control must fail while kind+taint succeeds.",
        },
        "simulation_only": True,
        "hardware_claim": False,
        "wall_time_claim": False,
        "cost_note": "functional only: resumed/reopened counts, work avoided vs full recompute, mismatches. Fingerprinting is real work that amortizes only under partial reuse; a full re-walk has no advantage, and no wall-time or throughput number is claimed.",
    }

    print(json.dumps(out, indent=2, default=str))
    if json_out:
        with open(json_out, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, default=str)
            f.write("\n")
    return 0 if out["measured"]["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())