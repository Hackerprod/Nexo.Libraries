"""Ejecuta la matriz D y reconstruye los instrumentos C en las dos extracciones."""
from pathlib import Path
import json
import os
import resource
import shutil
import struct
import subprocess
import tempfile

from checks import base, pair, run, record, sha, work

def render_client(path, name, dependencies, source):
    path.mkdir(exist_ok=True)
    (path / 'main.n').write_text(source)
    (path / 'nexo.toml').write_text(
        f'[package]\nname = "{name}"\nversion = "0.1.0"\nroot = "main.n"\n\n[dependencies]\n' + dependencies)

def read_process(label, directory, file):
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        argv = ['./' + file]
        p = subprocess.Popen(argv, cwd=directory, stdout=stdout, stderr=stderr)
        _, status, usage = os.wait4(p.pid, 0)
        p.returncode = os.waitstatus_to_exitcode(status)
        stdout.seek(0)
        stderr.seek(0)
        row = dict(cwd=str(directory.relative_to(work)), argv=argv, code=p.returncode,
                   stdout=stdout.read().decode(), stderr=stderr.read().decode(),
                   maxrss_kib=usage.ru_maxrss, affinity=sorted(os.sched_getaffinity(0)),
                   rlimit_as=resource.getrlimit(resource.RLIMIT_AS),
                   rlimit_stack=resource.getrlimit(resource.RLIMIT_STACK))
        record(label, **row)
        assert p.returncode == 0, row

def build(label, root, cwd, source, output):
    result = run(label, cwd, 'nexo', 'build', source, '-o', output, '--no-hot',
                 '--stack', '8', '--map-path', f'{root}=project')
    assert result['code'] == 0, result

def c_fixture(root, c):
    shutil.copyfile(c / 'elf-client/main.n', root / 'main.n')
    shutil.copyfile(c / 'elf-client/baseline.n', root / 'baseline.n')
    shutil.copyfile(c / 'elf-client/nexo.toml.in', root / 'nexo.toml')
    run(root.name + ' C ELF lock', root, 'nexo', 'lock')
    run(root.name + ' C ELF effects', root, 'nexo', 'check', '--costs', '--json')
    binary = root.name + '.bin'
    build(root.name + ' C ELF build', root, root, 'main.n', binary)
    read_process(root.name + ' C ELF execute', root, binary)
    return root / binary

def external(root):
    cwd = root / 'isolated'
    src = '''use codecs;
use std.test;
fn Main() {
    AssertEq(codecs.qoi.Format() == codecs.bmp.Format(), false);
    Print("codec-público");
}
'''
    render_client(cwd, 'independent_external', 'codecs = { path = "../Nexo.Image/codecs", version = "0.3.0" }\n', src)
    for order in [('lock',), ('lock', '--check'), ('check', '--json')]:
        run(root.name + ' isolated ' + ' '.join(order), cwd, 'nexo', *order)
    build(root.name + ' isolated build', root, cwd, 'main.n', 'isolated.bin')
    read_process(root.name + ' isolated run', cwd, 'isolated.bin')
    for module in ('compression.binary', 'codecs.internal'):
        name = module.replace('.', '_') + '.n'
        (cwd / name).write_text(f'use {module};\nfn Main() {{}}\n')
        run(root.name + ' namespace ' + module, cwd, 'nexo', 'check', name, '--json')
    record(root.name + ' isolated fixture',
           **{name: sha(cwd / name) for name in ('main.n', 'nexo.toml', 'nexo.lock')})

def matrix(root):
    p = root / 'Nexo.Image/codecs/tests/external'
    shutil.copyfile(work / 'matrix.n', p / 'delta.n')
    for order in [('fmt', 'delta.n', '--check'), ('test', '--json', 'delta.n', '--filter', 'TestDelta'),
                  ('check', 'delta.n', '--costs', '--json'), ('check', 'delta.n', '--trust', '--json')]:
        run(root.name + ' D matrix ' + ' '.join(order), p, 'nexo', *order)
    (p / 'empty.n').write_text('fn Main() {}\n')
    build(root.name + ' D ELF build', root, p, 'delta.n', 'delta.bin')
    build(root.name + ' D baseline build', root, p, 'empty.n', 'empty.bin')
    read_process(root.name + ' D ELF execute', p, 'delta.bin')
    read_process(root.name + ' D baseline execute', p, 'empty.bin')
    return p / 'delta.bin'

