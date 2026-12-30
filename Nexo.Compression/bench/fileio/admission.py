"""Volver a calcular los controles antes de cerrar los preparados o leer el archivo."""
import argparse
import gzip
import json
from pathlib import Path
import re

import clients as c
import baseline as b
from common import ROOT, digest, load, sha
import cli_examples
import delivery
import guards
import worker_io


def exact(a, b):
    assert json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def observed_files(report, product):
    data = load(report / 'files.json')
    old = load(b.ORIGIN / 'B/files.json')
    assert len(data) == len(old) == 33 and data.keys() == old.keys()
    for key, item in data.items():
        expected = old[key].copy()
        actual = item.copy()
        traces = actual.pop('trace', [])
        previous = expected.pop('trace', [])
        assert bool(traces) == bool(previous)
        control = False
        if traces:
            if product in 'OKV':
                def normalize(lines):
                    return [re.sub(r"si_pid=[0-9]+", "si_pid=@pid", re.sub(r"0x[0-9a-f]+", "@mem", line)) for line in lines]
                exact(normalize(traces), normalize(previous))
            if key.startswith('strace-close-'):
                n = int(key.split('-')[-1])
                control = n > (1 if product in 'WG' else 2)
                close = [s for s in traces if s.startswith('close(') and '<./out.part>' in s]
                assert len(close) == min(n, 1 if product in 'WG' else 2)
                assert all(('(INJECTED)' in line) == (i == n) for i, line in enumerate(close, 1))
            if key == 'native-partial':
                assert any(line.startswith('write(') and line.endswith('= 1') for line in traces)
                assert any(line.startswith('write(') and '= -1 EFBIG ' in line for line in traces)
            for fault in item['inject']:
                call, errno, pos = fault.split(':')
                filtered = [line for line in traces if line.startswith(call + '(')]
                n = int(pos.split('=')[-1])
                if control:
                    assert n > len(filtered)
                else:
                    assert '= -1 ' + errno.split('=')[1] + ' ' in filtered[n - 1]
                    assert '(INJECTED)' in filtered[n - 1]
            assert sum('(INJECTED)' in s for s in traces) == (0 if control else len(item['inject']))
        if product in 'WG':
            if '-after-close-' in key or key.startswith('strace-close-'):
                n = int(key.split('-')[-1])
                before = 'close ok\n' if '-after-close-' in key else ''
                if n == 1:
                    expected['part'] = None
                else:
                    expected.update(rc=0, stderr=before, stdout=guards.OK, output=sha(b'A'), part=None)
            if product == 'G' and key == 'delete-failed':
                expected['stderr'] = old['renaming']['stderr']
        exact(actual, expected)


def openings(report, product):
    data = load(report / 'io.json')
    source = load(b.ORIGIN / 'B/io.json')
    logs = json.loads(gzip.decompress((report / 'traces.json.gz').read_bytes()))
    keys = {k for k in source if product != 'G' or k.startswith('ejemplo.')}
    assert logs.keys() == data.keys() == keys and len(keys) == (3 if product == 'G' else 31)
    for key, old in source.items():
        if key not in data:
            continue
        row = c.row_for(c.selection()[key], product)
        entry = data[key]
        exact(entry, dict(old, opens=row['opens']))
        lines = logs[key]
        script = []
        for line in lines:
            if match := re.search(r'^(write|read)\(\d+<\./([^>]+)>.*\)\s+= (\d+)$', line):
                assert match[2] == ('input' if match[1] == 'read' else
                                     ('output.part' if key.startswith('ejemplo.') else 'output'))
                script.append(match[1][0] + match[3])
        assert script == old['actions']
        assert sum(s.startswith('openat(') for s in lines) == row['opens']
        assert sum(s.startswith('close(') and s.endswith('= 0') for s in lines) == row['opens']
        if row['mode'] == 'example':
            assert lines[-1].startswith('rename("output.part", "output")') and lines[-1].endswith('= 0')
        chunks = [int(s[1:]) for s in script if s.startswith('w')]
        assert row['opens'] == (2 if product in 'WG' else 2 + len(chunks))
        assert sum(chunks) == row['made'] and sum(int(s[1:]) for s in script if s.startswith('r')) == row['used']
        copied = [n for n in chunks if n < 65536 and product in 'OK']
        assert (row['copies'], row['copied']) == (len(copied), sum(copied))
        if key[1:].endswith('.d.zlib.P.dynamic.nexo.-'):
            assert (row['opens'], row['copies'], row['copied']) == (
                (19, 1, 1024) if product in 'OK' else (19, 0, 0) if product == 'V' else (2, 0, 0))


def samples(report, product):
    cases = load(report / 'cases.json')
    histories = load(b.ORIGIN / 'B/cases.json')
    results = load(report / 'captures.json')
    expected = load(b.ORIGIN / 'B/captures.json')
    assert len(cases) == 425 and cases.keys() == histories.keys() == results.keys() == expected.keys()
    for name, row in cases.items():
        exact(row, c.row_for(histories[name], product))
        controls = expected[name]
        actual = results[name]
        assert len(actual) == 10 and all(type(x) is int for x in actual)
        assert actual[0] > 0 and actual[-1] > 0
        exact(actual[1:-1], [*controls[1:5], *c.counters(controls, row, product), controls[8]])
    stored = load(report / 'sink.json')
    assert all(k == v for k, v in stored.items())
    assert all(row['output_sha'] in stored for row in c.selection().values() if row['mode'] in ('own', 'pre', 'sink'))


