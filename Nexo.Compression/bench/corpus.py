"""Corpus reproducible. No se descarga ni lee información externa."""

import hashlib

DIGESTS = {
    'Z': '30e14955ebf1352266dc2ff8067e68104607e750abb9d3b36582b8af909fcb58',
    'R': '8ffdf7e6cfde155ab118e1f70435db9efd0e96745e674854895edd173fc591ca',
    'L': '8af2bc349f2270701e7e883674adc9dd3028e0302a714dedcd9c8576e7abfdff',
    'P': 'efd6be7107d622bbdb37fd3daf10a7fc3a34ff2831aed8c3aecdb96083e9e73a',
}
LENGTHS = (0, 1, 32, 256, 4096, 32767, 32768, 32769, 65535, 65536)


def random_bytes(count):
    out = bytearray(count)
    x = 1
    for i in range(count):
        x = (1664525 * x + 1013904223) & 0xffffffff
        out[i] = x >> 24
    return bytes(out)


def collisions(count=131072):
    # 7 bytes por registro. La continuación de ABC difiere entre las
    # dieciséis últimas apariciones incluso al cambiar el byte alto.
    return b''.join(b'ABC' + i.to_bytes(4, 'little') for i in range(count // 7 + 1))[:count]


def corpus():
    data = {
        'Z': bytes(1 << 20),
        'R': random_bytes(1 << 20),
        'L': ''.join(f'{i:08d},GET,/asset/{i%257:03d},200,{i%8192:04d}\n'
                     for i in range(32768)).encode('ascii'),
        'P': b''.join(b'\0' + bytes((x + 3*y) % 256 for x in range(1024)) for y in range(1024)),
    }
    for name, plain in data.items():
        if hashlib.sha256(plain).hexdigest() != DIGESTS[name]:
            raise ValueError(f'huella del caso {name}')
    return data
