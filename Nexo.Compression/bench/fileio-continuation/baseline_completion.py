"""Fijar el origen de la sonda sin alterar sus instrumentos ni las pruebas anteriores."""
from dataclasses import dataclass
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from attempt_proof import ROOT, OLD, bank, exact, incident, old, p, seal, v
import common

BANK = '224152b1da6dc2f79bd90c04b5f13ecb79a2052d'
RESULT = 'dc67178913aa3ad962fd4f3988de6bd37b0e4f96'
HISTORY = 'd245b68bafe26686ba888e932618b44c91d0065b'
RULE = '3ba4965b782fc5879bb2c307487c284f3560e27f'
REVIEW = '717353bd9dd6be1fa3c360cde1f46c0ea3c7cb0c'
PARTIAL = '587402d3839585a872a7b7bcca5d90beca4b6811d5e1578c1e8178a7d05316ca'
PLAN = 'b48357ec04e6340379bf71bb6a7d702859abf1494b9835db98f0c79abfb84e2f'
FIRST = '6f819e1d52908ed72e2d2dee24ed1a07c5db5f107949455a06ec180f2c2c5a47'
SOURCE = OLD / 'partial-c'
HERE = Path(__file__).resolve().parent
METHOD = ('README.md', 'attempt_proof.py', 'baseline_completion.py', 'continue_memory.py',
          'verify_completion.py', 'test_completion.py')


@dataclass(frozen=True)
class Baseline:
    owner: str
    folder: Path
    setup: dict
    jobs: list
    previous: list
    prior: list
    header: dict

    @property
    def root(self):
        return self.folder / 'preparation'


def git_file(revision, name):
    current = ROOT / name
    assert not current.is_symlink() and current.is_file() and current.read_bytes() == v.show(revision, name)


def frozen(method):
    assert common.git('rev-parse', REVIEW + '^') == RULE
    assert common.git('rev-parse', RULE + '^') == HISTORY
    git_file(RULE, 'docs/precision-recuperacion-memoria.md')
    git_file(REVIEW, 'docs/validacion-precision-recuperacion-memoria.md')
    git_file(HISTORY, 'bench/fileio-recovery/resume_fileio.py')
    assert v.digest(ROOT / 'docs/precision-recuperacion-memoria.md') == (
        'f7e92133d096baa372b6008e3b1509562dbf84175d205cff9c9bd13f90d438de')
    if method is not None:
        assert HERE == ROOT / 'bench/fileio-continuation'
        assert re.fullmatch('[0-9a-f]{40}', method)
        assert common.git('merge-base', REVIEW, method) == REVIEW
        for filename in METHOD:
            git_file(method, str((HERE / filename).relative_to(ROOT)))
    return {filename: v.digest(HERE / filename) for filename in METHOD}


def copy_check():
    """Reproducir los tres rechazos históricos con los archivos de Git en una copia."""
    names = common.git('ls-tree', '-r', '--full-name', '--name-only', HISTORY, '--', 'bench/fileio-recovery').splitlines()
    prefix = ROOT.name + '/bench/fileio-recovery/'
    expected = {name.removeprefix(prefix) for name in names}
    assert len(expected) == 35 and expected == set(p.tree(OLD))
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / 'bench'
        copy = path / OLD.name
        shutil.copytree(OLD, copy, symlinks=True)
        for relative in expected:
            assert not (copy / relative).is_symlink()
            assert (copy / relative).read_bytes() == v.show(HISTORY, 'bench/fileio-recovery/' + relative)
        assert v.digest(copy / 'partial-c/SHA256SUMS') == PARTIAL
        assert v.digest(copy / 'io-resume-method.sha256') == PLAN
        (path / 'fileio').symlink_to(ROOT / 'bench/fileio', target_is_directory=True)
        for directory, manifest in [(copy, 'io-resume-method.sha256'), (copy / 'partial-c', 'SHA256SUMS')]:
            subprocess.run(['sha256sum', '--check', '--quiet', manifest], check=True, cwd=directory)
        subprocess.run([sys.executable, '-B', str(copy / 'check_partial.py')], check=True, cwd=ROOT)
        assert p.tree(copy) == p.tree(OLD)


