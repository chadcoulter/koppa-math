// koppa core (Node) — a language-agnostic implementation of the koppa math,
// used by the conformance runner to check the shared vectors.
//
// Exact ops use BigInt rationals (normalized, denominator > 0); float ops use
// IEEE doubles (same tolerance semantics as the Go/Ruby/Rust/Python runners).
// Deterministic; no external dependencies.
"use strict";

const MASK64 = (1n << 64n) - 1n;

// ---------------- rational helpers (normalized, d > 0) ----------------
const B = (x) => (typeof x === "bigint" ? x : BigInt(x));
function gcd(a, b) {
  a = a < 0n ? -a : a; b = b < 0n ? -b : b;
  while (b) { const t = a % b; a = b; b = t; }
  return a;
}
function norm(n, d) {
  if (d < 0n) { n = -n; d = -d; }
  const g = gcd(n, d) || 1n;
  return { n: n / g, d: d / g };
}
const rint = (x) => norm(B(x), 1n);
const radd = (a, b) => norm(a.n * b.d + b.n * a.d, a.d * b.d);
const rsub = (a, b) => norm(a.n * b.d - b.n * a.d, a.d * b.d);
const rmul = (a, b) => norm(a.n * b.n, a.d * b.d);
const rdiv = (a, b) => norm(a.n * b.d, a.d * b.n);
const req = (a, b) => a.n * b.d === b.n * a.d;
const rneg = (a) => norm(-a.n, a.d);
const rcmp = (a, b) => { const l = a.n * b.d, r = b.n * a.d; return l < r ? -1 : l > r ? 1 : 0; };
const rmin = (a, b) => (rcmp(a, b) <= 0 ? a : b);
const rmax = (a, b) => (rcmp(a, b) >= 0 ? a : b);
// floor of a normalized rational (d > 0)
function rfloor(a) {
  let q = a.n / a.d; // trunc toward zero
  if (a.n % a.d !== 0n && a.n < 0n) q -= 1n;
  return q;
}
const ratLit = (a) => ({ num: Number(a.n), den: Number(a.d) });
const numOrLit = (a) => (a.d === 1n ? Number(a.n) : ratLit(a));
function floorDivInt(a, b) { // floor division for BigInt ints, b != 0
  let q = a / b;
  if (a % b !== 0n && (a < 0n) !== (b < 0n)) q -= 1n;
  return q;
}

// ---------------- anchor (exact) ----------------
function divAnchor(a, b) {
  a = B(a); b = B(b);
  if (b === 0n) return { q: 0n, r: a };
  const q = floorDivInt(a, b);
  return { q, r: a - q * b };
}
function anchorSplit(v, d) { // v,d rationals; -> {q, r, koppa_floor, koppa_ceil, tie}
  const q = rfloor(rdiv(v, d));
  const r = rsub(v, rmul(rint(q), d));
  return { q, r, koppa_floor: r, koppa_ceil: rsub(r, d), tie: req(r, rdiv(d, rint(2n))) };
}

// ---------------- SplitMix64 + Box-Muller (float retention sim) ----------------
function splitmix64(seed) {
  let s = B(seed) & MASK64;
  return function next() {
    s = (s + 0x9E3779B97F4A7C15n) & MASK64;
    let z = s;
    z = ((z ^ (z >> 30n)) * 0xBF58476D1CE4E5B9n) & MASK64;
    z = ((z ^ (z >> 27n)) * 0x94D049BB133111EBn) & MASK64;
    return (z ^ (z >> 31n));
  };
}
function gauss(next) {
  let u1;
  do { u1 = Number(next() >> 11n) * 2 ** -53; } while (u1 === 0.0);
  const u2 = Number(next() >> 11n) * 2 ** -53;
  const radius = Math.sqrt(-2.0 * Math.log(u1));
  const theta = 2.0 * Math.PI * u2;
  return radius * Math.cos(theta);
}

