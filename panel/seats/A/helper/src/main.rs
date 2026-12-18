//! Thin driver over real photonic-core primitives.
//!
//! Modes:
//!   dec_jz <n_levels> <initial> <target_zero>   -- register DEC-JZ to zero (exact)
//!   inc     <n_levels> <initial>                -- register INC (mod n_levels)
//!   crt     <u32>                               -- VRE dynamic-CRT modulus set/residues
use nhf_core::arithmetic::ArithmeticUnit;
use nhf_core::registers::RegisterFile;
use photonic_vre::{CrtSelection, Modulus};

fn field(k: &str, v: String) -> String {
    format!("\"{}\":{}", k, v)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mode = args.first().map(|s| s.as_str()).unwrap_or("");

    match mode {
        "dec_jz" => {
            let n_levels: usize = args[1].parse().unwrap();
            let initial: usize = args[2].parse().unwrap();
            let target: usize = args[3].parse().unwrap();
            let unit = ArithmeticUnit::new(n_levels);
            let mut regs = RegisterFile::new(n_levels);
            let r = unit.dec_jz(&mut regs, 0, Some(initial), target, None);
            println!(
                "{{{}}}",
                [
                    field("register", r.register.to_string()),
                    field("initial", r.initial.to_string()),
                    field("iterations", r.iterations.to_string()),
                    field("loop_terminated", r.loop_terminated.to_string()),
                    field("final_counter", r.final_counter.to_string()),
                ]
                .join(",")
            );
        }
        "inc" => {
            let n_levels: usize = args[1].parse().unwrap();
            let initial: usize = args[2].parse().unwrap();
            let unit = ArithmeticUnit::new(n_levels);
            let mut regs = RegisterFile::new(n_levels);
            let v = unit.inc_with_initial(&mut regs, 0, initial).unwrap();
            println!("\"{}\"", v);
        }
        "crt" => {
            let x: u32 = args[1].parse().unwrap();
            let sel = CrtSelection::new(Modulus::ALL.to_vec());
            let vals = sel.values();
            let residues: Vec<u32> = vals.iter().map(|&m| x % m).collect();
            println!(
                "{{\"moduli\":[{}],\"residues\":[{}],\"product\":{},\"bit_length\":{},\"x\":{}}}",
                vals.iter()
                    .map(|m| m.to_string())
                    .collect::<Vec<_>>()
                    .join(","),
                residues
                    .iter()
                    .map(|r| r.to_string())
                    .collect::<Vec<_>>()
                    .join(","),
                sel.product(),
                sel.bit_length(),
                x
            );
        }
        _ => {
            eprintln!("usage: photic-helper <dec_jz|inc|crt> ...");
            std::process::exit(2);
        }
    }
}