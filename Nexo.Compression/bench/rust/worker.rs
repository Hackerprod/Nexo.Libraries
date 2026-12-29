// Trabajador Rust con flate2 y miniz_oxide. El lector de gzip agota
// todos los miembros incluso en los ensayos con destino preasignado.
use flate2::{bufread, write, Compression};
use std::fs::{self, File};
use std::io::{self, BufRead, Read, Write};
use std::time::Instant;

const SEED: u32 = 2166136261;
struct Config {
    mode: String,
    encode: bool,
    fmt: usize,
    level: u32,
    chunk: usize,
    repeats: usize,
    expected: usize,
    target: i64,
}

#[derive(Default)]
struct Counts {
    read: usize,
    made: usize,
    hash: u32,
    opens: usize,
}

fn digest(mut hash: u32, data: &[u8]) -> u32 {
    for &byte in data {
        hash = (hash ^ u32::from(byte)).wrapping_mul(16777619);
    }
    hash
}

struct Input<'a> {
    src: &'a [u8],
    tmp: &'a mut [u8],
    file: Option<File>,
    chunk: usize,
    total: usize,
    used: usize,
    begin: usize,
    end: usize,
}

impl BufRead for Input<'_> {
    fn fill_buf(&mut self) -> io::Result<&[u8]> {
        if let Some(file) = self.file.as_mut() {
            if self.begin == self.end {
                self.end = file.read(self.tmp)?;
                self.begin = 0;
            }
            return Ok(&self.tmp[self.begin..self.end]);
        }
        if self.total == self.used { return Ok(&[]); }
        let at = self.used % self.src.len();
        Ok(&self.src[at..(at + self.chunk).min(self.src.len())])
    }
    fn consume(&mut self, n: usize) {
        self.used += n;
        if self.file.is_some() { self.begin += n; }
    }
}

impl Read for Input<'_> {
    fn read(&mut self, dst: &mut [u8]) -> io::Result<usize> {
        let n = self.fill_buf()?.read(dst)?;
        self.consume(n);
        Ok(n)
    }
}

struct Sink<'a> {
    target: Option<File>,
    stats: &'a mut Counts,
    hash: bool,
    chunk: usize,
}

impl Write for Sink<'_> {
    fn write(&mut self, data: &[u8]) -> io::Result<usize> {
        for part in data.chunks(self.chunk) {
            if self.hash { self.stats.hash = digest(self.stats.hash, part); }
            if let Some(file) = self.target.as_mut() { file.write_all(part)?; }
            self.stats.made += part.len();
        }
        Ok(data.len())
    }
    fn flush(&mut self) -> io::Result<()> {
        if let Some(file) = self.target.as_mut() { file.flush()?; }
        Ok(())
    }
}

fn compress<W: Write, R: BufRead>(c: &Config, input: &mut R, target: W) -> io::Result<W> {
    let level = Compression::new(c.level);
    macro_rules! drive {
        ($encoder:ident) => {{
            let mut writer = write::$encoder::new(target, level);
            loop {
                let data = input.fill_buf()?;
                let n = data.len();
                if n == 0 { break; }
                writer.write_all(data)?;
                input.consume(n);
            }
            writer.finish()
        }};
    }
    match c.fmt {
        0 => drive!(DeflateEncoder),
        1 => drive!(ZlibEncoder),
        2 => drive!(GzEncoder),
        _ => unreachable!(),
    }
}

fn decompress<R: BufRead, F: FnOnce(&mut dyn Read) -> io::Result<()>>(
    c: &Config, input: &mut R, action: F,
) -> io::Result<()> {
    match c.fmt {
        0 => action(&mut bufread::DeflateDecoder::new(input)),
        1 => action(&mut bufread::ZlibDecoder::new(input)),
        2 => action(&mut bufread::MultiGzDecoder::new(input)),
        _ => unreachable!(),
    }
}

