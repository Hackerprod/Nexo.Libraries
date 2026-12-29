//! Adaptador externo de image 0.25.10. No forma parte de la biblioteca Nexo.
use image::{GrayImage, RgbImage, RgbaImage, imageops as ops};
use std::{
    env, fs,
    hint::black_box,
    io::{self, Write},
    time::Instant,
};

fn signal(phase: char, check: bool) {
    if check {
        return;
    }
    println!("{phase}");
    io::stdout().flush().unwrap();
    let mut line = String::new();
    io::stdin().read_line(&mut line).unwrap();
    assert_eq!(line, "GO\n");
}

fn bytes(width: usize, height: usize, channels: usize, seed: usize) -> Vec<u8> {
    let mut v = vec![0; width * height * channels];
    for y in 0..height {
        for x in 0..width {
            for c in 0..channels {
                v[(y * width + x) * channels + c] = (17 * x + 37 * y + 53 * c + 11 + seed) as u8;
            }
        }
    }
    v
}

enum Input {
    Y(GrayImage),
    Rgb(RgbImage),
    Rgba(RgbaImage),
}

impl Input {
    fn raw(&self) -> &Vec<u8> {
        match self {
            Input::Y(v) => v.as_raw(),
            Input::Rgb(v) => v.as_raw(),
            Input::Rgba(v) => v.as_raw(),
        }
    }
}

fn make(id: &str) -> Input {
    match id {
        "g" => Input::Y(GrayImage::from_raw(320, 180, bytes(320, 180, 1, 0)).unwrap()),
        "b" => Input::Rgb(RgbImage::from_raw(512, 384, bytes(512, 384, 3, 0)).unwrap()),
        _ => {
            let (w, h) = match id {
                "r" => (1024, 768),
                "p" => (512, 384),
                "h" => (384, 512),
                "i" => (1920, 1080),
                _ => panic!("id"),
            };
            Input::Rgba(RgbaImage::from_raw(w, h, bytes(w as usize, h as usize, 4, 0)).unwrap())
        }
    }
}

fn execute(id: &str, src: &mut Input, top: &RgbaImage, trace: bool) -> Option<Vec<u8>> {
    match (id, src) {
        ("r", Input::Rgba(im)) => Some(ops::rotate90(im).into_raw()),
        ("g", Input::Y(im)) => Some(ops::resize(im, 1280, 720, ops::Nearest).into_raw()),
        ("b", Input::Rgb(im)) => Some(ops::resize(im, 1024, 768, ops::Triangle).into_raw()),
        ("i", Input::Rgba(im)) => {
            ops::invert(im);
            None
        }
        ("p", Input::Rgba(im)) => {
            let mut out = im.clone();
            ops::overlay(&mut out, top, 0, 0);
            Some(out.into_raw())
        }
        ("h", Input::Rgba(im)) => {
            let right = ops::rotate90(im);
            if trace {
                fs::write("step1", right.as_raw()).unwrap();
            }
            let crop = ops::crop_imm(&right, 128, 96, 256, 192).to_image();
            drop(right);
            if trace {
                fs::write("step2", crop.as_raw()).unwrap();
            }
            let mut out = ops::resize(&crop, 512, 384, ops::Nearest);
            drop(crop);
            if trace {
                fs::write("step3", out.as_raw()).unwrap();
            }
            ops::overlay(&mut out, top, 0, 0);
            if trace {
                fs::write("step4", out.as_raw()).unwrap();
            }
            ops::invert(&mut out);
            Some(out.into_raw())
        }
        _ => unreachable!(),
    }
}

fn dump(prefix: &str, src: &Input, front: &RgbaImage, output: &Option<Vec<u8>>) {
    fs::write(format!("{prefix}s"), src.raw()).unwrap();
    if !front.as_raw().is_empty() {
        fs::write(format!("{prefix}l"), front.as_raw()).unwrap();
    }
    if let Some(v) = output {
        fs::write(format!("{prefix}d"), v).unwrap();
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let id = args[1].as_str();
    let cycles: usize = args[2].parse().unwrap();
    let check = args[3] == "check";
    signal('A', check);
    signal('B', check);
    let mut src = make(id);
    let front = if matches!(id, "p" | "h") {
        RgbaImage::from_raw(512, 384, bytes(512, 384, 4, 71)).unwrap()
    } else {
        RgbaImage::new(0, 0)
    };
    let ptr = src.raw().as_ptr();
    signal('P', check);
    let warm = execute(id, black_box(&mut src), black_box(&front), check);
    signal('W', check);
    let first = warm.as_ref().unwrap_or(src.raw())[0];
    dump("w", &src, &front, &warm);
    drop(warm);
    if id == "i" {
        execute(id, &mut src, &front, false);
    }
    signal('E', check);
    signal('S', check);
    let mut sum = 0u64;
    let mut output = None;
    let start = Instant::now();
    for j in 0..cycles {
        drop(output.take());
        output = black_box(execute(id, black_box(&mut src), black_box(&front), false));
        let v = output.as_ref().unwrap_or(src.raw());
        sum += v[(31 * j + 7) % v.len()] as u64;
    }
    let elapsed = start.elapsed().as_nanos();
    signal('F', check);
    assert_eq!(ptr, src.raw().as_ptr());
    dump("f", &src, &front, &output);
    let (len, cap) = output.as_ref().map_or((0, 0), |v| (v.len(), v.capacity()));
    println!(
        "{cycles} {elapsed} {first} {sum} {} {} {} {} {len} {cap} 0 0 0 0",
        src.raw().len(),
        src.raw().capacity(),
        front.as_raw().len(),
        front.as_raw().capacity()
    );
}
