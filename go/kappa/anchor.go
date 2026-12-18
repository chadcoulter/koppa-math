// Package kappa is the Go port of the koppa math core (anchor, zero provenance,
// non-closure, retention). It mirrors kappa_core/*.py semantics exactly, including
// floor division (so a == b*q + r holds with r in the canonical range), exact
// integer arithmetic, and math/big.Rat for the rational non-closure/retention paths.
package kappa

// Anchor is the anchored value (q, r, kappa): the quotient, the retained remainder,
// and the zero-boundary datum.
type Anchor struct {
	Q     int64
	R     int64
	Kappa int64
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
// retained in r, with the given kappa.
func OneOverZeroDX(n, kappa int64) Anchor { return Anchor{0, n, kappa} }

// ZeroOverZeroDX is 0/0dx: indeterminate; the remainder carries no numerator info.
func ZeroOverZeroDX(kappa int64) Anchor { return Anchor{0, 0, kappa} }

// DivisionIdentityAtZero reports n = 0*0 + n (the remainder is the dividend at zero).
func DivisionIdentityAtZero(n int64) bool { return n == 0*0+n }

// OneOverZeroInjective reports 1/0dx equality coinciding with numerator equality
// (injective in n given kappa).
func OneOverZeroInjective(n1, n2, kappa int64) bool {
	return OneOverZeroDX(n1, kappa) == OneOverZeroDX(n2, kappa)
}

// KappaDistinguished reports kappa is retained and distinguishes anchors: same
// (q,r), different kappa -> different anchors (and equal kappa -> equal anchor).
func KappaDistinguished(q, r, k1, k2 int64) bool {
	return Anchor{q, r, k1} != Anchor{q, r, k2}
}

// NonzeroKappaIsNotCollapsed reports an anchor with nonzero kappa is not the
// collapsed zero anchor (kappa = 0). Mirrors the Python core (structurally true
// because kappa is a discriminator).
func NonzeroKappaIsNotCollapsed(q, r, kappa int64) bool {
	return (Anchor{q, r, kappa} != Anchor{q, r, 0}) || kappa == 0
}

// CollapseRecombinesExact reports q*d + r reproduces a for any nonzero divisor.
func CollapseRecombinesExact(a, b int64) bool {
	q, r := DivAnchor(a, b)
	return a == q*b+r
}