fn whole(c: &Config, src: &[u8], dst: &mut [u8]) -> io::Result<(Vec<u8>, Counts)> {
    let mut input = src;
    let mut out = Vec::new();
    let mut s = Counts { hash: SEED, ..Default::default() };
    if c.encode {
        if c.mode == "own" {
            out = compress(c, &mut input, out)?;
            s.made = out.len();
        } else {
            let cap = dst.len();
            let rest = compress(c, &mut input, dst)?;
            s.made = cap - rest.len();
        }
    } else {
        decompress(c, &mut input, |reader| {
            if c.mode == "own" {
                s.made = reader.read_to_end(&mut out)?;
            } else {
                loop {
                    assert!(s.made < dst.len());
                    let n = reader.read(&mut dst[s.made..])?;
                    if n == 0 { break; }
                    s.made += n;
                }
            }
            Ok(())
        })?;
    }
    s.read = src.len() - input.len();
    Ok((out, s))
}

fn stream(c: &Config, src: &[u8], dst: &mut [u8], tmp: &mut [u8]) -> io::Result<Counts> {
    let mut s = Counts { hash: SEED, ..Default::default() };
    let files = c.mode == "file";
    if c.mode == "sink" {
        for part in src.chunks(c.chunk) { s.hash = digest(s.hash, part); }
        s.read = src.len();
        s.made = src.len();
        return Ok(s);
    }
    let mut input = Input {
        src, tmp, chunk: c.chunk, total: src.len() * c.repeats,
        file: if files { Some(File::open("input")?) } else { None },
        used: 0, begin: 0, end: 0,
    };
    let target = if files || c.target == 0 { Some(File::create("output")?) } else { None };
    s.opens = files as usize + target.is_some() as usize;
    let mut receiver = Sink { target, stats: &mut s, hash: !files, chunk: c.chunk };
    if c.encode {
        compress(c, &mut input, &mut receiver)?;
    } else {
        decompress(c, &mut input, |reader| {
            loop {
                let n = reader.read(dst)?;
                if n == 0 { break; }
                receiver.write_all(&dst[..n])?;
            }
            Ok(())
        })?;
    }
    receiver.flush()?;
    drop(receiver);
    s.read = input.used;
    Ok(s)
}

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args().collect();
    let c = Config {
        mode: args[1].clone(), encode: args[2] == "1",
        fmt: args[3].parse().unwrap(), level: args[4].parse().unwrap(),
        chunk: args[5].parse().unwrap(), repeats: args[6].parse().unwrap(),
        expected: args[7].parse().unwrap(), target: args[8].parse().unwrap(),
    };
    let src = if c.mode != "file" { fs::read("input")? } else { Vec::new() };
    let size = match c.mode.as_str() {
        "pre" => c.expected + 1, "flow" | "file" => c.chunk, _ => 0,
    };
    let mut dst = vec![161; size];
    let mut tmp = if c.mode == "file" { vec![162; c.chunk] } else { Vec::new() };
    if c.target < 0 {
        println!("0 0 {} {} 0 0 0 0 {}", src.len(), dst.len(), tmp.len());
        std::hint::black_box((src, dst, tmp));
        return Ok(());
    }
    let (mut calls, mut elapsed, mut probe) = (0usize, 0i64, 0u32);
    let mut s;
    loop {
        if c.mode == "own" || c.mode == "pre" {
            let start = Instant::now();
            let (owned, stats) = whole(&c, &src, &mut dst)?;
            elapsed += start.elapsed().as_nanos() as i64;
            s = stats;
            let data = if c.mode == "own" { owned.as_slice() } else { &dst[..s.made] };
            if !data.is_empty() { probe = probe.wrapping_add(data[calls % data.len()] as u32); }
            if elapsed >= c.target {
                s.hash = digest(SEED, data);
                if c.target == 0 { fs::write("output", data)?; }
            }
        } else {
            let start = Instant::now();
            s = stream(&c, &src, &mut dst, &mut tmp)?;
            elapsed += start.elapsed().as_nanos() as i64;
        }
        assert!(c.target == 0 || s.made == c.expected);
        assert!(c.mode == "file" || s.read == src.len() * c.repeats);
        calls += 1;
        if elapsed >= c.target { break; }
    }
    println!("{} {} {} {} {} {} 0 0 {}", elapsed, calls, s.read, s.made, s.hash, s.opens, probe);
    Ok(())
}
