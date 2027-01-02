import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tomllib

work = Path.cwd()
base, pair = [work / name for name in ('base', 'pair')]
roots = ('codecs', 'codecs/tests', 'codecs/tests/external', 'codecs/tests/space',
         'codecs/bench/nexo', 'examples/flow')
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
read = lambda path: tomllib.loads(path.read_text())
out = work / 'checks.jsonl'

def run(label, cwd, *args):
    p = subprocess.run(args, cwd=cwd, text=True, capture_output=True)
    row = dict(label=label, cwd=str(Path(cwd).relative_to(work)),
               argv=[a.replace(str(work), '<trabajo>') for a in args],
               code=p.returncode, stdout=p.stdout.replace(str(work), '<trabajo>'),
               stderr=p.stderr.replace(str(work), '<trabajo>'))
    with out.open('a') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    return row

def record(label, **values):
    with out.open('a') as f:
        f.write(json.dumps(dict(label=label, **values), ensure_ascii=False) + '\n')

def lock(p, relative):
    return p / 'Nexo.Image' / relative / 'nexo.lock'

def manifest(p, relative):
    return read(lock(p, relative).with_suffix('.toml'))

def graph(p, relative, profile):
    root = lock(p, relative).parent
    lock_data = read(root / 'nexo.lock')
    assert lock_data['format'] == 1
    identities = {
        'compression': ('0.1.0', '54c736cf21fbd4bf568565d8e184796f1d4e77a0884f30487e4d75ee76f3d4e9') if profile == 'base' else
                       ('0.2.0', '0dc4a296e84b227365c4dea5aba7d5ddede1b420a31f369e1c3c42752f959ca7'),
        'codecs': ('0.3.0', '7a7efa794b893b8b4a26fb314e7aada5bb446d3feb4d093ca175f41f64897ab7' if profile == 'base' else
                            '73f884ea1ec3b6316b1a8b40dbe9db801b57efdab41151b3747dda53a8754b0e'),
        'image': ('0.3.0', '053fbac89aab3f56641e707e94ff3002117da59d9236f799dfb7647aec7e4642'),
        'ui': ('0.1.0', 'f833ddea603cbdfe8ac63cde1823895320c454f9e609eda65fe20e6a2745dfc7'),
    }
    names = {'image', 'compression', 'codecs'} if relative != 'codecs' else {'image', 'compression'}
    if relative == 'examples/flow':
        names.add('ui')
    assert len(lock_data['package']) == len(names)
    assert {dep['name'] for dep in lock_data['package']} == names
    destinations = {'image': p / 'Nexo.Image', 'compression': p / 'Nexo.Compression',
                    'codecs': p / 'Nexo.Image/codecs', 'ui': p / 'Nexo.UI'}
    contents = manifest(p, relative)
    assert contents['package']['version'] == '0.3.0'
    direct = names if relative == 'codecs' else (names - {'compression'})
    assert set(contents['dependencies']) == direct
    for dep in lock_data['package']:
        name = dep['name']
        version, checksum = identities[name]
        assert (dep['version'], dep['checksum']) == (version, 'sha256:' + checksum)
        assert dep['path'] == os.path.relpath(destinations[name], root)
        assert (root / dep['path']).resolve() == destinations[name]
        assert read(destinations[name] / 'nexo.toml')['package']['version'] == version
        assert dep.get('dependencies', []) == (['compression', 'image'] if name == 'codecs' else [])
        if name in direct:
            assert contents['dependencies'][name] == {'version': version, 'path': dep['path']}
    record('graph ' + profile + ' ' + relative, manifest=contents, lock=lock_data,
           lock_sha256=sha(root / 'nexo.lock'), manifest_sha256=sha(root / 'nexo.toml'))
    return lock_data

