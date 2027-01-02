"""Puerta aislada para negativos del grafo congelado de la pareja."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from origin import BINARIES, INITIAL, PRODUCT, TARGET, TREES, digest, inventory, line, read, require, signature, write


def run(source, output):
    require(__debug__, 'Se requieren aserciones activas, no usar Python -O/-OO')
    source = source.resolve()
    output.mkdir(parents=True, exist_ok=False)
    expected = {
        'Nexo.Image': '2b8cb28a79a135f9fcd0df14cec7bd1e9fdb7814',
        'Nexo.UI': '2abcbf9a1dc0f6e2fbbe4b93dfea0cd6ed06e048',
        'Nexo.Compression': 'ccfea930d10c9d0f1ac21b13c909d3853d2548ec',
    }
    require(TREES == expected, 'Pins de entrada')
    manifest = read(source.parent/'sources.json')
    require(manifest['commit'] == PRODUCT and manifest['trees'] == expected and
            inventory(source) == manifest['files'] and signature(manifest['files']) == manifest['sha256'],
            'Inventario exacto de los tres árboles exportados')
    binary = Path(shutil.which('nexo')).resolve()
    version_info = json.loads(subprocess.check_output([binary, 'version', '--json'], text=True))
    revision = version_info['revision']
    expected_version = '0.9.0' if revision == INITIAL else '0.10.0' if revision == TARGET else None
    require(expected_version is not None and version_info ==
            dict(version=expected_version, revision=revision, dirty=False) and
            digest(binary) == BINARIES[revision], 'Binario, revisión y versión del perfil')
    configured = os.environ.get('NEXO_STABLE_REV')
    require(not configured or configured == revision, 'NEXO_STABLE_REV no coincide con el binario')
    script = source/'Nexo.Image/codecs/tests/negative.py'
    original = script.read_text()
    require(original.count("assert 'NX-E0002' in error") == 1, 'Ancla del negativo de lock')
    if revision == TARGET:
        adapted = original.replace("assert 'NX-E0002' in error", "assert 'NX-E1311' in error")
        lock_diagnostic = dict(base='NX-E0002', target='NX-E1311',
                               target_reason='lock not authored by Nexo or changed')
    else:
        adapted = original
        lock_diagnostic = dict(base='NX-E0002', target=None)
    namespace = {'__file__': str(script), '__name__': 'negative_66_snapshot'}
    exec(compile(adapted, str(script), 'exec'), namespace)
    calls = []

    def clean(value):
        return value.replace(str(output), '<evidencia>').replace(str(source), '<fuente>') if isinstance(value, str) else value

    def capture(folder, *args, fails=False, timeout=150):
        command = ['nexo', *args]
        proc = subprocess.run(command, cwd=folder, text=True, capture_output=True, timeout=timeout)
        expected_failure = proc.returncode != 0 and proc.returncode >= 0
        record = dict(cwd='<copia>', command=list(args), returncode=proc.returncode,
                      expected_failure=fails, stdout=clean(proc.stdout), stderr=clean(proc.stderr))
        calls.append(record)
        require(expected_failure == fails and proc.returncode >= 0,
                ('Estado inesperado del negativo', record))
        return proc.stdout+proc.stderr if fails else proc.stdout

    namespace['call'] = capture
    with tempfile.TemporaryDirectory(dir=output) as temp:
        base = namespace['copy_sources'](Path(temp))
        namespace['compile_cases'](base/'codecs/tests/external')
        namespace['package_cases'](base)
        result = dict(product=PRODUCT, roots=expected, compiler=dict(version=version_info,
                      sha256=digest(binary)), source=manifest['sha256'], negative_source_sha256=digest(script),
                      lock_diagnostic=lock_diagnostic,
                      checks=['consumer API and private import negatives', 'lock schema negatives',
                              'changed transitive source under same version',
                              'missing Compression while isolated Image consumer remains runnable'],
                      calls=calls)
        write(output/'negative-pair.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.output), ensure_ascii=False, sort_keys=True))
