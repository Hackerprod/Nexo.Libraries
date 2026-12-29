// Oráculo externo, con el mismo protocolo de registros que oracle.go.
use flate2::{bufread, write, Compression};
use std::io::{self, BufReader, BufWriter, Read, Write};

const CAP: usize = 4 << 20;

fn encode(op: u8, src: &[u8]) -> io::Result<Vec<u8>> {
    let level = if op % 2 == 0 { Compression::default() } else { Compression::none() };
    macro_rules! compress {
        ($stream:ident) => {{
            let mut encoder = write::$stream::new(Vec::new(), level);
            encoder.write_all(src)?;
            encoder.finish()
        }};
    }
    match (op - 6) / 2 {
        0 => compress!(DeflateEncoder),
        1 => compress!(ZlibEncoder),
        2 => compress!(GzEncoder),
        _ => unreachable!(),
    }
}

fn decode(op: u8, src: &[u8]) -> io::Result<(usize, Vec<u8>)> {
    let mut rest = src;
    let mut output = Vec::new();
    loop {
        let before = rest.len();
        let cap = (CAP + 1 - output.len()) as u64;
        macro_rules! extract {
            ($stream:ident) => {{
                let mut reader = bufread::$stream::new(rest);
                (&mut reader).take(cap).read_to_end(&mut output)?;
                rest = reader.into_inner();
            }};
        }
        match op / 2 {
            0 => extract!(DeflateDecoder),
            1 => extract!(ZlibDecoder),
            2 => extract!(GzDecoder),
            _ => unreachable!(),
        }
        if output.len() > CAP || rest.len() >= before {
            return Err(io::ErrorKind::InvalidData.into());
        }
        if op != 5 || rest.is_empty() { break; }
    }
    if op % 2 != 0 && !rest.is_empty() {
        return Err(io::ErrorKind::InvalidData.into());
    }
    Ok((src.len() - rest.len(), output))
}

fn main() -> io::Result<()> {
    let mut input = BufReader::new(io::stdin().lock());
    let mut output = BufWriter::new(io::stdout().lock());
    let mut op = [0; 1];
    while input.read(&mut op)? == 1 {
        let mut size = [0; 4];
        input.read_exact(&mut size)?;
        let n = u32::from_le_bytes(size) as usize;
        assert!(n <= CAP);
        let mut src = vec![0; n];
        input.read_exact(&mut src)?;
        let result = if op[0] < 6 {
            decode(op[0], &src)
        } else {
            encode(op[0], &src).map(|v| (n, v))
        };
        let (used, data) = result.unwrap_or((usize::MAX, Vec::new()));
        output.write_all(&(used as i32).to_le_bytes())?;
        output.write_all(&(data.len() as u32).to_le_bytes())?;
        output.write_all(&data)?;
    }
    output.flush()
}