// ---------------- retention float helpers ----------------
function buildIncrement(T, seed, sigma) {
  const next = splitmix64(seed);
  const out = [];
  for (let i = 0; i < T; i++) {
    const n1 = sigma * gauss(next);
    const n2 = sigma * gauss(next);
    out.push(n2 - n1);
  }
  return out;
}
function variance(x) {
  const n = x.length;
  if (n < 2) return 0.0;
  const m = x.reduce((a, b) => a + b, 0) / n;
  let s = 0;
  for (const v of x) s += (v - m) * (v - m);
  return s / (n - 1);
}
function rmse(a, b) {
  const n = Math.min(a.length, b.length);
  let s = 0;
  for (let i = 0; i < n; i++) { const d = a[i] - b[i]; s += d * d; }
  return Math.sqrt(s / n);
}
function firstDifferenceNoiseVar(dx) {
  const diffs = [];
  for (let t = 0; t < dx.length - 1; t++) diffs.push(dx[t + 1] - dx[t]);
  return variance(diffs) / 2.0;
}
function collapseVsAnchor(values, d) { // float arithmetic (matches Python within tol)
  const coll = [], full = [], rs = [];
  for (const v of values) {
    const q = Math.floor(v / d);
    const r = v - q * d;
    coll.push(q * d);
    full.push(q * d + r);
    rs.push(r);
  }
  return { coll, full, rs };
}
function costOfDiscarding(values, target, d) {
  const { coll, full } = collapseVsAnchor(values, d);
  const n = values.length;
  let mseC = 0, mseF = 0;
  for (let i = 0; i < n; i++) { mseC += (coll[i] - target[i]) ** 2; mseF += (full[i] - target[i]) ** 2; }
  mseC /= n; mseF /= n;
  return { delta: mseC - mseF, mse_c: mseC, mse_f: mseF };
}
function collapseIdentityDemo(values, d) {
  const { coll, full, rs } = collapseVsAnchor(values, d);
  const collErr = rmse(coll, values);
  const rmsR = Math.sqrt(rs.reduce((a, r) => a + r * r, 0) / rs.length);
  const reconErr = rmse(full, values);
  return {
    collapse_rms_error_vs_input: collErr,
    remainder_rms: rmsR,
    collapse_error_equals_remainder_rms: Math.abs(collErr - rmsR) < 1e-9,
    anchored_recon_rms_error_vs_input: reconErr,
    anchored_reconstructs_exactly: reconErr < 1e-9,
  };
}
function saturationDemo(T, seed, d, sigmas) {
  return sigmas.map((s) => {
    const dx = buildIncrement(T, seed + Math.trunc(s * 1000), s);
    const { rs } = collapseVsAnchor(dx, d);
    const varR = variance(rs);
    return {
      sigma_ind: s,
      true_increment_variance: 2.0 * s * s,
      first_difference_estimate: firstDifferenceNoiseVar(dx),
      remainder_variance_over_d2: varR / (d * d),
      uniform_limit_1_over_12: 1.0 / 12.0,
    };
  });
}

