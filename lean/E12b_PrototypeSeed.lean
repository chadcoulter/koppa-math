import Init

/-!
E12b — prototype seed: concrete reflection of the in-span/unspan theorem at the
N5 C7 boundary, kernel-checked in core Lean (no Mathlib, no sorry/axiom).

The N5 C7 boundary (labeled in core/nonclosure.py as the min-norm erasure) is: at
observation 0, the true null value (2,-2) and the min-norm representative (0,0)
have the SAME observation but different truth, so a min-norm test erases (2,-2).

Here we reflect the general E12 theorem (observation = sum, kernel = span{(1,-1)})
onto a concrete 2x2 rank-1 system M = [[1,1],[1,1]] (rows collinear: the bracket
boundary, one DOF), and seed it with the concrete witnesses:
  wNull = (1,-1)   null direction (in-span / kernel -> invisible)
  wTrue = (2,-2)   true null value (N5 C7, erased by min-norm)
  wMin  = (0,0)    min-norm representative
  wOut  = (1,0)    out of span (caught, observation nonzero)
-/

/-- The concrete 2x2 matrix M = [[1,1],[1,1]] (rows collinear, rank 1). -/
def M : Int × Int → Int × Int := fun v => (v.1 + v.2, v.1 + v.2)

/-- The scalar observation (the common row value): M v = (s, s) with s = v0+v1. -/
def obs (v : Int × Int) : Int := v.1 + v.2

/- ---- seed: concrete witnesses ---- -/
def wNull : Int × Int := (1, -1)   -- null direction (in-span / kernel)
def wTrue : Int × Int := (2, -2)   -- true null value (N5 C7)
def wMin : Int × Int := (0, 0)     -- min-norm representative
def wOut : Int × Int := (1, 0)     -- out of span (caught)

/- ---- in-span (kernel) directions are invisible: M(t,-t) = (0,0) ---- -/
theorem in_span_invisible (t : Int) : M (t, -t) = (0, 0) := by
  simp [M]; omega

theorem seed_null_in_kernel : M wNull = (0, 0) := by
  simp [M, wNull]

/- ---- out-of-span directions are caught: M(1,0) = (1,1) != (0,0) ---- -/
theorem out_of_span_caught : M wOut ≠ (0, 0) := by
  simp [M, wOut]

/- ---- N5 C7 min-norm erasure: true (2,-2) and min-norm (0,0) share observation 0
       but differ, so min-norm erases the true null value ---- -/
theorem n5c7_same_observation : M wTrue = M wMin ∧ wTrue ≠ wMin := by
  constructor <;> simp [M, wTrue, wMin]

theorem n5c7_zero_observation : obs wTrue = 0 ∧ obs wMin = 0 ∧ obs wOut ≠ 0 := by
  constructor <;> simp [obs, wTrue, wMin, wOut]

theorem n5c7_min_norm_erases :
    M wTrue = (0, 0) ∧ M wMin = (0, 0) ∧ wTrue ≠ wMin := by
  constructor <;> simp [M, wTrue, wMin]

/- ---- the null fiber over 0 is the line {(t,-t)} (one DOF / bracket): all map to 0,
       and (t,-t) = (0,0) iff t = 0 ---- -/
theorem null_fiber_maps_to_zero (t : Int) : M (t, -t) = (0, 0) := by
  simp [M]; omega
theorem null_fiber_point_iff (t : Int) : (t, -t) = (0, 0) ↔ t = 0 := by
  constructor
  · intro h
    have ht : t = 0 := by
      have h' : t = 0 ∧ -t = 0 := by simpa using h
      exact h'.1
    exact ht
  · intro ht; simp [ht]

#eval M wNull   -- (0, 0)
#eval M wOut    -- (1, 1)
#eval M wTrue   -- (0, 0)
#eval M wMin    -- (0, 0)
#eval obs wTrue -- 0
