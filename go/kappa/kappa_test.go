package kappa_test

import (
	"math"
	"math/big"
	"testing"

	"koppa/core/kappa"
)

func frac64(n, d int64) *big.Rat { return new(big.Rat).SetFrac64(n, d) }
func abs(x float64) float64       { return math.Abs(x) }

func TestAnchorDivisionIdentity(t *testing.T) {
	for a := -6; a <= 6; a++ {
		for b := 1; b <= 6; b++ {
			if !kappa.DivisionIdentity(int64(a), int64(b)) {
				t.Errorf("division_identity(%d,%d) false", a, b)
			}
			if q, r := kappa.DivAnchor(int64(a), int64(b)); int64(a) != int64(b)*q+r {
				t.Errorf("anchor recombine failed %d %d -> (%d,%d)", a, b, q, r)
			}
		}
		if q, r := kappa.DivAnchor(int64(a), 0); q != 0 || r != int64(a) {
			t.Errorf("div_anchor(%d,0) = (%d,%d), want (0,%d)", a, q, r, a)
		}
		if !kappa.DivisionIdentity(int64(a), 0) {
			t.Errorf("division_identity(%d,0) false", a)
		}
	}
	// floor division: -3/2 -> q=-2 r=1 (matches Python floor)
	if q, r := kappa.DivAnchor(-3, 2); q != -2 || r != 1 {
		t.Errorf("div_anchor(-3,2) = (%d,%d), want (-2,1)", q, r)
	}
}

func TestAnchorOneOverZero(t *testing.T) {
	for n := -5; n <= 5; n++ {
		for k := 0; k < 3; k++ {
			a := kappa.OneOverZeroDX(int64(n), int64(k))
			if a.Q != 0 || a.R != int64(n) || a.Kappa != int64(k) {
				t.Errorf("one_over_zero_dx(%d,%d) = %+v", n, k, a)
			}
			if a.Recombine(1) != int64(n) {
				t.Errorf("one_over_zero recombine(%d) = %d", n, a.Recombine(1))
			}
			for n2 := -4; n2 <= 4; n2++ {
				if got := kappa.OneOverZeroInjective(int64(n), int64(n2), int64(k)); got != (n == n2) {
					t.Errorf("one_over_zero_injective(%d,%d,%d)=%v want %v", n, n2, k, got, n == n2)
				}
			}
		}
		if z := kappa.ZeroOverZeroDX(0); z.Q != 0 || z.R != 0 {
			t.Errorf("zero_over_zero_dx(0) = %+v, want (0,0,0)", z)
		}
	}
}

func TestKappaDistinguished(t *testing.T) {
	for q := 0; q < 3; q++ {
		for r := 0; r < 3; r++ {
			for k1 := 0; k1 < 3; k1++ {
				for k2 := 0; k2 < 3; k2++ {
					want := k1 != k2
					if got := kappa.KappaDistinguished(int64(q), int64(r), int64(k1), int64(k2)); got != want {
						t.Errorf("kappa_distinguished(%d,%d,%d,%d)=%v want %v", q, r, k1, k2, got, want)
					}
				}
			}
		}
	}
}

func TestZeroProvenance(t *testing.T) {
	if r := kappa.ResolveTyped(kappa.ProvShared, 3, 7); r.Kind != "ratio" || r.U != 3 || r.V != 7 {
		t.Errorf("resolve_typed shared = %+v", r)
	}
	if r := kappa.ResolveTyped(kappa.ProvIndependent, 3, 7); r.Kind != "indeterminate" {
		t.Errorf("resolve_typed independent = %+v", r)
	}
	if !kappa.TypedVsValueKeyConflates(kappa.ZInheritedShared, kappa.ZInheritedIndependent) {
		t.Errorf("typed_vs_value_key_conflates false")
	}
	if kappa.SzValueKey(kappa.PosZero) != kappa.SzValueKey(kappa.NegZero) {
		t.Errorf("signed zero value eq false")
	}
	if !kappa.SignedZeroTypedDistinct(kappa.PosZero, kappa.NegZero) {
		t.Errorf("signed zero typed distinct false")
	}
	if !kappa.RecipZeroDistinguishesSigned(kappa.PosZero, kappa.NegZero) {
		t.Errorf("recip zero distinguishes signed false")
	}
	if got := kappa.RecipZeroSign(kappa.NegZero); got != -1 {
		t.Errorf("recip_zero_sign(neg) = %d want -1", got)
	}
}

