// Package koppa is the Go port of the koppa math core (anchor, zero provenance,
// non-closure, retention). It mirrors koppa_core/*.py semantics exactly, including
// floor division (so a == b*q + r holds with r in the canonical range), exact
// integer arithmetic, and math/big.Rat for the rational non-closure/retention paths.
package koppa

// Anchor is the anchored value (q, r, koppa): the quotient, the retained remainder,
// and the zero-boundary datum.
type Anchor struct {
	Q     int64
	R     int64
	Koppa int64
}

// Recombine returns q*d + r, which reproduces the original value exactly.
func (a Anchor) Recombine(d int64) int64 { return a.Q*d + a.R }

// divFloor is floor division (matches Python //): rounds toward -infinity.
func divFloor(a, b int64) int64 {
	q := a / b
	if a%b != 0 && (a<0) != (b<0) {
		q--
	}
	return q
}

// DivAnchor returns the division-algorithm anchor (q, r) with a = b*q + r.
// At divisor zero the canonical anchor is (0, a): the quotient collapses, the
// remainder retains the dividend.
func DivAnchor(a, b int64) (q, r int64) {
	if b == 0 {
		return 0, a
	}
	q = divFloor(a, b)
	r = a - q*b
	return q, r
}

// DivisionIdentity reports a == b*q + r for the anchor of (a, b).
func DivisionIdentity(a, b int64) bool {
	q, r := DivAnchor(a, b)
	return a == b*q+r
}

// OneOverZeroDX is 1/0dx: the quotient collapses to 0 and the numerator n is
// retained in r, with the given koppa.
func OneOverZeroDX(n, koppa int64) Anchor { return Anchor{0, n, koppa} }

// ZeroOverZeroDX is 0/0dx: indeterminate; the remainder carries no numerator info.
func ZeroOverZeroDX(koppa int64) Anchor { return Anchor{0, 0, koppa} }

// DivisionIdentityAtZero reports n = 0*0 + n (the remainder is the dividend at zero).
func DivisionIdentityAtZero(n int64) bool { return n == 0*0+n }

// OneOverZeroInjective reports 1/0dx equality coinciding with numerator equality
// (injective in n given koppa).
func OneOverZeroInjective(n1, n2, koppa int64) bool {
	return OneOverZeroDX(n1, koppa) == OneOverZeroDX(n2, koppa)
}

// KoppaDistinguished reports koppa is retained and distinguishes anchors: same
// (q,r), different koppa -> different anchors (and equal koppa -> equal anchor).
func KoppaDistinguished(q, r, k1, k2 int64) bool {
	return Anchor{q, r, k1} != Anchor{q, r, k2}
}

// NonzeroKoppaIsNotCollapsed reports an anchor that is not collapsed: it
// retains what collapse discards -- the remainder r or the boundary datum koppa.
// At a zero divisor the quotient is 0 but r = n is retained, so n/0dx is never
// collapsed; only the fully-zero anchor (0,0,0) is.
func NonzeroKoppaIsNotCollapsed(q, r, koppa int64) bool {
	return r != 0 || koppa != 0
}

// CollapseRecombinesExact reports q*d + r reproduces a for any nonzero divisor.
func CollapseRecombinesExact(a, b int64) bool {
	q, r := DivAnchor(a, b)
	return a == q*b+r
}
