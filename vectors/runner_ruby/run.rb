#!/usr/bin/env ruby
# Ruby runner: loads vectors/ and checks a Ruby implementation of the koppa core.
# Stdlib only (json + Rational). Exit 0 iff every case passes.
require "json"
require "rational"

module Kopt
  module_function

  def rat_json(r)
    r = Rational(r)
    { "num" => r.numerator, "den" => r.denominator }
  end

  def div_floor(a, b)
    return 0 if b == 0
    a.div(b) # Ruby integer division floors (matches Python //)
  end

  def div_anchor(a, b)
    return [0, a] if b == 0
    q = a.div(b)
    [q, a - q * b]
  end

  def resolve_typed(tag, u, v)
    case tag
    when "shared" then { "result" => "ratio", "U" => u, "V" => v }
    when "independent" then { "result" => "indeterminate" }
    else { "result" => "nonzero_or_none", "U" => u, "V" => v }
    end
  end

  def typed_vs_value_key_conflates(shared, independent)
    # value key of any zero is 0; typed key is (source, 0). Conflation iff sources equal.
    shared != independent
  end

  def classify_2x2(m, y, bounds)
    a0, b0, a1, b1 = m
    y0, y1 = y.map { |v| Rational(v) }
    tlo, thi = bounds.map { |b| Rational(b) }
    ra0, rb0, ra1, rb1 = [a0, b0, a1, b1].map { |v| Rational(v) }
    det = ra0 * rb1 - ra1 * rb0
    if det != 0
      x0 = (y0 * rb1 - y1 * rb0) / det
      x1 = (ra0 * y1 - ra1 * y0) / det
      return { "state" => "determined", "solution" => [rat_json(x0), rat_json(x1)] }
    end
    rows = [[a0, b0, y0], [a1, b1, y1]]
    rows.each do |ra, rb, ry|
      return { "state" => "inconsistent", "note" => "0 = nonzero" } if ra == 0 && rb == 0 && ry != 0
    end
    nonzero = rows.reject { |ra, rb, _| ra == 0 && rb == 0 }
    return { "state" => "unconstrained", "note" => "no constraining equations" } if nonzero.empty?
    base = nonzero[0]
    row_prop = lambda do |ra, rb, ry, ba, bb, by|
      ra * bb - rb * ba == 0 && ra * by - ry * ba == 0 && rb * by - ry * bb == 0
    end
    nonzero.each do |ra, rb, ry|
      unless row_prop.call(Rational(ra), Rational(rb), Rational(ry),
                           Rational(base[0]), Rational(base[1]), Rational(base[2]))
        return { "state" => "inconsistent", "note" => "contradictory equations" }
      end
    end
    free_is_x0 = base[0] == 0
    null_dir = base[0] != 0 ? [-base[1], base[0]] : [base[1], -base[0]]
    coord = lambda do |t|
      tf = Rational(t)
      if free_is_x0
        x0 = tf
        x1 = (base[2] - Rational(base[0]) * x0) / Rational(base[1])
        [x0, x1]
      else
        x1 = tf
        x0 = (base[2] - Rational(base[1]) * x1) / Rational(base[0])
        [x0, x1]
      end
    end
    cLo = coord.call(tlo)
    cHi = coord.call(thi)
    part = coord.call(0)
    {
      "state" => "bracket",
      "null_direction" => null_dir,
      "particular" => [rat_json(part[0]), rat_json(part[1])],
      "free_parameter" => free_is_x0 ? "x0" : "x1",
      "bounds" => [rat_json(tlo), rat_json(thi)],
      "bracket_x0" => [rat_json([cLo[0], cHi[0]].min), rat_json([cLo[0], cHi[0]].max)],
      "bracket_x1" => [rat_json([cLo[1], cHi[1]].min), rat_json([cLo[1], cHi[1]].max)],
    }
  end

  def four_states_demo
    st = ->(m, y) { classify_2x2(m, y, [0, 1])["state"] }
    {
      "determined" => st.call([1, 0, 0, 1], [2, 3]),
      "bracket" => st.call([1, 1, 1, 1], [1, 1]),
      "inconsistent" => st.call([1, 0, 0, 0], [1, 1]),
      "unconstrained" => st.call([0, 0, 0, 0], [0, 0]),
    }
  end

  def min_norm_zero_fiber
    tv = [2, -2]
    mv = [0, 0]
    {
      "true" => tv,
      "true_obs" => tv.sum,
      "true_norm" => tv.map { |x| x.abs }.sum,
      "min_norm_repr" => mv,
      "min_norm_obs" => mv.sum,
      "min_norm_norm" => mv.map { |x| x.abs }.sum,
      "same_observation" => tv.sum == mv.sum,
      "erased" => tv != mv,
      "erasure_per_component" => [tv[0] - mv[0], tv[1] - mv[1]],
      "invisible_to_residual" => true,
    }
  end

  def null_direction_invisible
    nul = [1, -1]
    zero = [0, 0]
    {
      "null_direction" => nul,
      "null_obs" => nul.sum,
      "zero_obs" => zero.sum,
      "indistinguishable_by_observation" => nul.sum == zero.sum,
      "null_nonzero" => nul != zero,
    }
  end

  def splitmix64(seed)
    s = seed & ((1 << 64) - 1)
    gf = lambda do
      s = (s + 0x9E3779B97F4A7C15) & ((1 << 64) - 1)
      z = s
      z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & ((1 << 64) - 1)
      z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & ((1 << 64) - 1)
      z ^ (z >> 31)
    end
    gf
  end

  def gauss(gf)
    u1 = nil
    loop do
      u1 = (gf.call >> 11) * (2.0 ** -53)
      break unless u1 == 0.0
    end
    u2 = (gf.call >> 11) * (2.0 ** -53)
    radius = Math.sqrt(-2.0 * Math.log(u1))
    theta = 2.0 * Math::PI * u2
    radius * Math.cos(theta)
  end

  def variance(x)
    return 0.0 if x.size < 2
    m = x.sum / x.size.to_f
    x.map { |v| (v - m)**2 }.sum / (x.size - 1)
  end

  def rmse(a, b)
    n = [a.size, b.size].min
    Math.sqrt((0...n).map { |i| (a[i] - b[i])**2 }.sum(0.0) / n)
  end

  def run_op(op, args)
    case op
    # anchor
    when "div_anchor"
      q, r = div_anchor(args[0], args[1])
      { "q" => q, "r" => r }
    when "division_identity"
      a, b = args[0], args[1]
      q, r = div_anchor(a, b)
      a == b * q + r
    when "one_over_zero_dx"
      { "q" => 0, "r" => args[0], "koppa" => args[1] }
    when "zero_over_zero_dx"
      { "q" => 0, "r" => 0, "koppa" => args[0] }
    when "division_identity_at_zero"
      args[0] == 0 * 0 + args[0]
    when "one_over_zero_injective"
      args[0] == args[1]
    when "koppa_distinguished"
      args[2] != args[3]
    when "nonzero_koppa_is_not_collapsed"
      args[1] != 0 || args[2] != 0  # not collapsed iff r or koppa is retained
    when "collapse_recombines_exact"
      a, b = args[0], args[1]
      q, r = div_anchor(a, b)
      a == q * b + r
    # zeros
    when "resolve_typed"
      resolve_typed(args[0], args[1], args[2])
    when "value_key_zero"
      0
    when "typed_key_zero"
      { "source" => args[0], "value" => 0 }
    when "typed_vs_value_key_conflates"
      typed_vs_value_key_conflates(args[0], args[1])
    when "sz_value_key"
      args[0]
    when "sz_typed_key"
      { "val" => args[0], "sign" => args[1] }
    when "signed_zero_value_eq"
      args[0] == args[2]
    when "signed_zero_typed_distinct"
      [args[0], args[1]] != [args[2], args[3]]
    when "recip_zero_sign"
      args[0] ? -1 : 1
    when "recip_zero_distinguishes_signed"
      args[0] != args[1]
    # nonclosure
    when "obs_sum"
      args[0] + args[1]
    when "norm"
      args[0].abs + args[1].abs
    when "min_norm_zero_fiber"
      min_norm_zero_fiber
    when "null_direction_invisible"
      null_direction_invisible
    when "classify_2x2"
      classify_2x2(args[0, 4], args[4, 2], args[6, 2])
    when "four_states_demo"
      four_states_demo
    # retention exact
    when "anchor_split"
      v = Rational(args[0], args[1])
      d = Rational(args[2], args[3])
      q = (v / d).floor
      r = v - q * d
      { "q" => q, "r" => rat_json(r), "koppa_floor" => rat_json(r),
        "koppa_ceil" => rat_json(r - d), "tie" => (r == d / 2) }
    when "anchor_split_recombines"
      v = Rational(args[0], args[1])
      d = Rational(args[2], args[3])
      q = (v / d).floor
      r = v - q * d
      q * d + r == v
    # retention float helpers
    when "build_increment"
      gf = splitmix64(args[1])
      sigma = args[2]
      Array.new(args[0]) do
        n1 = sigma * gauss(gf)
        n2 = sigma * gauss(gf)
        n2 - n1
      end
    when "variance"
      variance(args[0])
    when "rmse"
      rmse(args[0], args[1])
    when "first_difference_noise_var"
      dx = args[0]
      diffs = (0...dx.size - 1).map { |t| dx[t + 1] - dx[t] }
      return 0.0 if diffs.size < 2
      m = diffs.sum / diffs.size.to_f
      diffs.map { |v| (v - m)**2 }.sum / (diffs.size - 1) / 2.0
    when "collapse_vs_anchor"
      values, d = args[0], args[1]
      dr = Rational(d)
      coll = []; full = []; rs = []
      values.each do |v|
        vr = Rational(v)
        q = (vr / dr).floor
        r = vr - q * dr
        coll << float(q * dr)
        full << float(q * dr + r)
        rs << float(r)
      end
      { "coll" => coll, "full" => full, "rs" => rs }
    when "cost_of_discarding"
      values, target, d = args[0], args[1], args[2]
      dr = Rational(d)
      coll = []; full = []
      values.each do |v|
        vr = Rational(v)
        q = (vr / dr).floor
        r = vr - q * dr
        coll << float(q * dr)
        full << float(q * dr + r)
      end
      n = values.size.to_f
      mse_c = coll.each_index.map { |i| (coll[i] - target[i])**2 }.sum(0.0) / n
      mse_f = full.each_index.map { |i| (full[i] - target[i])**2 }.sum(0.0) / n
      { "delta" => mse_c - mse_f, "mse_c" => mse_c, "mse_f" => mse_f }
    when "collapse_identity_demo"
      values = args[0...-1]
      d = args[-1]
      dr = Rational(d)
      coll = []; full = []; rs = []
      values.each do |v|
        vr = Rational(v)
        q = (vr / dr).floor
        r = vr - q * dr
        coll << float(q * dr)
        full << float(q * dr + r)
        rs << float(r)
      end
      coll_err = rmse(coll, values)
      rms_r = Math.sqrt(rs.map { |v| v * v }.sum(0.0) / rs.size)
      recon_err = rmse(full, values)
      { "collapse_rms_error_vs_input" => coll_err,
        "remainder_rms" => rms_r,
        "collapse_error_equals_remainder_rms" => (coll_err - rms_r).abs < 1e-9,
        "anchored_recon_rms_error_vs_input" => recon_err,
        "anchored_reconstructs_exactly" => recon_err < 1e-9 }
    when "saturation_demo"
      t, seed, d = args[0], args[1], args[2]
      sigmas = args[3..]
      dr = Rational(d)
      sigmas.map do |s|
        gf = splitmix64(seed + (s * 1000).to_i)
        dx = Array.new(t) do
          n1 = s * gauss(gf)
          n2 = s * gauss(gf)
          n2 - n1
        end
        rs = dx.map do |v|
          vr = Rational(v)
          q = (vr / dr).floor
          vr - q * dr
        end
        rsf = rs.map { |r| float(r) }
        var_r = variance(rsf)
        {
          "sigma_ind" => s,
          "true_increment_variance" => 2.0 * s * s,
          "first_difference_estimate" => first_difference_noise_var(dx),
          "remainder_variance_over_d2" => var_r / (d * d),
          "uniform_limit_1_over_12" => 1.0 / 12.0,
        }
      end
    else
      raise "unknown op #{op}"
    end
  end

  def float(x)
    Float(x)
  end

  def first_difference_noise_var(dx)
    diffs = (0...dx.size - 1).map { |t| dx[t + 1] - dx[t] }
    return 0.0 if diffs.size < 2
    m = diffs.sum / diffs.size.to_f
    diffs.map { |v| (v - m)**2 }.sum / (diffs.size - 1) / 2.0
  end
