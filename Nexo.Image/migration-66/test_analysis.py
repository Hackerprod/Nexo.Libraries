"""Ensayos unitarios con entradas algebraicas, sin calendarios de rendimiento reales."""
import unittest
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import analysis
from bank import resume_state
from codepaths import assembly as parse_assembly
from jobs import ALL, CLOCKS, JOBS, MARKS, PAGE, calibration, plan, schedule
from origin import line, signature


def toy(key, r, scale, side, order, *, base=80000000, delta=10000000):
    cpu = scale*(base+delta*(side == 'R'))
    points = {}
    clock = wall = 10000
    for mark in MARKS:
        if mark == 'S':
            clock += 1500
            wall += 20000000 if r == 0 else 3000
        if mark == 'F':
            clock += cpu
            wall += cpu+30000
        ram = 512 + (round(PAGE[key[0]][1]/1024) if mark not in 'AB' else 0)
        points[mark] = dict(cpu_in=clock, cpu_out=clock+50, wall_in=wall, wall_out=wall+500,
                            ack=wall+500, KiB=dict(Rss=ram+1000, Anonymous=ram, Swap=0))
        clock += 50
        wall += 500
    cpu_start = points['S']['cpu_out']+100
    wall_start = points['S']['wall_out']+500
    raw = dict(zip(CLOCKS, [cpu_start, wall_start, wall_start+cpu-200, cpu_start+cpu-200], strict=True))
    return dict(key=key, side=side, index=r, round=r, signals=points, operations=scale, order=order,
                observed=raw, scale=scale, usage=dict(peak_KiB=20000), resolution=1,
                start=1, end=wall+500,
                before=dict(cpu=dict(nr_throttled=0, throttled_usec=0)),
                after=dict(cpu=dict(nr_throttled=0, throttled_usec=0)))


