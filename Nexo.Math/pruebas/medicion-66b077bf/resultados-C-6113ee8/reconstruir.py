#!/usr/bin/env python3
"""Reconstruye diagnóstico e índice a partir del corte JSONL conservado."""
import argparse
import csv
import json
import statistics
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input-dir', type=Path, default=Path(__file__).resolve().parent,
                    help='directorio con muestras, contexto y resúmenes JSONL')
    ap.add_argument('--output-dir', type=Path, default=None,
                    help='por defecto se usa input-dir')
    args = ap.parse_args()
    source = args.input_dir.resolve()
    output = (args.output_dir or source).resolve()
    output.mkdir(parents=True, exist_ok=True)
    def load(name):
        with (source / name).open(encoding='utf-8') as f:
            return [json.loads(line) for line in f if line.strip()]
    rows = load('muestras.jsonl')
    contexts = load('contexto.jsonl')
    summaries = load('resumenes.jsonl')
    useful = [r for r in rows if r['fase'] == 'útil']
    keys = ('user', 'nice', 'system', 'idle', 'iowait', 'irq', 'softirq', 'steal')
    def cgroup_stats(text):
        if not text:
            return {}
        result = {}
        for line in text.splitlines():
            fields = line.split()
            if len(fields) == 2:
                try:
                    result[fields[0]] = int(fields[1])
                except ValueError:
                    pass
        return result
    blocks = []
    if len(contexts) % 2:
        raise ValueError('contexto.jsonl debe tener snapshots inicio/fin en pares')
    for i in range(0, len(contexts), 2):
        a, b = contexts[i:i+2]
        key = (a['caso'], a['serie'], a['ronda'])
        if a['momento'] != 'inicio' or b['momento'] != 'fin' or key != (b['caso'], b['serie'], b['ronda']):
            raise ValueError(f'orden de contexto inválido en pareja {i//2 + 1}')
        delta = {k: b['ticks'][k] - a['ticks'][k] for k in keys}
        total, steal = sum(delta.values()), delta['steal']
        ca, cb = cgroup_stats(a.get('cpu.stat')), cgroup_stats(b.get('cpu.stat'))
        group = [r for r in useful if (r['caso'], r['serie'], r['ronda']) == key]
        programs = {}
        for r in group:
            cpu_us = r['user_us'] + r['system_us']
            programs[r['programa']] = {
                'ns': r['ns'], 'user_us': r['user_us'], 'system_us': r['system_us'],
                'rss_kib': r['rss_kib'],
                'wall_over_user_system': r['ns'] / (cpu_us * 1000) if cpu_us else None}
        blocks.append({
            'caso': key[0], 'serie': key[1], 'ronda': key[2], 'delta_ticks': delta,
            'delta_total_ticks': total, 'delta_steal_ticks': steal,
            'steal_over_total': steal / total if total else None,
            'wall_context_ns': b['monotonic_ns'] - a['monotonic_ns'],
            'load_start': a['loadavg'], 'load_end': b['loadavg'],
            'throttling_delta': {k: cb.get(k, 0) - ca.get(k, 0)
                                 for k in ('nr_periods', 'nr_throttled', 'throttled_usec')},
            'programas': programs})
    by_case = []
    for case in sorted({b['caso'] for b in blocks}):
        for series in ('compiladores', 'eigen', 'nalgebra'):
            bb = [b for b in blocks if b['caso'] == case and b['serie'] == series]
            if not bb:
                continue
            steals = [b['steal_over_total'] for b in bb if b['steal_over_total'] is not None]
            names = sorted({n for b in bb for n in b['programas']})
            times = {n: [b['programas'][n]['ns'] for b in bb if n in b['programas']] for n in names}
            cpus = {n: [b['programas'][n]['user_us'] + b['programas'][n]['system_us']
                        for b in bb if n in b['programas']] for n in names}
            ratios = {n: [b['programas'][n]['wall_over_user_system'] for b in bb
                          if n in b['programas'] and b['programas'][n]['wall_over_user_system'] is not None]
                      for n in names}
            total_ticks = sum(b['delta_total_ticks'] for b in bb)
            by_case.append({
                'caso': case, 'serie': series, 'bloques': len(bb),
                'steal_over_total_weighted': sum(b['delta_steal_ticks'] for b in bb) / total_ticks if total_ticks else None,
                'steal_over_total_median': statistics.median(steals) if steals else None,
                'steal_positive_blocks': sum(b['delta_steal_ticks'] > 0 for b in bb),
                'delta_nr_throttled': sum(b['throttling_delta']['nr_throttled'] for b in bb),
                'delta_throttled_usec': sum(b['throttling_delta']['throttled_usec'] for b in bb),
                'wall_over_user_system_median': {n: statistics.median(v) for n, v in ratios.items() if v},
                'ns_median': {n: statistics.median(v) for n, v in times.items()},
                'user_plus_system_us_median': {n: statistics.median(v) for n, v in cpus.items()}})
    smap = {(s['caso'], s['serie']): s for s in summaries}
    case_rows = []
    for case in sorted({s['caso'] for s in summaries}):
        comp, eigen, nalgebra = (smap[(case, name)] for name in ('compiladores', 'eigen', 'nalgebra'))
        target, base = comp['programas']['66'], comp['programas']['b87']
        short = [r for r in useful if r['caso'] == case and r['ns'] < 100_000_000]
        case_rows.append({
            'caso': case, 't66_tb87': comp['razones']['t66/tb87'],
            'ratio_paired_median': comp['razones']['mediana_razon_pareada'],
            'median_by_pair_order': comp['razones']['medianas_dos_ordenes'],
            'comp_mad_rel': {'b87': base['MAD_rel'], '66': target['MAD_rel']},
            'comp_min_ns': min(r['ns'] for r in useful if r['caso'] == case and r['serie'] == 'compiladores'),
            'short_samples': [{'serie': r['serie'], 'programa': r['programa'], 'round': r['ronda'], 'ns': r['ns']}
                              for r in short],
            'rss_max_kib': {'b87': base['rss_kib_max'], '66': target['rss_kib_max']},
            't66_tEigen': eigen['razones']['t66/tEigen'], 'tb87_tEigen': eigen['razones']['tb87/tEigen'],
            't66_tnalgebra': nalgebra['razones']['t66/tnalgebra'],
            'tb87_tnalgebra': nalgebra['razones']['tb87/tnalgebra'],
            'invalid_series': {name: smap[(case, name)]['estado'] for name in ('compiladores', 'eigen', 'nalgebra')},
            'worst_mad': {name: max(v['MAD_rel'] for v in smap[(case, name)]['programas'].values())
                          for name in ('compiladores', 'eigen', 'nalgebra')}})
    result = {
        'summary': {'samples': len(rows), 'useful': len(useful), 'contexts': len(contexts), 'blocks': len(blocks),
                    'returns': sorted({r['estado'] for r in rows}),
                    'bad_controls': sum(not r.get('control_correcto', False) for r in rows),
                    'short_samples': sum(r['ns'] < 100_000_000 for r in useful),
                    'series_short': sum(s['muestra_corta'] for s in summaries),
                    'series_mad_over_5': sum(s['MAD_supera_5_pct'] for s in summaries),
                    'null_psi_blocks': sum(b['load_start'] is not None and b['steal_over_total'] is None for b in blocks)},
        'case_summaries': case_rows, 'block_context': blocks, 'case_context': by_case}
    with (output / 'diagnostico.json').open('w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write('\n')
    with (output / 'indice-casos.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['caso', 't66_tb87', 'pareado_mediana', 'mad_b87', 'mad_66', 'estado_compiladores', 'n_short'])
        for c in case_rows:
            w.writerow([c['caso'], c['t66_tb87'], c['ratio_paired_median'], c['comp_mad_rel']['b87'],
                        c['comp_mad_rel']['66'], c['invalid_series']['compiladores'],
                        sum(s['serie'] == 'compiladores' for s in c['short_samples'])])
    print(json.dumps(result['summary'], ensure_ascii=False))

if __name__ == '__main__':
    main()