def routine(report, product):
    folder = report / 'routine'
    records = load(folder / 'log.json')
    assert len(records) == 16
    checks = [['lock', '--check'], ['check'], ['check', '--costs', '--json'], ['check', '--trust', '--json'],
              ['test'], ['test', '--doc'], ['fmt', '.', '--check'], ['build', '--no-hot', '-o']]
    for i, record in enumerate(records):
        role = 'worker' if i < 8 else 'example'
        args = record['command']
        foldername = str(Path(c.CLIENTS[role]).parent)
        assert record['cwd'] == f'$work/{product}/B/{ROOT.name}/{foldername}'
        assert record['rc'] == 0 and not record['stderr']
        assert args == ['nexo', *checks[i % 8]] + ([f'$work/{product}/B/checked-' + role] if i % 8 == 7 else [])
        if i % 8 in (2, 3):
            flag = args[2].removeprefix('--')
            path = folder / role / (flag + '.json')
            assert digest(path) == record['stdout_sha'] and not load(path)['errors']
    for role in ('worker', 'example'):
        source = ('nexo' if role == 'worker' else 'consumer')
        original = (b.ORIGIN if product == 'O' else c.CLOSURE / 'K/report') / 'B/routine' / source
        trust = load(folder / role / 'trust.json')
        if product == 'G' and role == 'example':
            # app.Report alcanza estos auxiliares privados del preludio de 07ac8865.
            allowed = {
                'app_last': '575793674f2dc2fffe71da46ffc85ae31f8870ce1c707f54ca3fafaab3219777',
                'app_detail': '81d83b9bc1938b76598b165b2c3aaa157033bea72762b5981c06aaf145513ba6',
                'app_exit_status': '07b62c276aa40409b6088d07c757c222768cfc1f89d6689365cf1b60a145a327',
                'app_exit_text': '4b02cf286013298b82d073cf025fba149f598a325c2b9b7d7bb3f9eb574dfb1c',
            }
            added = [f for f in trust['functions'] if f['symbol'] in allowed]
            assert len(added) == 4
            assert {f['symbol']: sha(json.dumps(f, sort_keys=True).encode()) for f in added} == allowed
            trust = dict(trust, functions=[f for f in trust['functions'] if f not in added])
        exact(trust, load(original / 'trust.json'))
        baseline = load(original / 'costs.json')
        updated = load(folder / role / 'costs.json')
        if product in 'OK':
            exact(updated, baseline)
            continue

        def without_lines(record):
            if type(record) is list:
                return [without_lines(x) for x in record]
            if type(record) is dict:
                return {k: without_lines(v) for k, v in record.items() if k not in ('line', 'column', 'start', 'end')}
            return record

        before = {row['name']: row for row in baseline['functions']}
        after = {row['name']: row for row in updated['functions']}
        keys = set(before)
        if product in 'WG':
            keys.remove('Save')
            if role == 'example':
                keys.add('Publish')
                if product == 'G':
                    keys.add('RequireFree')
        assert keys == after.keys() and len(keys) == len(updated['functions'])
        fixed = ['Zero', 'Digest', 'Encoder.Pass', 'Decoder.Pass', 'Own'] if role == 'worker' else ['CodecError']
        for key in fixed:
            exact(without_lines(after[key]), without_lines(before[key]))
        if product == 'G' and role == 'worker':
            parent = report.parents[2] / 'W/report/B/routine/worker'
            exact(updated, load(parent / 'costs.json'))


def verify(folder):
    assert load(folder / 'sources.json') == load(b.ORIGIN / 'assets.json')['sources']
    for product in c.PRODUCTS:
        report = folder / product / 'report/B'
        exact(load(report / 'compiler.json'), load(b.ORIGIN / 'B/compiler.json'))
        exact(load(report / 'sources.json'), c.inventory(product))
        files = load(report / 'binaries.json')
        prior = load(c.CLOSURE / ('O' if product == 'O' else 'K') / 'report/B/binaries.json')
        assert files.keys() == prior.keys()
        for key in files:
            if product in 'OK' or not key.startswith(('bin/consumer', 'bin/nexo-worker')):
                assert files[key] == prior[key]
            else:
                assert files[key] != prior[key]
            if product == 'G' and key.startswith('bin/nexo-worker'):
                assert files[key] == load(folder / 'W/report/B/binaries.json')[key]
        observed_files(report, product)
        routine(report, product)
        openings(report, product)
        if product != 'G':
            samples(report, product)
        result = load(report / 'delivery.json')
        assert result.keys() == c.CLIENTS.keys()
        for role, item in result.items():
            binary = 'bin/consumer' if role == 'example' else 'bin/nexo-worker'
            assert item['binary'] == files[binary] and item['emitted'] == files[binary + '.c']
            assert digest(report / (role + '.c.gz')) == item['body']
            asm = gzip.decompress((report / (role + ".asm.gz")).read_bytes()).decode()
            exact(item["frames"], delivery.frames(asm))
            delivery.validate_probe(item, product, role)
    probe = folder / 'probes/report'
    records = load(probe / 'cli.json')
    assert records.keys() == {'rename', 'detail'}
    assert records['rename']['main.n'] == sha(cli_examples.RENAME.encode())
    code = c.template('G', 'example').read_text()
    assert code.count(cli_examples.CAPTURE) == 1
    expected = code.replace(cli_examples.CAPTURE, cli_examples.DETAIL + cli_examples.CAPTURE)
    assert records['detail']['main.n'] == sha(expected.encode())
    count = guards.verify(probe)
    assert worker_io.verify(probe / "worker.json.gz") == 70
    print('5 variantes, 4 × 425 salidas, 5 × 33 controles y', count, 'ensayos adicionales y 70 del trabajador.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    verify(parser.parse_args().folder.resolve(strict=True))