def archive(root, setup, jobs, raw):
    """Solo para C. Ningún registro de aquí se incorpora al diagnóstico de D."""
    copy_check()
    exact(v.read(SOURCE / 'setup.json'), setup)
    assert v.digest(SOURCE / 'SHA256SUMS') == PARTIAL
    assert (SOURCE / 'SHA256SUMS').read_text() == v.sums(SOURCE)
    prior = SOURCE / 'incidents/0113-1'
    original = old.initial(root, setup, prior, jobs, (prior / 'observer.log').read_text())
    first_trace = (prior / 'incident.trace').read_text()
    assert old.validate_failure(first_trace, 'release', 529437, 529442) > 0
    assert '529449 madvise(' in p.complete(first_trace)
    saved = v.read(SOURCE / 'stopped.json')
    complete = []
    for index in range(9):
        data = json.loads(gzip.decompress((SOURCE / f'batch-{index:03d}.json.gz').read_bytes()))
        assert len(data) == 20
        complete.extend(data)
    assert len(saved['earlier']) == 11
    complete.extend(saved['earlier'])
    exact(complete[:113], original)
    assert len(complete) == saved['index'] == 191
    for i, data in enumerate(complete):
        p.examine(root, setup, jobs[i], data)
    if raw is not None:
        assert (raw / 'stopped.json').read_bytes() == (SOURCE / 'stopped.json').read_bytes()
        assert (raw / '0191-1/trace').read_bytes() == (raw / 'stopped.trace').read_bytes()
    for i, absent in [(117, ['exit']), (191, ['exit', 'release'])]:
        name = f'{i:04d}-1'
        path = SOURCE / 'incidents' / name / 'details.json'
        info = v.read(path)
        exact(incident(root, setup, jobs[i], info, raw / name if raw else None), absent)
        row = info['partial']
        if i == 117:
            assert row['pid'] == 532393 and row['pid'] != complete[117]['pid']
            continue
        assert v.digest(path) == FIRST and saved['error'] == info['detail']
        assert (row['parent'], row['pid'], row['wait4']) == (533509, 533510, 1044)
        assert info['states'] == dict(large=105, release=1, exit=1)
        assert row['answer'] == '1 1051 1048576 2166136261 2 0 0 0'
        assert row['output'] == '30e14955ebf1352266dc2ff8067e68104607e750abb9d3b36582b8af909fcb58'
        assert set(row['captures']) == {'large'}
        large = row['captures']['large']
        assert large['tid'] == 533511 and int(large['syscall'][2], 16) == 50331648
        trace = p.complete(row['trace'])
        first = re.search(r'^533511 munmap\((0x[0-9a-f]+), (\d+)\)\s+= 0 \(DELAYED\)$', trace, re.M)
        assert first[1] == large['syscall'][1] and int(first[2]) == 50331648
        assert re.search(r'^533511 madvise\(0x[0-9a-f]+, 268414976, MADV_DONTNEED\)'
                         r'\s+= 0 \(DELAYED\)$', trace, re.M)
    # Son referencias de contenido, no reconstrucciones de lanzamientos o de canales perdidos.
    attempts = []
    for i, entry in enumerate(jobs[:192]):
        if i in (113, 117, 191):
            stamp = SOURCE / 'incidents' / f'{i:04d}-1' / 'record.sha256'
            attempts.append(dict(index=i, ordinal=1, entry=list(entry), kind='interrupted', record=v.digest(stamp)))
        if i < 191:
            attempts.append(dict(index=i, ordinal=2 if i in (113, 117) else 1,
                                 entry=list(entry), kind='accepted', record=seal(complete[i])))
    assert len(attempts) == 194
    return complete, attempts


def live(work, owner, cpu, setup, report):
    assert os.sched_getaffinity(0) == {cpu}
    exact(common.system(cpu), dict(report['machine'], affinity=cpu))
    assert p.ENV == dict(PATH='/usr/bin:/bin', LC_ALL='C', TZ='UTC') == setup['environment']
    root = work / 'evidence/preparation'
    assert p.tree(work / 'assets/sources') == v.read(root / 'sources.json')
    for product in p.c.PRODUCTS:
        side = work / product / 'B'
        prepared = root / product / 'report/B'
        assert (work / product / 'assets/sources').resolve() == work / 'assets/sources'
        assert p.tree(side / ROOT.name) == p.c.inventory(product) == v.read(prepared / 'sources.json')
        assert v.digest(work / product / 'report/B/io.json') == v.digest(prepared / 'io.json')
        if product != 'G':
            assert p.tree(side / 'sink') == v.read(prepared / 'sink.json')
        for name, value in setup['programs'][product].items():
            assert v.digest(side / name) == value
    p.checks.material()


def start(folder, owner, cpu, method=None, work=None, raw=None):
    assert owner in ('C', 'D') and type(cpu) is int and cpu >= 0
    files = frozen(method)
    assert Path(p.acquire.__code__.co_filename).resolve() == ROOT / 'bench/fileio/resident_io.py'
    report = bank.identity(folder, owner, False)
    jobs = list(p.sequence(False))
    assert len(jobs) == 1604 and sum(x[3] == 'empty' for x in jobs) == 40
    setup = p.describe(folder, owner, cpu, False)
    if work is not None:
        assert folder == work / 'evidence'
        assert raw == (work / 'memory-private' if owner == 'C' else None)
        live(work, owner, cpu, setup, report)
    if owner == 'C':
        assert cpu == 4 and report['bank'] == BANK and report['machine']['affinity'] == 0
        reference = v.show(RESULT, 'bench/fileio/results-c/SHA256SUMS')
        assert reference == (folder / 'SHA256SUMS').read_bytes()
        previous, prior = archive(folder / 'preparation', setup, jobs, raw)
    else:
        assert raw is None
        previous, prior = [], []
    header = dict(owner=owner, cpu=cpu, primary=setup['primary'], preparation=report['preparation'],
                  baseline=HISTORY if owner == 'C' else None, partial=PARTIAL if owner == 'C' else None,
                  rule=RULE, review=REVIEW, method=method, files=files,
                  setup=seal(setup), sequence=seal(jobs), attempts=len(prior), accepted=len(previous))
    return Baseline(owner, folder, setup, jobs, previous, prior, header)
