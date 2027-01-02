"""Genera los vectores y las expectativas sin usar Image ni Compression."""
import json
from pathlib import Path
from struct import pack

def qoi(pixel):
    return (pack('>4sIIBB', b'qoif', 1, 1, len(pixel), 0)
            + bytes([0xfe if len(pixel) == 3 else 0xff]) + bytes(pixel)
            + bytes(7) + b'\x01')

def bmp(bits, height, masks, raster, v5=False):
    dib = pack('<IiiHHIIiiII', 124 if v5 else 40, 1, height, 1, bits,
               3 if masks else 0, len(raster), 0, 0, 0, 0)
    masks = pack('<' + 'I' * len(masks), *masks)
    color = pack('<I', 0x73524742) + bytes(64) if v5 else b''
    offset = 14 + len(dib) + len(masks) + len(color)
    return (pack('<2sIHHI', b'BM', offset + len(raster), 0, 0, offset)
            + dib + masks + color + raster)

def qoi_rejection(prefix):
    for end, codec, field, pixel in (
        (4, 'None', 'Signature', -1), (8, 'QOI', 'Width', -1),
        (12, 'QOI', 'Height', -1), (13, 'QOI', 'Channels', -1),
        (14, 'QOI', 'ColorSpace', -1), (19, 'QOI', 'Operation', 0),
        (27, 'QOI', 'Marker', -1),
    ):
        if prefix < end:
            return ['Truncated', codec, prefix, pixel, field, 0]
    raise ValueError(prefix)

def make():
    rgb = [0x12, 0x34, 0x56]
    rgba = [0x11, 0x22, 0x33, 0x44]
    masks565 = [0xf800, 0x07e0, 0x001f]
    masks8888 = [0x00ff0000, 0x0000ff00, 0x000000ff, 0xff000000]
    vectors = {
        'Q1': (qoi(rgb), rgb + [255]),
        'Q2': (qoi(rgba), rgba),
        'B1': (bmp(24, -1, [], bytes(reversed(rgb)) + bytes(1)), rgb + [255]),
        'B2': (bmp(16, -1, masks565, pack('<H', masks565[0]) + bytes(2)), [255, 0, 0, 255]),
        'B3': (bmp(32, 1, masks8888, pack('<I', 0x44112233), v5=True), rgba),
    }
    assert [len(wire) for wire, _ in vectors.values()] == [26, 27, 58, 70, 142]
    return {
        'vectors': {k: {'wire': list(w), 'pixel': p} for k, (w, p) in vectors.items()},
        'rejections': {
            'Q1': [['BufferTooShort', 'QOI', 3, -1, 'FileSize', 0]],
            'Q2': [qoi_rejection(n) for n in range(len(vectors['Q2'][0]))],
            'B2': [['BufferTooShort', 'BMP', 3, -1, 'FileSize', 0]],
            'B3': [['Truncated', 'BMP', 56, -1, 'Dib', 0]] +
                  [['Truncated', 'BMP', n, 0, 'Raster', 0] for n in range(139, 142)],
        },
        'helpers': {
            'LE16': {'value': 0x61ae, 'wire': list(pack('<H', 0x61ae))},
            'LE32': {'value': 0x98d73b25, 'wire': list(pack('<I', 0x98d73b25))},
            'BE32': {'value': 0xe21d5b68, 'wire': list(pack('>I', 0xe21d5b68))},
        },
    }

def error_text(e):
    kind, codec, byte, pixel, field, detail = e
    kind = 'Kind.Image(image.Error.BufferTooShort)' if kind == 'BufferTooShort' else 'Kind.' + kind
    codec = {'None': 'None', 'QOI': 'Some(qoi.Format())', 'BMP': 'Some(bmp.Format())'}[codec]
    return f'Error({kind}, {codec}, {byte}, {pixel}, Field.{field}, {detail})'

def render(fixture_dir, dst_dir):
    data = make()
    (dst_dir / 'oracle.json').write_text(json.dumps(data, indent=2) + '\n')
    matrix = (fixture_dir / 'matrix.n.in').read_text()
    for name, vector in data['vectors'].items():
        for key, value in vector.items():
            matrix = matrix.replace(f'@{name}_{key}@', str(value))
    for name, errors in data['rejections'].items():
        if name in ('Q1', 'B2'):
            matrix = matrix.replace(f'@{name}_error@', error_text(errors[0]))
        else:
            calls = '\n'.join(
                f'    Rejected(wire, {e[2]}, {error_text(e)});' for e in errors)
            matrix = matrix.replace(f'@{name}_rejects@', calls)
    (dst_dir / 'matrix.n').write_text(matrix)
    helper = (fixture_dir / 'helpers.n.in').read_text()
    for name, vector in data['helpers'].items():
        for key, value in vector.items():
            helper = helper.replace(f'@{name}_{key}@', str(value))
    (dst_dir / 'helpers.n').write_text(helper)

if __name__ == '__main__':
    render(Path.cwd(), Path.cwd())
