"""Clientes externos para contratos, aritmética y registros de paso."""
import argparse
from collections import Counter
import gzip
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import zlib

from common import ROOT, compiler, digest, dump, load, sha

PROMISES = 'with no_alloc, no_io, no_block, no_suspend'
OUT = None


def run(cwd, key, args, codes=(), stdin=None, stdout=None):
    proc = subprocess.run(args, cwd=cwd, input=stdin, capture_output=True, timeout=240)
    reply = proc.stdout + proc.stderr
    log = dict(command=[Path(a).name if os.path.isabs(a) else str(a) for a in args], rc=proc.returncode,
               stdout=sha(proc.stdout), stderr=sha(proc.stderr))
    if (cwd / 'main.n').exists():
        log['client'] = digest(cwd / 'main.n')
    if len(reply) < 10000:
        log['reply'] = reply.decode(errors='replace').replace(str(cwd), '.')
    dump(OUT / (key + '.json'), log)
    assert proc.returncode == int(bool(codes)), (key, proc.returncode, reply[:2000])
    for code in codes:
        assert code.encode() in reply, (key, code, reply)
    if stdout is not None:
        assert proc.stdout == stdout, (key, proc.stdout[:256], stdout[:256])
    return proc.stdout


def client(folder, key, source, errors=(), execute=False):
    (folder / 'main.n').write_text(source)
    result = run(folder, key, ['nexo', 'check'], errors)
    if execute:
        assert not errors
        run(folder, key + '-interp', ['nexo', 'run', '--no-hot'])
        run(folder, key + '-build', ['nexo', 'build', '--no-hot', '-o', 'test'])
        run(folder, key + '-native', ['./test'])
    return result


def contracts(folder, root, name):
    client(folder, 'private-engine',
           'use compression.engine.Min;\nfn Main() { Print(Min(1, 2)); }\n', ['NX-E1308'])
    client(folder, 'private-field', '''use compression;
fn Main() {
    let r = compression.NewDecoder(compression.Format.Raw, compression.Mode.First, compression.DefaultLimits());
    match r { Ok(d) => { Print(d.closed); }, Err(_) => {} }
}
''', ['NX-E1308'])
    for obj, mode in [('Decoder', 'Mode.First'), ('Encoder', 'Strategy.Store')]:
        code = '''use compression;
fn Bad() with no_alloc {
    Drop(compression.TryNew@TYPE(compression.Format.Zlib, compression.@MODE, compression.DefaultLimits()));
}
fn Main() { Bad(); }
'''.replace('@TYPE', obj).replace('@MODE', mode)
        client(folder, 'reserve-' + obj, code, ['NX-E0412', 'TryNew' + obj])
    generic = '''fn Reserve<T: Copy>(values: edit List<T>) -> Result<(), I64> with @EFFECTS {
    return (edit values.TryReserve(7)).OrErr(-1);
}
fn Main() { var values: Bytes = []; AssertEq(Reserve(edit values), Ok(())); }
'''
    client(folder, 'reserve-assert', generic.replace('@EFFECTS', 'no_alloc'), ['NX-E0412', 'TryReserve'])
    client(folder, 'reserve-ok', generic.replace('@EFFECTS', 'no_io, no_block, no_suspend'), execute=True)
    client(folder, 'init-enum', '''use compression.InitError;
fn Identify(e: view InitError) -> I64 {
    return match e {
        InitError.InvalidArgument => { value: 1; },
        InitError.ReserveFailed => { value: 2; }
    };
}
fn Main() {
    AssertEq(Identify(InitError.InvalidArgument), 1);
    AssertEq(Identify(InitError.ReserveFailed), 2);
}
''', execute=True)
    for kind, value in [('I64', '42'), ('compression.InitError', 'compression.InitError.InvalidArgument')]:
        for mode in ['OrErr', 'MapErr', 'concrete']:
            key = mode + '-' + kind
            params, ok = ('', 'I64') if mode == 'concrete' else ('<T: Copy and SuspendSafe>', 'T')
            call = 'MapErr(Change)' if mode == 'MapErr' else f'OrErr({value})'
            use = 'use compression;\n' if kind != 'I64' else ''
            code = use + f'''fn Change(e: move I64) -> {kind} {PROMISES} {{ return {value}; }}
fn Translate{params}(r: move Result<{ok}, I64>) -> Result<{ok}, {kind}> {PROMISES} {{
    return move r.{call};
}}
fn Main() {{
    let good: Result<I64, I64> = Ok(12);
    let bad: Result<I64, I64> = Err(-1);
    AssertEq(Translate(move good), Ok(12));
    AssertEq(Translate(move bad), Err({value}));
}}
'''
            error = ['NX-E0412', 'NX-E0415', 'NX-E0413'] if mode == 'OrErr' else []
            client(folder, key, code, error, not error)
    official = Path(os.environ['NEXO_REF_B']) / 'compilador'
    for relative, before, after in (
        ('contrato/invalido/p05_print_puede_esperar', [], ['NX-E0413']),
        ('contrato/invalido/p05_cerrar_un_archivo_puede_esperar', [], ['NX-E0413']),
        ('contrato/valido/p05_escribir_no_reserva', [], []),
        ('contrato/invalido/d13_nombrar_algo_del_paquete', ['NX-E0002'], ['NX-E1310']),
        ('tests/programas/tabla_junto_a_otra', ['NX-E1318'], []),
        ('tests/programas/numero_prestado', [], []),
    ):
        source = (official / (relative + '.n')).read_text()
        key = Path(relative).name
        client(folder, key, source, before if name == 'A' else after)
        if key == 'numero_prestado':
            run(folder, key + '-build', ['nexo', 'build', '--no-hot', '--emit-c', '-o', 'copia.c'])
    (folder / 'helper.n').write_text('pub(package) fn Add(x: view I64) -> I64 with no_io { return x + 1; }\n')
    client(folder, 'package-private', 'pub(package) mod helper;\nfn Main() { AssertEq(helper.Add(1), 2); }\n',
           ['NX-E0002'] if name == 'A' else [])
    (folder / 'helper.n').unlink()


