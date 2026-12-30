"""Calcula de forma independiente la cobertura y cada palabra IEEE 754 del consumidor."""
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from origin import FLAGS, PRODUCT, activate, check, digest, require, write


def reference():
    def f32(x):
        return struct.unpack('<f', struct.pack('<f', x))[0]

    for alpha in range(256):
        # El cuarto píxel tiene una décima parte de cobertura del primero.
        coverage = (alpha+5)//10
        yield f'{255 if coverage else 0} {coverage}'
    means = [0.125, 127.5, -11.25]
    scales = [f32(1/255), f32(-1/3), f32(1/7)]
    for index in [range(768), (3*i+c for c in range(3) for i in range(256))]:
        for i in index:
            value = ((19*i+7) % 256 - means[i % 3])*scales[i % 3]
            yield str(int.from_bytes(struct.pack('<f', value), 'little'))
    yield 'ok'


def main(folder):
    activate(folder)
    sources = check(folder)
    require(sources['commit'] == PRODUCT, 'Revisión inicial')
    out = folder/'review-contract'
    out.mkdir(mode=0o700)
    shutil.copyfile(Path(__file__).with_suffix('.n.txt'), out/'main.n')
    (out/'nexo.toml').write_text("""[package]
name = "review"
version = "0.1.0"
root = "main.n"
[dependencies]
image = { path = "../source/Nexo.Image", version = "0.3.0" }
codecs = { path = "../source/Nexo.Image/codecs", version = "0.3.0" }
""")

    def run(*args):
        p = subprocess.run(args, cwd=out, text=True, capture_output=True, timeout=120)
        require(p.returncode == 0 and not p.stderr, (p.returncode, p.stdout[-1200:], p.stderr))
        return p.stdout

    run('nexo', 'lock')
    run('nexo', 'lock', '--check')
    costs = json.loads(run('nexo', 'check', '--costs', '--json'))
    expand, = [f for f in costs['functions'] if f['name'] == 'Expand']
    require(expand['allocates'] == 'never' and
            set(expand['promises']) == {'no_io', 'no_block', 'no_suspend', 'no_alloc'}, expand)
    run('nexo', *FLAGS, f'{folder}=project', '-o', 'app')
    expected = list(reference())
    result = dict(source=digest(out/'main.n'), lock=digest(out/'nexo.lock'), costs=expand,
                  executable=digest(out/'app'), engines={})
    for engine, cmd in [('native', ['./app']), ('interpreter', ['nexo', 'run', '--no-hot'])]:
        answers = run(*cmd)
        for n, (want, got) in enumerate(zip(expected, answers.splitlines(), strict=True)):
            require(want == got, (engine, n, want, got))
        result['engines'][engine] = answers
    require(check(folder) == sources, 'Fuentes modificadas')
    write(folder/'review-contract.json', result)
    print('Diez anchos de YA, 256 coberturas, 1.536 palabras F32, límites y formatos comprobados.')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