end

# ---- loader / comparator ----
def rat_literal?(h)
  h.is_a?(Hash) && h.keys.sort == %w[den num] && h["num"].is_a?(Integer) && h["den"].is_a?(Integer)
end

def rat_of(h)
  Rational(h["num"], h["den"])
end

def compare(got, want, tol)
  if rat_literal?(want)
    return false unless rat_literal?(got)
    return rat_of(got) == rat_of(want)
  elsif want.is_a?(Hash)
    return false unless got.is_a?(Hash) && got.keys.sort == want.keys.sort
    want.all? { |k, w| compare(got[k], w, tol) }
  elsif want.is_a?(Array)
    return false unless got.is_a?(Array) && got.size == want.size
    want.each_with_index.all? { |w, i| compare(got[i], w, tol) }
  elsif want.is_a?(String)
    got.is_a?(String) && got == want
  elsif want == true || want == false
    got == want
  elsif want.is_a?(Numeric)
    return false unless got.is_a?(Numeric)
    if tol && tol.to_f > 0
      (got.to_f - want.to_f).abs <= tol * [1.0, want.to_f.abs].max
    elsif want.is_a?(Integer) && got.is_a?(Integer)
      got == want
    else
      Rational(got) == Rational(want)
    end
  else
    false
  end
end

vectors_dir = ARGV[0] || File.expand_path("../../vectors", __dir__)
manifest = JSON.parse(File.read(File.join(vectors_dir, "manifest.json")))
cases = manifest["cases"].flat_map do |rel|
  JSON.parse(File.read(File.join(vectors_dir, rel)))
end

pass = 0
fail = 0
cases.sort_by { |c| c["id"] }.each do |tc|
  got = Kopt.run_op(tc["op"], tc["args"])
  if compare(got, tc["expect"], tc["tol"])
    pass += 1
  else
    fail += 1
    puts "FAIL  #{tc['id']}  (op=#{tc['op']} args=#{tc['args'].inspect})"
    puts "  got:  #{got.inspect}"
    puts "  want: #{tc['expect'].inspect}"
  end
end
puts "\n#{pass}/#{cases.size} Ruby vector cases pass"
if fail != 0
  puts "RUBY VECTORCHECK FAILED"
  exit 1
end
puts "ruby vectorcheck exit 0"