def arithmetic(folder):
    start = '''use compression;
use compression.binary;
use compression.{Error, Kind, Format};
use std.core;

fn Main() -> Result<(), Error> {
    var x: U32 = 123456789;
    for i in 0..<2048 {
        x = x.WrappingMul(1664525).WrappingAdd(1013904223);
        let at = 1 + i % 7;
        let n = if i == 0 then U32(4294967295) else if i == 1 then U32(0) else x;
'''
    lines = []
    expected = []
    x = 123456789
    for i in range(2048):
        x = (x * 1664525 + 1013904223) & 0xffffffff
        at = 1 + i % 7
        n = 0xffffffff if i == 0 else 0 if i == 1 else x
        for order, fmt in [('Little', '<'), ('Big', '>')]:
            for bits, token in [(16, 'H'), (32, 'I')]:
                word = n & ((1 << bits) - 1)
                dst = bytearray([171] * 13)
                struct.pack_into(fmt + token, dst, at, word)
                other = 'big' if order == 'Little' else 'little'
                number = int.from_bytes(dst[at:at + bits // 8], other)
                expected.append(f'{number} {list(dst)}')
    for order, other in [('Little', 'Big'), ('Big', 'Little')]:
        for bits in (16, 32):
            var = f'd{order}{bits}'
            value = 'n.WrappingU16()' if bits == 16 else 'n'
            lines.append(f'''        var {var} = core.FillList(U8(171), 13);
        binary.Write{order}U{bits}(edit {var}, at, {value})?;
        let r{var} = binary.Read{other}U{bits}({var}, at)?;
        Print("{{r{var}}} {{{var}}}");''')
    lines.append('    }')
    lines.append('    var short = core.FillList(U8(171), 13);\n    let original = short;')
    for bits in (16, 32):
        short = 14 - bits // 8
        lines.append(f'''    for at in [-9223372036854775807 - 1, -2, -1, {short}, 13, 14, 9223372036854775807] {{
        let e = Error(Kind.OutOfRange, at, 0, 0, None);''')
        for order in ('Little', 'Big'):
            lines.append(f'''        AssertEq(binary.Read{order}U{bits}(short, at), Err(e));
        AssertEq(binary.Write{order}U{bits}(edit short, at, 0), Err(e));
        AssertEq(short, original);''')
        lines.append('    }')
    lines.append('''    var data: Bytes = [];
    for i in 0..<4097 { edit data.Push(U8((i * 179 + 91) % 256)); }
    for n in [0, 1, 2, 3, 4, 5, 255, 4095, 4096, 4097] {
        for seed in [0, 1, 65535, 305419896, 4294967295] {
            for cut in [0, n / 3, n] {
                let crc = compression.Crc32(data[cut..<n], compression.Crc32(data[0..<cut], U32(seed)));
                let adler = compression.Adler32(data[cut..<n], compression.Adler32(data[0..<cut], U32(seed)));
                Print("{crc} {adler}");
            }
        }
    }
    let digits = "123456789".ToBytes();
    AssertEq(compression.Crc32(digits), U32(3421780262));
    AssertEq(compression.Adler32(digits), U32(152961502));''')
    for n in (0, 1, 2, 3, 4, 5, 255, 4095, 4096, 4097):
        data = bytes((i * 179 + 91) % 256 for i in range(n))
        for seed in (0, 1, 65535, 305419896, 4294967295):
            a, b = seed & 65535, seed >> 16
            for byte in data:
                a = (a + byte) % 65521
                b = (b + a) % 65521
            expected.extend([f'{zlib.crc32(data, seed)} {(b << 16) | a}'] * 3)
    maximum = (1 << 63) - 1
    for fmt, extra in [('Raw', 0), ('Zlib', 6), ('Gzip', 18)]:
        def bound(n):
            return n + 6 * max(1, (n + 32767) // 32768) + extra
        low, high = 0, maximum
        while low + 1 < high:
            mid = (low + high) // 2
            if bound(mid) <= maximum:
                low = mid
            else:
                high = mid
        for n in [-maximum, -1, 0, 1, 2, 32767, 32768, 32769, 65535, 65536, 65537,
                  (1 << 32), low - 1, low, high, maximum]:
            issue = 'InvalidArgument' if n < 0 else 'SizeOverflow' if bound(n) > maximum else None
            verdict = f'Err(Error(Kind.{issue}, 0, 0, 0, None))' if issue else f'Ok({bound(n)})'
            lines.append(f'    AssertEq(compression.EncodedBound(Format.{fmt}, {n}), {verdict});')
    code = start + '\n'.join(lines) + '\n    return Ok(());\n}\n'
    (folder / 'main.n').write_text(code)
    data = ('\n'.join(expected) + '\n').encode()
    run(folder, 'arithmetic-check', ['nexo', 'check'])
    run(folder, 'arithmetic-interp', ['nexo', 'run', '--no-hot'], stdout=data)
    run(folder, 'arithmetic-build', ['nexo', 'build', '--no-hot', '-o', 'arithmetic'])
    run(folder, 'arithmetic-native', ['./arithmetic'], stdout=data)
    (OUT / 'arithmetic.gz').write_bytes(gzip.compress(data, mtime=0))


def cases(root, directory):
    sys.path.insert(0, str(root / 'tests'))
    import matrix
    src = bytes.fromhex('78016360f8cfd0500f00058101ff')
    good = matrix.Result('ok', 14, data=bytes.fromhex('0000ff00807f'))
    jobs, answers = [], []
    for mode in (2, 3):
        for width in (1, 2, 7):
            for a in range(15):
                for b in range(a, 15):
                    for data, cap, result in [(src, 14, good), (src[:-1] + b'\xfe', 14, matrix.Result('AdlerMismatch', 14)),
                                              (src + b'\xde\xad', 16, good if mode == 2 else matrix.Result('TrailingData', 14)),
                                              (src, 13, matrix.Result('InputLimit', 13))]:
                        jobs.append(matrix.Job(mode, data, width, (a, b, len(data)), (cap, 6, 1, 0, 0)))
                        answers.append(result)
    direct = matrix.run(root.parent / 'bin/stream', jobs)
    assert direct == answers, next((a, b) for a, b in zip(direct, answers) if a != b)
    code = (root / 'tests/stream/main.n').read_text()
    for name in ('Encoder', 'Decoder'):
        code = code.replace(f'compression.New{name}(', f'Pair{name}(')
    code += '\n' + (root / 'tests/init/pair.n.in').read_text()
    (directory / 'main.n').write_text(code)
    run(directory, 'paired-build', ['nexo', 'build', '--no-hot', '-o', 'paired'])
    assert matrix.run(directory / 'paired', jobs) == answers
    dump(OUT / 'idat.json', dict(input=sha(b''.join(j.pack() for j in jobs)),
                                  results=dict(Counter(r.kind for r in answers))))
    trace = '''        match a {
            Ok(s) => { Print("step {eof} {Len(src)} {s.Consumed} {s.Written} {s.Status} {dst}"); },
            Err(e) => {
                if e.Kind == Kind.DictionaryRequired {
                    AssertEq(e.DictionaryId, Some(U32(0)));
                } else {
                    AssertEq(e.DictionaryId, None);
                }
                Print("error {eof} {Len(src)} {e.Kind} {e.Byte} {e.Bit} {e.Member} {e.DictionaryId} {dst}");
            }
        }
'''
    code = code.replace('        AssertEq(a, b);', '        AssertEq(a, b);\n' + trace)
    assert trace in code
    (directory / 'main.n').write_text(code)
    inputs = []
    for op in range(12):
        fmt = (op % 6) // 2
        data = b'AABAABAAB'
        stream = zlib.compress(data, wbits=(-15, 15, 31)[fmt])
        options = [data, b''] if op >= 6 else [stream, stream[:-1], stream + b'\xde\xad']
        if op in (2, 3):
            options.append(bytes.fromhex('782000000000'))
        if op in (4, 5):
            options += [stream + tail for tail in (b'\x1f', b'\x1f\x00', b'\x1f\x8b\x09')]
        for sample in options:
            n = len(sample)
            inputs.append(matrix.Job(op, sample, 2, (0, n // 2, n // 2, n)))
            inputs.append(matrix.Job(op, sample, 1, (n,), (128, 0, 3, 2, 64)))
    record = b''.join(t.pack() for t in inputs)
    (directory / 'cases.bin').write_bytes(record)
    run(directory, 'trace-build', ['nexo', 'build', '--no-hot', '-o', 'steps'])
    replies = []
    for key, cmd in [('interp', ['nexo', 'run', '--no-hot']), ('native', ['./steps'])]:
        (directory / 'actual.bin').unlink(missing_ok=True)
        result = run(directory, 'trace-' + key, cmd)
        replies.append((result, (directory / 'actual.bin').read_bytes()))
    assert replies[0] == replies[1] and b'DictionaryRequired' in replies[0][0]
    for name, payload in zip(['jobs', 'steps', 'actual'], [record, *replies[0]]):
        (OUT / (name + '.gz')).write_bytes(gzip.compress(payload, mtime=0))


def main():
    global OUT
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('side', choices=('A', 'B'))
    p.add_argument('actions', nargs='+', choices=('contracts', 'arithmetic', 'cases'))
    args = p.parse_args()
    side = args.work.resolve() / args.side
    root = side / ROOT.name
    OUT = args.work.resolve() / 'report' / args.side / 'probes'
    assert compiler(args.side) == load(OUT.parent / 'compiler.json')
    for action in args.actions:
        folder = side / action / ROOT.name / 'tests/stream'
        if not folder.exists():
            shutil.copytree(root, side / action / ROOT.name)
        if action == 'contracts':
            contracts(folder, root, args.side)
        elif action == 'arithmetic':
            arithmetic(folder)
        else:
            cases(root, folder)
        print(args.side, action, 'OK', flush=True)


if __name__ == '__main__':
    main()