def helpers(root, c):
    p = root / 'h1d'
    comp = '0.1.0' if root.name == 'base' else '0.2.0'
    render_client(p, 'independent_helpers', f'compression = {{ path = "../Nexo.Compression", version = "{comp}" }}\n',
                  (work / 'helpers.n').read_text())
    for order in [('lock',), ('lock', '--check'), ('fmt', 'main.n', '--check'),
                  ('test', '--json', 'main.n', '--filter', 'TestDeltaH1')]:
        run(root.name + ' D H1 ' + ' '.join(order), p, 'nexo', *order)
    record(root.name + ' H1 fixture',
           **{name: sha(p / name) for name in ('main.n', 'nexo.toml', 'nexo.lock')})
    if root.name != 'pair':
        return
    p = root / 'h1c'
    p.mkdir(exist_ok=True)
    shutil.copyfile(c / 'h1/main.n', p / 'main.n')
    shutil.copyfile(c / 'h1/nexo.toml.in', p / 'nexo.toml')
    for order in [('lock',), ('lock', '--check'), ('fmt', 'main.n', '--check'),
                  ('test', '--json', 'main.n', '--filter', 'TestH1')]:
        run(root.name + ' C H1 ' + ' '.join(order), p, 'nexo', *order)
    record(root.name + ' C H1 exact lock',
           comparison=sha(p / 'nexo.lock') == sha(c / 'h1/nexo.lock.expected'),
           sha256=sha(p / 'nexo.lock'))

def load(path):
    raw = path.read_bytes()
    assert raw[:6] == b'\x7fELF\x02\x01'
    head = struct.unpack_from('<HHIQQQIHHHHHH', raw, 16)
    _, machine, _, entry, phoff, shoff, _, _, phsize, phnum, shsize, shnum, strndx = head
    assert machine == 62
    ph = [struct.unpack_from('<IIQQQQQQ', raw, phoff + i * phsize) for i in range(phnum)]
    sh = [struct.unpack_from('<IIQQQQIIQQ', raw, shoff + i * shsize) for i in range(shnum)]
    _, _, _, _, start, size, *_ = sh[strndx]
    names = raw[start:start + size]
    sections = {names[item[0]:].split(b'\0', 1)[0].decode(): item for item in sh}
    return raw, entry, ph, sections

def elf(label, paths):
    def digest(buf):
        import hashlib
        return hashlib.sha256(buf).hexdigest()

    left, right = [load(p) for p in paths]
    lraw, le, lp, ls = left
    rraw, re, rp, rs = right
    info = []
    for binary, data in zip(paths, [left, right]):
        raw, entry, headers, _ = data
        info.append(dict(path=str(binary.relative_to(work)), sha256=sha(binary), entry=entry,
                         size=len(raw), loads=[
                             dict(type=h[0], flags=h[1], offset=h[2], vaddr=h[3], paddr=h[4],
                                  file_size=h[5], mem_size=h[6], alignment=h[7],
                                  sha256=digest(raw[h[2]:h[2] + h[5]])) for h in headers if h[0] == 1
                         ]))
    assert le == re
    assert lp == rp
    assert info[0]['loads'] == info[1]['loads']
    assert len(info[0]['loads']) == 4

    def contents(raw, section):
        return raw[section[4]:section[4] + section[5]]

    for name in ('.text', '.rodata', '.data', '.dynamic', '.dynsym', '.dynstr', '.rela.dyn', '.rela.plt'):
        assert (name in ls) == (name in rs)
        if name in ls:
            assert ls[name] == rs[name] and contents(lraw, ls[name]) == contents(rraw, rs[name])
    changed = [i for i, (l, r) in enumerate(zip(lraw, rraw)) if l != r]
    locations = sorted({name for name, section in ls.items()
                        if section[1] != 8 and any(section[4] <= i < section[4] + section[5] for i in changed)})
    record(label, profiles=info, program_headers=lp, changed_overlap_bytes=len(changed),
           changed_overlap_sections=locations, complete_size_equal=len(lraw) == len(rraw),
           no_load_diff=True)
    for binary in paths:
        run(label + ' ELF headers and relocations ' + binary.name, binary.parent, 'readelf',
            '-lWr', binary.name)
        run(label + ' ELF producer ' + binary.name, binary.parent, 'readelf', '-p', '.comment', binary.name)

def main():
    c = pair / 'Nexo.Image/docs/pareja-03-c'
    c_elf = []
    d_elf = []
    for root in (base, pair):
        c_elf.append(c_fixture(root, c))
        external(root)
        d_elf.append(matrix(root))
        helpers(root, c)
    elf('C reconstructed ELF', c_elf)
    elf('D independent ELF', d_elf)

if __name__ == '__main__':
    main()
