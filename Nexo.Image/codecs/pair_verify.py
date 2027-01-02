"""Comprueba los seis grafos congelados de Image 0.3.0 con Compression 0.1/0.2."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tomllib

CODECS = {
    'historical': '7a7efa794b893b8b4a26fb314e7aada5bb446d3feb4d093ca175f41f64897ab7',
    'pair': '73f884ea1ec3b6316b1a8b40dbe9db801b57efdab41151b3747dda53a8754b0e',
}
COMPRESSION = {
    'historical': ('0.1.0', '54c736cf21fbd4bf568565d8e184796f1d4e77a0884f30487e4d75ee76f3d4e9'),
    'pair': ('0.2.0', '0dc4a296e84b227365c4dea5aba7d5ddede1b420a31f369e1c3c42752f959ca7'),
}
IMAGE = ('0.3.0', '053fbac89aab3f56641e707e94ff3002117da59d9236f799dfb7647aec7e4642')
UI = ('0.1.0', 'f833ddea603cbdfe8ac63cde1823895320c454f9e609eda65fe20e6a2745dfc7')
PROJECTS = {
    'codecs': ('codecs', 'codecs.n', {'image': ('..', IMAGE), 'compression': ('../../Nexo.Compression', None)}),
    'codecs/tests': ('codec_checks', 'main.n', {'image': ('../..', IMAGE), 'codecs': ('..', None)}),
    'codecs/tests/external': ('interop', 'main.n', {'image': ('../../..', IMAGE), 'codecs': ('../..', None)}),
    'codecs/tests/space': ('space', 'main.n', {'image': ('../../..', IMAGE), 'codecs': ('../..', None)}),
    'codecs/bench/nexo': ('imagebench', 'main.n', {'image': ('../../..', IMAGE), 'codecs': ('../..', None)}),
    'examples/flow': ('flow', 'main.n', {'image': ('../..', IMAGE), 'codecs': ('../../codecs', None), 'ui': ('../../../Nexo.UI', UI)}),
}
TRANSITIVE_COMPRESSION_PATH = {
    'codec_checks': '../../../Nexo.Compression',
    'interop': '../../../../Nexo.Compression',
    'space': '../../../../Nexo.Compression',
    'imagebench': '../../../../Nexo.Compression',
    'flow': '../../../Nexo.Compression',
}


def require(condition: bool, detail: str) -> None:
    if not condition:
        raise ValueError(detail)


def validate(root: Path, profile: str) -> None:
    comp_version, comp_checksum = COMPRESSION[profile]
    codec_identity = ('0.3.0', CODECS[profile])
    for relative, (name, entry, direct) in PROJECTS.items():
        cwd = root / relative
        manifest = tomllib.loads((cwd / 'nexo.toml').read_text())
        want_manifest = {'package': {'name': name, 'version': '0.3.0', 'root': entry}}
        want_lock_packages = []
        want_direct = {}
        resolved = {}
        for dep, (path, identity) in direct.items():
            if identity is None:
                identity = codec_identity if dep == 'codecs' else (comp_version, comp_checksum)
            version, checksum = identity
            want_direct[dep] = {'path': path, 'version': version}
            resolved[dep] = {'name': dep, 'version': version, 'path': path,
                             'checksum': 'sha256:' + checksum}
        if name != 'codecs':
            resolved['compression'] = {
                'name': 'compression', 'version': comp_version,
                'path': TRANSITIVE_COMPRESSION_PATH[name],
                'checksum': 'sha256:' + comp_checksum,
            }
        for dep in sorted(resolved):
            item = resolved[dep]
            if dep == 'codecs':
                item = dict(item, dependencies=['compression', 'image'])
            want_lock_packages.append(item)
        if want_direct:
            want_manifest['dependencies'] = want_direct
        require(manifest == want_manifest, f'{relative}: nexo.toml differs from {profile}')
        lock = tomllib.loads((cwd / 'nexo.lock').read_text())
        require(lock == {'format': 1, 'package': want_lock_packages},
                f'{relative}: nexo.lock differs from {profile}')
        env = os.environ.copy()
        env['NEXO_CACHE'] = 'no'
        checked = subprocess.run(['nexo', 'lock', '--check'], cwd=cwd,
                                 text=True, capture_output=True, env=env)
        require(checked.returncode == 0,
                f'{relative}: physical nexo lock --check failed ({checked.returncode}): '
                f'{checked.stdout}{checked.stderr}')
        print(f'PASS {profile} {relative}', flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', choices=tuple(COMPRESSION), required=True)
    parser.add_argument('--root', type=Path, help='raíz Nexo.Image')
    args = parser.parse_args()
    root = args.root.resolve() if args.root else Path(__file__).resolve().parent.parent
    validate(root, args.profile)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, tomllib.TOMLDecodeError) as error:
        print(f'FAIL {error}', file=sys.stderr)
        raise SystemExit(1)
