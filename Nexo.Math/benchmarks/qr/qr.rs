// QR con pivoteo y una carga. Clonar cada matriz dentro del intervalo medido.
use nalgebra::{DMatrix, DVector};
use std::{env, fs, time::Instant};

fn main() {
    let args: Vec<_> = env::args().collect();
    let bytes = fs::read(&args[1]).unwrap();
    let n: usize = args[2].parse().unwrap();
    let reps: usize = args[3].parse().unwrap();
    assert!((1..=4096).contains(&n));
    assert_eq!(bytes.len(), 16 * n * (n + 1));
    let values: Vec<_> = bytes
        .chunks_exact(8)
        .map(|v| f64::from_le_bytes(v.try_into().unwrap()))
        .collect();
    let inputs: Vec<_> = values
        .chunks_exact(n * (n + 1))
        .map(|row| {
            let matrix = DMatrix::from_row_slice(n, n, &row[..n * n]);
            let rhs = DVector::from_column_slice(&row[n * n..]);
            (matrix, rhs)
        })
        .collect();
    let mut total: f64 = 0.;
    let start = Instant::now();
    for j in 0..(if reps == 0 { 2 } else { reps }) {
        let (matrix, rhs) = &inputs[j % 2];
        let qr = matrix.clone().col_piv_qr();
        let answer = qr.solve(rhs).unwrap();
        let mut sum = 0.;
        for &v in answer.iter() {
            if reps == 0 {
                println!("{}", v.to_bits());
            }
            sum += v;
        }
        total += sum;
    }
    let elapsed = start.elapsed().as_nanos();
    if reps != 0 {
        println!("{} {}", elapsed, total.to_bits());
    }
}
