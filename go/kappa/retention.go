package kappa

import (
	"math"
	"math/big"
)

// floorRat returns floor(x) as a big.Int (rounds toward -infinity).
func floorRat(x *big.Rat) *big.Int {
	num, den := new(big.Int).Set(x.Num()), new(big.Int).Set(x.Denom())
	q, r := new(big.Int), new(big.Int)
	q.QuoRem(num, den, r)
	if r.Sign() != 0 && ((num.Sign() < 0) != (den.Sign() < 0)) {
		q.Sub(q, big.NewInt(1))
	}
	return q
}

// ratFromFloat converts a float64 to its exact rational value (mirrors Fraction(value)).
func ratFromFloat(f float64) *big.Rat {
	if f == 0 {
		return new(big.Rat)
	}
	fl := math.Float64bits(f)
	neg := fl>>63 != 0
	exp := int64((fl >> 52) & 0x7ff)
	man := fl & ((1 << 52) - 1)
	var num *big.Int
	var exp2 int64
	if exp == 0 {
		num = new(big.Int).SetUint64(man)
		exp2 = -1074
	} else {
		num = new(big.Int).SetUint64(man | (1 << 52))
		exp2 = exp - 1023 - 52
	}
	r := new(big.Rat)
	two := big.NewInt(2)
	if exp2 >= 0 {
		r.SetFrac(new(big.Int).Mul(num, new(big.Int).Exp(two, big.NewInt(exp2), nil)), big.NewInt(1))
	} else {
		r.SetFrac(num, new(big.Int).Exp(two, big.NewInt(-exp2), nil))
	}
	if neg {
		r.Neg(r)
	}
	return r
}

// AnchorSplit returns (q, r, kappaFloor, kappaCeil, tie) for value = q*d + r with
// r in [0, d) and q the floor quotient (mirrors anchor_split).
func AnchorSplit(value, d *big.Rat) (q int64, r, kf, kc *big.Rat, tie bool) {
	ratio := new(big.Rat).Quo(value, d)
	qBig := floorRat(ratio)
	q = qBig.Int64()
	qd := new(big.Rat).Mul(new(big.Rat).SetInt64(q), d)
	r = new(big.Rat).Sub(value, qd)
	kf = new(big.Rat).Set(r)
	kc = new(big.Rat).Sub(r, d)
	half := new(big.Rat).Quo(d, big.NewRat(2, 1))
	tie = r.Cmp(half) == 0
	return
}

// CollapseVsAnchor returns collapsed (q*d), anchored (q*d+r), and remainder r for each value.
func CollapseVsAnchor(values []*big.Rat, d *big.Rat) (coll, full, rs []*big.Rat) {
	for _, v := range values {
		q, r, _, _, _ := AnchorSplit(v, d)
		qd := new(big.Rat).Mul(new(big.Rat).SetInt64(q), d)
		coll = append(coll, new(big.Rat).Set(qd))
		full = append(full, new(big.Rat).Add(qd, r))
		rs = append(rs, new(big.Rat).Set(r))
	}
	return
}

func toFloatSlice(rs []*big.Rat) []float64 {
	out := make([]float64, len(rs))
	for i, r := range rs {
		f, _ := r.Float64()
		out[i] = f
	}
	return out
}

func rmse(a, b []float64) float64 {
	n := min(len(a), len(b))
	var sum float64
	for i := 0; i < n; i++ {
		d := a[i] - b[i]
		sum += d * d
	}
	return math.Sqrt(sum / float64(n))
}

func variance(x []float64) float64 {
	n := len(x)
	if n < 2 {
		return 0.0
	}
	var m float64
	for _, v := range x {
		m += v
	}
	m /= float64(n)
	var sum float64
	for _, v := range x {
		d := v - m
		sum += d * d
	}
	return sum / float64(n-1)
}

// FirstDifferenceNoiseVar: Var(dx[t+1]-dx[t])/2 (white independent-increment estimator).
func FirstDifferenceNoiseVar(dx []float64) float64 {
	diffs := make([]float64, len(dx)-1)
	for t := 0; t < len(dx)-1; t++ {
		diffs[t] = dx[t+1] - dx[t]
	}
	return variance(diffs) / 2.0
}