def series(key='Ff', **kw):
    return [toy(key, r, s, side, i%2, **kw) for r in range(26)
            for i, s in [(max(0, r-2)//2, 1+r%2)] for side in 'LR']


class Decisions(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(len(ALL), 35)
        self.assertEqual(len(ALL)*2, 70)
        self.assertEqual(len(schedule()), 910)
        pilots = [toy(k, -1, 1, side, 0) for k in ALL for side in 'LR']
        result = calibration(pilots, ALL)
        items = plan(ALL, result)
        self.assertEqual(len(items), 1820)
        self.assertEqual(sum(x['discard'] for x in items), 140)
        self.assertTrue(all(result[k]['n'] == JOBS[k].n0 for k in ALL))
        for side in 'LR':
            for key in ALL:
                for low, high in ((2, 14), (14, 26)):
                    block = [x for x in items if x['side'] == side and x['key'] == key and
                             low <= x['round'] < high]
                    self.assertEqual(sorted((x['scale'], x['order']) for x in block),
                                     sorted([(1, 0), (1, 1), (2, 0), (2, 1)]*3))
        pilots[0]['signals']['F']['cpu_in'] = pilots[0]['signals']['S']['cpu_out']
        with self.assertRaises(ValueError):
            calibration(pilots, ALL)

    def test_synthetic_resume_and_controls(self):
        env = {'schedule': 'fixed', 'machine': {'cpu': 4}}
        prior = {**env, 'id': 'synthetic'}
        controls = {'A0': {'1024': {'report': {'cycles': 1024}}}}
        status = {'complete': False, 'series': signature(prior)}
        rows = [dict(index=0, key='A0')]
        with TemporaryDirectory() as folder:
            path = Path(folder)/'rows.jsonl'
            path.write_bytes(line(rows[0]))
            got, archived = resume_state(prior, env, status, controls, controls, path, 2)
            self.assertEqual(got, prior)
            self.assertEqual(archived, rows)
            for changed_env, changed_status, changed_controls, count in (
                    ({**env, 'schedule': 'changed'}, status, controls, 2),
                    (env, {**status, 'complete': True}, controls, 2),
                    (env, status, {'A0': {}}, 2),
                    (env, status, controls, 0)):
                with self.assertRaises(ValueError):
                    resume_state(prior, changed_env, changed_status, controls,
                                 changed_controls, path, count)
            path.write_bytes(b'{ "index": 0}\n')
            with self.assertRaises(ValueError):
                resume_state(prior, env, status, controls, controls, path, 2)

    def test_synthetic_codepath_call_coverage(self):
        text = ('0000000000000000 <f1_Copy>:\n\t0:\tcall 0x10 <f2_Run>\n\n'
                '0000000000000010 <f2_Run>:\n\t10:\tret\n')
        parsed = parse_assembly(text)
        self.assertEqual(parsed['f1_Copy']['']['calls']['f2_Run'], 1)
        self.assertEqual(parsed['f1_Copy']['']['lines'], 1)
        self.assertEqual(parsed['f2_Run']['']['lines'], 1)

    def test_optimized_entrypoints_refuse_side_effects(self):
        root = Path(__file__).resolve().parent
        env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
        for mode in ('-O', '-OO'):
            with self.subTest(mode=mode), TemporaryDirectory() as folder:
                folder = Path(folder)
                memory_out = folder/'memory-output'
                memory = subprocess.run([sys.executable, mode,
                    str(root/'space/run_66.py'), str(memory_out)],
                    capture_output=True, text=True, env=env, timeout=10)
                self.assertNotEqual(memory.returncode, 0)
                self.assertIn('no usar Python -O/-OO', memory.stderr)
                self.assertFalse(memory_out.exists())
                negative_out = folder/'negative-output'
                negative = subprocess.run([sys.executable, mode,
                    str(root/'negative_66.py'), str(folder/'missing-source'), str(negative_out)],
                    capture_output=True, text=True, env=env, timeout=10)
                self.assertNotEqual(negative.returncode, 0)
                self.assertIn('no usar Python -O/-OO', negative.stderr)
                self.assertFalse(negative_out.exists())

    def test_signs(self):
        self.assertEqual(analysis.signs([13]*4+[10]*2, 10), 0)
        self.assertEqual(analysis.signs([13]*5+[-17], 10), 1)
        self.assertEqual(analysis.signs([-11]*5+[17], 10), -1)
        self.assertEqual(analysis.stats(range(12), interval=True)['interval'], [2, 9])
        for delta, sign in ((-10000000, -1), (0, 0), (10000000, 1)):
            rows = series(delta=delta)
            result = analysis.summarize(rows, ['Ff'])
            self.assertEqual(result['signs']['Ff']['cpu_ns_op'], sign)
            self.assertEqual(result['signs']['Ff']['peak_KiB'], 0)

    def test_insufficient(self):
        baseline = series()
        for reason in ('duración nula', 'resolución', 'vacío', 'espera', 'MAD', 'escala', 'duración a n'):
            rows = deepcopy(baseline)
            if reason == 'duración a n':
                rows = series(base=15000000, delta=1000000)
            elif reason == 'espera':
                rows[0]['signals']['S']['cpu_in'] += 5000000
            elif reason == 'resolución':
                rows[4]['resolution'] = 4000000
            elif reason == 'vacío':
                rows[4]['signals']['S']['cpu_in'] += 4000000
            elif reason == 'duración nula':
                rows[4]['observed']['cpu_end'] = rows[4]['observed']['cpu_start']
            elif reason == 'escala':
                for r in rows:
                    if r['scale'] == 2:
                        r['signals']['F']['cpu_in'] *= 3
            elif reason == 'MAD':
                for r in rows:
                    if r['order']:
                        r['signals']['F']['cpu_in'] += 25000000
            report = analysis.summarize(rows, ['Ff'])
            self.assertIn(reason, report['groups']['Ff']['all'][0]['L']['cpu'])
            self.assertEqual(report['signs']['Ff']['cpu_ns_op'], 0)

    def test_memory_and_orders(self):
        rows = series()
        for r in rows:
            if r['side'] == 'R':
                r['signals']['F']['KiB']['Anonymous'] += 144
                if r['order'] == 1:
                    r['signals']['F']['cpu_in'] -= 20000000*r['scale']
        result = analysis.summarize(rows, ['Ff'])
        self.assertIn('orden', result['groups']['Ff']['all'][0]['pairs']['cpu_ns_op']['reasons'])
        self.assertEqual(result['signs']['Ff']['F-S_KiB'], 1)
        rows[4]['signals']['S']['KiB']['Anonymous'] += 96
        self.assertEqual(analysis.summarize(rows, ['Ff'])['signs']['Ff']['F-S_KiB'], 0)
        rows[4]['signals']['S']['KiB']['Anonymous'] -= 96
        rows[4]['signals']['P']['KiB']['Swap'] = 1
        self.assertEqual(analysis.summarize(rows, ['Ff'])['signs']['Ff']['F-S_KiB'], 0)


if __name__ == '__main__':
    unittest.main()
