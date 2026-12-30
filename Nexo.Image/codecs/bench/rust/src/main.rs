//! Motor de referencia para Linux x86-64. Los archivos circulan fuera del canal de señales.
use image::codecs::bmp::{BmpDecoder, BmpEncoder};
use image::codecs::qoi::QoiEncoder;
use image::{DynamicImage, ExtendedColorType, ImageDecoder, ImageEncoder, ImageFormat, ImageReader};
use std::env;
use std::fs;
use std::io::{self, Cursor, Read, Write};

#[repr(C)]
struct Timespec {
    sec: i64,
    ns: i64,
}

extern "C" {
    fn clock_gettime(id: i32, out: *mut Timespec) -> i32;
}

fn tick(id: i32) -> u64 {
    let mut t = Timespec { sec: 0, ns: 0 };
    // ABI de Linux x86-64. El puntero es exclusivo y el valor de retorno se comprueba.
    assert_eq!(unsafe { clock_gettime(id, &mut t) }, 0);
    (t.sec * 1_000_000_000 + t.ns) as u64
}

fn signal(mark: u8) {
    let mut stdout = io::stdout().lock();
    stdout.write_all(&[mark, b'\n']).unwrap();
    stdout.flush().unwrap();
    let mut reply = [0u8; 3];
    io::stdin().read_exact(&mut reply).unwrap();
    assert_eq!(reply, *b"GO\n");
}

struct Job {
    id: u8,
    w: u32,
    h: u32,
    channels: usize,
    size: usize,
    pad: usize,
}

impl Job {
    fn once(&self, src: &[u8], dst: &mut Vec<u8>) {
        let kind = if self.channels == 3 {
            ExtendedColorType::Rgb8
        } else {
            ExtendedColorType::Rgba8
        };
        let p = self.pad;
        match self.id {
            b'a' | b'c' | b'd' | b'k' => {
                let decoder = BmpDecoder::new(Cursor::new(src)).unwrap();
                assert_eq!(decoder.dimensions(), (self.w, self.h));
                assert_eq!(decoder.total_bytes(), self.size as u64);
                decoder.read_image(&mut dst[p..p + self.size]).unwrap();
            }
            b'b' => {
                let mut file = Cursor::new(&mut dst[p..p + self.size]);
                BmpEncoder::new(&mut file)
                    .encode(src, self.w, self.h, kind)
                    .unwrap();
                assert_eq!(file.position(), self.size as u64);
            }
            b'e' | b'g' => {
                let im = ImageReader::with_format(Cursor::new(src), ImageFormat::Qoi)
                    .decode()
                    .unwrap();
                assert_eq!((im.width(), im.height()), (self.w, self.h));
                *dst = match (self.channels, im) {
                    (4, DynamicImage::ImageRgba8(rgba)) => rgba.into_raw(),
                    (3, DynamicImage::ImageRgb8(rgb)) => rgb.into_raw(),
                    _ => panic!("canales de salida distintos"),
                };
            }
            b'f' | b'h' => {
                QoiEncoder::new(dst)
                    .write_image(src, self.w, self.h, kind)
                    .unwrap();
            }
            _ => panic!("ruta no prevista"),
        }
    }

    fn save(&self, prefix: &str, input: &[u8], output: &[u8]) {
        let p = self.pad;
        assert_eq!(output.len(), self.size + p * 2);
        assert!(output[..p].iter().all(|&v| v == 173));
        assert!(output[p + self.size..].iter().all(|&v| v == 173));
        fs::write(format!("{prefix}.src"), input).unwrap();
        fs::write(format!("{prefix}.out"), &output[p..p + self.size]).unwrap();
    }
}

fn main() {
    signal(b'A');
    signal(b'B');
    let args: Vec<String> = env::args().collect();
    assert_eq!(args.len(), 9);
    let id = args[1].as_bytes()[0];
    let fresh = matches!(id, b'e' | b'f' | b'g' | b'h');
    let p = if fresh { 0 } else { 16 };
    let job = Job {
        id,
        w: args[2].parse().unwrap(),
        h: args[3].parse().unwrap(),
        channels: args[4].parse().unwrap(),
        size: args[6].parse().unwrap(),
        pad: p,
    };
    let n: usize = args[7].parse().unwrap();
    let src = fs::read(&args[8]).unwrap();
    assert_eq!(src.len(), args[5].parse::<usize>().unwrap());
    let mut dst = if fresh { Vec::new() } else { vec![173; job.size + p * 2] };
    signal(b'P');
    job.once(&src, &mut dst);
    signal(b'W');
    let warm = dst[p + 7 % job.size];
    let first = dst.len() - 2 * p;
    let cap = dst.capacity();
    job.save("w", &src, &dst);
    if fresh {
        dst = Vec::new();
    } else {
        dst.fill(173);
    }
    let mut sum = 0u64;
    signal(b'E');
    signal(b'S');
    let start_cpu = tick(2);
    let start = tick(1);
    for index in 0..n {
        if fresh {
            dst = Vec::new();
        }
        job.once(&src, &mut dst);
        sum += u64::from(dst[p + (31 * index + 7) % job.size]);
    }
    let end = tick(1);
    let end_cpu = tick(2);
    signal(b'F');
    job.save("f", &src, &dst);
    println!(
        "{n} {start_cpu} {start} {end} {end_cpu} {warm} {sum} {} {} {first} {cap} {} {} {p}",
        src.len(), src.capacity(), dst.len() - p * 2, dst.capacity()
    );
}
