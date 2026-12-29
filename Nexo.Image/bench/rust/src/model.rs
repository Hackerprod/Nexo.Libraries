// El cotejo usa una tabla periódica y una fila de referencia, igual que los otros dos procesos.

#[derive(Clone, Copy, Default)]
pub struct Shape {
    pub b: usize,
    pub offset: usize,
    pub stride: usize,
    pub size: usize,
}

#[derive(Clone, Copy)]
pub struct Job {
    pub op: usize,
    pub w: usize,
    pub h: usize,
    pub b: usize,
    pub d: usize,
    pub a: usize,
    pub extra: bool,
    pub src: Shape,
    pub dst: Shape,
}

fn shape(op: usize, w: usize, h: usize, channels: usize, d: usize, dest: bool) -> Shape {
    if (dest && !(8..=13).contains(&op)) || (!dest && matches!(op, 12 | 13)) {
        return Shape::default();
    }
    let b = if dest && matches!(op, 9 | 10) {
        4
    } else {
        channels
    };
    let row = w * b;
    if d == 0 || (dest && !matches!(op, 9 | 11)) {
        return Shape {
            b,
            offset: 0,
            stride: row,
            size: row * h,
        };
    }
    let (offset, tail, extra) = if dest { (7, 13, 4) } else { (5, 11, 0) };
    let stride = row + 3 - row % 2 + extra;
    Shape {
        b,
        offset,
        stride,
        size: offset + (h - 1) * stride + row + tail,
    }
}

pub fn q(k: usize) -> [u8; 4] {
    std::array::from_fn(|i| (7 + 47 * k + 29 * i) as u8)
}

fn write(line: &mut [u8], x: usize, p: [u8; 4], b: usize, orig: usize) {
    let value = if b == orig {
        p
    } else {
        match orig {
            1 => [p[0], p[0], p[0], 255],
            2 => [p[0], p[0], p[0], p[1]],
            3 => [p[0], p[1], p[2], 255],
            _ => p,
        }
    };
    line[x * b..(x + 1) * b].copy_from_slice(&value[..b]);
}

impl Job {
    pub fn parse(args: &[String]) -> Self {
        let number = |i: usize| args[i].parse::<usize>().unwrap();
        let op = if args[0] == "vacio" { 0 } else { number(1) };
        let (w, h) = [
            (32, 32),
            (257, 129),
            (1920, 1080),
            (3840, 2160),
            (1, 4096),
            (4096, 1),
        ][number(3)];
        let (b, d, a, extra) = (number(2) + 1, number(4), number(5), number(6) != 0);
        Self {
            op,
            w,
            h,
            b,
            d,
            a,
            extra,
            src: shape(op, w, h, b, d, false),
            dst: shape(op, w, h, b, d, true),
        }
    }

    fn expected(&self, line: &mut [u8], table: &[u8], y: usize, b: usize, inv: usize) {
        let (w, h) = (self.w, self.h);
        match self.op {
            3 | 14 => {
                let first = ((y + 11 * h - 11) * inv) % h;
                for k in (first..1024).step_by(h) {
                    write(line, (37 * k + 7) % w, q(k), b, b);
                }
            }
            4 | 5 => {
                let (u, v) = if self.op == 4 {
                    (w, h)
                } else {
                    ((w / 2).max(1), (h / 2).max(1))
                };
                let (left, top) = ((w - u) / 2, (h - v) / 2);
                if y >= top && y < top + v {
                    for x in left..left + u {
                        write(line, x, q(1), b, b);
                    }
                }
            }
            6 => {
                let (dx, dy) = (usize::from(w > 1), usize::from(h > 1));
                if y == 0 {
                    write(line, 0, q(1), b, b);
                }
                if y >= dy {
                    let first = if y == h - 1 && dy == 1 { dx } else { w - dx };
                    let at = ((213 * (y - dy)) % 256 + first - dx) * b;
                    line[first * b..].copy_from_slice(&table[at..at + (w - first) * b]);
                }
            }
            8..=11 if y == 0 => write(line, 0, q(1), b, self.b),
            _ => {}
        }
    }

    pub fn surface(&self, data: &mut [u8], dest: bool, check: bool, pages: bool) {
        let s = if dest { self.dst } else { self.src };
        assert_eq!(data.len(), s.size);
        if s.size == 0 {
            return;
        }
        let n = s.b * self.w;
        let constant = dest && (!check || pages || matches!(self.op, 12 | 13));
        let value = if !check || pages {
            57
        } else if self.op == 12 {
            0
        } else {
            2
        };
        let mut table = [0u8; 17408];
        let mut scratch = [0u8; 16384];
        let line = &mut scratch[..n];
        if !constant {
            for x in 0..self.w + 255 {
                let p = if self.a == 0 {
                    [17, 54, 91, 128]
                } else {
                    std::array::from_fn(|c| (11 + 17 * x + 61 * c) as u8)
                };
                write(&mut table, x, p, s.b, self.b);
            }
        }
        let mut inverse = 1;
        if self.h > 1 && matches!(self.op, 3 | 14) {
            while 53 * inverse % self.h != 1 {
                inverse += 1;
            }
        }
        let margin = |bytes: &mut [u8]| {
            if check {
                for &c in bytes.iter() {
                    assert_eq!(c, 165, "centinela")
                }
            } else {
                bytes.fill(165);
            }
        };
        margin(&mut data[..s.offset]);
        for y in 0..self.h {
            let at = s.offset + y * s.stride;
            if constant {
                line.fill(value);
            } else {
                let phase = (213 * y % 256) * s.b;
                line.copy_from_slice(&table[phase..phase + n]);
                if y == 0 && self.a == 1 && matches!(self.b, 2 | 4) {
                    line[s.b - 1] = 0;
                }
                if check && !pages {
                    self.expected(line, &table, y, s.b, inverse);
                }
            }
            if check {
                for (i, (&want, &got)) in line.iter().zip(&data[at..at + n]).enumerate() {
                    assert_eq!(got, want, "fila {y} byte {i}");
                }
            } else {
                data[at..at + n].copy_from_slice(line);
            }
            let end = if y == self.h - 1 {
                s.size
            } else {
                at + s.stride
            };
            margin(&mut data[at + n..end]);
        }
    }

    pub fn prepare(&self, src: &mut Vec<u8>, dst: &mut Vec<u8>, pages: bool) {
        src.resize(self.src.size, 0);
        self.surface(src, false, false, pages);
        if pages || matches!(self.op, 9 | 11) {
            dst.resize(self.dst.size, 0);
            self.surface(dst, true, false, pages);
        } else {
            *dst = Vec::new();
        }
    }
}
