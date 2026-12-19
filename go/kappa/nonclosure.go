package kappa

import "math/big"

// ResolutionState is the non-closure resolution (mirrors ResolutionState).
type ResolutionState int

const (
	Determined ResolutionState = iota
	Bracket
	Inconsistent
	Unconstrained
)

func (s ResolutionState) String() string {
	switch s {
	case Determined:
		return "determined"
	case Bracket:
		return "bracket"
	case Inconsistent:
		return "inconsistent"
	case Unconstrained:
		return "unconstrained"
	}
	return "unknown"
}

// Report is the classify_2x2 report (rationals via big.Rat).
type Report struct {
	State           ResolutionState
	Solution        *[2]*big.Rat // determined
	NullDirection   *[2]int64    // bracket
	Particular      *[2]*big.Rat // bracket
	FreeParameter   string       // bracket ("x0" or "x1")
	Bounds          [2]*big.Rat  // bracket
	BracketX0       [2]*big.Rat  // bracket
	BracketX1       [2]*big.Rat  // bracket
	Note            string       // inconsistent / unconstrained
}

func rat(x int64) *big.Rat { return new(big.Rat).SetInt64(x) }

func ratEq(a, b *big.Rat) bool { return a.Cmp(b) == 0 }

func ratMinMax(u, v *big.Rat) [2]*big.Rat {
	if u.Cmp(v) <= 0 {
		return [2]*big.Rat{new(big.Rat).Set(u), new(big.Rat).Set(v)}
	}
	return [2]*big.Rat{new(big.Rat).Set(v), new(big.Rat).Set(u)}
}

// rowProportional reports whether row (ra,rb,ry) is proportional to base
// (ba,bb,by): all 2x2 minors vanish. (The old check only compared rb/ra*ry to
// base.y, which mislabels consistent rank-1 systems as contradictory.)
func rowProportional(ra, rb, ry, ba, bb, by *big.Rat) bool {
	m1 := new(big.Rat).Mul(ra, bb)
	m1.Sub(m1, new(big.Rat).Mul(rb, ba))
	m2 := new(big.Rat).Mul(ra, by)
	m2.Sub(m2, new(big.Rat).Mul(ry, ba))
	m3 := new(big.Rat).Mul(rb, by)
	m3.Sub(m3, new(big.Rat).Mul(ry, bb))
	return m1.Sign() == 0 && m2.Sign() == 0 && m3.Sign() == 0
}

// Classify2x2 classifies a 2x2 linear system (exact rationals).
// m = (a0,b0,a1,b1), y = (y0,y1), bounds = (t_lo,t_hi). Mirrors Python _solve_2x2.
func Classify2x2(m [4]int64, y [2]int64, bounds [2]int64) (ResolutionState, Report) {
	a0, b0, a1, b1 := m[0], m[1], m[2], m[3]
	y0, y1 := rat(y[0]), rat(y[1])
	A0, B0, A1, B1 := rat(a0), rat(b0), rat(a1), rat(b1)

	det := new(big.Rat).Mul(A0, B1)
	det.Sub(det, new(big.Rat).Mul(A1, B0))
	if det.Sign() != 0 {
		x0 := new(big.Rat).Quo(new(big.Rat).Sub(new(big.Rat).Mul(y0, B1), new(big.Rat).Mul(y1, B0)), det)
		x1 := new(big.Rat).Quo(new(big.Rat).Sub(new(big.Rat).Mul(A0, y1), new(big.Rat).Mul(A1, y0)), det)
		sol := [2]*big.Rat{x0, x1}
		return Determined, Report{State: Determined, Solution: &sol}
	}

	type row struct{ a, b int64; y *big.Rat }
	rows := []row{{a0, b0, y0}, {a1, b1, y1}}
	for _, r := range rows {
		if r.a == 0 && r.b == 0 && r.y.Sign() != 0 {
			return Inconsistent, Report{State: Inconsistent, Note: "0 = nonzero"}
		}
	}
	nonzero := make([]row, 0, 2)
	for _, r := range rows {
		if r.a != 0 || r.b != 0 {
			nonzero = append(nonzero, r)
		}
	}
	if len(nonzero) == 0 {
		return Unconstrained, Report{State: Unconstrained, Note: "no constraining equations"}
	}
	base := nonzero[0]
	for _, r := range nonzero {
		if !rowProportional(rat(r.a), rat(r.b), r.y, rat(base.a), rat(base.b), base.y) {
			return Inconsistent, Report{State: Inconsistent, Note: "contradictory equations"}
		}
	}

	freeIsX0 := base.a == 0
	var nullDir [2]int64
	if base.a != 0 {
		nullDir = [2]int64{-base.b, base.a}
	} else {
		nullDir = [2]int64{base.b, -base.a}
	}
	coord := func(t *big.Rat) [2]*big.Rat {
		if freeIsX0 {
			x0 := new(big.Rat).Set(t)
			x1 := new(big.Rat).Quo(new(big.Rat).Sub(base.y, new(big.Rat).Mul(rat(base.a), x0)), rat(base.b))
			return [2]*big.Rat{x0, x1}
		}
		x1 := new(big.Rat).Set(t)
		x0 := new(big.Rat).Quo(new(big.Rat).Sub(base.y, new(big.Rat).Mul(rat(base.b), x1)), rat(base.a))
		return [2]*big.Rat{x0, x1}
	}
	tLo, tHi := rat(bounds[0]), rat(bounds[1])
	free := "x1"
	if freeIsX0 {
		free = "x0"
	}
	cLo, cHi := coord(tLo), coord(tHi)
	rep := Report{
		State:         Bracket,
		NullDirection: &nullDir,
		Particular:    &[2]*big.Rat{coord(rat(0))[0], coord(rat(0))[1]},
		FreeParameter: free,
		Bounds:        [2]*big.Rat{tLo, tHi},
		BracketX0:     ratMinMax(cLo[0], cHi[0]),
		BracketX1:     ratMinMax(cLo[1], cHi[1]),
	}
	return Bracket, rep
}

