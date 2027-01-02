#!/usr/bin/env python3
"""Fija el plan de Compression sin generar corpus ni ejecutar el reloj."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

parser = argparse.ArgumentParser()
parser.add_argument('--package', type=Path, required=True, help='Extracción literal del commit 21d0767')
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
root = args.package.resolve()
sys.path.insert(0, str(root / 'bench'))
from plan import plan

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def selected(row):
    phase, op, fmt, data = (row[k] for k in ('phase', 'operation', 'fmt', 'data'))
    kind = row['label'] if op == 'c' else row['variant']
    if phase in ('ram', 'archivos'):
        return True
    if phase == 'memoria':
        return fmt == 0 and kind in ('Fast', 'Store', 'dynamic')
    if phase == 'conocido':
        return data == 'R' and fmt == 0 and kind in ('Store', 'stored')
    if phase == 'mensajes':
        return data in ('m1', 'm32767', 'm32768', 'm32769') and kind in ('Fast', 'z6')
    return kind in {('P', 1): ['Fast', 'Store', 'dynamic'], ('L', 2): ['Fast', 'multi'],
                    ('R', 0): ['Store', 'stored'], ('Z', 0): ['fixed']}.get((data, fmt), [])

reference = json.loads((root / 'bench/results/cases.json').read_text())
cases = [case for case in plan() if case.engine == 'nexo']
keys = [case.key for case in cases]
assert len(keys) == len(set(keys)) == 425
assert set(keys) == {key for key, row in reference.items() if row['engine'] == 'nexo'}
entries = []
for case in cases:
    row = reference[case.key]
    for field in ('phase', 'operation', 'fmt', 'data', 'variant', 'engine', 'level', 'chunk', 'repeat'):
        assert row[field] == getattr(case, field)
    limits = ([67108864, 268435456, 65536, 1024, 131072] if case.mode == 'own' else
              [536870912, 536870912, 65536, 1024, 131072])
    entries.append({
        'key': case.key,
        'plan_entry': {'phase': case.phase, 'mode': case.mode, 'fmt': case.fmt, 'data': case.data,
                       'operation': case.operation, 'variant': case.variant, 'engine': case.engine,
                       'level': case.level, 'chunk': case.chunk, 'repeat': case.repeat},
        'selected_for_later_timing': selected(row),
        'functional_regime': {'target': 0, 'destination': 'materialize and verify the complete output',
                              'worker_arguments': {'mode': case.mode, 'encode': int(case.operation == 'c'),
                                  'fmt': case.fmt, 'level': case.level, 'chunk': case.chunk,
                                  'repeat': case.repeat, 'expected_made': row['made'], 'target': 0},
                              'limits': limits},
        'reference_from_21d0767': {name: row[name] for name in
            ('orig', 'compressed', 'used', 'made', 'fnv', 'opens', 'copies', 'copied',
             'input_sha', 'output_sha', 'blocks', 'label')},
    })
selected_count = sum(entry['selected_for_later_timing'] for entry in entries)
assert selected_count == 78, selected_count
by_phase = {name: sum(case.phase == name for case in cases) for name in
            ('memoria', 'conocido', 'flujo4', 'flujo64', 'mensajes', 'archivos', 'ram')}
assert by_phase == {'memoria': 88, 'conocido': 88, 'flujo4': 88, 'flujo64': 88,
                     'mensajes': 33, 'archivos': 28, 'ram': 12}
manifest = {
    'schema': 'compression-66-functional-freeze-v1',
    'status': 'plan frozen; target=0 functional work only; no formal samples',
    'base_product_commit': '21d076782fa7366942353c1609618c8b67202fbd',
    'base_product_tree': 'ccfea930d10c9d0f1ac21b13c909d3853d2548ec',
    'target_compiler': '66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024',
    'base_compiler': 'bc58b9b20bae1bdea09893579591d61b54f5f867',
    'sha256': {name: sha(root / name) for name in
        ('bench/plan.py', 'bench/corpus.py', 'bench/run.py', 'bench/results/cases.json')},
    'recovered_instrument_sources': {
        '1508dba23c2ff70573c5caf6b9183baf99c4e994:Nexo.Compression/bench/migration/measure.py':
            '58922bcd6c8d33da3a41634b103b7bea230fe2398f7c309c85df0d2ddb410e4f',
        '1508dba23c2ff70573c5caf6b9183baf99c4e994:Nexo.Compression/bench/migration/test_measure.py':
            'a590c3c9b9fce55350d09c42d447d4742bc7218d944fa2749ff200e7bbec3b43',
    },
    'counts': {'nexo_functional_unique': len(entries), 'by_phase': by_phase,
               'selected_for_later_timing_not_run': selected_count,
               'constructor_controls_not_run': 36, 'sink_controls_not_run': 16,
               'examples_not_run': 3},
    'formal_protocol_frozen_not_started': {
        'warmups': 2, 'paired_rounds': 16, 'minimum_batch_ns': 250000000,
        'ratio': 'ns/op target own / ns/op bc58b9b, median of per-round ratios',
        'replicate': 'if median > 1.10, shift seed and reverse order; block if same case/pair exceeds 1.10 again',
        'rss': 'compare absolute wait4 maxima; publish contemporaneous controls without subtraction',
        'sink_separate_from_codec_flow': True, 'coordinator_authorization_required': True,
    },
    'entries': entries,
}
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=False) + '\n')
print(f'{len(entries)} keys; {selected_count} later timing keys; SHA-256 {sha(args.output)}')
