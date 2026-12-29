"""Cabeceras y sumas producidas fuera del lector bajo prueba."""

import struct
import zlib
from streams import distance

ZLIB = bytes.fromhex('780173040000420042')
GZIP = bytes.fromhex('1f8b08000000000000ff7304008b9ed9d301000000')
OPTIONAL = bytes.fromhex('1f8b081f0000000000ff06004141020080ff66ff00686921006a3e7304008b9ed9d301000000')
PNG = bytes.fromhex('78016360f8cfd0500f00058101ff')
ROWS = bytes.fromhex('0000ff00807f')


def gzip_header(extra=None, name=None, comment=None, crc=True):
    flags = 4 * (extra is not None) + 8 * (name is not None) + 16 * (comment is not None) + 2 * crc
    out = GZIP[:3] + bytes([flags]) + GZIP[4:10]
    if extra is not None:
        out += struct.pack('<H', len(extra)) + extra
    for field in (name, comment):
        if field is not None:
            out += field + b'\0'
    return out + (struct.pack('<H', zlib.crc32(out) & 65535) if crc else b'')


def gzip_member(flow, output, header=GZIP[:10]):
    return header + flow + struct.pack('<II', zlib.crc32(output), len(output) % (1 << 32))


def small_window(n):
    flow, output = distance(n)
    return b'\x08\x1d' + flow + struct.pack('>I', zlib.adler32(output)), output


def changed(src, at, bit=0):
    data = bytearray(src)
    data[at] ^= 1 << bit
    return bytes(data)


def zlib_valid():
    yield 'zlib', ZLIB, b'A'
    yield 'idat', PNG, ROWS
    yield 'zlib-vacío', bytes.fromhex('789c030000000001'), b''
    yield 'cinfo-0', *small_window(256)
    for window in range(1, 8):
        cmf = window * 16 + 8
        flags = (window % 4) * 64
        flags += (-(cmf * 256 + flags)) % 31
        yield f'cinfo-{window}', bytes([cmf, flags]) + ZLIB[2:], b'A'


def zlib_invalid():
    yield 'cm', b'\x79' + ZLIB[1:], 'InvalidHeader'
    yield 'cinfo', b'\x88\x1c' + ZLIB[2:], 'InvalidHeader'
    yield 'fcheck', changed(ZLIB, 1), 'InvalidHeader'
    yield 'dict', bytes.fromhex('782000000001') + ZLIB[2:], 'DictionaryRequired'
    yield 'dict-incompleto', bytes.fromhex('7820000000'), 'Truncated'
    yield 'adler', changed(ZLIB, -1), 'AdlerMismatch'
    yield 'ventana', small_window(257)[0], 'InvalidDistance'


def gzip_valid():
    yield 'gzip', GZIP, b'A'
    yield 'opciones', OPTIONAL, b'A'
    yield 'gzip-vacío', gzip_member(b'\x03\0', b''), b''
    yield 'concatenado', GZIP + GZIP, b'AA'
    yield 'opciones-dobles', OPTIONAL + OPTIONAL, b'AA'
    for i, hdr in enumerate((
        gzip_header(b'', b'', b''), gzip_header(b'\xff' * 65535),
        gzip_header(name=b'\xff', crc=False), gzip_header(comment=b'\xfe'),
        gzip_header(name=b'N' * 131061, crc=False)
    )):
        yield f'cabecera-{i}', hdr + GZIP[10:], b'A'


def gzip_invalid():
    for i in range(4):
        yield f'fijo-{i}', changed(GZIP, i, 5 if i == 3 else 0), 'InvalidHeader'
    yield 'xlen', changed(OPTIONAL, 11), 'Truncated'
    yield 'sin-nombre', GZIP[:3] + b'\x08' + GZIP[4:10] + b'x', 'Truncated'
    yield 'sin-comentario', GZIP[:3] + b'\x10' + GZIP[4:10] + b'x', 'Truncated'
    yield 'fhcrc', changed(OPTIONAL, 26), 'HeaderCrc'
    yield 'crc', changed(GZIP, -8), 'CrcMismatch'
    yield 'isize', changed(GZIP, -1), 'SizeMismatch'
    yield 'crc-e-isize', changed(changed(GZIP, -8), -1), 'CrcMismatch'
    yield 'segundo-crc', GZIP + changed(GZIP, -8), 'CrcMismatch'
    yield 'segundo-historial', GZIP + gzip_member(b'\x03\x02\0', b'AAA'), 'InvalidDistance'
    for tail, kind in ((b'\x1f', 'Truncated'), (b'\x1f\x00', 'TrailingData'),
                       (b'\x1f\x8b\x09', 'InvalidHeader'), (b'\0\0\0', 'TrailingData')):
        yield 'sufijo-' + tail.hex(), GZIP + tail, kind
