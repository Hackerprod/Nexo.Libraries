"""Preparar o completar una sola vez la observación funcional, fuera del reloj del banco."""
from argparse import ArgumentParser
from contextlib import contextmanager
import gc
import gzip
import linecache
import os
from pathlib import Path
import shutil
import sys
import tempfile
import traceback

from attempt_proof import PHASE_LINES, assess, encode, p, seal, v
from baseline_completion import SOURCE, start


class Journal:
    """Un miembro gzip autónomo por suceso. El fichero debe ser nuevo."""

    def __init__(self, folder):
        self.folder = folder
        self.previous = None
        self.path = folder / 'events.jsonl.gz'
        self.path.touch(exist_ok=False)
        directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)

    def add(self, event, sync=True):
        body = dict(previous=self.previous, event=event)
        fingerprint = seal(body)
        member = gzip.compress(encode(dict(body, sha256=fingerprint)) + b'\n', mtime=0)
        with self.path.open('ab', buffering=0) as stream:
            written = stream.write(member)
            if written != len(member):
                raise OSError('Escritura incompleta del registro')
            if sync:
                os.fsync(stream.fileno())
        self.previous = fingerprint


@contextmanager
def returned_locals(function):
    """Leer solo al retorno de la función, tras communicate. No instrumentar el bucle de sondeo."""
    monitor = sys.monitoring
    tool = monitor.PROFILER_ID
    assert monitor.get_tool(tool) is None
    code = function.__code__
    saved = {}

    def read_return(called, offset, value):
        frame = sys._getframe(1)
        assert frame.f_code is called is code and not saved
        local = frame.f_locals
        for name in ('reply', 'error', 'proc', 'states'):
            saved[name] = local[name]

    monitor.use_tool_id(tool, 'compression-observation')
    try:
        monitor.register_callback(tool, monitor.events.PY_RETURN, read_return)
        monitor.set_local_events(tool, code, monitor.events.PY_RETURN)
        yield saved
    finally:
        monitor.set_local_events(tool, code, 0)
        monitor.register_callback(tool, monitor.events.PY_RETURN, None)
        monitor.free_tool_id(tool)


def channels(here, raw, local, exc=None):
    for label, name in [('stdout', 'reply'), ('stderr', 'error')]:
        if name in local:
            (raw / label).write_bytes(local[name].encode())
        elif isinstance(getattr(exc, label, None), bytes):
            (raw / label).write_bytes(getattr(exc, label))
    if (here / 'trace').exists():
        shutil.copyfile(here / 'trace', raw / 'trace')


def observed_file(path):
    if not os.path.lexists(path):
        return None
    assert path.is_file() and not path.is_symlink()
    return v.digest(path)


def interrupted(exc, here, raw, entry, source):
    frame = exc.__traceback__
    last = frame
    observed = None
    while frame:
        if frame.tb_frame.f_code is p.acquire.__code__:
            observed = frame
        last, frame = frame, frame.tb_next
    if observed is None:
        channels(here, raw, {})
        raise exc
    local = observed.tb_frame.f_locals
    channels(here, raw, local, exc)
    if (type(exc) is not AssertionError or last is not observed or observed.tb_lineno not in PHASE_LINES.values()
            or not local.get('ids') or 'pid' not in local or 'parent' not in local):
        # No interpretar otro fallo como una ausencia. Guardar lo que se alcanzó a leer.
        fields = ('pid', 'parent', 'identity', 'temporary', 'captures', 'states', 'peak', 'cleaned', 'word')
        partial = {k: local[k] for k in fields if k in local}
        partial['status'] = getattr(local.get('proc'), 'returncode', None)
        partial['line'] = observed.tb_lineno
        p.dump(raw / 'partial.json', partial)
        raise exc
    line = observed.tb_lineno
    code = observed.tb_frame.f_code
    phase, = (name for name, where in PHASE_LINES.items() if where == line)
    error = dict(source=Path(code.co_filename).name, frame=code.co_name, line=line,
                 code=linecache.getline(code.co_filename, line).strip(), error=type(exc).__name__,
                 missing=phase, detail=str(exc))
    data = dict(entry=list(entry), input=source, pid=int(local['pid']), parent=int(local['parent']),
                identity=local['identity'], temporary=local['temporary'], captures=local['captures'],
                trace=local['cleaned'], answer=' '.join(local['word']), wait4=local['peak'],
                output=observed_file(here / 'output'))
    return local, data, error


def obtain(here, raw, binaries, entry, role, args, source, fast):
    mode = entry[3]
    with returned_locals(p.acquire) as final:
        try:
            gc.disable()
            try:
                data = p.acquire(here, binaries, args, role, mode, fast)
            finally:
                gc.enable()
        except BaseException as exc:
            local, data, error = interrupted(exc, here, raw, entry, source)
        else:
            data.update(entry=list(entry), input=source)
            local, error = final, None
            channels(here, raw, local)
    proc = local['proc']
    return dict(record=data, status=proc.returncode, tracer=proc.pid, private=p.tree(raw),
                stderr=local['error'], states=dict(local['states']), error=error,
                input=observed_file(here / 'input'), output=observed_file(here / 'output'),
                part=os.path.lexists(here / 'output.part'),
                active=(int(local['reply'].split()[0]) > 0 if role == 'worker' else None))


