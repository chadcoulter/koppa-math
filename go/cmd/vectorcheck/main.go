// Command vectorcheck runs the Go core against the language-agnostic vectors in
// ../vectors. Exit 0 iff every case passes (exact or within tolerance).
package main

import (
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"koppa/core/kappa"
)

type number = json.Number

// canonical normalizes Go values into a comparable tree: arrays -> []any,
// rationals *big.Rat -> map{"num","den"} (int64), ints stay int64, floats stay float64.
func canonical(v any) any {
	switch x := v.(type) {
	case *big.Rat:
		return map[string]any{"num": x.Num().Int64(), "den": x.Denom().Int64()}
	case []int64:
		out := make([]any, len(x))
		for i, e := range x {
			out[i] = e
		}
		return out
	case [2]int64:
		return []any{x[0], x[1]}
	case [2]*big.Rat:
		out := make([]any, 2)
		for i, e := range x {
			if e == nil {
				out[i] = nil
			} else {
				out[i] = canonical(e)
			}
		}
		return out
	case map[string]any:
		out := make(map[string]any, len(x))
		for k, e := range x {
			out[k] = canonical(e)
		}
		return out
	case []map[string]any:
		out := make([]any, len(x))
		for i, e := range x {
			out[i] = canonical(e)
		}
		return out
	case []float64:
		out := make([]any, len(x))
		for i, e := range x {
			out[i] = e
		}
		return out
	case map[string]string:
		out := make(map[string]any, len(x))
		for k, e := range x {
			out[k] = e
		}
		return out
	case string, bool, int64, float64, nil:
		return x
	}
	return v
}

func toRat(v any) (*big.Rat, bool) {
	switch x := v.(type) {
	case int64:
		return new(big.Rat).SetInt64(x), true
	case float64:
		r := new(big.Rat)
		r.SetFloat64(x)
		return r, true
	case map[string]any:
		n, ok1 := x["num"].(int64)
		d, ok2 := x["den"].(int64)
		if ok1 && ok2 && d != 0 {
			return new(big.Rat).SetFrac64(n, d), true
		}
		return nil, false
	}
	return nil, false
}

func wantRat(s number) (*big.Rat, bool) {
	r, ok := new(big.Rat).SetString(string(s))
	return r, ok
}

// compare compares got (canonical) to want (decoded with UseNumber -> json.Number).
func compare(got, want any, tol float64) bool {
	switch w := want.(type) {
	case map[string]any:
		g, ok := got.(map[string]any)
		if !ok || len(g) != len(w) {
			return false
		}
		for k, wv := range w {
			gv, ok := g[k]
			if !ok || !compare(gv, wv, tol) {
				return false
			}
		}
		return true
	case []any:
		g, ok := got.([]any)
		if !ok || len(g) != len(w) {
			return false
		}
		for i := range w {
			if !compare(g[i], w[i], tol) {
				return false
			}
		}
		return true
	case string:
		g, ok := got.(string)
		return ok && g == w
	case bool:
		g, ok := got.(bool)
		return ok && g == w
	case number:
		gr, ok1 := toRat(got)
		wr, ok2 := wantRat(w)
		if !ok1 || !ok2 {
			return false
		}
		if tol == 0 {
			return gr.Cmp(wr) == 0
		}
		gf, _ := gr.Float64()
		wf, _ := wr.Float64()
		return math.Abs(gf-wf) <= tol*math.Max(1, math.Abs(wf))
	default:
		return false
	}
}

type testCase struct {
	ID    string          `json:"id"`
	Op    string          `json:"op"`
	Args  []any           `json:"args"`
	Expect json.RawMessage `json:"expect"`
	Tol   float64         `json:"tol"`
}

func argInt(args []any, i int) int64 {
	switch v := args[i].(type) {
	case float64:
		return int64(v)
	case json.Number:
		n, _ := v.Int64()
		return n
	}
	return 0
}

func argBool(args []any, i int) bool {
	if b, ok := args[i].(bool); ok {
		return b
	}
	return false
}

func argString(args []any, i int) string {
	if s, ok := args[i].(string); ok {
		return s
	}
	return ""
}

func toFloat(e any) float64 {
	switch v := e.(type) {
	case float64:
		return v
	case json.Number:
		f, _ := v.Float64()
		return f
	case int64:
		return float64(v)
	}
	return 0
}

