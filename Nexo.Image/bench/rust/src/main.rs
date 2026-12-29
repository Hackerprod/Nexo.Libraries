mod model;
mod work;
use image::{GenericImageView, Luma, LumaA, Pixel, Rgb, Rgba};
use model::{Job, Shape};
use std::{env, fs, time::Instant};

fn crops<P: Pixel<Subpixel = u8> + 'static>(out: &mut Vec<u8>) {
    let b = P::CHANNEL_COUNT as usize;
    for w in [1, 2, 5, 17, 31] {
        for h in [1, 2, 4, 9] {
            for pad in [0, 1, 3, 17] {
                let stride = w * b + pad;
                let size = 3 + (h - 1) * stride + w * b;
                let shape = Shape {
                    b,
                    offset: 3,
                    stride,
                    size,
                };
                let (x, y) = (usize::from(w > 2), usize::from(h > 2));
                let mut raw = vec![165; size];
                for j in 0..h {
                    for i in 0..w {
                        for k in 0..b {
                            raw[3 + j * stride + i * b + k] =
                                if i == x && j == y && k + 1 == b && matches!(b, 2 | 4) {
                                    0
                                } else {
                                    (11 + 17 * i + 37 * j + 61 * k) as u8
                                };
                        }
                    }
                }
                let short = work::flat(&raw[3..size - 1], shape, w as u32, h as u32);
                assert!(short.as_view::<P>().is_err());
                let samples = work::flat(&raw[3..], shape, w as u32, h as u32);
                let borrowed = samples.as_view::<P>().unwrap();
                let part = borrowed.view(
                    x as u32,
                    y as u32,
                    ((w as u32).saturating_sub(2)).max(1),
                    ((h as u32).saturating_sub(2)).max(1),
                );
                for j in 0..part.height() {
                    for i in 0..part.width() {
                        out.extend_from_slice(part.get_pixel(i, j).channels());
                    }
                }
            }
        }
    }
}

fn dispatch(j: Job, src: &mut Vec<u8>, dst: &mut Vec<u8>, n: usize) -> (u128, i64) {
    match j.b {
        1 => work::run::<Luma<u8>>(j, src, dst, n),
        2 => work::run::<LumaA<u8>>(j, src, dst, n),
        3 => work::run::<Rgb<u8>>(j, src, dst, n),
        4 => work::run::<Rgba<u8>>(j, src, dst, n),
        _ => unreachable!(),
    }
}

fn one(j: Job, mode: &str, n: usize, expected: i64) -> u128 {
    let pages = mode == "paginas";
    let (mut src, mut dst) = (Vec::new(), Vec::new());
    let start = Instant::now();
    j.prepare(&mut src, &mut dst, pages);
    let (elapsed, total) = if pages {
        (start.elapsed().as_nanos(), 0)
    } else {
        let (_, warm) = dispatch(j, &mut src, &mut dst, 1);
        assert_eq!(warm, expected);
        j.prepare(&mut src, &mut dst, false);
        dispatch(j, &mut src, &mut dst, n)
    };
    assert_eq!(total, n as i64 * expected);
    j.surface(&mut src, false, true, pages);
    j.surface(&mut dst, true, true, pages);
    if mode == "correccion" {
        fs::write("src.bin", &src).unwrap();
        fs::write("dst.bin", &dst).unwrap();
    }
    println!(
        "{n} {elapsed} {total} {} {} {} {}",
        src.len(),
        src.capacity(),
        dst.len(),
        dst.capacity()
    );
    elapsed
}

fn main() {
    let args: Vec<_> = env::args().skip(1).collect();
    let mode = &args[0];
    if mode == "recortes" {
        let mut out = vec![];
        crops::<Luma<u8>>(&mut out);
        crops::<LumaA<u8>>(&mut out);
        crops::<Rgb<u8>>(&mut out);
        crops::<Rgba<u8>>(&mut out);
        assert_eq!(out.len(), 21560);
        fs::write("crops.rust.bin", out).unwrap();
        return;
    }
    let j = Job::parse(&args);
    let cycles = args[7].parse().unwrap();
    let expected = args[8].parse().unwrap();
    match mode.as_str() {
        "vacio" => {
            let start = Instant::now();
            println!("0 {} 0 0 0 0 0", start.elapsed().as_nanos());
        }
        "piloto" => {
            let mut total = 0;
            for n in [1, 4, 16, 64, 256, 1024, 4096, 16384] {
                let elapsed = one(j, mode, n, expected);
                total += elapsed;
                if elapsed >= 3000000 || total >= 100000000 {
                    break;
                }
            }
        }
        _ => {
            one(j, mode, cycles, expected);
        }
    }
}
