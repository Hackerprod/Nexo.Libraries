"""Cotejar los registros conservados y los rechazos, sin ejecutar ningún hijo de la sonda."""
import gzip
import json
from pathlib import Path
import traceback

import resume_fileio as r

p, v = r.p, r.v
HERE = Path(__file__).resolve().parent
DATA = HERE / 'partial-c'
PRIMARY = HERE.parent / 'fileio' / 'results-c'


def rejects(action, line):
    try:
        action()
    except AssertionError as error:
        assert traceback.extract_tb(error.__traceback__)[-1].line == line
    else:
        raise ValueError('Se aceptó un registro incompleto')


def check():
    if not __debug__:
        raise ValueError('Se requieren aserciones')
    assert v.digest(HERE / 'io-resume-method.sha256') == 'b48357ec04e6340379bf71bb6a7d702859abf1494b9835db98f0c79abfb84e2f'
    assert v.digest(DATA / 'SHA256SUMS') == '587402d3839585a872a7b7bcca5d90beca4b6811d5e1578c1e8178a7d05316ca'
    assert (DATA / 'SHA256SUMS').read_text() == v.sums(DATA)
    setup = v.read(DATA / 'setup.json')
    assert setup == p.describe(PRIMARY, 'C', 4, False)
    root = PRIMARY / 'preparation'
    incidents = DATA / 'incidents'
    prior = incidents / '0113-1'
    assert {entry.name for entry in incidents.iterdir()} == {'0113-1', '0117-1', '0191-1'}
    for path in incidents.iterdir():
        assert (path / 'record.sha256').is_file()
        r.seal(path)
    assert v.read(DATA / 'resume.json') == dict(first=113, maximum=4,
        prior=v.digest(prior / 'record.sha256'), reader=v.digest(Path(r.__file__)),
        plan=v.digest(HERE / 'io-resume-plan.md'))
    assert (prior / 'observer.rc').read_text() == (DATA / 'observer.rc').read_text() == '1\n'
    sequence = list(p.sequence(False))
    assert len(sequence) == 1604
    original = r.initial(root, setup, prior, sequence, (prior / 'observer.log').read_text())
    saved = v.read(DATA / 'stopped.json')
    assert saved['index'] == 191 and len(saved['earlier']) == 11
    complete = []
    for i in range(9):
        name = f'batch-{i:03d}.json.gz'
        if i < 5:
            assert v.digest(DATA / name) == v.digest(prior / name)
        rows = json.loads(gzip.decompress((DATA / name).read_bytes()))
        assert len(rows) == 20
        complete.extend(rows)
    complete.extend(saved['earlier'])
    assert len(complete) == 191 and complete[:113] == original
    for entry, observation in zip(sequence, complete):
        p.examine(root, setup, entry, observation)
    retry = v.read(incidents / '0117-1/details.json')
    assert retry['missing'] == 'exit' and retry['partial']['pid'] != complete[117]['pid']
    r.check_missed(root, setup, sequence[117], retry)
    bad = v.read(incidents / '0191-1/details.json')
    terminal = (DATA / 'observer.txt').read_text()
    condition = "assert need - data['captures'].keys() == {missing}"
    assert condition in terminal and bad['code'] in terminal and bad['detail'] == saved['error']
    entry = sequence[191]
    assert bad['entry'] == list(entry) == [0, 'archivos.d.gzip.Z.dynamic.nexo.-', 'W', 'operation']
    assert bad['status'] == 0 and bad['stderr'] == '' and bad['error'] == 'AssertionError'
    assert bad['states'] == dict(large=105, release=1, exit=1)
    data = bad['partial']
    assert (data['parent'], data['pid']) == (533509, 533510)
    assert data['entry'] == bad['entry'] and set(data['captures']) == {'large'}
    role, _, source, fast = p.mode_info(root, entry)
    assert role == 'worker' and not fast and data['input'] == source
    assert (data['answer'], data['output']) == p.expected(*entry[1:], role)
    for missing in ['exit', 'release']:
        assert r.validate_failure(data['trace'], missing, data['parent'], data['pid']) == data['wait4']
    p.summarize(data, 'large', role)
    rejects(lambda: p.examine(root, setup, entry, data),
            "assert required <= data['captures'].keys() <= required | {'large'}")
    rejects(lambda: r.check_missed(root, setup, entry, bad), condition)
    rejects(lambda: p.verify(PRIMARY, DATA, 'C'), 'assert len(paths) == (len(entries) + 19) // 20')
    print('191 de 1604 observaciones completas. El índice 191 y su recuperación quedan rechazados.')


if __name__ == '__main__':
    check()