func argList(args []any, i int) []float64 {
	arr, ok := args[i].([]any)
	if !ok {
		return nil
	}
	out := make([]float64, len(arr))
	for j, e := range arr {
		out[j] = toFloat(e)
	}
	return out
}

func parseZeroSource(s string) kappa.ZeroSource {
	switch s {
	case "intrinsic":
		return kappa.ZIntrinsic
	case "inherited_shared":
		return kappa.ZInheritedShared
	}
	return kappa.ZInheritedIndependent
}

// runOp dispatches an op to the Go core and returns the canonical output.
func runOp(op string, args []any) (any, error) {
	switch op {
	// anchor
	case "div_anchor":
		q, r := kappa.DivAnchor(argInt(args, 0), argInt(args, 1))
		return map[string]any{"q": q, "r": r}, nil
	case "division_identity":
		return kappa.DivisionIdentity(argInt(args, 0), argInt(args, 1)), nil
	case "one_over_zero_dx":
		a := kappa.OneOverZeroDX(argInt(args, 0), argInt(args, 1))
		return map[string]any{"q": a.Q, "r": a.R, "kappa": a.Kappa}, nil
	case "zero_over_zero_dx":
		a := kappa.ZeroOverZeroDX(argInt(args, 0))
		return map[string]any{"q": a.Q, "r": a.R, "kappa": a.Kappa}, nil
	case "division_identity_at_zero":
		return kappa.DivisionIdentityAtZero(argInt(args, 0)), nil
	case "one_over_zero_injective":
		return kappa.OneOverZeroInjective(argInt(args, 0), argInt(args, 1), argInt(args, 2)), nil
	case "kappa_distinguished":
		return kappa.KappaDistinguished(argInt(args, 0), argInt(args, 1), argInt(args, 2), argInt(args, 3)), nil
	case "nonzero_kappa_is_not_collapsed":
		return kappa.NonzeroKappaIsNotCollapsed(argInt(args, 0), argInt(args, 1), argInt(args, 2)), nil
	case "collapse_recombines_exact":
		return kappa.CollapseRecombinesExact(argInt(args, 0), argInt(args, 1)), nil
	// zeros
	case "resolve_typed":
		tag := argString(args, 0)
		var p kappa.Prov
		switch tag {
		case "shared":
			p = kappa.ProvShared
		case "independent":
			p = kappa.ProvIndependent
		case "nonzero":
			p = kappa.ProvNonzero
		default:
			p = kappa.ProvNone
		}
		res := kappa.ResolveTyped(p, argInt(args, 1), argInt(args, 2))
		out := map[string]any{"result": res.Kind}
		if res.Kind != "indeterminate" {
			out["U"] = res.U
			out["V"] = res.V
		}
		return out, nil
	case "value_key_zero":
		return kappa.ValueKeyZero(), nil
	case "typed_key_zero":
		s := parseZeroSource(argString(args, 0))
		src2, val := kappa.TypedKeyZero(s)
		return map[string]any{"source": src2.String(), "value": val}, nil
	case "typed_vs_value_key_conflates":
		return kappa.TypedVsValueKeyConflates(parseZeroSource(argString(args, 0)), parseZeroSource(argString(args, 1))), nil
	case "sz_value_key":
		return kappa.SzValueKey(kappa.Sz{Val: argInt(args, 0), Sign: argBool(args, 1)}), nil
	case "sz_typed_key":
		v, s := kappa.SzTypedKey(kappa.Sz{Val: argInt(args, 0), Sign: argBool(args, 1)})
		return map[string]any{"val": v, "sign": s}, nil
	case "signed_zero_value_eq":
		return kappa.SignedZeroValueEq(kappa.Sz{Val: argInt(args, 0), Sign: argBool(args, 1)}, kappa.Sz{Val: argInt(args, 2), Sign: argBool(args, 3)}), nil
	case "signed_zero_typed_distinct":
		return kappa.SignedZeroTypedDistinct(kappa.Sz{Val: argInt(args, 0), Sign: argBool(args, 1)}, kappa.Sz{Val: argInt(args, 2), Sign: argBool(args, 3)}), nil
	case "recip_zero_sign":
		return kappa.RecipZeroSign(kappa.Sz{Val: 0, Sign: argBool(args, 0)}), nil
	case "recip_zero_distinguishes_signed":
		return kappa.RecipZeroDistinguishesSigned(kappa.Sz{Val: 0, Sign: argBool(args, 0)}, kappa.Sz{Val: 0, Sign: argBool(args, 1)}), nil
	// nonclosure
	case "obs_sum":
		return kappa.ObsSum([2]int64{argInt(args, 0), argInt(args, 1)}), nil
	case "norm":
		return kappa.Norm([2]int64{argInt(args, 0), argInt(args, 1)}), nil
	case "min_norm_zero_fiber":
		return canonical(kappa.MinNormZeroFiber()), nil
	case "null_direction_invisible":
		return canonical(kappa.NullDirectionInvisible()), nil
	case "classify_2x2":
		m := [4]int64{argInt(args, 0), argInt(args, 1), argInt(args, 2), argInt(args, 3)}
		y := [2]int64{argInt(args, 4), argInt(args, 5)}
		b := [2]int64{argInt(args, 6), argInt(args, 7)}
		st, rep := kappa.Classify2x2(m, y, b)
		out := map[string]any{"state": st.String()}
		switch st {
		case kappa.Determined:
			sol := make([]any, 2)
			for i, r := range *rep.Solution {
				sol[i] = map[string]any{"num": r.Num().Int64(), "den": r.Denom().Int64()}
			}
			out["solution"] = sol
		case kappa.Bracket:
			nd := make([]any, 2)
			nd[0], nd[1] = rep.NullDirection[0], rep.NullDirection[1]
			out["null_direction"] = nd
			part := make([]any, 2)
			for i, r := range *rep.Particular {
				part[i] = map[string]any{"num": r.Num().Int64(), "den": r.Denom().Int64()}
			}
			out["particular"] = part
			out["free_parameter"] = rep.FreeParameter
			bnd := make([]any, 2)
			for i, r := range rep.Bounds {
				bnd[i] = map[string]any{"num": r.Num().Int64(), "den": r.Denom().Int64()}
			}
			out["bounds"] = bnd
			bx0 := make([]any, 2)
			for i, r := range rep.BracketX0 {
				bx0[i] = map[string]any{"num": r.Num().Int64(), "den": r.Denom().Int64()}
			}
			out["bracket_x0"] = bx0
			bx1 := make([]any, 2)
			for i, r := range rep.BracketX1 {
				bx1[i] = map[string]any{"num": r.Num().Int64(), "den": r.Denom().Int64()}
			}
			out["bracket_x1"] = bx1
		default:
			out["note"] = rep.Note
		}
		return out, nil
	case "four_states_demo":
		return canonical(kappa.FourStatesDemo()), nil
	// retention (exact rationals)
	case "anchor_split":
		value := new(big.Rat).SetFrac64(argInt(args, 0), argInt(args, 1))
		d := new(big.Rat).SetFrac64(argInt(args, 2), argInt(args, 3))
		q, r, kf, kc, tie := kappa.AnchorSplit(value, d)
		return map[string]any{
			"q":              q,
			"r":              map[string]any{"num": r.Num().Int64(), "den": r.Denom().Int64()},
			"kappa_floor":    map[string]any{"num": kf.Num().Int64(), "den": kf.Denom().Int64()},
			"kappa_ceil":     map[string]any{"num": kc.Num().Int64(), "den": kc.Denom().Int64()},
			"tie":            tie,
		}, nil
	case "anchor_split_recombines":
		value := new(big.Rat).SetFrac64(argInt(args, 0), argInt(args, 1))
		d := new(big.Rat).SetFrac64(argInt(args, 2), argInt(args, 3))
		q, r, _, _, _ := kappa.AnchorSplit(value, d)
		qd := new(big.Rat).Mul(new(big.Rat).SetInt64(q), d)
		return new(big.Rat).Add(qd, r).Cmp(value) == 0, nil
	// retention (float / tolerance)
	case "collapse_identity_demo":
		vals := make([]float64, (len(args)-1))
		for i := range vals {
			vals[i] = argFloat(args, i)
		}
		d := argFloat(args, len(args)-1)
		return canonical(kappa.CollapseIdentityDemo(vals, d)), nil
	case "saturation_demo":
		T := int(argInt(args, 0))
		seed := argInt(args, 1)
		d := argFloat(args, 2)
		sigmas := make([]float64, len(args)-3)
		for i := range sigmas {
			sigmas[i] = argFloat(args, 3+i)
		}
		return canonical(kappa.SaturationDemo(T, uint64(seed), sigmas, d)), nil
	case "build_increment":
		T := int(argInt(args, 0))
		seed := uint64(argInt(args, 1))
		sigma := argFloat(args, 2)
		return canonical(kappa.BuildIncrement(T, seed, sigma)), nil
	case "variance":
		return canonical(kappa.Variance(argList(args, 0))), nil
	case "rmse":
		return canonical(kappa.RMSE(argList(args, 0), argList(args, 1))), nil
	case "first_difference_noise_var":
		return canonical(kappa.FirstDifferenceNoiseVar(argList(args, 0))), nil
	case "collapse_vs_anchor":
		values := argList(args, 0)
		d := argFloat(args, 1)
		coll, full, rs := kappa.CollapseVsAnchor(kappa.RatSlice(values), kappa.RatFromFloat(d))
		return canonical(map[string]any{
			"coll": kappa.ToFloatSlice(coll),
			"full": kappa.ToFloatSlice(full),
			"rs":   kappa.ToFloatSlice(rs),
		}), nil
	case "cost_of_discarding":
		values := argList(args, 0)
		target := argList(args, 1)
		d := argFloat(args, 2)
		delta, mseC, mseF := kappa.CostOfDiscarding(values, target, d)
		return canonical(map[string]any{"delta": delta, "mse_c": mseC, "mse_f": mseF}), nil
	}
	return nil, fmt.Errorf("unknown op %q", op)
}