func TestNonClosure(t *testing.T) {
	fs := kappa.FourStatesDemo()
	want := map[string]string{"determined": "determined", "bracket": "bracket",
		"inconsistent": "inconsistent", "unconstrained": "unconstrained"}
	for k, v := range want {
		if fs[k] != v {
			t.Errorf("four_states %s = %q want %q", k, fs[k], v)
		}
	}
	mn := kappa.MinNormZeroFiber()
	mnr := mn["min_norm_repr"].([2]int64)
	if mnr[0] != 0 || mnr[1] != 0 {
		t.Errorf("min_norm_repr = %v want [0 0]", mnr)
	}
	if !mn["same_observation"].(bool) || !mn["erased"].(bool) {
		t.Errorf("min_norm fiber flags wrong: %+v", mn)
	}
	if er := mn["erasure_per_component"].([2]int64); er[0] != 2 || er[1] != -2 {
		t.Errorf("erasure_per_component = %v want [2 -2]", er)
	}
	nd := kappa.NullDirectionInvisible()
	if !nd["indistinguishable_by_observation"].(bool) || !nd["null_nonzero"].(bool) {
		t.Errorf("null direction invisible flags wrong: %+v", nd)
	}
	st, rep := kappa.Classify2x2([4]int64{1, 1, 1, 1}, [2]int64{1, 1}, [2]int64{0, 1})
	if st != kappa.Bracket {
		t.Errorf("classify collinear = %v want bracket", st)
	}
	if rep.BracketX0[0].Cmp(big.NewRat(0, 1)) > 0 || rep.BracketX0[1].Cmp(big.NewRat(1, 1)) < 0 {
		t.Errorf("bracket_x0 = %v %v want contain 0", rep.BracketX0[0], rep.BracketX0[1])
	}
	if rep.BracketX1[0].Cmp(big.NewRat(0, 1)) > 0 || rep.BracketX1[1].Cmp(big.NewRat(1, 1)) < 0 {
		t.Errorf("bracket_x1 = %v %v want contain 1", rep.BracketX1[0], rep.BracketX1[1])
	}
	if st, _ := kappa.Classify2x2([4]int64{1, 0, 0, 0}, [2]int64{1, 1}, [2]int64{0, 1}); st != kappa.Inconsistent {
		t.Errorf("classify contradiction = %v want inconsistent", st)
	}
	if st, rep := kappa.Classify2x2([4]int64{1, 0, 0, 1}, [2]int64{2, 3}, [2]int64{0, 1}); st != kappa.Determined {
		t.Errorf("classify determined = %v want determined", st)
	} else if rep.Solution[0].Cmp(big.NewRat(2, 1)) != 0 || rep.Solution[1].Cmp(big.NewRat(3, 1)) != 0 {
		t.Errorf("determined solution = %v %v want 2 3", rep.Solution[0], rep.Solution[1])
	}
}

func TestRetentionExactAndFloat(t *testing.T) {
	if q, r, _, _, tie := kappa.AnchorSplit(frac64(1, 2), frac64(1, 2)); q != 1 || r.Cmp(big.NewRat(0, 1)) != 0 || tie {
		t.Errorf("anchor_split(1/2,1/2) = (%d,%v,%v) want (1,0,false)", q, r, tie)
	}
	if q, r, _, _, tie := kappa.AnchorSplit(frac64(1, 4), frac64(1, 2)); q != 0 || r.Cmp(big.NewRat(1, 4)) != 0 || !tie {
		t.Errorf("anchor_split(1/4,1/2) = (%d,%v,%v) want (0,1/4,true)", q, r, tie)
	}
	for _, vc := range [][2][2]int64{{{1, 2}, {1, 2}}, {{7, 1}, {3, 1}}, {{-7, 1}, {3, 1}}, {{0, 1}, {5, 1}}} {
		q, r, _, _, _ := kappa.AnchorSplit(frac64(vc[0][0], vc[0][1]), frac64(vc[1][0], vc[1][1]))
		qd := new(big.Rat).Mul(new(big.Rat).SetInt64(q), frac64(vc[1][0], vc[1][1]))
		if new(big.Rat).Add(qd, r).Cmp(frac64(vc[0][0], vc[0][1])) != 0 {
			t.Errorf("anchor_split recombine failed for %v d=%v", vc[0], vc[1])
		}
	}
	ci := kappa.CollapseIdentityDemo([]float64{0.37, -1.2, 2.5, 0.0, -0.0, 3.14159, -7.5, 1.0}, 0.25)
	if !ci["collapse_error_equals_remainder_rms"].(bool) || !ci["anchored_reconstructs_exactly"].(bool) {
		t.Errorf("collapse identity failed: %+v", ci)
	}
	sat := kappa.SaturationDemo(512, 7, []float64{0.02, 0.08, 0.5, 1.0}, 0.02)
	for _, row := range sat {
		est := row["first_difference_estimate"].(float64)
		truev := row["true_increment_variance"].(float64)
		if abs(est-truev) > 0.35*truev+1e-9 {
			t.Errorf("saturation sigma=%v est=%v true=%v not tracking", row["sigma_ind"], est, truev)
		}
	}
	if last := sat[len(sat)-1]["remainder_variance_over_d2"].(float64); last >= 0.15 {
		t.Errorf("remainder_variance_over_d2 = %v want < 0.15", last)
	}
}
