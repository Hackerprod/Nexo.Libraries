"""Sondas de contratos en una copia desechable, sin modificar fuentes ni bloqueos."""

import json
from pathlib import Path
from shutil import copy2
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def call(folder, *args, fails=False):
    p = subprocess.run(['nexo', *args], cwd=folder, text=True, capture_output=True, timeout=150)
    if (p.returncode != 0) != fails or p.returncode < 0:
        raise RuntimeError((folder, args, p.returncode, p.stdout[:1400], p.stderr[:1400]))
    return p.stdout + p.stderr if fails else p.stdout


def copy_sources(folder):
    # Los caminos relativos de los manifiestos deben seguir resolviendo el mismo grafo.
    for location in ('Nexo.Image', 'Nexo.Image/codecs', 'Nexo.Image/codecs/internal',
                     'Nexo.Image/examples/consumer', 'Nexo.Image/examples/flow',
                     'Nexo.Image/codecs/tests', 'Nexo.Image/codecs/bench/nexo',
                     'Nexo.Compression', 'Nexo.Compression/engine', 'Nexo.UI',
                     'Nexo.UI/css', 'Nexo.UI/declaration', 'Nexo.UI/media',
                     'Nexo.UI/selector', 'Nexo.UI/dom', 'Nexo.UI/dom/html', 'Nexo.UI/variable'):
        origin = ROOT.parent/location
        target = folder/location
        target.mkdir(parents=True)
        for name in ('*.n', 'nexo.lock', 'nexo.toml'):
            for file in origin.glob(name):
                assert file.is_file() and not file.is_symlink()
                copy2(file, target/file.name)
    return folder/'Nexo.Image'


def instance_probe(codecs):
    root = codecs/'codecs.n'
    text = root.read_text().replace('mod internal;', 'mod internal;\nmod promises;')
    root.write_text(text)
    client = (codecs/'tests/promises.n').read_text()
    (codecs/'promises.n').write_text(client.replace('use codecs;', '').replace('codecs.', 'package.'))
    return json.loads(call(codecs, 'check', '--costs', '--json'))


def manifest(client, direct=True):
    client.mkdir(exist_ok=True)
    text = ('[package]\nname = "outside"\nversion = "0.3.0"\nroot = "main.n"\n'
            '[dependencies]\ncodecs = {path = "../..", version = "0.3.0"}\n')
    if direct:
        text += 'image = {path = "../../..", version = "0.3.0"}\n'
    (client/'nexo.toml').write_text(text)
    (client/'main.n').write_text('use codecs;\nfn Main() { Print(codecs.DefaultLimits().MaxHeader); }\n')
    call(client, 'lock')
    call(client, 'check')


def compile_cases(client):
    def reject(ok, bad, expected):
        main = client/'main.n'
        main.write_text(ok+'\n')
        call(client, 'check')
        main.write_text(bad+'\n')
        errors = json.loads(call(client, 'check', '--json', fails=True))
        assert [(e['code'], e['file']) for e in errors] == [('NX-E'+expected, 'main.n')], errors

    def pair(before, after, code):
        start = 'use codecs;\nuse std.test;\nuse image;\nfn Main() {\n'
        reject(start + before + '\n}', start + after + '\n}', code)

    manifest(client)
    tag = 'let f=codecs.qoi.Format(); Print(f);'
    pair(tag, tag.replace('Print(f)', 'Print(f.tag)'), '1308')
    moved = 'let r=test.Value(codecs.NewReader()); let _x=move r.Open<image.Rgb8>();'
    pair(moved, moved+' let _y=r.Info();', '0202')
    alias = ('var data:Bytes=[1,2,3,4]; var file:Bytes=[2]; '
             'let layout=test.Value(image.Tight<image.Rgb8>(1,1)); '
             'let v=test.Value(layout.Bind(data)); '
             'let _x=codecs.EncodeInto(v,codecs.qoi.Srgb(),edit file);')
    pair(alias, alias.replace('edit file', 'edit data'), '1105')
    typed = alias.replace('let v=', 'let v:image.View<image.Rgb8> = ')
    pair(typed, typed.replace('View<image.Rgb8>', 'View<image.Rgba8>'), '0102')
    reject('use codecs.bmp;\nfn Main() {}', 'use codecs.internal;\nfn Main() {}', '1308')
    leak = 'fn Leak() -> Bytes { let b:Bytes=[1]; return b; }\nfn Main() {}'
    reject(leak, leak.replace('Bytes {', 'Slice<U8> {').replace('return b;', 'return b[0..<1];'), '1318')
    manifest(client, False)
    for dependency in ('image', 'compression.binary'):
        reject('use codecs;\nfn Main() {}', f'use {dependency};\nfn Main() {{}}', '1311')


def package_cases(base):
    core = base/'examples/consumer'
    flow = base/'examples/flow'
    codecs = base/'codecs'
    for project in (core, flow, codecs):
        call(project, 'lock', '--check')
        call(project, 'check')
    lock = flow/'nexo.lock'
    original = lock.read_text()
    for invalid in ('[package]', '[[other]]'):
        call(flow, 'lock', '--check')
        lock.write_text(original.replace('[[package]]', invalid))
        error = call(flow, 'lock', '--check', fails=True)
        assert 'NX-E0002' in error, error
        lock.write_text(original)
    source = codecs/'internal.n'
    text = source.read_text()
    call(flow, 'lock', '--check')
    source.write_text(text+'\nfn Added() -> I64 with no_alloc, no_io, no_block, no_suspend { return 1; }\n')
    call(codecs, 'check')
    error = call(flow, 'lock', '--check', fails=True)
    assert 'codecs 0.3.0' in error and 'ha cambiado' in error, error
    call(core, 'lock', '--check')
    source.write_text(text)
    call(flow, 'lock', '--check')
    directory = base.parent/'Nexo.Compression'
    parked = base.parent/'apartada'
    directory.rename(parked)
    call(core, 'lock', '--check')
    assert call(core, 'run', '--no-hot').strip() == '[81, 9, 2, 83, 10, 4, 85]'
    error = call(codecs, 'check', '--json', fails=True)
    assert 'NX-E1321' in error, error
    parked.rename(directory)
    call(codecs, 'lock', '--check')
