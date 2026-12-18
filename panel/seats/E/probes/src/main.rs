use num_complex::Complex64;
use photonic_qminsky::qminsky::QminskyInterface;

fn peak(r: &QminskyInterface) -> usize {
    r.registers.counter.iter().position(|c| c.norm_sqr() > 0.99).unwrap()
}

fn main() {
    let n = 256usize;
    let mut r = QminskyInterface::new(n, 8);
    println!("start level={}", peak(&r));
    let _ = r.qminsky_dec_branch(0, 1, 0);
    println!("after dec_branch from zero: level={} (N-1={} == wrap: {})", peak(&r), n - 1, peak(&r) == n - 1);

    let mut r2 = QminskyInterface::new(n, 8);
    let _ = r2.qminsky_inc(0);
    let after_inc = peak(&r2);
    let _ = r2.qminsky_dec_branch(0, 1, 0);
    let after_dec = peak(&r2);
    println!("inc->{} dec->{} roundtrip_ok={}", after_inc, after_dec, after_inc == after_dec && after_inc == 1);

    let mut r3 = QminskyInterface::new(64, 6);
    r3.registers.qft_counter().unwrap();
    let fq: f64 = r3.registers.counter.iter().map(|c| c.norm_sqr()).sum();
    let maxp = r3.registers.counter.iter().map(|c| c.norm_sqr()).fold(0.0f64, f64::max);
    println!("QFT|0>: total_prob={:.6} max_prob={:.6} expected_each={:.6}", fq, maxp, 1.0/64.0);
    r3.registers.iqft_counter().unwrap();
    println!("IQFT after QFT: |amp0|^2={:.6} expected 1.0", r3.registers.counter[0].norm_sqr());

    let mut r4 = QminskyInterface::new(64, 6);
    r4.registers.counter[1] = Complex64::new(1.0, 0.0);
    r4.registers.qft_counter().unwrap();
    r4.registers.iqft_counter().unwrap();
    println!("QFT|1>IQFT: |amp1|^2={:.6} expected 1.0", r4.registers.counter[1].norm_sqr());

    let mut r5 = QminskyInterface::new(64, 6);
    for j in 0..64 { r5.registers.control[j] = Complex64::new(1.0/8.0, 0.0); }
    r5.registers.counter[0] = Complex64::new(1.0, 0.0);
    let _ = r5.registers.cinc(0);
    let cp: f64 = r5.registers.counter.iter().map(|c| c.norm_sqr()).sum();
    let nonzero = r5.registers.counter.iter().filter(|c| c.norm_sqr() > 1e-12).count();
    println!("cinc |+>|0>: total_prob={:.6} nonzero_levels={} (coherent would be 64, incoherent 1)", cp, nonzero);
}
