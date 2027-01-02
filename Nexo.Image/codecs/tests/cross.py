"""Ensayo de identidad de tipos sobre 142e0be5, aislado del paquete publicado."""

from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from negative import ROOT, call

sys.path.insert(0, str(ROOT/'tests'))
from contracts import FIXED, NEW, OLD, fingerprint, signatures, toolchain
from history import PREVIOUS, exported


PROBE = """use image;
use compression.binary;
use std.core;
pub mod bmp;
mod internal;

pub struct State {
    palette: Array<image.Rgba8, length: 256>;
    header: Array<U8, length: 138>;
}

pub fn New() -> State with no_alloc, no_io, no_block, no_suspend {
    return State(core.FillArray(image.Rgba8(0, 0, 0, 0)), core.FillArray(U8(0)));
}

extend State {
    pub fn Read<P: image.Pixel8 and Copy and SuspendSafe>(self: edit, src: view image.View<P>, target: view image.Layout<P>, dst: edit Slice<U8>) -> Result<U32, image.Error> with no_alloc, no_io, no_block, no_suspend {
        let row = src.Row(0)?;
        target.CopyFrom(edit dst, src)?;
        self.header[0] = row[0];
        self.palette[0] = image.Rgba8(row[0], row[1], row[2], row[3]);
        return binary.ReadBigU32(row, 0).OrErr(image.Error.BufferTooShort);
    }
    pub fn Length(self: view) -> I64 with no_alloc, no_io, no_block, no_suspend {
        return bmp.Tag() + I64(self.header[0]);
    }
    pub fn Take<P: image.Pixel8 and Copy and SuspendSafe>(self: move) -> Result<image.Layout<P>, image.Error> with no_alloc, no_io, no_block, no_suspend {
        return image.Tight<P>(1, 2);
    }
}
"""
MAIN = """use std.mem;
use std.test;
use image;
use image.Rgba8;
use codecs;

fn Main() {
    let src: Bytes = [255, 1, 2, 3, 4];
    var dst: Bytes = [11, 11, 11, 11, 11, 11];
    let layout = test.Value(image.Strided<Rgba8>(1, 1, 7, 1));
    let view1 = test.Value(layout.Bind(src));
    var state = codecs.New();
    let word = test.Value(edit state.Read(view1, layout, edit dst));
    let n = layout.ByteLen();
    AssertEq(state.Length(), n);
    let steps: Array<image.Step, length: 1> = [image.Step.Invert];
    let need = test.Value(layout.Estimate(steps));
    var scratch = image.EmptyWorkspace();
    test.Value(image.RunInto(view1, steps, layout, edit dst, edit scratch));
    let shape = test.Value(move state.Take<Rgba8>());
    let size = mem.SizeOf<codecs.State>();
    Print("{word} {n} {dst} {size} {need.LiveBytes()} {need.Work()} {shape.ByteLen()}");
}

fn TestCross() {
    AssertEq(test.Value(move codecs.New().Take<Rgba8>()).ByteLen(), 8);
}
"""
EXPECTED = '16909060 4 [11, 254, 253, 252, 4, 11] 1162 8 1 8'


def install(archive):
    base = archive/'Nexo.Image'
    old = json.loads(call(base, 'doc', '--json'))
    assert old['version'] == '0.2.0' and len(signatures(old)) == 200
    assert fingerprint(signatures(old)) == 'f5e992624036376cb07afb9e3cb9a2071220a7ce59aec53ccad9e8b9066cd589'
    for entry in ROOT.glob('*.n'):
        assert entry.read_bytes() == (base/entry.name).read_bytes()
    for key in (*OLD, *NEW):
        call(base/key, 'lock', '--check')
    manifest = base/'nexo.toml'
    manifest.write_text(manifest.read_text().replace('0.2.0', '0.3.0'))
    assert manifest.read_bytes() == (ROOT/'nexo.toml').read_bytes()
    for key in (*OLD, *NEW):
        message = call(base/key, 'lock', '--check', fails=True)
        assert 'image' in message, message
        call(base/key, 'lock')
        call(base/key, 'lock', '--check')
        assert (base/key/'nexo.lock').read_bytes() == (ROOT/key/'nexo.lock').read_bytes()
    assert json.loads(call(base, 'doc', '--json')) == dict(old, version='0.3.0')
    for key in ('Nexo.Compression', 'Nexo.Compression/engine'):
        target = archive/key
        target.mkdir()
        for file in (ROOT.parent/key).iterdir():
            if file.suffix == '.n' or file.name == 'nexo.toml':
                shutil.copy2(file, target)
    for key in ('codecs', 'examples/flow'):
        folder = base/key
        folder.mkdir()
        shutil.copy2(ROOT/key/'nexo.toml', folder)
    codecs = base/'codecs'
    flow = base/'examples/flow'
    (codecs/'codecs.n').write_text(PROBE)
    (codecs/'internal.n').write_text('pub fn Tag() -> I64 with no_alloc, no_io, no_block, no_suspend { return 3; }\n')
    (codecs/'bmp.n').write_text('pub fn Tag() -> I64 with no_alloc, no_io, no_block, no_suspend { return package.internal.Tag(); }\n')
    (flow/'main.n').write_text(MAIN)
    for project in (codecs, flow):
        call(project, 'lock')
        call(project, 'lock', '--check')
        call(project, 'check')
    assert (codecs/'nexo.lock').read_bytes() == (ROOT/'codecs/nexo.lock').read_bytes()
    costs = json.loads(call(codecs, 'check', '--costs', '--json'))
    assert len(costs['functions']) == 6 and not costs['errors']
    for fn in costs['functions']:
        assert set(fn['promises']) == FIXED and fn['allocates'] == 'never', fn
    trust = json.loads(call(codecs, 'check', '--trust', '--json'))
    assert not trust['errors'] and all(m['library'] and not m['links'] for m in trust['modules'])
    result = call(base, 'test', '--filter', 'TestCross')
    assert 'TestCross' in result, result
    assert call(flow, 'run', '--no-hot').strip() == EXPECTED


def build(archive):
    binary = archive/'cross'
    call(archive/'Nexo.Image/examples/flow', 'build', '--no-hot', '--stack', '8',
         '--map-path', f'{archive}=project', '-o', binary)
    assert subprocess.check_output([binary], text=True, timeout=15).strip() == EXPECTED
    return sha256(binary.read_bytes()).hexdigest()


def verify(tmp):
    toolchain()
    archive = exported(tmp, PREVIOUS)
    install(archive)
    other = tmp/'otra-ruta'
    shutil.copytree(archive, other)
    first, second = build(archive), build(other)
    assert first == second
    print(EXPECTED, first)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Ejecutar con las aserciones habilitadas')
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