func argFloat(args []any, i int) float64 {
	switch v := args[i].(type) {
	case float64:
		return v
	case json.Number:
		f, _ := v.Float64()
		return f
	}
	return 0
}

func main() {
	vectorsDir := filepath.Join("..", "vectors")
	if len(os.Args) > 1 {
		vectorsDir = os.Args[1]
	}
	// Load manifest + all case files.
	var manifest struct {
		Cases []string `json:"cases"`
	}
	mb, err := os.ReadFile(filepath.Join(vectorsDir, "manifest.json"))
	if err != nil {
		fmt.Fprintln(os.Stderr, "read manifest:", err)
		os.Exit(2)
	}
	if err := json.Unmarshal(mb, &manifest); err != nil {
		fmt.Fprintln(os.Stderr, "parse manifest:", err)
		os.Exit(2)
	}
	var all []testCase
	for _, rel := range manifest.Cases {
		cb, err := os.ReadFile(filepath.Join(vectorsDir, rel))
		if err != nil {
			fmt.Fprintln(os.Stderr, "read", rel, err)
			os.Exit(2)
		}
		var cases []testCase
		if err := json.Unmarshal(cb, &cases); err != nil {
			fmt.Fprintln(os.Stderr, "parse", rel, err)
			os.Exit(2)
		}
		all = append(all, cases...)
	}
	sort.Slice(all, func(i, j int) bool { return all[i].ID < all[j].ID })

	pass, fail := 0, 0
	for _, tc := range all {
		var want any
		dec := json.NewDecoder(strings.NewReader(string(tc.Expect)))
		dec.UseNumber()
		if err := dec.Decode(&want); err != nil {
			fmt.Printf("FAIL  %s  (bad expect json: %v)\n", tc.ID, err)
			fail++
			continue
		}
		got, err := runOp(tc.Op, tc.Args)
		if err != nil {
			fmt.Printf("FAIL  %s  (op error: %v)\n", tc.ID, err)
			fail++
			continue
		}
		if compare(canonical(got), want, tc.Tol) {
			pass++
		} else {
			fmt.Printf("FAIL  %s  (op=%s args=%v)\n", tc.ID, tc.Op, tc.Args)
			fail++
		}
	}
	fmt.Printf("\n%d/%d vector cases pass\n", pass, len(all))
	if fail != 0 {
		fmt.Println("VECTORCHECK FAILED")
		os.Exit(1)
	}
	fmt.Println("vectorcheck exit 0")
}
