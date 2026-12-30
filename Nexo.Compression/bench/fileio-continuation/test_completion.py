"""Pruebas en copias reselladas de C. No ejecutar acquire ni un hijo de la sonda."""
from argparse import ArgumentParser
from copy import deepcopy
import gzip
from pathlib import Path
import re
import shutil
import tempfile
from types import SimpleNamespace

from attempt_proof import EMPTY, PHASE_LINES, assertion_line, encode, exact, p, seal, v
from baseline_completion import SOURCE, start
from continue_memory import Journal, returned_locals
from verify_completion import compare_block, events, history, trial

REJECTED = []


def rejected(label, action):
    before = len(REJECTED)
    try:
        action()
    except (AssertionError, KeyError, TypeError, ValueError):
        REJECTED.append(label)
    assert len(REJECTED) == before + 1, label
    print('rechazo', label)


def feed(records):
    """Cambiar el contenido antes de volver a escribir cada enlace y la suma exterior."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        log = Journal(root)
        for item in records:
            log.add(item, sync=False)
        (root / 'SHA256SUMS').write_text(v.sums(root))
        with gzip.open(log.path, 'rb') as source:
            decoded = list(events(source))
        exact(decoded, records)
        assert (root / 'SHA256SUMS').read_text() == v.sums(root)
    return iter(decoded)


def return_check():
    def stand_in():
        reply, error, proc, states = 'resultado', '', SimpleNamespace(returncode=0), {'exit': 1}
        return 23

    with returned_locals(stand_in) as seen:
        assert stand_in() == 23
    assert seen['reply'] == 'resultado' and seen['error'] == ''
    assert seen['proc'].returncode == 0 and seen['states'] == {'exit': 1}
    print('Lectura local de retorno sin sondeo')


def prior_events(base):
    return ([dict(kind='header', data=base.header)] +
            [dict(kind='archive', data=item) for item in base.prior] +
            [dict(kind='boundary', index=191, ordinal=2, prefix=[seal(x) for x in base.previous[180:]])])


def prior_check(base):
    original = prior_events(base)

    def run(records):
        reader = feed(records)
        result = history(reader, base)
        assert next(reader, None) is None
        return result

    baseline = run(original)
    for index in (113, 117, 191):
        altered = deepcopy(original)
        position, = (i for i, row in enumerate(altered)
                     if row['kind'] == 'archive' and row['data']['index'] == index and row['data']['ordinal'] == 1)
        del altered[position]
        rejected('omisión del incidente ' + str(index), lambda: run(altered))
    for name, locate, key, value in [
            ('reinicio de 113', 113, 'ordinal', 1), ('salto de ordinal', 117, 'ordinal', 3),
            ('sustitución del éxito 190', 190, 'record', seal(base.previous[189]))]:
        altered = deepcopy(original)
        row, = (r['data'] for r in altered if r['kind'] == 'archive'
                and r['data']['index'] == locate and r['data']['kind'] == 'accepted')
        row[key] = value
        rejected(name, lambda: run(altered))
    altered = deepcopy(original)
    altered[-1]['prefix'].pop()
    rejected('prefijo abierto incompleto', lambda: run(altered))
    exact(run(original), baseline)
    print('194 intentos históricos y once registros abiertos restaurados')


def block_check(base):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        block = root / 'batch-000.json.gz'
        original = (SOURCE / block.name).read_bytes()
        block.write_bytes(original)
        expected = base.previous[:20]
        compare_block(root, 0, expected)
        altered = deepcopy(expected)
        altered[0]['temporary'] += 1
        p.examine(base.root, base.setup, base.jobs[0], altered[0])
        block.write_bytes(gzip.compress(encode(altered), mtime=0))
        (root / 'SHA256SUMS').write_text(v.sums(root))
        rejected('cambio de una observación aun siendo válida', lambda: compare_block(root, 0, expected))
        block.write_bytes(original)
        (root / 'SHA256SUMS').write_text(v.sums(root))
        compare_block(root, 0, expected)


def historical(index):
    info = v.read(SOURCE / 'incidents' / f'{index:04d}-1' / 'details.json')
    data = info['partial']
    error = {key: info[key] for key in ('source', 'code', 'missing', 'error', 'detail')}
    error.update(frame='acquire', line=PHASE_LINES[error['missing']])
    return dict(record=data, tracer=data['identity']['launcher']['status']['PPid'],
                private=info['private'], status=info['status'], stderr=info['stderr'],
                states=info['states'], error=error, input=data['input'], output=data['output'],
                part=False, active=True)


def fixture(base, index):
    """Envoltura sintética. No existen canales privados para estos éxitos anteriores."""
    record = deepcopy(base.previous[index])
    role = p.mode_info(base.root, base.jobs[index])[0]
    return dict(record=record, tracer=record['identity']['launcher']['status']['PPid'],
                private=dict(stdout=v.sha(b'fixture-stdout'), stderr=EMPTY, trace=v.sha(b'fixture-trace')),
                status=0, stderr='', states={name: 1 for name in record['captures']}, error=None,
                input=record['input'], output=record['output'], part=False,
                active=base.jobs[index][3] == 'operation' if role == 'worker' else None)


def detail(base, index, body, missing):
    data = body['record']
    role, args, _, _ = p.mode_info(base.root, base.jobs[index])
    args6 = [] if missing == 'release' else [args[:6]]
    message = (role, base.jobs[index][3], *args6, sorted(data['captures']), body['states'], data['trace'][-650:])
    body['error'] = dict(source='resident_io.py', frame='acquire', line=PHASE_LINES[missing],
                         code=assertion_line(missing), missing=missing, error='AssertionError', detail=str(message))


def sample(base, index, ordinal, body, missing):
    prefix = [seal(x) for x in base.previous[index // 20 * 20:index]]
    head = dict(kind='start', index=index, ordinal=ordinal, entry=base.jobs[index],
                input=p.mode_info(base.root, base.jobs[index])[2], prefix=prefix)
    end = (dict(kind='retry', missing=missing, prefix=prefix) if missing else
           dict(kind='accept', prefix=prefix + [seal(body['record'])]))
    return [head, dict(kind='result', data=body), end]


def replay(base, index, ordinal, records, private=None):
    prefix = [seal(x) for x in base.previous[index // 20 * 20:index]]
    reader = feed(records)
    data = trial(reader, base, index, ordinal, prefix, private)
    assert next(reader, None) is None
    return data


def order_check(base):
    body = historical(191)
    absent = ['exit', 'release']
    good = sample(base, 191, 2, body, absent)
    assert replay(base, 191, 2, good) is None
    for attempted in (1, 3, 5):
        wrong = sample(base, 191, attempted, body, absent)
        rejected('ordinal inesperado ' + str(attempted), lambda: replay(base, 191, 2, wrong))
    wrong = sample(base, 191, 4, body, absent)
    rejected('autorizar otro intento tras el cuarto incompleto', lambda: replay(base, 191, 4, wrong))
    wrong = sample(base, 191, 5, body, absent)
    rejected('admitir el quinto aun con ordinal declarado', lambda: replay(base, 191, 5, wrong))
    rejected('lanzamiento sin resultado', lambda: replay(base, 191, 2, good[:1]))
    rejected('resultado sin decisión', lambda: replay(base, 191, 2, good[:2]))
    wrong = deepcopy(good)
    wrong[-1]['missing'] = ['exit']
    rejected('omitir una de las dos ausencias', lambda: replay(base, 191, 2, wrong))
    wrong = deepcopy(good)
    wrong[0]['prefix'].reverse()
    rejected('prefijo abierto de otro orden', lambda: replay(base, 191, 2, wrong))
    assert replay(base, 191, 2, good) is None


def proof_check(base, private):
    for i, missing in [(117, ['exit']), (191, ['exit', 'release'])]:
        rows = sample(base, i, 1, historical(i), missing)
        assert replay(base, i, 1, rows, private) is None
    body = historical(191)

    def execute(record):
        return replay(base, 191, 1, sample(base, 191, 1, record, ['exit', 'release']))

    for name, path, value in [
            ('retirar identidad', ['record', 'identity'], None),
            ('retirar identidad del padre', ['record', 'identity', 'launcher'], {}),
            ('mezclar hijo de otro intento', ['record', 'captures', 'large', 'tid'], 532398),
            ('TGID distinto', ['record', 'identity', 'child', 'status', 'Tgid'], 533511),
            ('trazador equivocado', ['tracer'], 1),
            ('respuesta alterada', ['record', 'answer'], '1 1051 1048576 2166136261 3 0 0 0'),
            ('resultado equivocado', ['output'], None), ('retorno de error', ['status'], 1),
            ('error estándar', ['stderr'], 'error'), ('temporal activo', ['part'], True),
            ('objetivo de reposo', ['active'], False), ('marco ajeno', ['error', 'frame'], 'obtain'),
            ('línea ajena', ['error', 'line'], 223), ('máximo distinto', ['record', 'wait4'], 1045),
            ('quitar contador de sondeo', ['states', 'large'], 0)]:
        altered = deepcopy(body)
        pointer = altered
        for key in path[:-1]:
            pointer = pointer[key]
        pointer[path[-1]] = value
        rejected(name, lambda: execute(altered))
    for name, pattern, replacement in [
            ('sin prueba de salida', r'^533510 exit_group.*\n', ''),
            ('sin prueba de devolución', r'^533511 madvise.*\n', ''),
            ('retardo ausente', r'(533511 madvise.*) \(DELAYED\)', r'\1'),
            ('otro hilo devuelve la pila', r'^533511 madvise', '533512 madvise'),
            ('devolución demasiado corta', r'268414976, MADV_DONTNEED', '4096, MADV_DONTNEED'),
            ('sin retorno de espera', r'^533509 <.*wait4 resumed>.*\n', '')]:
        altered = deepcopy(body)
        trace, n = re.subn(pattern, replacement, altered['record']['trace'], flags=re.M)
        assert n == 1
        altered['record']['trace'] = trace
        detail(base, 191, altered, 'exit')
        rejected(name, lambda: execute(altered))
    altered = deepcopy(body)
    detail(base, 191, altered, 'release')
    rejected('aserción que no es la primera ausencia', lambda: execute(altered))
    assert execute(body) is None
    print('Ambas ausencias de 191 comprobadas en la copia restaurada')


def special_cases(base):
    empty = fixture(base, 0)
    empty['record']['captures'].clear()
    detail(base, 0, empty, 'exit')
    sample_empty = sample(base, 0, 1, empty, ['exit'])
    assert replay(base, 0, 1, sample_empty) is None
    wrong = deepcopy(sample_empty)
    wrong[1]['data']['record']['identity'] = None
    rejected('vacío sin instantánea ni identidad', lambda: replay(base, 0, 1, wrong))
    fast = historical(117)
    del fast['record']['captures']['index']
    detail(base, 117, fast, 'exit')
    fast_sample = sample(base, 117, 1, fast, ['exit', 'index'])
    assert replay(base, 117, 1, fast_sample) is None
    altered = deepcopy(fast)
    trace, n = re.subn(r'munmap\(0x[0-9a-f]+, 528384', 'munmap(0x1000, 528384', altered['record']['trace'])
    assert n == 1
    altered['record']['trace'] = trace
    detail(base, 117, altered, 'exit')
    wrong = sample(base, 117, 1, altered, ['exit', 'index'])
    rejected('dirección de índice distinta', lambda: replay(base, 117, 1, wrong))
    original = fixture(base, 117)
    original['record']['captures'].pop('large', None)
    ok = sample(base, 117, 2, original, [])
    exact(replay(base, 117, 2, ok), original['record'])
    wrong = deepcopy(ok)
    wrong[-1]['kind'] = 'retry'
    rejected('repetición tras éxito sin large', lambda: replay(base, 117, 2, wrong))
    wrong = deepcopy(ok)
    wrong[1]['data']['record']['captures']['exit']['tid'] = 533510
    wrong[-1]['prefix'][-1] = seal(wrong[1]['data']['record'])
    rejected('fusionar salida de otro hijo', lambda: replay(base, 117, 2, wrong))
    exact(replay(base, 117, 2, ok), original['record'])
    print('Restaurados vacío, índice y éxito sin fase opcional')


def private_check(base, original):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        location = root / '0191-1'
        shutil.copytree(original / location.name, location)
        stdout = location / 'stdout'
        before = stdout.read_bytes()
        first = historical(191)

        def run_mutation():
            case = deepcopy(first)
            case['private'] = p.tree(location)
            records = sample(base, 191, 1, case, ['exit', 'release'])
            return replay(base, 191, 1, records, root)

        assert run_mutation() is None
        stdout.write_bytes(b'0 ' + before.split(maxsplit=1)[1])
        rejected('intervalo de control en operación', run_mutation)
        words = before.split()
        words[1] = b'2'
        stdout.write_bytes(b' '.join(words) + b'\n')
        rejected('más de una operación', run_mutation)
        stdout.write_bytes(before)
        assert run_mutation() is None
    print('Canal original restaurado y verificado')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--private', type=Path, help='carpeta original memory-private de C, solo lectura')
    parser.add_argument('--method')
    options = parser.parse_args()
    return_check()
    origin = start(options.folder.resolve(strict=True), 'C', 4, options.method, raw=options.private)
    prior_check(origin)
    block_check(origin)
    order_check(origin)
    proof_check(origin, options.private)
    special_cases(origin)
    if options.private:
        private_check(origin, options.private)
    print('Alteraciones rechazadas', len(REJECTED))
