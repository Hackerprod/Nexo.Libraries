"""Revalidar los negativos originales, guardando el incidente y comprobando la forma de las listas."""
import argparse
from contextlib import redirect_stdout
import json
import shutil
import sys
import tempfile
from pathlib import Path
from types import FunctionType

import test_verify_correction as original
import verify_correction as checker

v = checker.v
FIELDS = 'calls control empty fnv idle made ns probe rss steps used'.split()
EXPECTED = [
    'origin', 'correction', 'bank', 'preparation', 'target', 'seed', 'rounds', 'warm',
    'input_sha', 'output_sha', 'limits', 'steps', 'fnv', 'probe', 'round', 'ns', 'calls',
    'rss', 'idle', 'empty', 'position', 'control', 'orden', 'cambio O/K', 'quitar R',
    'duplicar', 'omitir', 'réplica obligatoria', 'fuente', 'binario', 'liberación', 'lock',
    'privacidad', 'apertura', 'inyección', 'centinela', 'error primario', 'dirección y huella de la traza',
    'fallo histórico', 'perfil', 'exceso inventado', 'dictamen', 'clásico de referencia',
    'summary.tsv', 'ratios.tsv', 'memory.tsv', 'positions.tsv',
]


def integers(values, count):
    assert type(values) is list and len(values) == count
    assert all(type(x) is int for x in values)


def validate_sample(row, profile=False):
    assert type(row) is dict
    assert set(row) == (set(FIELDS) if profile else checker.FIELDS)
    if not profile:
        assert type(row['key']) is str and type(row['variant']) is str
    for key in set(row) - {'control', 'key', 'variant'}:
        assert type(row[key]) is int
    integers(row['control'], 8)


def validate_group(group):
    assert type(group) is dict and set(group) == {'index', 'round', 'key', 'order', 'samples', 'seal'}
    assert type(group['index']) is type(group['round']) is int
    assert type(group['key']) is type(group['seal']) is str
    assert type(group['order']) is type(group['samples']) is list
    assert len(group['order']) == len(group['samples']) == 8
    assert all(type(x) is str for x in group['order'])
    for row in group['samples']:
        validate_sample(row)


def validate(folder):
    count = 0
    for label in ['main', 'repeat']:
        with (folder / (label + '.jsonl')).open() as stream:
            for line in stream:
                validate_group(json.loads(line))
                count += 1
    for row in v.read(folder / 'profiles/index.json').values():
        validate_sample(row['stats'], profile=True)
    assert count == 324


class Checked:
    selection = staticmethod(checker.selection)

    @staticmethod
    def audit(folder, owner, full=True):
        validate(folder)
        return checker.audit(folder, owner, full=full)


def previous(folder, owner):
    # Debe fallar precisamente en el caso de la lista vacía. Los demás
    # errores se propagan, incluso otro IndexError en una función distinta.
    try:
        original.alter(folder, owner)
    except IndexError as error:
        frame = error.__traceback__
        trace = []
        while frame:
            code = frame.tb_frame.f_code
            trace.append([Path(code.co_filename).name, frame.tb_lineno, code.co_name])
            if not frame.tb_next:
                assert code is v.sample.__code__ and frame.tb_frame.f_locals['row']['control'] == []
            frame = frame.tb_next
        return dict(error=type(error).__name__, message=str(error), trace=trace[1:], field='control', value=[])
    raise AssertionError('No se reprodujo el rechazo anómalo del control vacío')


def enhanced(folder, owner):
    # Nueva función con las mismas instrucciones del arnés, sin escribir
    # sus módulos. Solo se antepone la comprobación a cada llamada a audit.
    base = original.alter
    checked = FunctionType(base.__code__, dict(base.__globals__, a=Checked), base.__name__)
    assert checked.__code__ is base.__code__ and base.__globals__['a'] is checker
    rejected = checked(folder, owner)
    assert rejected == EXPECTED and base.__globals__['a'] is checker
    return rejected


def bad_types(folder, owner):
    with (folder / 'main.jsonl').open() as f:
        sample = json.loads(f.readline())['samples'][0]
    validate_sample(sample)
    refused = []
    for title, field, value in [
        ('posición booleana', 'position', False),
        ('ronda decimal', 'round', 0.0),
        ('control escalar', 'control', 0),
        ('control corto', 'control', sample['control'][:-1]),
        ('control largo', 'control', sample['control'] + [0]),
        ('booleano en el control', 'control', [False, *sample['control'][1:]]),
        ('decimal en el control', 'control', [0.0, *sample['control'][1:]]),
    ]:
        with tempfile.TemporaryDirectory() as tmp:
            copied = Path(tmp) / 'copy'
            shutil.copytree(folder, copied)
            groups = [json.loads(line) for line in (folder / 'main.jsonl').read_text().splitlines()]
            groups[0]['samples'][0][field] = value
            stamp = v.seal(v.digest(copied / 'system.json'), 'main')
            with (copied / 'main.jsonl').open('w') as out:
                for row in groups:
                    del row['seal']
                    stamp = v.seal(stamp, row)
                    print(json.dumps(dict(row, seal=stamp), separators=(',', ':'), sort_keys=True), file=out)
            (copied / 'SHA256SUMS').write_text(v.sums(copied))
            assert (copied / 'SHA256SUMS').read_text() == v.sums(copied)
            assert v.digest(copied / 'main.jsonl') != v.digest(folder / 'main.jsonl')
            try:
                Checked.audit(copied, owner, full=False)
            except AssertionError:
                refused.append(title)
            else:
                raise AssertionError(title)
            for name in ['main.jsonl', 'SHA256SUMS']:
                shutil.copyfile(folder / name, copied / name)
            Checked.audit(copied, owner, full=False)
    validate_sample(sample)
    return refused


def revalidate(folder, owner):
    if owner == 'C':
        reference = '4af735098bca0db39669ff558ea7cc8e780eb672'
        assert v.show(reference, 'bench/correction/results-c/SHA256SUMS') == (folder / 'SHA256SUMS').read_bytes()
    before = v.digest(folder / 'SHA256SUMS')
    verdict = checker.audit(folder, owner)
    incidence = previous(folder, owner)
    rejected = enhanced(folder, owner)
    extra = bad_types(folder, owner)
    assert Checked.audit(folder, owner) == verdict
    assert before == v.digest(folder / 'SHA256SUMS')
    assert len(rejected) == 47 and len(extra) == 7
    return dict(owner=owner, sha256=before, event=incidence, rejected=rejected, extra=extra,
                ordinary_samples=2592, profile_samples=verdict['profile_count'], restored=True,
                decision=verdict['time_gate'])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--owner', choices=checker.SEEDS, required=True)
    args = p.parse_args()
    with redirect_stdout(sys.stderr):
        report = revalidate(args.folder.resolve(), args.owner)
    print(json.dumps(report, ensure_ascii=False, indent=2))