def main():
    out.unlink(missing_ok=True)
    for tool in [('nexo', '--version', '--json'), ('gcc', '--version'), ('ld', '--version'), ('uname', '-srm')]:
        run('toolchain', work, *tool)
    c = pair / 'Nexo.Image/docs/pareja-03-c'
    run('C hashes', c, 'sha256sum', '-c', 'SHA256SUMS')
    for profile, root in [('base', base), ('pair', pair)]:
        p = root / 'Nexo.Image/codecs'
        for relative in roots:
            graph(root, relative, profile)
            run(f'{profile} exact lock {relative}', lock(root, relative).parent, 'nexo', 'lock', '--check')
        for name, args in [('check', ('check', '--json')), ('costs', ('check', '--costs', '--json')),
                           ('trust', ('check', '--trust', '--json')), ('doc', ('doc', '--json')),
                           ('doc helpers', ('doc', 'compression.binary', '--json'))]:
            run(f'{profile} {name}', p, 'nexo', *args)
        run(f'{profile} compression costs', root / 'Nexo.Compression', 'nexo', 'check', '--costs', '--json')
        e = p / 'tests/external'
        run(f'{profile} TestBlue', e, 'nexo', 'test', '--json', 'main.n', '--filter', 'TestBlue')
        run(f'{profile} example', e, 'nexo', 'test', '--doc', '--json', 'README.md')
        run(f'{profile} fmt main', e, 'nexo', 'fmt', 'main.n', '--check')
    p = pair / 'Nexo.Image/codecs'
    e = p / 'tests/external'
    run('C fmt pair', e, 'nexo', 'fmt', 'pair.n', '--check')
    run('C TestPair', e, 'nexo', 'test', '--json', 'pair.n', '--filter', 'TestPair')
    for root, valid in [(base, 'historical'), (pair, 'pair')]:
        for profile in ('historical', 'pair'):
            run(f'{root.name} verifier {profile}', p, 'python3', '-B', '-O', 'pair_verify.py',
                '--profile', profile, '--root', str(root / 'Nexo.Image'))
            for r in roots:
                graph(root, r, root.name)
    run('pair verifier default root', p, 'python3', '-B', 'pair_verify.py', '--profile', 'pair')
    run('historical gate', base / 'Nexo.Image/codecs/tests', 'python3', '-B', '-c',
        "import gate; gate.validate_packages('codecs')")
    run('historical bench', base / 'Nexo.Image/codecs/bench', 'python3', '-B', '-c',
        'import build; build.dependencies()')
    record('historical instruments', **{
        rel: [sha(directory / 'Nexo.Image/codecs' / rel) for directory in (base, pair)]
        for rel in ['tests/gate.py', 'tests/inventory.json', 'bench/build.py']
    })
    for rel in roots:
        old, new = lock(base, rel), lock(pair, rel)
        before = new.read_bytes()
        shutil.copyfile(old, new)
        try:
            run(f'stale lock {rel}', new.parent, 'nexo', 'lock', '--check')
            run(f'stale check {rel}', new.parent, 'nexo', 'check', '--json')
            run(f'regenerate {rel}', new.parent, 'nexo', 'lock')
            run(f'regenerated lock {rel}', new.parent, 'nexo', 'lock', '--check')
            record(f'regenerated exact {rel}', equal=new.read_bytes() == before, sha256=sha(new))
        finally:
            new.write_bytes(before)
    compression = pair / 'Nexo.Compression'
    aside = pair / 'compression-away'
    compression.rename(aside)
    try:
        shutil.copytree(base / 'Nexo.Compression', compression)
        try:
            run('wrong tree direct check', p, 'nexo', 'check', '--json')
            run('wrong tree pair verifier', p, 'python3', '-B', 'pair_verify.py', '--profile', 'pair')
            run('wrong tree direct lock', p, 'nexo', 'lock', '--check')
        finally:
            shutil.rmtree(compression)
        run('missing compression codecs', p, 'nexo', 'check', '--json')
        run('missing compression pair verifier', p, 'python3', '-B', 'pair_verify.py', '--profile', 'pair')
        con = pair / 'Nexo.Image/examples/consumer'
        run('image consumer lock', con, 'nexo', 'lock', '--check')
        run('image consumer check', con, 'nexo', 'check', '--json')
        run('image consumer binary', con, 'nexo', 'build', '-o', 'consumer.bin', '--no-hot')
        if (con / 'consumer.bin').exists():
            run('image consumer run', con, './consumer.bin')
    finally:
        aside.rename(compression)

if __name__ == '__main__':
    main()
