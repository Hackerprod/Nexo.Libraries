"""Repite solo el delta de verificador, guardas y matriz nativa."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess

work = Path.cwd()
base, pair = [work / name for name in ('base', 'pair')]
new = pair / 'Nexo.Image'
c = new / 'docs/pareja-03-c-reparacion'
log = work / 'ejecuciones.jsonl'
roots = ('codecs', 'codecs/tests', 'codecs/tests/external', 'codecs/tests/space',
         'codecs/bench/nexo', 'examples/flow')
real = Path(shutil.which('nexo')).resolve()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def record(label, **values):
    with log.open('a') as target:
        target.write(json.dumps(dict(label=label, **values), ensure_ascii=False) + '\n')

def run(label, cwd, *args, expected=0, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True)
    normalize = lambda item: item.replace(str(work), '<trabajo>') if item else item
    record(label, cwd=str(cwd.relative_to(work)), argv=[normalize(item) for item in args],
           code=result.returncode, stdout=normalize(result.stdout), stderr=normalize(result.stderr))
    assert result.returncode == expected, (label, result)
    return result

def snapshots(image):
    return {f'{rel}/{f}': sha((image / rel / f).read_bytes())
            for rel in roots for f in ('nexo.toml', 'nexo.lock')}

def verifier(image, profile, label, *, expected=0, optimize=False, message=None, count=6):
    path = new/'codecs'
    trace = work / 'nexo-trace.jsonl'
    trace.unlink(missing_ok=True)
    env = os.environ.copy()
    env['PATH'] = str(work/'trace') + os.pathsep + env['PATH']
    env['NEXO_REAL'] = str(real)
    env['NEXO_TRACE'] = str(trace)
    before = snapshots(image)
    flags = ('-B', '-O') if optimize else ('-B',)
    args = ('python3', *flags, 'pair_verify.py', '--profile', profile, '--root', str(image))
    response = run(label, path, *args, expected=expected, env=env)
    after = snapshots(image)
    assert before == after, label
    calls = [json.loads(line) for line in trace.read_text().splitlines()] if trace.exists() else []
    assert len(calls) == count, (label,calls)
    assert all(row['argv'] == ['lock', '--check'] and row['cache'] == 'no' for row in calls)
    assert [row['path'] for row in calls] == [str(image / rel) for rel in roots[:count]]
    if not expected:
        assert response.stdout.splitlines() == [f'PASS {profile} {rel}' for rel in roots]
    else:
        assert not response.stdout, (label, response.stdout)
        assert message in response.stderr, (label,response.stderr)
    for row in calls:
        row['path'] = str(Path(row['path']).relative_to(work))
    record(label + ' huellas y resolución', before=before, after=after, calls=calls)

def physical():
    trace = work/'trace'
    trace.mkdir(exist_ok=True)
    helper = trace/'nexo'
    helper.write_text('''#!/usr/bin/env python3
import json
import os
import sys
with open(os.environ['NEXO_TRACE'], 'a') as trace:
    trace.write(json.dumps(dict(argv=sys.argv[1:], path=os.getcwd(), cache=os.environ.get('NEXO_CACHE'))) + '\\n')
program = os.environ['NEXO_REAL']
os.execv(program, [program, *sys.argv[1:]])
''')
    helper.chmod(0o700)
    history = base / 'Nexo.Image'
    for optimize in (False, True):
        mode = 'optimizado' if optimize else 'normal'
        verifier(new, 'pair', 'pareja ' + mode, optimize=optimize)
        verifier(history, 'historical', 'histórico ' + mode, optimize=optimize)
        verifier(new, 'historical', 'candidata con perfil histórico ' + mode, expected=1,
                 optimize=optimize, message='nexo.toml differs', count=0)
        verifier(history, 'pair', 'base con perfil pareja ' + mode, expected=1,
                 optimize=optimize, message='nexo.toml differs', count=0)
    dep = pair/'Nexo.Compression'
    away = pair/'compression-original'
    dep.rename(away)
    try:
        for optimize in (False,True):
            mode = 'optimizado' if optimize else 'normal'
            verifier(new, 'pair', 'compression ausente ' + mode, expected=1,
                     optimize=optimize, message='NX-E1321', count=1)
        shutil.copytree(base/'Nexo.Compression', dep)
        try:
            for optimize in (False,True):
                mode = 'optimizado' if optimize else 'normal'
                verifier(new, 'pair', 'compression 0.1.0 ' + mode, expected=1,
                         optimize=optimize, message='NX-E1311', count=1)
        finally:
            shutil.rmtree(dep)
    finally:
        away.rename(dep)
    source = dep/'binary.n'
    old = source.read_bytes()
    try:
        source.write_bytes(old + b'\n// Validacion de checksum D.\n')
        record('identidad del control de mutación', original=sha(old), changed=sha(source.read_bytes()))
        for optimize in (False,True):
            mode = 'optimizado' if optimize else 'normal'
            verifier(new, 'pair', 'compression 0.2.0 alterada ' + mode, expected=1,
                     optimize=optimize, message='su código ha cambiado', count=1)
    finally:
        source.write_bytes(old)

def read_elf(path):
    raw = path.read_bytes()
    assert raw[:6] == b'\x7fELF\x02\x01'
    head = struct.unpack_from('<HHIQQQIHHHHHH', raw, 16)
    assert head[1] == 62
    entry, phoff, shoff, _, _, phsize, phnum, shsize, shnum, strndx = head[3:]
    programs = [struct.unpack_from('<IIQQQQQQ', raw, phoff + i * phsize) for i in range(phnum)]
    sections = [struct.unpack_from('<IIQQQQIIQQ', raw, shoff + i * shsize) for i in range(shnum)]
    names = sections[strndx]
    name_data = raw[names[4]:names[4] + names[5]]
    sections = {name_data[s[0]:].split(b'\0', 1)[0].decode(): s for s in sections}
    segments = [raw[h[2]:h[2] + h[5]] for h in programs if h[0] == 1]
    return raw, entry, programs, sections, segments

def elf(paths, variant):
    stats = [read_elf(path) for path in paths]
    a, b = stats
    assert a[1:3] == b[1:3] and len(a[4]) == len(b[4]) == 4
    assert a[4] == b[4]
    for name in ('.text','.rodata','.data','.dynamic','.rela.dyn','.rela.plt'):
        x, y = a[3].get(name), b[3].get(name)
        assert x == y
        if x:
            assert a[0][x[4]:x[4]+x[5]] == b[0][x[4]:x[4]+x[5]]
    assert len(a[0]) == len(b[0])
    diffs = [i for i, (x,y) in enumerate(zip(a[0], b[0])) if x != y]
    assert a[3]['.strtab'] == b[3]['.strtab']
    start, size = a[3]['.strtab'][4:6]
    assert all(start <= i < start + size for i in diffs)
    report = {}
    for path, (raw,entry,programs,_,segments) in zip(paths, stats):
        run(variant + ' ' + path.name + ' ELF', path.parent, 'readelf', '-WlSr', str(path))
        report[path.name.split('-', 1)[0]] = dict(sha256=sha(raw), size=len(raw), entry=entry,
                                       program_headers=programs, load_sha256=[sha(s) for s in segments])
    announced = json.loads((c/'native-matrix-elf.json').read_text())['elf']
    for name, dat in report.items():
        same = dat['sha256'] == announced[name]['sha256']
        same_loads = dat['load_sha256'] == [seg['sha256'] for seg in announced[name]['pt_load']]
        record(variant + ' ' + name + ' identidad con C', sha256=dat['sha256'],
               c_sha256=announced[name]['sha256'], exact=same, same_loads=same_loads)
        assert (same and same_loads) if variant == 'relativo' else (not same and not same_loads)
    record('comparación ELF ' + variant, profiles=report, same_loads=True,
           overlap_differences=len(diffs), changed_file_sections=['.strtab'] if diffs else [])
    return stats[0][2]

def absolute_to_relative(root):
    client = root/'client'
    manifest = client/'nexo.toml'
    lock = client/'nexo.lock'
    manifest_before = manifest.read_text()
    lock_before = lock.read_bytes()
    opts = ('--no-hot','--stack','8','--map-path',f'{root}=project')
    run(root.name + ' C emitido absoluto', client, 'nexo','build','main.n',*opts,'--emit-c','-o','absolute.c')
    try:
        manifest.write_text(manifest_before.replace(str(root) + '/', '../'))
        record(root.name + ' manifiesto relativo', manifest_sha256=sha(manifest.read_bytes()))
        run(root.name + ' bloqueo relativo', client,'nexo','lock')
        assert lock_before == lock.read_bytes()
        run(root.name + ' C emitido relativo', client,'nexo','build','main.n',*opts,'--emit-c','-o','relative.c')
        a,b = [(client/f).read_bytes() for f in ('absolute.c','relative.c')]
        assert a.count(b'"project/') == 40 and a.replace(b'"project/',b'"../') == b
        record(root.name + ' diferencia de diagnósticos emitidos', source_names=40,
               absolute_sha256=sha(a),relative_sha256=sha(b),equal_after_prefix_replacement=True)
        path = root/'relative-out'/(root.name+'-pair-matrix')
        path.parent.mkdir(exist_ok=True)
        run(root.name + ' compilar cliente relativo', client,'nexo','build','main.n','-o',str(path),*opts)
        run(root.name + ' ejecutar cliente relativo', client,str(path))
        return path
    finally:
        manifest.write_text(manifest_before)
        lock.write_bytes(lock_before)


def matrix():
    source = new/'codecs/tests/external/pair.n'
    text = source.read_text()
    cases = ['TestPairQ1','TestPairQ2','TestPairB1','TestPairB2','TestPairB3']
    assert re.findall(r'(TestPair\w+)\(\);', text.split('pub fn RunPairMatrix()', 1)[1]) == cases
    binaries = []
    for root in (base,pair):
        external = root/'Nexo.Image/codecs/tests/external'
        if root == base:
            shutil.copyfile(source, external/'pair.n')
        assert sha(source.read_bytes()) == sha((external/'pair.n').read_bytes())
        run(root.name + ' formato de la matriz', external, 'nexo', 'fmt', 'pair.n', '--check')
        result = run(root.name + ' cinco pruebas', external, 'nexo','test','--json','pair.n','--filter','TestPair')
        outcomes = json.loads(result.stdout)
        assert outcomes['passed'] == 5 and outcomes['failed'] == 0
        assert {test['name'] for test in outcomes['tests']} == set(cases)
        client = root/'client'
        client.mkdir(exist_ok=True)
        shutil.copyfile(source, client/'pair.n')
        shutil.copyfile(c/'native-main.n.in', client/'main.n')
        (client/'nexo.toml').write_text((c/'native-nexo.toml.in').read_text().replace('<raiz>',str(root)))
        fingerprints = {f:sha((client/f).read_bytes()) for f in ('main.n','pair.n','nexo.toml')}
        assert fingerprints['pair.n'] == sha((external/'pair.n').read_bytes())
        run(root.name + ' bloqueo cliente', client, 'nexo', 'lock')
        run(root.name + ' chequeo cliente', client, 'nexo', 'check', '--json')
        binary = root/(root.name+'-pair-matrix')
        run(root.name + ' compilar cliente', client, 'nexo','build','main.n','-o',str(binary),
            '--no-hot','--stack','8','--map-path',f'{root}=project')
        run(root.name + ' ejecutar cliente', client, str(binary))
        record(root.name + ' huellas de entrada', **fingerprints,
               lock=sha((client/'nexo.lock').read_bytes()))
        binaries.append(binary)
    absolute = elf(binaries, 'absoluto')
    relative = elf([absolute_to_relative(root) for root in (base,pair)], 'relativo')
    assert [h[5] for h in absolute if h[0] == 1] == [4144,120381,9260,1816]
    assert [h[5] for h in relative if h[0] == 1] == [4144,120381,9020,1816]

def main():
    log.unlink(missing_ok=True)
    assert os.sched_getaffinity(0) == {0,1}
    assert sha(real.read_bytes()) == 'ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910'
    ver = run('Nexo fijado', work, 'nexo','--version','--json')
    assert json.loads(ver.stdout) == dict(version='0.9.0',
                                         revision='bc58b9b20bae1bdea09893579591d61b54f5f867',dirty=False)
    run('huellas del suplemento C', c, 'sha256sum','-c','SHA256SUMS')
    run('huellas históricas C', work/'pre/Nexo.Image/docs/pareja-03-c', 'sha256sum','-c','SHA256SUMS')
    physical()
    matrix()

if __name__ == '__main__':
    main()