// ---------------- nonclosure (exact) ----------------
function classify2x2(m, y, bounds) {
  const [a0, b0, a1, b1] = m.map(rint);
  const [y0, y1] = y.map(rint);
  const [tlo, thi] = bounds.map(rint);
  const zero = rint(0n);
  const det = rsub(rmul(a0, b1), rmul(a1, b0));
  if (!req(det, zero)) {
    const x0 = rdiv(rsub(rmul(y0, b1), rmul(y1, b0)), det);
    const x1 = rdiv(rsub(rmul(a0, y1), rmul(a1, y0)), det);
    return { state: "determined", solution: [ratLit(x0), ratLit(x1)] };
  }
  const rows = [[a0, b0, y0], [a1, b1, y1]];
  if (rows.some(([ra, rb, ry]) => req(ra, zero) && req(rb, zero) && !req(ry, zero)))
    return { state: "inconsistent", note: "0 = nonzero" };
  const nonzero = rows.filter(([ra, rb]) => !req(ra, zero) || !req(rb, zero));
  if (nonzero.length === 0) return { state: "unconstrained", note: "no constraining equations" };
  const rowProp = (ra, rb, ry, ba, bb, by) =>
    req(rsub(rmul(ra, bb), rmul(rb, ba)), zero) &&
    req(rsub(rmul(ra, by), rmul(ry, ba)), zero) &&
    req(rsub(rmul(rb, by), rmul(ry, bb)), zero);
  const base = nonzero[0];
  if (!nonzero.every(([ra, rb, ry]) => rowProp(ra, rb, ry, base[0], base[1], base[2])))
    return { state: "inconsistent", note: "contradictory equations" };
  const freeIsX0 = req(base[0], zero);
  const nullDir = freeIsX0 ? [base[1], rneg(base[0])] : [rneg(base[1]), base[0]];
  const coord = (t) => {
    const tf = (t && typeof t === "object" && "n" in t) ? t : rint(t);
    if (freeIsX0) {
      const x0 = tf;
      const x1 = rdiv(rsub(base[2], rmul(base[0], x0)), base[1]);
      return [x0, x1];
    }
    const x1 = tf;
    const x0 = rdiv(rsub(base[2], rmul(base[1], x1)), base[0]);
    return [x0, x1];
  };
  const cLo = coord(tlo), cHi = coord(thi), part = coord(0);
  return {
    state: "bracket",
    null_direction: nullDir.map(numOrLit),
    particular: [ratLit(part[0]), ratLit(part[1])],
    free_parameter: freeIsX0 ? "x0" : "x1",
    bounds: [ratLit(tlo), ratLit(thi)],
    bracket_x0: [ratLit(rmin(cLo[0], cHi[0])), ratLit(rmax(cLo[0], cHi[0]))],
    bracket_x1: [ratLit(rmin(cLo[1], cHi[1])), ratLit(rmax(cLo[1], cHi[1]))],
  };
}
function minNormZeroFiber() {
  const tv = [2, -2], mv = [0, 0];
  return {
    true: tv,
    true_obs: tv[0] + tv[1],
    true_norm: Math.abs(tv[0]) + Math.abs(tv[1]),
    min_norm_repr: mv,
    min_norm_obs: mv[0] + mv[1],
    min_norm_norm: Math.abs(mv[0]) + Math.abs(mv[1]),
    same_observation: tv[0] + tv[1] === mv[0] + mv[1],
    erased: tv[0] !== mv[0] || tv[1] !== mv[1],
    erasure_per_component: [tv[0] - mv[0], tv[1] - mv[1]],
    invisible_to_residual: true,
  };
}
function nullDirectionInvisible() {
  const nul = [1, -1], zero = [0, 0];
  return {
    null_direction: nul,
    null_obs: nul[0] + nul[1],
    zero_obs: zero[0] + zero[1],
    indistinguishable_by_observation: nul[0] + nul[1] === zero[0] + zero[1],
    null_nonzero: nul[0] !== zero[0] || nul[1] !== zero[1],
  };
}

