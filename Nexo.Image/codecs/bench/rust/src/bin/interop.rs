//! Aislado de la implementación Nexo. Cada invocación trabaja con un archivo.
use image::codecs::{bmp::BmpEncoder, qoi::QoiEncoder};
use image::{ExtendedColorType, ImageEncoder, ImageFormat, ImageReader};
use std::env;
use std::fs;
use std::io::Cursor;

fn main() {
    let args: Vec<String> = env::args().collect();
    assert_eq!(args.len(), 8);
    let data = fs::read(&args[3]).unwrap();
    let w = args[5].parse::<u32>().unwrap();
    let h = args[6].parse::<u32>().unwrap();
    let channels = args[7].parse::<usize>().unwrap();
    let format = match args[2].as_str() {
        "bmp" => ImageFormat::Bmp,
        "qoi" => ImageFormat::Qoi,
        _ => panic!(),
    };
    let mut result = Vec::new();
    if args[1] == "read" {
        let im = ImageReader::with_format(Cursor::new(&data), format)
            .decode()
            .unwrap_or_else(|error| {
                eprintln!("{error}");
                std::process::exit(42);
            });
        assert_eq!((im.width(), im.height()), (w, h));
        result = if channels == 4 {
            im.into_rgba8().into_raw()
        } else {
            im.into_rgb8().into_raw()
        };
    } else {
        assert_eq!(args[1], "write");
        assert_eq!(data.len(), w as usize * h as usize * channels);
        let kind = match channels {
            1 => ExtendedColorType::L8,
            3 => ExtendedColorType::Rgb8,
            4 => ExtendedColorType::Rgba8,
            _ => panic!(),
        };
        match format {
            ImageFormat::Bmp => BmpEncoder::new(&mut result)
                .encode(&data, w, h, kind)
                .unwrap(),
            ImageFormat::Qoi => QoiEncoder::new(&mut result)
                .write_image(&data, w, h, kind)
                .unwrap(),
            _ => panic!(),
        }
    }
    fs::write(&args[4], result).unwrap();
}
