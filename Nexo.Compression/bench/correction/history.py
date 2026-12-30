"""Revalidar las tres campañas cerradas con sus propias herramientas."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import baseline as b
from common import digest, dump, extract, git, load
import functional

EXPECTED = {'migration': '6f3e678270fe6860e8dd876ffb66276d010e9a13d4080e79be966db820f3ae5c',
            'diagnostico': 'c16153cafe5dcb7ad70a9990c8d3461904ad6251e52b3168f733c7bdee3a20b1'}
BLOCKS = [['inicio.' + key, 'classic', side, 'checked', side]
          for key, side in [('D-create', 'A'), ('D-empty', 'B'), ('S-create', 'A'), ('S-create', 'B')]]


def verify(directory):
    report = load(directory / 'migration.json')
    assert report['commit'] == b.FIRST and report['manifests'] == EXPECTED
    assert report['verdict'] == load(b.ORIGIN / 'decision.json')
    assert report['verdict']['blocks'] == BLOCKS
    assert report['verdict']['bank'] == 'a82de5757f9f34ff0c2bda4d2373d3a22c5645d4'
    checks = report['checks']
    assert [c['status'] for c in checks] == [0, 0, 0, 1, 0, 0, 0, 0]
    assert '27 alteraciones rechazadas y copia restaurada' in checks[2]['stdout']
    assert json.loads(checks[3]['stdout']) == report['verdict']
    assert checks[3]['stderr'].strip() == 'FAIL por exceso de tiempo repetido'
    initial = load(directory / 'log.json')
    assert len(initial) == 7 and all(x['rc'] == 0 for x in initial)


def run(work):
    assert sys.version_info[:2] == (3, 12)
    holder = work / 'previous'
    target = work / 'history'
    functional.WORK = holder
    functional.OUTPUT = target
    functional.history(holder)
    path = extract(holder / 'migration', b.FIRST)
    env = dict(os.environ, GIT_DIR=git('rev-parse', '--absolute-git-dir'), GIT_WORK_TREE=str(path.parent))
    data = dict(commit=b.FIRST, manifests=EXPECTED, checks=[])
    for kind, expected in EXPECTED.items():
        folder = path / 'bench' / kind / 'results-c'
        assert digest(folder / 'SHA256SUMS') == expected
        p = subprocess.run(['sha256sum', '--check', '--quiet', 'SHA256SUMS'], cwd=folder,
                           capture_output=True, text=True, check=True, timeout=120)
        data['checks'].append(dict(command=p.args, status=p.returncode, cwd=kind, stdout=p.stdout, stderr=p.stderr))
    raw = 'bench/migration/results-c'
    verdict = load(path / raw / 'decision.json')
    assert verdict['blocks'] == BLOCKS
    data['verdict'] = verdict
    for cmd, code in [
        (['bench/test_verify_migration.py', raw, '--owner', 'C'], 0),
        (['bench/verify_migration.py', raw, '--owner', 'C'], 1),
        *[(['bench/diagnostico/' + tool + '.py', 'bench/diagnostico/results-c/' + name], 0)
          for tool, name in [('counts', 'counts'), ('pages', 'pages'), ('pages', 'flow'), ('layout', 'layout.json')]]
    ]:
        p = subprocess.run([sys.executable, '-B', *cmd], cwd=path, env=env, text=True,
                           capture_output=True, timeout=300)
        assert p.returncode == code, (cmd, p.returncode, p.stderr)
        data['checks'].append(dict(command=['python3', '-B', *cmd], status=p.returncode,
                                   stdout=p.stdout, stderr=p.stderr))
    dump(target / 'migration.json', data)
    verify(target)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    run(b.owned(p.parse_args().work))
