// Las matrices se convierten de orden de filas a la disposición por columnas de nalgebra.
use nalgebra::{DMatrix, DVector, Matrix4, Vector3, Vector4};
use std::{env, fs, time::Instant};

struct Input {
    values: Vec<f64>,
    offset: usize,
}

impl Input {
    fn read(&mut self, n: usize) -> &[f64] {
        let begin = self.offset;
        self.offset += n;
        &self.values[begin..self.offset]
    }

    fn matrix(&mut self, m: usize, n: usize) -> DMatrix<f64> {
        DMatrix::from_row_slice(m, n, self.read(m * n))
    }

    fn vector(&mut self, n: usize) -> DVector<f64> {
        DVector::from_row_slice(self.read(n))
    }
}

struct Trial {
    op: usize,
    m: usize,
    k: usize,
    n: usize,
    reps: usize,
    dump: bool,
}

impl Trial {
    fn take(&self, value: f64) -> f64 {
        if self.dump { println!("{}", value.to_bits()); }
        value
    }

    fn vector(&self, v: &DVector<f64>) -> f64 {
        v.iter().fold(0.0, |sum, &x| sum + self.take(x))
    }

    fn matrix(&self, a: &DMatrix<f64>) -> f64 {
        let mut sum = 0.;
        for i in 0..a.nrows() {
            for j in 0..a.ncols() { sum += self.take(a[(i, j)]); }
        }
        sum
    }

    fn measure(&self, mut body: impl FnMut(usize) -> f64) {
        let mut total = 0.;
        let start = Instant::now();
        for r in 0..self.reps { total += body(r % 2); }
        let ns = start.elapsed().as_nanos();
        if !self.dump { println!("{} {}", ns, total.to_bits()); }
    }

    fn fixed3(&self, input: &mut Input) {
        let mut a = Vec::new();
        let mut b = Vec::new();
        for _ in 0..2 {
            for _ in 0..self.m { a.push(Vector3::from_row_slice(input.read(3))); }
            for _ in 0..self.m { b.push(Vector3::from_row_slice(input.read(3))); }
        }
        self.measure(|bank| {
            let mut sum = 0.;
            for i in bank * self.m..(bank + 1) * self.m {
                if self.op == 1 {
                    sum += self.take(a[i].dot(&b[i]));
                } else {
                    let v = a[i].cross(&b[i]);
                    for &x in v.iter() { sum += self.take(x); }
                }
            }
            sum
        });
    }

    fn fixed4(&self, input: &mut Input) {
        let mut a = Vec::new();
        let mut b = Vec::new();
        let mut v = Vec::new();
        for _ in 0..2 {
            for _ in 0..self.m { a.push(Matrix4::from_row_slice(input.read(16))); }
            for _ in 0..self.m {
                if self.op == 3 { b.push(Matrix4::from_row_slice(input.read(16))); }
                else { v.push(Vector4::from_row_slice(input.read(4))); }
            }
        }
        self.measure(|bank| {
            let mut sum = 0.;
            for i in bank * self.m..(bank + 1) * self.m {
                if self.op == 3 {
                    let p = a[i] * b[i];
                    for r in 0..4 {
                        for c in 0..4 { sum += self.take(p[(r, c)]); }
                    }
                } else {
                    let p = a[i] * v[i];
                    for &x in p.iter() { sum += self.take(x); }
                }
            }
            sum
        });
    }

    fn products(&self, input: &mut Input) {
        let mut a = Vec::new();
        let mut b = Vec::new();
        let mut x = Vec::new();
        for _ in 0..2 {
            a.push(input.matrix(self.m, self.k));
            if self.op == 5 { x.push(input.vector(self.k)); }
            else { b.push(input.matrix(self.k, self.n)); }
        }
        let mut c = DMatrix::zeros(self.m, self.n);
        let mut y = DVector::zeros(self.m);
        self.measure(|j| match self.op {
            5 => {
                y.gemv(1., &a[j], &x[j], 0.);
                self.vector(&y)
            }
            6 => {
                c.gemm(1., &a[j], &b[j], 0.);
                self.matrix(&c)
            }
            _ => {
                let fresh = &a[j] * &b[j];
                self.matrix(&fresh)
            }
        });
    }

    fn systems(&self, input: &mut Input) {
        let mut a = Vec::new();
        let mut rhs = Vec::new();
        let mut factors = Vec::new();
        let count = if self.op == 10 { 1 } else { 16 };
        for j in 0..2 {
            a.push(input.matrix(self.m, self.m));
            rhs.push((0..count).map(|_| input.vector(self.m)).collect::<Vec<_>>());
            if self.op == 9 { factors.push(a[j].clone().lu()); }
        }
        self.measure(|j| match self.op {
            8 => {
                let lu = a[j].clone().lu();
                let x = lu.solve(&rhs[j][0]).expect("LU");
                self.vector(&x)
            }
            9 => {
                let mut sum = 0.;
                for b in &rhs[j] {
                    let x = factors[j].solve(b).expect("LU");
                    sum += self.vector(&x);
                }
                sum
            }
            _ => {
                let ch = a[j].clone().cholesky().expect("Cholesky");
                let x = ch.solve(&rhs[j][0]);
                self.vector(&x)
            }
        });
    }

    fn probability(&self, input: &mut Input) {
        let a = [input.matrix(self.m, self.k), input.matrix(self.m, self.k)];
        let mut out = DMatrix::<f64>::zeros(self.m, self.k);
        self.measure(|j| {
            for i in 0..self.m {
                let row = a[j].row(i);
                let mut dst = out.row_mut(i);
                assert!(row.len() == dst.len() && !row.is_empty());
                let mut maximum = row[0];
                for &x in row.iter() {
                    assert!(x.is_finite());
                    if x > maximum { maximum = x; }
                }
                let (mut sum, mut correction) = (0.0_f64, 0.0_f64);
                for (value, &x) in dst.iter_mut().zip(row.iter()) {
                    let term = (x - maximum).exp();
                    *value = term;
                    let next = sum + term;
                    correction += if sum.abs() >= term.abs() {
                        (sum - next) + term
                    } else {
                        (term - next) + sum
                    };
                    sum = next;
                }
                dst /= sum + correction;
            }
            self.matrix(&out)
        });
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args[1] == "--simd" {
        #[cfg(target_arch = "x86_64")]
        println!("avx512f={} fma={} avx2={} avx={}", is_x86_feature_detected!("avx512f"),
                 is_x86_feature_detected!("fma"), is_x86_feature_detected!("avx2"),
                 is_x86_feature_detected!("avx"));
        return;
    }
    let bytes = fs::read(&args[1]).unwrap();
    assert_eq!(bytes.len() % 8, 0);
    let values = bytes.chunks_exact(8).map(|part| f64::from_le_bytes(part.try_into().unwrap())).collect();
    let mut input = Input {values, offset: 0};
    let number = |i: usize| args[i].parse::<usize>().unwrap();
    let reps = number(6);
    let trial = Trial {op: number(2), m: number(3), k: number(4), n: number(5),
                       reps: if reps == 0 { 2 } else { reps }, dump: reps == 0};
    match trial.op {
        1..=2 => trial.fixed3(&mut input),
        3..=4 => trial.fixed4(&mut input),
        5..=7 => trial.products(&mut input),
        8..=10 => trial.systems(&mut input),
        11 => trial.probability(&mut input),
        _ => panic!("operación desconocida"),
    }
    assert_eq!(input.offset, input.values.len());
}