// ---------------- op dispatch (vector `op` -> value in vector shape) ----------------
const SOURCE = {
  intrinsic: "intrinsic",
  inherited_shared: "inherited_shared",
  inherited_independent: "inherited_independent",
};
function runOp(op, args) {
  switch (op) {
    // anchor
    case "div_anchor": { const { q, r } = divAnchor(args[0], args[1]); return { q: Number(q), r: Number(r) }; }
    case "division_identity": { const { q, r } = divAnchor(args[0], args[1]); return B(args[0]) === B(args[1]) * q + r; }
    case "one_over_zero_dx": return { q: 0, r: args[0], koppa: args[1] };
    case "zero_over_zero_dx": return { q: 0, r: 0, koppa: args[0] };
    case "division_identity_at_zero": return true; // n == 0*0 + n
    case "one_over_zero_injective": return args[0] === args[1];
    case "koppa_distinguished": return args[2] !== args[3];
    case "nonzero_koppa_is_not_collapsed": return args[1] !== 0 || args[2] !== 0;  // retains r or koppa
    case "collapse_recombines_exact": { const { q, r } = divAnchor(args[0], args[1]); return B(args[0]) === q * B(args[1]) + r; }
    // zeros
    case "resolve_typed": {
      const tag = args[0];
      if (tag === "shared") return { result: "ratio", U: args[1], V: args[2] };
      if (tag === "independent") return { result: "indeterminate" };
      return { result: "nonzero_or_none", U: args[1], V: args[2] };
    }
    case "value_key_zero": return 0;
    case "typed_key_zero": return { source: args[0], value: 0 };
    case "typed_vs_value_key_conflates": return args[0] !== args[1];
    case "sz_value_key": return args[0];
    case "sz_typed_key": return { val: args[0], sign: args[1] };
    case "signed_zero_value_eq": return args[0] === args[2];
    case "signed_zero_typed_distinct": return args[0] !== args[2] || args[1] !== args[3];
    case "recip_zero_sign": return args[0] ? -1 : 1;
    case "recip_zero_distinguishes_signed": return args[0] !== args[1];
    // nonclosure
    case "obs_sum": return args[0] + args[1];
    case "norm": return Math.abs(args[0]) + Math.abs(args[1]);
    case "min_norm_zero_fiber": return minNormZeroFiber();
    case "null_direction_invisible": return nullDirectionInvisible();
    case "classify_2x2": return classify2x2(args.slice(0, 4), args.slice(4, 6), args.slice(6, 8));
    case "four_states_demo":
      return {
        determined: "determined", bracket: "bracket",
        inconsistent: "inconsistent", unconstrained: "unconstrained",
      };
    // retention exact
    case "anchor_split": {
      const v = norm(B(args[0]), B(args[1]));
      const d = norm(B(args[2]), B(args[3]));
      const s = anchorSplit(v, d);
      return { q: Number(s.q), r: ratLit(s.r), koppa_floor: ratLit(s.koppa_floor), koppa_ceil: ratLit(s.koppa_ceil), tie: s.tie };
    }
    case "anchor_split_recombines": {
      const v = norm(B(args[0]), B(args[1]));
      const d = norm(B(args[2]), B(args[3]));
      const s = anchorSplit(v, d);
      return req(radd(rmul(rint(s.q), d), s.r), v);
    }
    // retention float (nested / flat)
    case "build_increment": return buildIncrement(args[0], args[1], args[2]);
    case "variance": return variance(args[0]);
    case "rmse": return rmse(args[0], args[1]);
    case "first_difference_noise_var": return firstDifferenceNoiseVar(args[0]);
    case "collapse_vs_anchor": {
      const { coll, full, rs } = collapseVsAnchor(args[0], args[1]);
      return { coll, full, rs };
    }
    case "cost_of_discarding": return costOfDiscarding(args[0], args[1], args[2]);
    case "collapse_identity_demo": return collapseIdentityDemo(args.slice(0, -1), args[args.length - 1]);
    case "saturation_demo": {
      const [T, seed, d] = args;
      const sigmas = args.slice(3);
      return saturationDemo(T, seed, d, sigmas);
    }
    default: throw new Error(`unknown op ${op}`);
  }
}

// ---------------- comparator (structural; rat literals exact, numerics tol) ----------------
function compare(got, want, tol) {
  const isRat = (o) => o && typeof o === "object" && !Array.isArray(o)
    && setEq(Object.keys(o), ["num", "den"])
    && Number.isInteger(o.num) && Number.isInteger(o.den);
  if (isRat(want)) {
    if (!isRat(got)) return false;
    return BigInt(got.num) * BigInt(want.den) === BigInt(want.num) * BigInt(got.den);
  }
  if (want && typeof want === "object" && !Array.isArray(want)) {
    if (!got || typeof got !== "object" || Array.isArray(got)) return false;
    if (!setEq(Object.keys(got), Object.keys(want))) return false;
    return Object.keys(want).every((k) => compare(got[k], want[k], tol));
  }
  if (Array.isArray(want)) {
    if (!Array.isArray(got) || got.length !== want.length) return false;
    return want.every((w, i) => compare(got[i], w, tol));
  }
  if (typeof want === "string") return typeof got === "string" && got === want;
  if (typeof want === "boolean") return got === want;
  if (typeof want === "number") {
    if (typeof got !== "number") return false;
    if (tol && tol > 0) return Math.abs(got - want) <= tol * Math.max(1, Math.abs(want));
    if (Number.isInteger(want) && Number.isInteger(got)) return got === want;
    return got === want;
  }
  return false;
}
function setEq(a, b) {
  if (a.length !== b.length) return false;
  const s = new Set(a);
  return b.every((x) => s.has(x));
}

module.exports = { runOp, compare, classify2x2, anchorSplit, buildIncrement, variance, rmse };
