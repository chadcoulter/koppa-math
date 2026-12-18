package kappa

import "math"

// SplitMix64 is the deterministic PRNG from kappa_core.retention (own implementation,
// fixed seeds, sorted output; simulation only, no hardware/throughput claims).
type SplitMix64 struct {
	s uint64
}

const (
	mix64Mask  = (1 << 64) - 1
	splitmixGamma = 0x9E3779B97F4A7C15
	splitmixMul1  = 0xBF58476D1CE4E5B9
	splitmixMul2  = 0x94D049BB133111EB
)

// NewSplitMix64 returns a SplitMix64 seeded with seed (masked to 64 bits).
func NewSplitMix64(seed uint64) *SplitMix64 { return &SplitMix64{s: seed & mix64Mask} }

// NextU64 returns the next 64-bit output.
func (r *SplitMix64) NextU64() uint64 {
	r.s = (r.s + splitmixGamma) & mix64Mask
	z := r.s
	z = ((z ^ (z >> 30)) * splitmixMul1) & mix64Mask
	z = ((z ^ (z >> 27)) * splitmixMul2) & mix64Mask
	return z ^ (z >> 31)
}

// Uniform returns a float in [0,1).
func (r *SplitMix64) Uniform() float64 {
	return math.Ldexp(float64(r.NextU64()>>11), -53)
}

// Gauss returns a standard normal variate (Box-Muller).
func (r *SplitMix64) Gauss() float64 {
	u1 := r.Uniform()
	for u1 == 0.0 {
		u1 = r.Uniform()
	}
	u2 := r.Uniform()
	radius := math.Sqrt(-2.0 * math.Log(u1))
	theta := 2.0 * math.Pi * u2
	return radius * math.Cos(theta)
}