def reserve(work, side, here, entry, source):
    if source is not None:
        key = entry[1]
        src = p.measure.source(work, side, key, p.c.selection()[key])
        assert v.digest(src) == source
        os.link(src, here / 'input')
    assert set(here.iterdir()) == ({here / 'input'} if source is not None else set())


def attempt(base, work, journal, private, group, index, ordinal):
    assert 1 <= ordinal <= 4
    assert os.sched_getaffinity(0) == {base.setup['cpu']}
    entry = base.jobs[index]
    role, args, source, fast = p.mode_info(base.root, entry)
    product = entry[2]
    side = work / product / 'B'
    binaries = [side / 'bin/launch', side / 'bin' / p.PROGRAMS[role]]
    for binary in binaries:
        assert v.digest(binary) == base.setup['programs'][product]['bin/' + binary.name]
    raw = private / f'{index:04d}-{ordinal}'
    raw.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=side) as scratch:
        here = Path(scratch)
        reserve(work, side, here, entry, source)
        # Un fallo a partir de este instante consume el ordinal, aunque no conste el final.
        journal.add(dict(kind='start', index=index, ordinal=ordinal, entry=list(entry), input=source,
                         prefix=[seal(value) for value in group]))
        try:
            result = obtain(here, raw, binaries, entry, role, args, source, fast)
            journal.add(dict(kind='result', data=result))
            missing = assess(base.root, base.setup, entry, result, raw)
            if missing:
                if ordinal >= 4:
                    raise RuntimeError('Cuarto intento incompleto')
                journal.add(dict(kind='retry', missing=missing, prefix=[seal(value) for value in group]))
                print('Interrupción recuperable', index, ordinal, entry, missing, flush=True)
                return None
            group.append(result['record'])
            journal.add(dict(kind='accept', prefix=[seal(value) for value in group]))
            return result['record']
        except BaseException as exc:
            # El archivo completo de un fallo no interpretable permanece privado y nunca se reutiliza.
            (raw / 'exception.txt').write_text(traceback.format_exc())
            shutil.copytree(here, raw / 'directory', symlinks=True)
            journal.add(dict(kind='stop', index=index, ordinal=ordinal, cause=type(exc).__name__,
                             private=p.tree(raw), prefix=[seal(value) for value in group]))
            raise


def collect(base, work):
    assert base.header['method'] is not None
    out = work / 'continuation'
    out.mkdir(mode=0o700)
    matrix, recovery, private = (out / label for label in ('matrix', 'journal', 'private'))
    for folder in (matrix, recovery, private):
        folder.mkdir(mode=0o700)
    p.dump(matrix / 'setup.json', base.setup)
    journal = Journal(recovery)
    journal.add(dict(kind='header', data=base.header))
    for old in base.prior:
        journal.add(dict(kind='archive', data=old), sync=False)
    start_at = len(base.previous)
    first = 2 if base.owner == 'C' else 1
    assert (start_at, first) == ((191, 2) if base.owner == 'C' else (0, 1))
    for number in range(start_at // 20):
        filename = f'batch-{number:03d}.json.gz'
        shutil.copyfile(SOURCE / filename, matrix / filename)
        assert v.digest(SOURCE / filename) == v.digest(matrix / filename)
    group = base.previous[start_at // 20 * 20:]
    journal.add(dict(kind='boundary', index=start_at, ordinal=first, prefix=[seal(x) for x in group]))
    attempts = len(base.prior)
    gc.collect()
    for index in range(start_at, len(base.jobs)):
        for ordinal in range(first if index == start_at else 1, 5):
            attempts += 1
            if attempt(base, work, journal, private, group, index, ordinal) is not None:
                break
        else:
            raise AssertionError('Sin éxito dentro del cupo')
        if len(group) == 20 or index + 1 == len(base.jobs):
            path = matrix / f'batch-{index // 20:03d}.json.gz'
            with path.open('xb') as stream:
                stream.write(gzip.compress(encode(group), mtime=0))
            group.clear()
            print(index + 1, '/', len(base.jobs), 'observaciones, intentos', attempts, flush=True)
    assert not group and len(list(matrix.glob('batch-*.json.gz'))) == 81
    p.verify(base.folder, matrix, base.owner, write=True)
    p.verify(base.folder, matrix, base.owner)
    journal.add(dict(kind='closed', attempts=attempts, accepted=1604, matrix=v.digest(matrix / 'SHA256SUMS')))
    (recovery / 'SHA256SUMS').write_text(v.sums(recovery))
    print('Comprobar ahora el registro con el verificador independiente.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--owner', required=True, choices=('C', 'D'))
    parser.add_argument('--cpu', type=int, required=True)
    parser.add_argument('--method')
    parser.add_argument('--collect', action='store_true')
    options = parser.parse_args()
    if options.collect and not options.method:
        parser.error('Se necesita la revisión completa del método publicado.')
    directory = options.work.resolve(strict=True)
    initial = start(directory / 'evidence', options.owner, options.cpu, options.method,
                    directory, directory / 'memory-private' if options.owner == 'C' else None)
    print('Origen reconstruido', options.owner, len(initial.prior), 'intentos,',
          len(initial.previous), 'válidos, quedan', len(initial.jobs) - len(initial.previous), flush=True)
    if options.collect:
        collect(initial, directory)
