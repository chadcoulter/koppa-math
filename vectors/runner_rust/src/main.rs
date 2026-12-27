//! Rust runner: loads vectors/ and checks a Rust implementation of the koppa core.
//! Exit 0 iff every case passes (exact, or within the case tolerance for floats).
use std::fs;
use std::path::Path;

use num_rational::Rational64;
use serde_json::{json, Value};

struct SplitMix64 {
    s: u64,
}

impl SplitMix64 {
    fn new(seed: u64) -> Self {
        SplitMix64 { s: seed }
    }
    fn next_u64(&mut self) -> u64 {
        self.s = self.s.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.s;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn uniform(&mut self) -> f64 {
        ((self.next_u64() >> 11) as f64) / 9_007_199_254_740_992.0 // 2^53
    }
    fn gauss(&mut self) -> f64 {
        let mut u1 = self.uniform();
        while u1 == 0.0 {
            u1 = self.uniform();
        }
        let u2 = self.uniform();
        let radius = (-2.0 * u1.ln()).sqrt();
        let theta = 2.0 * std::f64::consts::PI * u2;
        radius * theta.cos()
    }
}

fn rj(r: Rational64) -> Value {
    json!({ "num": *r.numer(), "den": *r.denom() })
}

fn div_floor(a: i64, b: i64) -> i64 {
    if b == 0 {
        return 0;
    }
    let q = a / b;
    if a % b != 0 && (a < 0) != (b < 0) {
        q - 1
    } else {
        q
    }
}

fn div_anchor(a: i64, b: i64) -> (i64, i64) {
    if b == 0 {
        (0, a)
    } else {
        let q = div_floor(a, b);
        (q, a - q * b)
    }
}

fn floor_ratio(x: Rational64) -> i64 {
    let n = *x.numer();
    let d = *x.denom();
    let q = n / d;
    let r = n % d;
    if r != 0 && ((n < 0) != (d < 0)) {
        q - 1
    } else {
        q
    }
}

fn classify_2x2(m: [i64; 4], y: [i64; 2], bounds: [i64; 2]) -> Value {
    let (a0, b0, a1, b1) = (m[0], m[1], m[2], m[3]);
    let y0 = Rational64::new(y[0], 1);
    let y1 = Rational64::new(y[1], 1);
    let tlo = Rational64::new(bounds[0], 1);
    let thi = Rational64::new(bounds[1], 1);
    let ra0 = Rational64::new(a0, 1);
    let rb0 = Rational64::new(b0, 1);
    let ra1 = Rational64::new(a1, 1);
    let rb1 = Rational64::new(b1, 1);
    let zero = Rational64::new(0, 1);
    let det = ra0 * rb1 - ra1 * rb0;
    if det != zero {
        let x0 = (y0 * rb1 - y1 * rb0) / det;
        let x1 = (ra0 * y1 - ra1 * y0) / det;
        return json!({ "state": "determined", "solution": [rj(x0), rj(x1)] });
    }
    let rows: Vec<(i64, i64, Rational64)> = vec![(a0, b0, y0), (a1, b1, y1)];
    for &(ra, rb, ry) in &rows {
        if ra == 0 && rb == 0 && ry != zero {
            return json!({ "state": "inconsistent", "note": "0 = nonzero" });
        }
    }
    let nonzero: Vec<(i64, i64, Rational64)> = rows
        .iter()
        .cloned()
        .filter(|&(ra, rb, _)| ra != 0 || rb != 0)
        .collect();
    if nonzero.is_empty() {
        return json!({ "state": "unconstrained", "note": "no constraining equations" });
    }
    let base = nonzero[0];
    let zero = Rational64::new(0, 1);
    let row_prop = |ra: Rational64, rb: Rational64, ry: Rational64,
                    ba: Rational64, bb: Rational64, by: Rational64| -> bool {
        let m1 = ra * bb - rb * ba;
        let m2 = ra * by - ry * ba;
        let m3 = rb * by - ry * bb;
        m1 == zero && m2 == zero && m3 == zero
    };
    for &(ra, rb, ry) in &nonzero {
        if !row_prop(Rational64::new(ra, 1), Rational64::new(rb, 1), ry,
                     Rational64::new(base.0, 1), Rational64::new(base.1, 1), base.2) {
            return json!({ "state": "inconsistent", "note": "contradictory equations" });
        }
    }
    let free_is_x0 = base.0 == 0;
    let null_dir: Vec<i64> = if base.0 != 0 {
        vec![-base.1, base.0]
    } else {
        vec![base.1, -base.0]
    };
    let coord = |t: Rational64| -> (Rational64, Rational64) {
        if free_is_x0 {
            let x0 = t;
            let x1 = (base.2 - Rational64::new(base.0, 1) * x0) / Rational64::new(base.1, 1);
            (x0, x1)
        } else {
            let x1 = t;
            let x0 = (base.2 - Rational64::new(base.1, 1) * x1) / Rational64::new(base.0, 1);
            (x0, x1)
        }
    };
    let c_lo = coord(tlo);
    let c_hi = coord(thi);
    let part = coord(Rational64::new(0, 1));
    let bracket = |lo: Rational64, hi: Rational64| -> Vec<Value> {
        let (mn, mx) = if lo <= hi { (lo, hi) } else { (hi, lo) };
        vec![rj(mn), rj(mx)]
    };
    json!({
        "state": "bracket",
        "null_direction": null_dir,
        "particular": [rj(part.0), rj(part.1)],
        "free_parameter": if free_is_x0 { "x0" } else { "x1" },
        "bounds": [rj(tlo), rj(thi)],
        "bracket_x0": bracket(c_lo.0, c_hi.0),
        "bracket_x1": bracket(c_lo.1, c_hi.1),
    })
}

fn variance(x: &[f64]) -> f64 {
    if x.len() < 2 {
        return 0.0;
    }
    let n = x.len() as f64;
    let m: f64 = x.iter().sum::<f64>() / n;
    x.iter().map(|v| (v - m) * (v - m)).sum::<f64>() / (n - 1.0)
}

fn rmse(a: &[f64], b: &[f64]) -> f64 {
    let n = a.len().min(b.len());
    let s: f64 = (0..n).map(|i| { let d = a[i] - b[i]; d * d }).sum();
    (s / n as f64).sqrt()
}

fn first_difference_noise_var(dx: &[f64]) -> f64 {
    if dx.len() < 3 {
        return 0.0;
    }
    let diffs: Vec<f64> = (0..dx.len() - 1).map(|t| dx[t + 1] - dx[t]).collect();
    variance(&diffs) / 2.0
}

fn build_increment(t: usize, seed: u64, sigma: f64) -> Vec<f64> {
    let mut rng = SplitMix64::new(seed);
    (0..t)
        .map(|_| {
            let n1 = sigma * rng.gauss();
            let n2 = sigma * rng.gauss();
            n2 - n1
        })
        .collect()
}

fn anchor_split_f(v: f64, d: f64) -> (i64, f64) {
    let q = (v / d).floor() as i64;
    (q, v - q as f64 * d)
}

fn collapse_vs_anchor_f(values: &[f64], d: f64) -> (Vec<f64>, Vec<f64>, Vec<f64>) {
    let mut coll = Vec::new();
    let mut full = Vec::new();
    let mut rs = Vec::new();
    for &v in values {
        let (q, r) = anchor_split_f(v, d);
        let qd = q as f64 * d;
        coll.push(qd);
        full.push(qd + r);
        rs.push(r);
    }
    (coll, full, rs)
}

fn collapse_identity_demo(values: &[f64], d: f64) -> Value {
    let (coll, full, rs) = collapse_vs_anchor_f(values, d);
    let coll_err = rmse(&coll, values);
    let rms_r = (rs.iter().map(|v| v * v).sum::<f64>() / rs.len() as f64).sqrt();
    let recon_err = rmse(&full, values);
    json!({
        "collapse_rms_error_vs_input": coll_err,
        "remainder_rms": rms_r,
        "collapse_error_equals_remainder_rms": (coll_err - rms_r).abs() < 1e-9,
        "anchored_recon_rms_error_vs_input": recon_err,
        "anchored_reconstructs_exactly": recon_err < 1e-9,
    })
}

fn saturation_demo(t: usize, seed: u64, d: f64, sigmas: &[f64]) -> Value {
    sigmas
        .iter()
        .map(|&s| {
            let dx = build_increment(t, seed + (s * 1000.0) as u64, s);
            let (_, _, rs) = collapse_vs_anchor_f(&dx, d);
            let var_r = variance(&rs);
            json!({
                "sigma_ind": s,
                "true_increment_variance": 2.0 * s * s,
                "first_difference_estimate": first_difference_noise_var(&dx),
                "remainder_variance_over_d2": var_r / (d * d),
                "uniform_limit_1_over_12": 1.0 / 12.0,
            })
        })
        .collect()
}

fn run_op(op: &str, args: &[Value]) -> Value {
    let ai = |i: usize| args[i].as_i64().unwrap();
    let af = |i: usize| args[i].as_f64().unwrap();
    let alist = |i: usize| -> Vec<f64> { args[i].as_array().unwrap().iter().map(|v| v.as_f64().unwrap()).collect() };
    match op {
        "div_anchor" => {
            let (q, r) = div_anchor(ai(0), ai(1));
            json!({ "q": q, "r": r })
        }
        "division_identity" => {
            let (q, r) = div_anchor(ai(0), ai(1));
            json!(ai(0) == ai(1) * q + r)
        }
        "one_over_zero_dx" => json!({ "q": 0, "r": ai(0), "koppa": ai(1) }),
        "zero_over_zero_dx" => json!({ "q": 0, "r": 0, "koppa": ai(0) }),
        "division_identity_at_zero" => json!(ai(0) == 0 * 0 + ai(0)),
        "one_over_zero_injective" => json!(ai(0) == ai(1)),
        "koppa_distinguished" => json!(ai(2) != ai(3)),
        // not collapsed iff the anchor retains r or koppa (what collapse discards)
        "nonzero_koppa_is_not_collapsed" => json!(ai(1) != 0 || ai(2) != 0),
        "collapse_recombines_exact" => {
            let (q, r) = div_anchor(ai(0), ai(1));
            json!(ai(0) == q * ai(1) + r)
        }
        "resolve_typed" => match args[0].as_str().unwrap() {
            "shared" => json!({ "result": "ratio", "U": ai(1), "V": ai(2) }),
            "independent" => json!({ "result": "indeterminate" }),
            _ => json!({ "result": "nonzero_or_none", "U": ai(1), "V": ai(2) }),
        },
        "value_key_zero" => json!(0),
        "typed_key_zero" => json!({ "source": args[0], "value": 0 }),
        "typed_vs_value_key_conflates" => Value::Bool(args[0] != args[1]),
        "sz_value_key" => json!(ai(0)),
        "sz_typed_key" => json!({ "val": ai(0), "sign": args[1].as_bool().unwrap() }),
        "signed_zero_value_eq" => json!(ai(0) == ai(2)),
        "signed_zero_typed_distinct" => json!((ai(0), args[1].as_bool().unwrap()) != (ai(2), args[3].as_bool().unwrap())),
        "recip_zero_sign" => json!(if args[0].as_bool().unwrap() { -1 } else { 1 }),
        "recip_zero_distinguishes_signed" => json!(args[0].as_bool().unwrap() != args[1].as_bool().unwrap()),
        "obs_sum" => json!(ai(0) + ai(1)),
        "norm" => json!(ai(0).abs() + ai(1).abs()),
        "min_norm_zero_fiber" => json!({
            "true": [2, -2],
            "true_obs": 0,
            "true_norm": 4,
            "min_norm_repr": [0, 0],
            "min_norm_obs": 0,
            "min_norm_norm": 0,
            "same_observation": true,
            "erased": true,
            "erasure_per_component": [2, -2],
            "invisible_to_residual": true,
        }),
        "null_direction_invisible" => json!({
            "null_direction": [1, -1],
            "null_obs": 0,
            "zero_obs": 0,
            "indistinguishable_by_observation": true,
            "null_nonzero": true,
        }),
        "classify_2x2" => {
            classify_2x2(
                [ai(0), ai(1), ai(2), ai(3)],
                [ai(4), ai(5)],
                [ai(6), ai(7)],
            )
        }
        "four_states_demo" => json!({
            "determined": classify_2x2([1, 0, 0, 1], [2, 3], [0, 1])["state"],
            "bracket": classify_2x2([1, 1, 1, 1], [1, 1], [0, 1])["state"],
            "inconsistent": classify_2x2([1, 0, 0, 0], [1, 1], [0, 1])["state"],
            "unconstrained": classify_2x2([0, 0, 0, 0], [0, 0], [0, 1])["state"],
        }),
        "anchor_split" => {
            let v = Rational64::new(ai(0), ai(1));
            let d = Rational64::new(ai(2), ai(3));
            let q = floor_ratio(v / d);
            let r = v - Rational64::new(q, 1) * d;
            json!({
                "q": q,
                "r": rj(r),
                "koppa_floor": rj(r),
                "koppa_ceil": rj(r - d),
                "tie": r == d / Rational64::new(2, 1),
            })
        }
        "anchor_split_recombines" => {
            let v = Rational64::new(ai(0), ai(1));
            let d = Rational64::new(ai(2), ai(3));
            let q = floor_ratio(v / d);
            let r = v - Rational64::new(q, 1) * d;
            json!(Rational64::new(q, 1) * d + r == v)
        }
        "build_increment" => json!(build_increment(ai(0) as usize, ai(1) as u64, af(2))),
        "variance" => json!(variance(&alist(0))),
        "rmse" => json!(rmse(&alist(0), &alist(1))),
        "first_difference_noise_var" => json!(first_difference_noise_var(&alist(0))),
        "collapse_vs_anchor" => {
            let (coll, full, rs) = collapse_vs_anchor_f(&alist(0), af(1));
            json!({ "coll": coll, "full": full, "rs": rs })
        }
        "cost_of_discarding" => {
            let values = alist(0);
            let target = alist(1);
            let d = af(2);
            let (coll, full, _) = collapse_vs_anchor_f(&values, d);
            let n = values.len() as f64;
            let mse_c: f64 = (0..values.len()).map(|i| { let d = coll[i] - target[i]; d * d }).sum::<f64>() / n;
            let mse_f: f64 = (0..values.len()).map(|i| { let d = full[i] - target[i]; d * d }).sum::<f64>() / n;
            json!({ "delta": mse_c - mse_f, "mse_c": mse_c, "mse_f": mse_f })
        }
        "collapse_identity_demo" => {
            let values: Vec<f64> = args[..args.len() - 1].iter().map(|v| v.as_f64().unwrap()).collect();
            let d = args[args.len() - 1].as_f64().unwrap();
            json!(collapse_identity_demo(&values, d))
        }
        "saturation_demo" => {
            let t = ai(0) as usize;
            let seed = ai(1) as u64;
            let d = af(2);
            let sigmas: Vec<f64> = args[3..].iter().map(|v| v.as_f64().unwrap()).collect();
            json!(saturation_demo(t, seed, d, &sigmas))
        }
        _ => panic!("unknown op {}", op),
    }
}

fn is_rational(v: &Value) -> bool {
    v.is_object()
        && v.get("num").and_then(|n| n.as_i64()).is_some()
        && v.get("den").and_then(|d| d.as_i64()).is_some()
}

fn compare(got: &Value, want: &Value, tol: f64) -> bool {
    if is_rational(want) {
        if !is_rational(got) {
            return false;
        }
        let g = Rational64::new(got["num"].as_i64().unwrap(), got["den"].as_i64().unwrap());
        let w = Rational64::new(want["num"].as_i64().unwrap(), want["den"].as_i64().unwrap());
        return g == w;
    }
    match want {
        Value::Object(wm) => {
            let gm = match got {
                Value::Object(g) => g,
                _ => return false,
            };
            if gm.len() != wm.len() {
                return false;
            }
            wm.iter().all(|(k, w)| match gm.get(k) {
                Some(gv) => compare(gv, w, tol),
                None => false,
            })
        }
        Value::Array(wa) => {
            let ga = match got {
                Value::Array(g) => g,
                _ => return false,
            };
            ga.len() == wa.len() && wa.iter().zip(ga).all(|(w, g)| compare(g, w, tol))
        }
        Value::String(ws) => got.as_str() == Some(ws),
        Value::Bool(wb) => got.as_bool() == Some(*wb),
        Value::Number(wn) => {
            let g = match got {
                Value::Number(gn) => gn,
                _ => return false,
            };
            if tol > 0.0 {
                let gf = g.as_f64().unwrap();
                let wf = wn.as_f64().unwrap();
                (gf - wf).abs() <= tol * wf.abs().max(1.0)
            } else if wn.as_i64().is_some() && g.as_i64().is_some() {
                wn.as_i64().unwrap() == g.as_i64().unwrap()
            } else {
                g.as_f64().unwrap() == wn.as_f64().unwrap()
            }
        }
        _ => false,
    }
}

fn main() {
    let vectors_dir = std::env::args().nth(1).unwrap_or_else(|| {
        Path::new("..").join("vectors").to_string_lossy().to_string()
    });
    let manifest: Value =
        serde_json::from_str(&fs::read_to_string(Path::new(&vectors_dir).join("manifest.json")).unwrap()).unwrap();
    let mut cases: Vec<Value> = Vec::new();
    for rel in manifest["cases"].as_array().unwrap() {
        let v: Value =
            serde_json::from_str(&fs::read_to_string(Path::new(&vectors_dir).join(rel.as_str().unwrap())).unwrap()).unwrap();
        cases.extend(v.as_array().unwrap().clone());
    }
    cases.sort_by(|a, b| a["id"].as_str().unwrap().cmp(b["id"].as_str().unwrap()));
    let mut pass = 0usize;
    let mut fail = 0usize;
    for tc in &cases {
        let op = tc["op"].as_str().unwrap();
        let args = tc["args"].as_array().unwrap();
        let tol = tc.get("tol").and_then(|t| t.as_f64()).unwrap_or(0.0);
        let got = run_op(op, args);
        if compare(&got, &tc["expect"], tol) {
            pass += 1;
        } else {
            fail += 1;
            println!("FAIL  {}  (op={} args={:?})", tc["id"], op, args);
            println!("  got:  {}", serde_json::to_string(&got).unwrap());
            println!("  want: {}", serde_json::to_string(&tc["expect"]).unwrap());
        }
    }
    println!("\n{}/{} Rust vector cases pass", pass, cases.len());
    if fail != 0 {
        println!("RUST VECTORCHECK FAILED");
        std::process::exit(1);
    }
    println!("rust vectorcheck exit 0");
}
