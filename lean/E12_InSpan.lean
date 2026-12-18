import Init

/-!
# E12 — in-span/out-of-span identifiability theorem (N5 C6/C7 boundary)

An unmodeled actor's influence is invisible to a residual test exactly when it lies
in the kernel of the observation (the span of directions the model cannot see); if
it is out of that kernel, the observation is nonzero and the actor is caught.
Concrete here: the observation is the sum (kernel = {(t,-t)}); null directions are
invisible, (1,0) is caught. Also the min-norm erasure: the zero observation's
min-norm representative is (0,0), while the true null value (2,-2) has the same
observation and is erased. Kernel-checked, core Lean only.
-/

def obs (v : Int × Int) : Int := v.1 + v.2
def nullDir : Int × Int := (1, -1)
def outSpan : Int × Int := (1, 0)

/-- In-span (kernel) directions are invisible: obs(t,-t) = 0, same as the zero. -/
theorem in_span_invisible (t : Int) : obs (t, -t) = 0 := by
  simp [obs]
  omega

theorem in_span_same_as_zero : obs nullDir = obs (0, 0) := by
  simp [obs, nullDir]

/-- Out-of-span directions are caught: obs(1,0) = 1 ≠ 0. -/
theorem out_of_span_caught : obs outSpan ≠ obs (0, 0) := by
  simp [obs, outSpan]

/-- Min-norm erasure: the zero observation's min-norm representative is (0,0),
while the true null value (2,-2) has the same observation but is erased. -/
def minNormZeroRepr : Int × Int := (0, 0)
theorem min_norm_erases_true_null :
    obs (2, -2) = obs minNormZeroRepr ∧ (2, -2) ≠ minNormZeroRepr := by
  constructor <;> simp [obs, minNormZeroRepr]

#eval obs (1, -1)
#eval obs (1, 0)
