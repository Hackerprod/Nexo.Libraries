"""Cruces y mutaciones reproducibles. Los ejecutables se construyen en temporal."""

import argparse
from collections import Counter
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import zlib

from blockscan import inspect
from matrix import ROOT, Job, TAIL, build, cuts_for, restrict, run
from native import build_c, build_rust
from readers import batches, compile_go, python_read
from streams import FIXED, codes, unit
from wrappers import gzip_member

SEED = 0x19501952
MUTATIONS = 10000
GENERATED = 1024
LIMITS = (1 << 16, 1 << 16, 4096, 32, 16384)


def generate(rng, i):
    size = rng.randrange(385)
    op = 6 + 2 * (i % 3) + (i // 3) % 2
    kind = rng.randrange(5)
    if kind == 0:
        data = rng.randbytes(size)
    elif kind == 1:
        data = bytes([i % 256]) * size
    elif kind == 2:
        unit = rng.randbytes(rng.randrange(1, 32))
        data = (unit * (1 + size // len(unit)))[:size]
    elif kind == 3:
        data = bytes(rng.randrange(8) for _ in range(size))
    else:
        data = (f'{i:04d},asset,200\n'.encode() * (size // 15 + 1))[:size]
    return op, data


def change(rng, record, kind):
    op, src, plain = record
    if kind == 0:
        return op, src[:rng.randrange(len(src))]
    at = rng.randrange(len(src))
    if kind == 1:
        return op, src[:at] + rng.randbytes(rng.randrange(1, 5)) + src[at:]
    if kind == 2:
        return op, src[:at] + bytes([src[at] ^ (1 << rng.randrange(8))]) + src[at + 1:]
    if kind == 3:
        end = rng.randrange(at + 1, len(src) + 1)
        return op, src[:at] + src[end:]
    if kind == 4:
        # Duplicar un bloque almacenado no final completo. Se mantiene
        # el cuerpo original y con él sus posibles referencias internas.
        size = rng.randrange(min(32, len(plain)) + 1)
        prefix = struct.pack('<BHH', 0, size, 65535 - size) + plain[:size]
        start = (0, 2, 10)[op // 2]
        return op, src[:start] + prefix * 2 + src[start:]
    if kind == 5:
        member = src if op == 5 else zlib.compress(plain, wbits=31)
        return 5, member * 2
    if kind == 6:
        return op, src + rng.randbytes(rng.randrange(1, 5))
    end = rng.randrange(at + 1, len(src) + 1)
    return op, src[:at] + src[at:end] + src[at:]


def status(answer):
    return (answer.at, answer.data) if answer.kind == 'ok' else None


def generated(stream, engines, rng):
    cases = [generate(rng, i) for i in range(GENERATED)]
    sources = []
    gzip_stream = bytearray()
    gzip_plain = bytearray()
    types = set()
    for start in range(0, GENERATED, 128):
        part = cases[start:start + 128]
        produced = run(stream, [Job(op, data, rng.choice((1, 2, 7, 257, 258)),
                                    cuts_for(len(data), rng), LIMITS) for op, data in part])
        encoded = []
        truth = []
        for (op, data), answer in zip(part, produced):
            assert answer.kind == 'ok' and answer.at == len(data)
            plain = (len(answer.data), data)
            mode = (op - 6) | 1
            assert python_read(mode, answer.data) == plain
            encoded += [(mode, answer.data), (mode - 1, answer.data + TAIL)]
            truth += [plain, plain]
            if mode == 5:
                gzip_stream += answer.data
                gzip_plain += data
        for engine, exe in engines.items():
            assert batches(exe, encoded) == truth, (start, engine)
            external = batches(exe, part)
            reads, expected = [], []
            for local, ((op, data), (used, payload)) in enumerate(zip(part, external)):
                assert used == len(data)
                mode = (op - 6) | 1
                assert python_read(mode, payload) == (len(payload), data)
                blocks = inspect(payload, mode // 2)
                types.update(kind for kind, *_ in blocks)
                assert sum(block[1] for block in blocks) == len(data)
                for which in (mode, mode - 1):
                    src = payload if which == mode else payload + TAIL
                    reads.append(Job(which, src, rng.choice((1, 7, 258)),
                                     cuts_for(len(src), rng), LIMITS))
                    expected.append((len(payload), data))
                if (local + start) % len(engines) == list(engines).index(engine):
                    sources.append((mode, payload, data))
            actual = [status(answer) for answer in run(stream, reads)]
            assert actual == expected, (start, engine)
    assert len(sources) == GENERATED and types == {0, 1, 2}
    for args in (['gzip', '-t'], ['gzip', '-dc']):
        output = subprocess.run(args, input=gzip_stream, stdout=subprocess.PIPE,
                                timeout=15, preexec_fn=restrict, check=True).stdout
        assert output == (gzip_plain if args[1] == '-dc' else b'')
    for name, exe in engines.items():
        assert batches(exe, [(5, gzip_stream)]) == [(len(gzip_stream), gzip_plain)], name
    print(f'{GENERATED} entradas · {len(engines)} familias en ambos sentidos, tipos {sorted(types)}, GNU gzip',
          flush=True)
    return sources


def reserved(stream, engines):
    # libdeflate 1.27 rellena las entradas 286 y 287 con longitud 258.
    # Hace falta historial para que la referencia a distancia 1 pueda pasar.
    cases = []
    for word in ('731c0300', '731c0700'):
        raw = bytes.fromhex(word)
        plain = b'A' * 259
        z = b'\x78\x01' + raw + struct.pack('>I', zlib.adler32(plain))
        cases.extend([(1, raw), (3, z), (5, gzip_member(raw, plain))])
    # Semilla independiente 0xd1950202, mutación 218.
    cases.append((5, bytes.fromhex('1f8b08000000000000ff32303235d1492c2e4e2dd1313230'
                                   'e01ae752990b18001244622a60010000')))
    answers = run(stream, [Job(op, data) for op, data in cases])
    for name, exe in engines.items():
        values = batches(exe, cases)
        for i, ((op, data), result, other) in enumerate(zip(cases, answers, values)):
            at = (2, 4, 12)[op // 2] if i < 6 else 26
            assert (result.kind, result.at, result.bit, result.member) == ('InvalidCode', at, 3, int(op == 5))
            if name == 'libdeflate':
                assert other and (i == 6 or other == (len(data), b'A' * 259))
                reserved_alias(op, data, result, other)
            else:
                assert other is None


def unitary(stream, engines):
    # Las dos ramas inválidas son, respectivamente, de literal/fin y de distancia.
    good = unit(literal=False, empty=True).finish()
    for valid, broken, plain in ((good, good[:-1] + b'\x02', b''),
                                 (bytes.fromhex('0dc081000000008020b6fca53e0b'),
                                  bytes.fromhex('0dc081000000008020b6fca53e0f'), b'AAAA')):
        cases = [(1, valid), (1, broken)]
        ok, issue = run(stream, [Job(op, data) for op, data in cases])
        assert (ok.kind, ok.at, ok.data) == ('ok', len(valid), plain)
        assert issue.kind == 'InvalidCode'
        if plain:
            assert (issue.at, issue.bit) == (13, 3)
        for name, exe in engines.items():
            normal, other = batches(exe, cases)
            assert normal == (len(valid), plain)
            if name == 'libdeflate':
                assert normal == other
                assert reserved_alias(1, broken, issue, other) == 'rama'
            else:
                assert other is None


def reserved_alias(op, data, answer, other):
    end = 8 * answer.at + answer.bit
    assert 8 <= end <= 8 * len(data) and op in (1, 3, 5)
    words = codes(FIXED)
    bits = int.from_bytes(data, 'little')
    start = end - 8
    value = (bits >> start) & 255
    if bits >> (end - 1) & 1:
        one = (bits ^ (1 << (end - 1))).to_bytes(len(data), 'little')
        if python_read(op, one) == other:
            singletons = set()
            inspect(one, op // 2, singletons=singletons)
            if end in singletons:
                return 'rama'
    assert value in {int(words[i][::-1], 2) for i in (286, 287)}
    repaired = (bits ^ ((value ^ int(words[285][::-1], 2)) << start)).to_bytes(len(data), 'little')
    # Comprobar todo el archivo, incluidas sumas y miembros. Además exigir
    # que el cursor corresponda a un símbolo fijo, no a ocho bits casuales.
    assert python_read(op, repaired) == other
    fixed_285 = set()
    inspect(repaired, op // 2, fixed_285=fixed_285)
    assert end in fixed_285
    return "286-287"


def mutate(stream, engines, rng, sources):
    reserved(stream, engines)
    unitary(stream, engines)
    counts, differences = Counter(), Counter()
    seen = set()
    mutants = []
    i = 0
    while len(mutants) < MUTATIONS:
        case = change(rng, rng.choice(sources), i % 8)
        i += 1
        if case not in seen:
            seen.add(case)
            mutants.append(case)
    for start in range(0, MUTATIONS, 200):
        tests = mutants[start:start + 200]
        normal = [Job(op, data, 258, (), LIMITS) for op, data in tests]
        split = [Job(op, data, rng.choice((1, 2, 7, 257, 258)), cuts_for(len(data), rng), LIMITS)
                 for op, data in tests]
        answers = run(stream, normal)
        assert answers == run(stream, split), start
        refs = {name: batches(exe, tests) for name, exe in engines.items()}
        for index, ((op, data), answer) in enumerate(zip(tests, answers)):
            counts[answer.kind] += 1
            actual = status(answer)
            expected = python_read(op, data)
            assert expected == refs['zlib'][index], (start + index, 'zlib', data.hex())
            assert actual == expected, (start + index, 'Nexo', op, data.hex(), answer.kind)
            for name, values in refs.items():
                other = values[index]
                if other == actual:
                    continue
                if (name == 'Go' and op == 5 and len(data) > 3 and data[3] & 224 and
                        answer.kind == 'InvalidHeader' and other is not None):
                    differences['Go/flags'] += 1
                elif name == 'libdeflate' and answer.kind == 'InvalidCode' and other is not None:
                    reason = reserved_alias(op, data, answer, other)
                    differences['libdeflate/' + reason] += 1
                elif name == 'Rust' and answer.kind == 'InvalidDistance' and other is not None:
                    differences['Rust/distancia'] += 1
                elif name == 'libdeflate' and answer.kind == 'HeaderCrc' and other is not None:
                    differences['libdeflate/FHCRC'] += 1
                else:
                    raise AssertionError((start + index, name, op, data.hex(), answer.kind, str(other)[:80]))
    assert sum(counts.values()) == MUTATIONS
    print(f'{MUTATIONS} mutaciones · {dict(counts)}')
    print('Divergencias clasificadas', dict(differences))


def main():
    if not __debug__:
        raise SystemExit('Se requieren las aserciones de Python.')
    parser = argparse.ArgumentParser()
    parser.add_argument('archives', type=Path, help='Carpeta de zlib.tar.gz y libdeflate.tar.gz')
    parser.add_argument('--seed', type=lambda n: int(n, 0), default=SEED)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        c, _, _ = build_c(work, args.archives)
        engines = {'zlib': [c, 'zlib'], 'libdeflate': [c, 'libdeflate'], 'Go': compile_go(work),
                   'Rust': build_rust(work, ROOT / 'tests/rust/Cargo.toml', 'oracle-rs')}
        stream = build(work)
        rng = random.Random(args.seed)
        samples = generated(stream, engines, rng)
        mutate(stream, engines, rng, samples)


if __name__ == '__main__':
    main()
