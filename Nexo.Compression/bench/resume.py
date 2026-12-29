"""Ensayo destructivo solo en una copia temporal, sin afectar a las series."""

import argparse
import os
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

import run


def reject(fn, part):
    try:
        fn()
    except RuntimeError as exc:
        if part not in str(exc):
            raise
        return
    raise RuntimeError('Se aceptó una alteración', part)


def test(work):
    meta = run.read(work/'system.json')
    rows = run.read(work/'cases.json')
    cpu = meta['affinity']
    os.sched_setaffinity(0, {cpu})
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)
        for d in ('bin', 'sources', 'sink'):
            (dest/d).symlink_to(work/d, target_is_directory=True)
        for f in ('system.json', 'cases.json', 'corpus.json'):
            shutil.copy2(work/f, dest/f)
        samples = dest/'samples'
        samples.mkdir()
        (dest/'current').mkdir()
        phase = 'flujo4'
        path = samples/f'{phase}.tsv'
        sequence = run.schedule(rows, phase)[:6]
        identity = run.state_id(dest)
        real = run.trial

        def interrupt(*args):
            if args[1] == rows[sequence[3][3]]:
                raise RuntimeError('Simulacro')
            return real(*args)

        with patch.object(run, 'schedule', return_value=sequence):
            with patch.object(run, 'trial', side_effect=interrupt):
                reject(lambda: run.measure(dest, [phase], cpu), 'Simulacro')
            prefix = path.read_bytes()
            run.require(len(prefix.splitlines()) == 4, 'prefijo')
            with path.open('ab') as f:
                f.write(b'flujo4\t0\t3\t')
            run.measure(dest, [phase], cpu)
            data = path.read_bytes()
            run.require(data.startswith(prefix) and len(data.splitlines()) == 7, 'reanudación')
            run.measure(dest, [phase], cpu)
            run.require(data == path.read_bytes(), 'repetición inesperada')
        check = lambda: run.start_point(path, sequence, identity)
        run.require(len(check()) == 6, 'serie incompleta')
        reject(lambda: run.start_point(path, list(reversed(sequence)), identity), 'orden')
        reject(lambda: run.start_point(path, sequence, {'series': 'otra'}), 'huella')
        path.write_bytes(data.replace(b'\t0\t0\t', b'\t0\t9\t', 1))
        reject(check, 'huella')
        path.write_bytes(data)
        with (dest/'cases.json').open('a') as f:
            f.write(' ')
        reject(lambda: run.check_state(dest, rows, cpu), 'otras fuentes')
        meta['workers']['go-worker'] = '0' * 64
        run.put(dest/'system.json', meta)
        reject(lambda: run.check_state(dest, rows, cpu), 'workers')
        print('Reanudación y rechazo de cambios verificados')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('work', type=Path)
    test(parser.parse_args().work.resolve())