// ObsSum is the observation (sum of two actor contributions); null direction (1,-1) is annihilated.
func ObsSum(v [2]int64) int64 { return v[0] + v[1] }

// Norm is the L1 norm |v0| + |v1|.
func Norm(v [2]int64) int64 {
	a, b := v[0], v[1]
	if a < 0 {
		a = -a
	}
	if b < 0 {
		b = -b
	}
	return a + b
}

// MinNormZeroFiber is the N4 E4 / N5 C7 min-norm erasure: the zero observation's
// minimal-norm representative is (0,0); the true null value (2,-2) has observation
// 0 but norm 4, so min-norm erases it.
func MinNormZeroFiber() map[string]any {
	trueV := [2]int64{2, -2}
	minV := [2]int64{0, 0}
	return map[string]any{
		"true":                     trueV,
		"true_obs":                 ObsSum(trueV),
		"true_norm":                Norm(trueV),
		"min_norm_repr":            minV,
		"min_norm_obs":             ObsSum(minV),
		"min_norm_norm":            Norm(minV),
		"same_observation":         ObsSum(trueV) == ObsSum(minV),
		"erased":                   trueV != minV,
		"erasure_per_component":    [2]int64{trueV[0] - minV[0], trueV[1] - minV[1]},
		"invisible_to_residual":    true,
	}
}

// NullDirectionInvisible: the null direction (1,-1) maps to 0, same as the zero.
func NullDirectionInvisible() map[string]any {
	nul := [2]int64{1, -1}
	zero := [2]int64{0, 0}
	return map[string]any{
		"null_direction":                   nul,
		"null_obs":                         ObsSum(nul),
		"zero_obs":                         ObsSum(zero),
		"indistinguishable_by_observation": ObsSum(nul) == ObsSum(zero),
		"null_nonzero":                     nul != zero,
	}
}

// FourStatesDemo returns the four resolution states.
func FourStatesDemo() map[string]string {
	state := func(m [4]int64, y [2]int64) string {
		s, _ := Classify2x2(m, y, [2]int64{0, 1})
		return s.String()
	}
	return map[string]string{
		"determined":    state([4]int64{1, 0, 0, 1}, [2]int64{2, 3}),
		"bracket":       state([4]int64{1, 1, 1, 1}, [2]int64{1, 1}),
		"inconsistent":  state([4]int64{1, 0, 0, 0}, [2]int64{1, 1}),
		"unconstrained": state([4]int64{0, 0, 0, 0}, [2]int64{0, 0}),
	}
}