// BuildIncrement: deterministic differential increment n2-n1 (shared slow signal cancels).
func BuildIncrement(T int, seed uint64, sigmaInd float64) []float64 {
	rng := NewSplitMix64(seed)
	out := make([]float64, T)
	for i := 0; i < T; i++ {
		n1 := sigmaInd * rng.Gauss()
		n2 := sigmaInd * rng.Gauss()
		out[i] = n2 - n1
	}
	return out
}

// SaturationDemo: Var(r)/d^2 saturates near 1/12 while the first-difference
// estimator tracks the true increment variance 2*sigma^2.
func SaturationDemo(T int, seed uint64, sigmas []float64, d float64) []map[string]any {
	rows := make([]map[string]any, 0, len(sigmas))
	for _, s := range sigmas {
		dx := BuildIncrement(T, seed+uint64(int(s*1000)), s)
		dRat := ratFromFloat(d)
		vr := make([]*big.Rat, len(dx))
		for i, v := range dx {
			vr[i] = ratFromFloat(v)
		}
		_, _, rs := CollapseVsAnchor(vr, dRat)
		rsF := toFloatSlice(rs)
		varR := variance(rsF)
		rows = append(rows, map[string]any{
			"sigma_ind":                     s,
			"true_increment_variance":       2.0 * s * s,
			"first_difference_estimate":     FirstDifferenceNoiseVar(dx),
			"remainder_variance_over_d2":    varR / (d * d),
			"uniform_limit_1_over_12":       1.0 / 12.0,
		})
	}
	return rows
}

// CollapseIdentityDemo: collapse error == RMS(r) and anchored reconstruction exact.
func CollapseIdentityDemo(values []float64, d float64) map[string]any {
	dRat := ratFromFloat(d)
	vr := make([]*big.Rat, len(values))
	for i, v := range values {
		vr[i] = ratFromFloat(v)
	}
	coll, full, rs := CollapseVsAnchor(vr, dRat)
	collF, fullF, rsF := toFloatSlice(coll), toFloatSlice(full), toFloatSlice(rs)
	collErr := rmse(collF, values)
	rmsR := math.Sqrt(sumSq(rsF) / float64(len(rsF)))
	reconErr := rmse(fullF, values)
	return map[string]any{
		"collapse_rms_error_vs_input":          collErr,
		"remainder_rms":                        rmsR,
		"collapse_error_equals_remainder_rms":  math.Abs(collErr-rmsR) < 1e-9,
		"anchored_recon_rms_error_vs_input":    reconErr,
		"anchored_reconstructs_exactly":        reconErr < 1e-9,
	}
}

func sumSq(x []float64) float64 {
	var s float64
	for _, v := range x {
		s += v * v
	}
	return s
}

// Variance / RMSE / CostOfDiscarding are exported wrappers for the vector ops.
func Variance(x []float64) float64 { return variance(x) }

func RMSE(a, b []float64) float64 { return rmse(a, b) }

func ratSlice(xs []float64) []*big.Rat {
	out := make([]*big.Rat, len(xs))
	for i, v := range xs {
		out[i] = ratFromFloat(v)
	}
	return out
}

func sumSqDiff(a, b []float64) float64 {
	var s float64
	n := min(len(a), len(b))
	for i := 0; i < n; i++ {
		d := a[i] - b[i]
		s += d * d
	}
	return s
}

// CostOfDiscarding returns (mse_c - mse_f, mse_c, mse_f): the cost of discarding r.
func CostOfDiscarding(values, target []float64, d float64) (float64, float64, float64) {
	coll, full, _ := CollapseVsAnchor(ratSlice(values), ratFromFloat(d))
	collF, fullF := toFloatSlice(coll), toFloatSlice(full)
	n := float64(len(values))
	mseC := sumSqDiff(collF, target) / n
	mseF := sumSqDiff(fullF, target) / n
	return mseC - mseF, mseC, mseF
}

// Exported aliases for the vector runner.
func RatFromFloat(f float64) *big.Rat { return ratFromFloat(f) }

func RatSlice(xs []float64) []*big.Rat { return ratSlice(xs) }

func ToFloatSlice(rs []*big.Rat) []float64 { return toFloatSlice(rs) }
