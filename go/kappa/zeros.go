package kappa

// Prov is the zero provenance tag (mirrors kappa_core.zeros.Prov).
type Prov int

const (
	ProvShared Prov = iota // identical shared factor -> cancels
	ProvIndependent        // one side genuinely zero -> indeterminate
	ProvNonzero
	ProvNone
)

// ZeroSource is the intrinsic/inherited source of a zero (mirrors ZeroSource).
type ZeroSource int

const (
	ZIntrinsic ZeroSource = iota // the structure is zero (0/0)
	ZInheritedShared             // a shared factor cancels
	ZInheritedIndependent        // an independent zero does not
)

// TypedResult is the typed resolution of a zero quotient.
type TypedResult struct {
	Kind string // "ratio" | "indeterminate" | "nonzero_or_none"
	U    int64
	V    int64
}

// ResolveTyped is the typed resolution: shared cancels to the retained ratio
// (U, V); independent is indeterminate and is not cancelled; nonzero/none passes
// through as nonzero_or_none.
func ResolveTyped(tag Prov, U, V int64) TypedResult {
	switch tag {
	case ProvShared:
		return TypedResult{"ratio", U, V}
	case ProvIndependent:
		return TypedResult{"indeterminate", 0, 0}
	default:
		return TypedResult{"nonzero_or_none", U, V}
	}
}

// ValueKeyZero is the value-keyed key for any zero: every zero has value 0, so
// shared and independent zeros collapse to one key.
func ValueKeyZero() int64 { return 0 }

// TypedKeyZero is the typed key for a zero: (source, 0), keeping sources distinct.
func TypedKeyZero(source ZeroSource) (ZeroSource, int64) { return source, 0 }

// String renders the source name used in JSON vectors.
func (s ZeroSource) String() string {
	switch s {
	case ZIntrinsic:
		return "intrinsic"
	case ZInheritedShared:
		return "inherited_shared"
	default:
		return "inherited_independent"
	}
}

// TypedVsValueKeyConflates reports a value-keyed structure cannot tell shared from
// independent zeros (both value 0) while a typed structure can.
func TypedVsValueKeyConflates(shared, independent ZeroSource) bool {
	return ValueKeyZero() == ValueKeyZero() && func() bool {
		s, _ := TypedKeyZero(shared)
		i, _ := TypedKeyZero(independent)
		return s != i
	}()
}

// Sz is a signed zero modeled as (value, sign) -- exact and cross-language, like
// the Lean Sz (true = negative).
type Sz struct {
	Val  int64
	Sign bool
}

var PosZero = Sz{0, false}
var NegZero = Sz{0, true}

// SzValueKey is the value-keyed key (both +0 and -0 are 0).
func SzValueKey(z Sz) int64 { return z.Val }

// SzTypedKey is the typed key (value + sign).
func SzTypedKey(z Sz) (int64, bool) { return z.Val, z.Sign }

// SignedZeroValueEq reports +0 and -0 are value-equal.
func SignedZeroValueEq(a, b Sz) bool { return SzValueKey(a) == SzValueKey(b) }

// SignedZeroTypedDistinct reports +0 and -0 are distinct by sign bit.
func SignedZeroTypedDistinct(a, b Sz) bool {
	va, sa := SzTypedKey(a)
	vb, sb := SzTypedKey(b)
	return va != vb || sa != sb
}

// RecipZeroSign models the reciprocal's sign of zero (abstract model; plain
// Python raises, numpy gives -/+inf). true (negative) -> -1, else +1.
func RecipZeroSign(z Sz) int64 {
	if z.Sign {
		return -1
	}
	return 1
}

// RecipZeroDistinguishesSigned reports the reciprocal distinguishes +0/-0 by sign.
func RecipZeroDistinguishesSigned(a, b Sz) bool {
	return RecipZeroSign(a) != RecipZeroSign(b)
}
