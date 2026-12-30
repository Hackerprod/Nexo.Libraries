"""Controles mínimos de la estándar, del compilador y de los campos de Image."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess as sp
import tomllib

from instrument import bodies
from origin import FLAGS, INITIAL, TARGET, activate, check, digest, git, inventory, read, require, write

EFFECTS = 'no_alloc, no_io, no_block, no_suspend'
MINMAX = '''use std.math;
fn Bound(a: view I64, b: view I64) -> I64 with no_alloc, no_io, no_block, no_suspend {
    return math.Max(math.Min(a,b),b);
}
fn Main() {
    Print(Bound(9223372036854775807,-9));
    Print(Bound(-1,19));
}
'''
CONVERSION = '''@derive(PartialEq, Format)
enum Code { Bad(I64) }
fn Convert<T: Copy and SuspendSafe>(r: move Result<T, I64>) -> Result<T, Code> with no_alloc, no_io, no_block, no_suspend {
    BODY
}
fn Main() {
    let a: Result<U8,I64> = Ok(U8(3));
    let b: Result<U8,I64> = Err(-19);
    let c: Result<U8,I64> = Err(2);
    Print(Convert(move a));
    Print(Convert(move b));
    Print(Convert(move c));
}
'''
BODIES = {'or': 'return move r.OrErr(Code.Bad(2));',
          'map': 'return move r.MapErr(fn(e: move I64) -> Code { return Code.Bad(e); });',
          'match': '''match move r {
        Ok(move v) => { return Ok(move v); },
        Err(e) => { return Err(Code.Bad(e)); }
    }'''}
OUTPUT = 'Ok(3)\nErr(Code.Bad(-19))\nErr(Code.Bad(2))\n'
ROWS = '''use std.core;
use image.Pixel8;
use image.Error;
fn Exercise<P: Pixel8 and Copy and SuspendSafe>(b: view I64, w: view I64, at: view I64, tail: view I64) -> Result<(), Error> {
    let h = 3;
    let srcStride = w * b + 3;
    let span = image.Strided<P>(w, h, srcStride, at)?;
    let dstStride = 4 * w + 1;
    let dst = image.Strided<image.Rgba8>(w, h, dstStride, 4 - at)?;
    var a = core.FillList(U8(177), span.End() + tail);
    var z = core.FillList(U8(211), dst.End() + tail);
    let cap = z.Capacity();
    let srcCap = a.Capacity();
    let raw: Array<U8, length: 4> = [9, 68, 127, 0];
    span.Fill(edit a, P.Unpack(raw))?;
    image.ExpandInto(span.Bind(a)?, dst, edit z)?;
    AssertEq(cap, z.Capacity());
    AssertEq(srcCap, a.Capacity());
    AssertEq(span.End() + tail, Len(a));
    AssertEq(dst.End() + tail, Len(z));
    for i in 0..<Len(a) {
        let j = i - at;
        let active = j >= 0 and i < span.End() and j % srcStride < b * w;
        let v = if active then raw[(j % srcStride) % b] else U8(177);
        AssertEq(a[i], v);
    }
    for i in 0..<Len(z) {
        let j = i - (4 - at);
        let active = j >= 0 and i < dst.End() and j % dstStride < 4 * w;
        let c = (j % dstStride) % 4;
        var v = U8(211);
        if active {
            if c == 3 {
                v = if b == 2 or b == 4 then raw[b - 1] else U8(255);
            } else {
                v = if b <= 2 then raw[0] else raw[c];
            }
        }
        AssertEq(z[i], v);
    }
    return Ok(());
}

fn Main() -> Result<(), Error> {
    var n = 0;
    for w in [1, 2, 3, 4, 5, 17, 127, 128, 129, 257] {
        for at in 0..<5 {
            for tail in 0..<4 {
                Exercise<image.Gray8>(1, w, at, tail)?;
                Exercise<image.GrayAlpha8>(2, w, at, tail)?;
                Exercise<image.Rgb8>(3, w, at, tail)?;
                Exercise<image.Rgba8>(4, w, at, tail)?;
                n += 4;
            }
        }
    }
    Print(n);
    return Ok(());
}
'''


def aligned(folder, image):
    folder.mkdir(exist_ok=True)
    (folder/'nexo.toml').write_text('''[package]
name = "offsets"
version = "0.3.0"
root = "main.n"
[dependencies]
image = { path = "../../source/Nexo.Image", version = "0.3.0" }
''')
    (folder/'main.n').write_text(ROWS)
    invoke(folder, 'nexo', 'lock')
    invoke(folder, 'nexo', 'lock', '--check')
    result = run(folder, [])
    require(result['native'] == result['interpreter'] == ('800\n', ''), result)
    result.update(source=digest(folder/'main.n'), lock=digest(folder/'nexo.lock'))
    return result

BITS = 'ba292e6ac91c5bd8ee0a16f79561164d181f30e88ddd86cea0c2ff98503195c5'


def invoke(cwd, *cmd, data=b'', status=0):
    p = sp.run(cmd, cwd=cwd, input=data, capture_output=True, timeout=150)
    require(p.returncode == status if status is not None else p.returncode > 0,
            (cmd, p.returncode, p.stdout[-900:], p.stderr[-1400:]))
    return p.stdout.decode(), p.stderr.decode()


def run(cwd, file, data=b'', status=0):
    exe = cwd/'program'
    c = cwd/'emitted.c'
    for output, extra in ((exe, []), (c, ['--emit-c'])):
        invoke(cwd, 'nexo', *FLAGS, f'{cwd}=project', *file, *extra, '-o', output)
    interpreted = invoke(cwd, 'nexo', 'run', '--no-hot', *file, data=data, status=status)
    native = invoke(cwd, exe, data=data, status=status)
    return dict(interpreter=interpreted, native=native, binary=digest(exe), c=digest(c))


def case(out, key, text, expected, *, title=None):
    path = out/key
    path.mkdir(exist_ok=True)
    file = path/(title or key+'.n')
    file.write_text(text)
    report = run(path, [file.name])
    for engine in ('interpreter', 'native'):
        require(report[engine] == (expected, ''), (key, report[engine]))
    report['source'] = digest(file)
    return report


def compile_check(cwd, file, bad=False):
    data, diagnostic = invoke(cwd, 'nexo', 'check', *file, '--costs', '--json',
                              status=None if bad else 0)
    require(not diagnostic, diagnostic)
    result = json.loads(data)
    (cwd/'costs.json').write_text(data)
    return result


def effects(cost, name, allocates='never', uses=None):
    fn, = [f for f in cost['functions'] if f['name'] == name]
    require(fn['allocates'] == allocates, fn)
    if uses is not None:
        require(fn['uses'] == [dict(types=t, allocates=allocates) for t in uses], fn)
    return fn


def errors(output):
    return [item['code'] for item in (output['errors'] if isinstance(output, dict) else output)]


def official(out, source, new):
    probes = {}
    root = source/'compilador/tests/programas'
    for name in ('numero_prestado', 'cuatro_bytes', 'coste_generico', 'tabla_junto_a_otra', 'leer_en_lo_reservado'):
        dest = out/name
        dest.mkdir(exist_ok=True)
        for f in root.glob(name+'.*'):
            shutil.copyfile(f, dest/f.name)
        files = inventory(dest)
        file = [name+'.n']
        if name == 'tabla_junto_a_otra' and not new:
            stdout, stderr = invoke(dest, 'nexo', 'build', '--no-hot', '--emit-c', *file, '-o',
                                    dest/'emitted.c', status=None)
            require('NX-E1318' in stdout+stderr and '43' in stdout+stderr, (stdout, stderr))
            probes[name] = dict(inputs=files, diagnostic=stdout+stderr)
            continue
        stdin = dest/(name+'.in')
        data = stdin.read_bytes() if stdin.exists() else b''
        expected = (dest/(name+'.out')).read_text()
        failed = name == 'cuatro_bytes'
        record = run(dest, file, data, 101 if failed else 0)
        record['inputs'] = files
        for engine in ('interpreter', 'native'):
            stdout, stderr = record[engine]
            if name == 'leer_en_lo_reservado' and not new and engine == 'interpreter':
                require(stdout.replace('false', 'true') == expected and 'false' in stdout and not stderr,
                        record)
            else:
                require(stdout == expected, (name, engine, stdout, expected))
                if failed:
                    require('267' in stderr and '11:9' in stderr, stderr)
                else:
                    require(not stderr, stderr)
        if failed:
            functions = bodies((dest/'emitted.c').read_text())
            record['put4'] = {k: v.count('nx_put4(') for k, v in functions.items() if 'nx_put4(' in v}
            require(sum(record['put4'].values()) == (4 if new else 0), record['put4'])
        if name == 'coste_generico':
            report = compile_check(dest, file)
            for key in ('Nada', 'Leer', 'CopyBytes', 'Read', 'Tres', 'Con', 'Cuatro'):
                effects(report, 'Box<P>.'+key, 'never' if key in ('Nada', 'Leer') else 'maybe', ['U8'])
        probes[name] = record
    return probes


def visibility(out, source, new):
    result = {}
    contract = source/'compilador/contrato'
    for tag, sub, code in [('d13_solo_el_paquete', 'valido', None),
                           ('d13_solo_el_paquete_desde_otro', 'invalido', 'NX-E1308'),
                           ('d13_tipo_sin_ruta_publica', 'invalido', 'NX-E1310')]:
        cwd = out/tag
        shutil.copytree(contract/sub/tag, cwd, dirs_exist_ok=True)
        target = [] if (cwd/'nexo.toml').is_file() else ['raiz.n']
        failed = bool(code) if new else not target
        text, message = invoke(cwd, 'nexo', 'check', *target, '--json', status=None if failed else 0)
        if new and code:
            require(code in errors(json.loads(text)), text)
        result[tag] = dict(files=inventory(cwd), check=json.loads(text), stderr=message)
        if not failed:
            data, log = invoke(cwd, 'nexo', 'run', '--no-hot', *target)
            require(data == ('3 12\n' if new else '') and not log, (tag, data, log))
            result[tag]['stdout'] = data
    blocked = sorted((contract/'invalido').glob('p05*puede_esperar*.n'))
    require(len(blocked) == 6, blocked)
    for f in blocked:
        shutil.copyfile(f, out/f.name)
        data, message = invoke(out, 'nexo', 'check', f.name, '--json', status=None if new else 0)
        if new:
            require('NX-E0413' in errors(json.loads(data)), data)
        result[f.name] = dict(file=digest(f), check=json.loads(data), stderr=message)
    return result


def alternatives(out, image, new):
    results = {'bound': case(out, 'bound', MINMAX, '-9\n19\n')}
    report = compile_check(out/'bound', ['bound.n'])
    require(set(effects(report, 'Bound')['promises']) == set(EFFECTS.split(', ')), 'Min/Max')
    for key, body in BODIES.items():
        folder = out/key
        folder.mkdir(exist_ok=True)
        program = CONVERSION.replace('BODY', body)
        (folder/'main.n').write_text(program)
        check = compile_check(folder, ['main.n'], bad=key == 'or')
        if key == 'or':
            require(sorted(errors(check)) == ['NX-E0412', 'NX-E0413', 'NX-E0415'], errors(check))
            results[key] = dict(source=digest(folder/'main.n'), errors=check['errors'])
        else:
            fn = effects(check, 'Convert', uses=['U8'])
            require(set(fn['promises']) == set(EFFECTS.split(', ')), fn)
            results[key] = case(out, key, program, OUTPUT, title='main.n')
    original = (out/'tabla_junto_a_otra/tabla_junto_a_otra.n').read_text()
    compact = original.split('fn Antes')[0] + '''fn Main() {
    var buf = [U8(1), 2, 3];
    Print(Suma([U8(1), 2, 255], edit buf));
    Print(buf);
}
'''
    results['table'] = case(out, 'table', compact, '129.0\n[2, 2, 3]\n')
    generated = bodies((out/'table/emitted.c').read_text())
    loop, = [v for k, v in generated.items() if k.endswith('_Suma')]
    require(('f2_mitades()' in loop) != new and ('sk2' in loop) == new, loop)
    interior = (image/'interior.n').read_text()
    color = (image/'color.n').read_text()
    program = ('use std.core;\nuse std.math;\n'+interior[interior.index('fn Ratios()'):interior.index('pub fn Kernel(')]
               +color[color.index('fn Table()'):color.index('pub fn Colors(')]+'''fn Main() {
    for i in 0..<256 {
        let d = F64(i) / 255.0;
        AssertEq(math.Bits(valueOf[i]), math.Bits(d));
        let s = if d <= 0.04045 then d / 12.92 else math.Pow((d + 0.055) / 1.055, 2.4);
        AssertEq(math.Bits(srgb[i]), math.Bits(s));
        Print("{math.Bits(valueOf[i])} {math.Bits(srgb[i])}");
    }
}
''')
    folder = out/'bits'
    folder.mkdir(exist_ok=True)
    (folder/'main.n').write_text(program)
    results['bits'] = record = run(folder, ['main.n'])
    require(record['native'] == record['interpreter'] and not record['native'][1], 'Tablas distintas')
    rows = [tuple(map(int, row.split())) for row in record['native'][0].splitlines()]
    require(len(rows) == 256, 'Tablas incompletas')
    for i, (bits, corrected) in enumerate(rows):
        value = i/255
        srgb = value/12.92 if value <= .04045 else ((value+.055)/1.055)**2.4
        require(bits == struct.unpack('<Q', struct.pack('<d', value))[0] and
                abs(srgb-struct.unpack('<d', struct.pack('<Q', corrected))[0]) <= 2*math.ulp(srgb), i)
    require(sha256(''.join(f'{b}\n' for b, _ in rows).encode()).hexdigest() == BITS, 'Tabla de cocientes')
    return results


def fields(folder, image):
    version = tomllib.loads((image/'codecs/nexo.toml').read_text())['dependencies']['compression']['version']
    folder.mkdir(exist_ok=True)
    (folder/'nexo.toml').write_text(f'''[package]
name = "fields"
version = "0.3.0"
root = "main.n"
[dependencies]
compression = {{ path = "../../source/Nexo.Compression", version = "{version}" }}
image = {{ path = "../../source/Nexo.Image", version = "0.3.0" }}
codecs = {{ path = "../../source/Nexo.Image/codecs", version = "0.3.0" }}
''')
    source = ['use compression;', 'use compression.binary;', 'use image;', 'use codecs;']
    tests = []
    names = []
    for typ, endian, width in [('LittleU16', 'little', 2), ('LittleU32', 'little', 4), ('BigU32', 'big', 4)]:
        t = 'U'+str(width*8)
        readfn = 'Read'+typ
        writefn = 'Write'+typ
        names += [readfn, writefn]
        source.append(f'''fn {readfn}(src: view Slice<U8>, i: view I64) -> Result<{t}, compression.Error> with {EFFECTS} {{
    return binary.{readfn}(src, i);
}}
fn {writefn}(dst: edit Slice<U8>, i: view I64, v: view {t}) -> Result<(), compression.Error> with {EFFECTS} {{
    return binary.{writefn}(edit dst, i, v);
}}''')
        for i in (0, 1, 7-width, 8-width, -1, 2**63-1):
            for values in [bytes(width), bytes([255])*width, bytes(range(1, width+1))]:
                v = int.from_bytes(values, endian)
                error = f'Err(compression.Error(compression.Kind.OutOfRange, {i}, 0, 0, None))'
                raw = [177]*7
                ok = 0 <= i <= 7-width
                if ok:
                    raw[i:i+width] = values
                x = len(tests)
                expected_read = f'Ok({t}({v}))' if ok else error
                expected_write = 'Ok(())' if ok else error
                tests.append(f'''    let a{x}: Bytes = {raw};
    var b{x}: Bytes = [177,177,177,177,177,177,177];
    AssertEq({readfn}(a{x}, {i}), {expected_read});
    AssertEq({writefn}(edit b{x}, {i}, {t}({v})), {expected_write});
    AssertEq(a{x}, b{x});''')
    source += ['fn Main() {', *tests, '    Print("54");', '}']
    (folder/'main.n').write_text('\n'.join(source)+'\n')
    invoke(folder, 'nexo', 'lock')
    invoke(folder, 'nexo', 'lock', '--check')
    report = compile_check(folder, [])
    for name in names:
        require(set(effects(report, name)['promises']) == set(EFFECTS.split(', ')), name)
    result = run(folder, [])
    require(result['native'] == result['interpreter'] == ('54\n', '') and len(tests) == 54, result)
    result.update(source=digest(folder/'main.n'), lock=digest(folder/'nexo.lock'), functions=names)
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--target', type=Path, required=True)
    p.add_argument('--part', choices=['official', 'visibility', 'alternatives', 'fields', 'aligned'])
    args = p.parse_args()
    folder = args.folder.resolve()
    image = activate(folder)
    require(git('rev-parse', 'HEAD', cwd=args.target) == TARGET and
            not git('status', '--porcelain', cwd=args.target), 'Origen de las sondas')
    check(folder)
    new = read(folder/'local.json')['revision'] == TARGET
    out = folder/'probes'
    out.mkdir(exist_ok=True)
    tasks = dict(official=lambda: official(out, args.target, new),
                 visibility=lambda: visibility(out, args.target, new),
                 alternatives=lambda: alternatives(out, image, new),
                 fields=lambda: fields(out/'fields', image), aligned=lambda: aligned(out/'aligned', image))
    for key, task in tasks.items():
        if not args.part or key == args.part:
            write(out/(key+'.json'), task())
            print(key, digest(out/(key+'.json')), flush=True)
    check(folder)
