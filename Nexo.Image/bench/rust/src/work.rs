// Una especialización por formato. Las operaciones con ImageBuffer y FlatSamples
// se distinguen en el manifiesto de los controles sobre muestras.

use crate::model::{Job, Shape, q};
use image::{
    FlatSamples, GenericImage, GenericImageView, ImageBuffer, Pixel, Rgba, flat::SampleLayout,
    math::Rect,
};
use std::{hint::black_box, mem::take, time::Instant};

type Timing = (u128, u64);

pub fn flat<T>(samples: T, shape: Shape, w: u32, h: u32) -> FlatSamples<T> {
    let mut layout = SampleLayout::row_major_packed(shape.b as u8, w, h);
    layout.height_stride = shape.stride;
    FlatSamples {
        samples,
        layout,
        color_hint: None,
    }
}

fn sum(row: &[u8]) -> u64 {
    row.iter().map(|&v| u64::from(v)).sum()
}
fn observe<P: Pixel<Subpixel = u8>>(p: P) -> u64 {
    sum(black_box(p.channels()))
}
fn marker<P: Pixel<Subpixel = u8>>(k: usize) -> P {
    *P::from_slice(&q(k)[..P::CHANNEL_COUNT as usize])
}

fn read<I>(job: Job, src: &I, cycles: usize) -> Timing
where
    I: GenericImageView,
    I::Pixel: Pixel<Subpixel = u8>,
{
    let (w, h) = (job.w, job.h);
    let (u, v) = ((w / 2).max(1), (h / 2).max(1));
    let mut total = 0;
    let start = Instant::now();
    for n in 0..cycles {
        for i in 0..1024 {
            let k = (i + n) % 1024;
            if job.op == 0 {
                let x = ((37 * k + 7) % (w - u + 1)) as u32;
                let y = ((53 * k + 11) % (h - v + 1)) as u32;
                let window = black_box(src).view(x, y, u as u32, v as u32);
                total += observe(black_box(window).get_pixel(0, 0));
            } else {
                total += observe(
                    black_box(src).get_pixel(((37 * k + 7) % w) as u32, ((53 * k + 11) % h) as u32),
                );
            }
        }
    }
    (start.elapsed().as_nanos(), total)
}

fn controls(job: Job, src: &mut [u8], dst: &mut [u8], cycles: usize) -> Timing {
    let (w, h, b) = (job.w, job.h, job.b);
    let (u, v) = if job.op == 5 {
        ((w / 2).max(1), (h / 2).max(1))
    } else {
        (w, h)
    };
    let (left, top) = ((w - u) / 2, (h - v) / 2);
    let s = job.src;
    let d = job.dst;
    let n = if job.op == 1 { 1024 } else { 2 };
    let mut total = 0;
    let start = Instant::now();
    for count in 0..cycles {
        for i in 0..n {
            let k = if job.op == 1 { (i + count) % 1024 } else { i };
            let (x, y) = ((37 * k + 7) % w, (53 * k + 11) % h);
            let at = s.offset + y * s.stride;
            let sample = q(k);
            if job.extra {
                src[s.offset..s.offset + b].copy_from_slice(&sample[..b]);
                if job.d == 0 {
                    black_box(&mut *dst).copy_from_slice(black_box(&*src));
                } else {
                    for r in 0..h {
                        let (a, t) = (s.offset + r * s.stride, d.offset + r * d.stride);
                        black_box(&mut dst[t..t + w * b])
                            .copy_from_slice(black_box(&src[a..a + w * b]));
                    }
                }
                total += sum(black_box(&dst[d.offset..d.offset + b]));
                continue;
            }
            if job.op == 1 {
                let row = black_box(&src[at..at + w * b]);
                total += sum(&row[x * b..(x + 1) * b]);
                continue;
            }
            for r in top..top + v {
                let pos = s.offset + r * s.stride + left * b;
                let row = black_box(&mut src[pos..pos + u * b]);
                if job.op == 7 {
                    for byte in row {
                        *byte ^= 1;
                    }
                } else {
                    for pixel in row.chunks_exact_mut(b) {
                        pixel.copy_from_slice(&sample[..b]);
                    }
                }
            }
            let pos = if job.op == 5 {
                s.offset + top * s.stride + left * b
            } else {
                at + x * b
            };
            total += sum(black_box(&src[pos..pos + b]));
        }
    }
    (start.elapsed().as_nanos(), total)
}

fn copy_into<I, D>(src: &mut I, dst: &mut D, cycles: usize) -> Timing
where
    I: GenericImage,
    D: GenericImage<Pixel = I::Pixel>,
    I::Pixel: Pixel<Subpixel = u8>,
{
    let mut total = 0;
    let start = Instant::now();
    for _ in 0..cycles {
        for k in 0..2 {
            src.put_pixel(0, 0, marker(k));
            let source = black_box(&*src);
            black_box(&mut *dst).copy_from(source, 0, 0).unwrap();
            total += observe(black_box(&*dst).get_pixel(0, 0));
        }
    }
    (start.elapsed().as_nanos(), total)
}

fn expand_into<I, D>(src: &mut I, dst: &mut D, cycles: usize) -> Timing
where
    I: GenericImage,
    D: GenericImage<Pixel = Rgba<u8>>,
    I::Pixel: Pixel<Subpixel = u8>,
{
    let (w, h) = src.dimensions();
    let mut total = 0;
    let start = Instant::now();
    for _ in 0..cycles {
        for k in 0..2 {
            src.put_pixel(0, 0, marker(k));
            let source = black_box(&*src);
            let target = black_box(&mut *dst);
            for y in 0..h {
                for x in 0..w {
                    target.put_pixel(x, y, source.get_pixel(x, y).to_rgba());
                }
            }
            total += observe(black_box(&*dst).get_pixel(0, 0));
        }
    }
    (start.elapsed().as_nanos(), total)
}

