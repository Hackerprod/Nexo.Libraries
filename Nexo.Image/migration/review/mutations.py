"""Alteraciones con índices rehechos sobre copias temporales de la réplica."""
from contextlib import redirect_stdout
from copy import deepcopy
import gzip
import io
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from replay import C, digest, line, require

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import audit


def full(folder, owner):
    with redirect_stdout(io.StringIO()):
        return audit.verify(folder, owner)


def rebuilt(folder, env, rows, controls):
    series = folder/'series'
    status = json.loads((series/'status.json').read_bytes())
    env['controls'] = digest(line(controls))
    status['series'] = digest(line(env))
    for item in status['attempts']:
        item['row']['series'] = status['series']
    raw = b''.join(line(dict(r, series=status['series'])) for r in rows)
    status['sha256'] = digest(raw)
    status['total'] = len(rows)
    (series/'rows.jsonl.gz').write_bytes(gzip.compress(raw, compresslevel=1, mtime=0))
    for field, value in [('status', status), ('controls', controls), ('environment', env)]:
        (series/(field+'.json')).write_bytes(line(value))


def reject(label, action):
    try:
        action()
    except (ValueError, TypeError, KeyError, IndexError) as error:
        print(label, 'rechazado', str(error)[:70])
    else:
        raise ValueError('Se aceptó '+label)


def test(replica):
    original = full(replica, 'D')
    prior = full(C, 'C')
    for index in (0, 1):
        audit.independent(prior[index], original[index])
        serial, controls, rows, status = prior[index]
        forged = deepcopy(serial)
        forged['owner'] = 'D'
        forged['id'] = original[index][0]['id']
        reused = (forged, controls, rows, status)
        reject('Observaciones de C como D', lambda: audit.independent(prior[index], reused))
        audit.independent(prior[index], original[index])
    env, controls, rows, status = original[1]
    with TemporaryDirectory() as tmp:
        path = shutil.copytree(replica, Path(tmp)/'copia')
        calendar = json.loads((path/'calendar.json').read_bytes())

        def check():
            audit.check_files(path, False)
            result = audit.verify_phase(path/'series', calendar['plan'], calendar, 'D', False)
            audit.independent(prior[1], result)
            return result

        def index():
            (path/'SHA256SUMS').write_text(audit.index(path))
            audit.check_files(path, False)
        check()
        for defect in ('clave', 'falta', 'duplicado', 'orden', 'reloj', 'binario', 'acuse',
                       'mezcla', 'páginas', 'capacidad', 'centinela', 'centinela 2n', 'plazo'):
            changed = list(rows)
            row = changed[0] = deepcopy(rows[0])
            control = deepcopy(controls)
            if defect == 'clave':
                row['key'] = 'A7' if row['key'] != 'A7' else 'A6'
            elif defect == 'falta':
                changed.pop()
            elif defect == 'duplicado':
                changed[1] = changed[0]
            elif defect == 'orden':
                changed[0], changed[1] = changed[1], changed[0]
            elif defect == 'reloj':
                row['clock_id'] = rows[1]['clock_id']
            elif defect == 'binario':
                row['observed_sha256'] = 'f'*64
            elif defect == 'acuse':
                row['signals']['F']['sent'] = 1
            elif defect == 'mezcla':
                row['observed']['cpu_start'] = row['observed']['wall_start']
                parts = row['stdout'].split()
                parts[1] = parts[2]
                row['stdout'] = ' '.join(parts)+'\n'
            elif defect == 'páginas':
                del control['A3']
            elif defect == 'capacidad':
                control[row['key']][str(row['cycles'])]['report']['out_cap'] += 1
            elif defect.startswith('centinela'):
                scale = 2 if defect.endswith('2n') else 1
                n = calendar['calibration']['A7']['n'] * scale
                control['A7'][str(n)]['dumps']['dst.bin'] = digest(b'alterado')
            elif defect == 'plazo':
                row['end'] = row['start']+row['seconds']*10**9+1
            rebuilt(path, deepcopy(env), changed, control)
            index()
            reject(defect, check)
            shutil.copytree(replica/'series', path/'series', dirs_exist_ok=True)
            index()
            check()
        for defect in ('alerta', 'signo', 'denominador', 'relojes'):
            report = deepcopy(original[2])
            group = report['groups']['A7']['all'][0]
            cpu = group['pairs']['cpu_ns_op']
            if defect == 'alerta':
                target = next(p for v in report['groups'].values() for segment in v.values()
                              for g in segment for p in g['pairs'].values() if p['investigate'])
                target['investigate'].pop()
            elif defect == 'signo':
                cpu['sign'] = -1 if cpu['sign'] >= 0 else 1
            elif defect == 'denominador':
                cpu['ratio'] = group['R']['stats']['cpu_ns_op']['median'] / (group['L']['stats']['cpu_ns_op']['median']+1)
            else:
                group['pairs']['cpu_ns_op'] = group['pairs']['inner_cpu_ns_op']
            (path/'analysis.json.gz').write_bytes(gzip.compress(line(report), compresslevel=1, mtime=0))
            index()
            reject(defect, lambda: full(path, 'D'))
            shutil.copyfile(replica/'analysis.json.gz', path/'analysis.json.gz')
            index()
            require((path/'SHA256SUMS').read_bytes() == (replica/'SHA256SUMS').read_bytes(), 'Restauración')
        full(path, 'D')
    print('Restauración válida. Sin ejecutar hijos de los bancos.')


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve())