fn image_ops<I>(job: Job, src: &mut I, dst: &mut Vec<u8>, cycles: usize) -> Timing
where
    I: GenericImage,
    I::Pixel: Pixel<Subpixel = u8> + 'static,
{
    let (w, h) = src.dimensions();
    if matches!(job.op, 0 | 2) {
        return read(job, &*src, cycles);
    }
    if matches!(job.op, 9 | 11) {
        if job.d == 0 {
            if job.op == 11 {
                let mut target = ImageBuffer::<I::Pixel, _>::from_raw(w, h, take(dst)).unwrap();
                let result = copy_into(src, &mut target, cycles);
                *dst = target.into_raw();
                return result;
            }
            let mut target = ImageBuffer::<Rgba<u8>, _>::from_raw(w, h, take(dst)).unwrap();
            let result = expand_into(src, &mut target, cycles);
            *dst = target.into_raw();
            return result;
        }
        let mut target = flat(&mut dst[job.dst.offset..], job.dst, w, h);
        if job.op == 11 {
            return copy_into(src, &mut target.as_view_mut::<I::Pixel>().unwrap(), cycles);
        }
        return expand_into(src, &mut target.as_view_mut::<Rgba<u8>>().unwrap(), cycles);
    }
    let (dx, dy) = (u32::from(w > 1), u32::from(h > 1));
    let mut total = 0;
    let n = if job.op == 3 { 1024 } else { 2 };
    let start = Instant::now();
    for _ in 0..cycles {
        for k in 0..n {
            match job.op {
                3 => {
                    let (x, y) = (
                        ((37 * k + 7) % job.w) as u32,
                        ((53 * k + 11) % job.h) as u32,
                    );
                    black_box(&mut *src).put_pixel(x, y, marker(k));
                    total += observe(black_box(&*src).get_pixel(x, y));
                }
                6 => {
                    let (x, y) = (k as u32 * dx, k as u32 * dy);
                    src.put_pixel(x, y, marker(k));
                    let rect = Rect {
                        x,
                        y,
                        width: w - dx,
                        height: h - dy,
                    };
                    assert!(black_box(&mut *src).copy_within(rect, dx - x, dy - y));
                    total += observe(black_box(&*src).get_pixel(dx - x, dy - y));
                }
                8 | 10 => {
                    src.put_pixel(0, 0, marker(k));
                    let source = black_box(&*src);
                    drop(take(dst));
                    if job.op == 8 {
                        let mut out = ImageBuffer::<I::Pixel, _>::new(w, h);
                        black_box(&mut out).copy_from(source, 0, 0).unwrap();
                        total += observe(*black_box(&out).get_pixel(0, 0));
                        *dst = out.into_raw();
                    } else {
                        let out = ImageBuffer::<Rgba<u8>, _>::from_fn(w, h, |x, y| {
                            source.get_pixel(x, y).to_rgba()
                        });
                        total += observe(*black_box(&out).get_pixel(0, 0));
                        *dst = out.into_raw();
                    }
                }
                _ => unreachable!(),
            }
        }
    }
    (start.elapsed().as_nanos(), total)
}

pub fn run<P: Pixel<Subpixel = u8> + 'static>(
    job: Job,
    src: &mut Vec<u8>,
    dst: &mut Vec<u8>,
    cycles: usize,
) -> Timing {
    let (w, h, b) = (job.w as u32, job.h as u32, job.b);
    if job.extra || matches!(job.op, 1 | 4 | 5 | 7) {
        return controls(job, src, dst, cycles);
    }
    if job.op == 14 {
        let (len, cap) = (src.len(), src.capacity());
        let mut total = 0;
        let start = Instant::now();
        for _ in 0..cycles {
            for k in 0..1024 {
                let pos = (((53 * k + 11) % job.h) * job.w + (37 * k + 7) % job.w) * b;
                src[pos..pos + b].copy_from_slice(&q(k)[..b]);
                let owner = ImageBuffer::<P, _>::from_raw(w, h, black_box(take(src))).unwrap();
                *src = black_box(owner).into_raw();
                assert_eq!((src.len(), src.capacity()), (len, cap));
                total += sum(black_box(&src[pos..pos + b]));
            }
        }
        return (start.elapsed().as_nanos(), total);
    }
    if matches!(job.op, 12 | 13) {
        let mut total = 0;
        let start = Instant::now();
        for _ in 0..cycles {
            for k in 0..2 {
                drop(take(dst));
                let mut out = black_box(ImageBuffer::<P, _>::new(w, h));
                if job.op == 12 {
                    total += observe(*out.get_pixel(0, 0));
                } else {
                    let bytes: &mut [u8] = out.as_mut();
                    for c in bytes {
                        total += u64::from(*c);
                        *c = k + 1;
                    }
                }
                total += observe(*black_box(&out).get_pixel(w - 1, h - 1));
                *dst = out.into_raw();
            }
        }
        return (start.elapsed().as_nanos(), total);
    }
    if job.d == 0 {
        let mut owner = ImageBuffer::<P, _>::from_raw(w, h, take(src)).unwrap();
        let result = image_ops(job, &mut owner, dst, cycles);
        *src = owner.into_raw();
        return result;
    }
    let mut samples = flat(&mut src[job.src.offset..], job.src, w, h);
    if matches!(job.op, 0 | 2) {
        return read(job, &samples.as_view::<P>().unwrap(), cycles);
    }
    image_ops(job, &mut samples.as_view_mut::<P>().unwrap(), dst, cycles)
}
