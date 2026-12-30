"""Identifica llamadas de Nexo ejecutadas dentro de cada lote en copias con contadores."""
import argparse
import gzip
import json
import os
from pathlib import Path
import re
import subprocess

from counts import GCC, run_job
from replay import C, NAME, N0, digest, line, require

HERE = Path(__file__).resolve().parent
FUNCTION = re.compile(r'^static [^;\n]+ (f\d+_\w+)\([^;\n]*\)\{\n(.*?)^\}', re.M | re.S)
BEGIN = '(review_first=nx_allocs)'
END = '(void)fprintf(stderr, "@review'
CLOCK = 'nx_time_ticks()'
COUNTERS = r"""
static int nx_review_active;
static unsigned long long nx_review_calls[SIZE];
static void nx_review_start(int entry) {
    memset(nx_review_calls, 0, sizeof nx_review_calls);
    nx_review_calls[entry] = 1;
    nx_review_active = 1;
}
static void nx_review_stop(void) {
    nx_review_active = 0;
    FILE *out = fopen(getenv("NX_REVIEW_TRACE"), "a");
    if (!out) abort();
    for (int i=0; i<SIZE; i++) {
        if (nx_review_calls[i]) fprintf(out, "%d=%llu ", i, nx_review_calls[i]);
    }
    fputc(10, out);
    if (fclose(out)) abort();
}

"""


def annotate(source, names, regions):
    entries = {}
    ids = {name: i for i, name in enumerate(names)}
    seen = set()

    def enter(match):
        name, raw = match[1], match[2]
        require(name in ids and name not in seen, name)
        seen.add(name)
        index = ids[name]
        prefix = f' if (nx_review_active) nx_review_calls[{index}]++;\n'
        if name not in regions:
            return match[0].replace(raw, prefix+raw, 1)
        qty = len(regions[name])
        require(raw.count(BEGIN) == raw.count(END) == qty and raw.count(CLOCK) == 2*qty, name)
        entries[name] = qty
        parts = raw.split(CLOCK)
        body = parts[0]
        for i, part in enumerate(parts[1:]):
            body += ('((nx_i64)1)' if i % 2 == 0 else '((nx_i64)2)') + part
        body = body.replace(BEGIN, f'(nx_review_start({index}), review_first=nx_allocs)')
        body = body.replace(END, 'nx_review_stop(), '+END)
        return match[0].replace(raw, prefix+body, 1)

    result = FUNCTION.sub(enter, source)
    require(seen == set(names) and set(entries) == set(regions), 'Funciones')
    offset = FUNCTION.search(result).start()
    return result[:offset]+COUNTERS.replace('SIZE', str(len(names)))+result[offset:]


def load(filename):
    return json.loads(filename.read_bytes())


def prepare(folder, side, vector):
    result = dict(files={}, rows={})
    dest = folder/'review-calls'
    dest.mkdir(mode=0o700)
    bank = load(folder/'bank.json')
    controls = load(next(folder.glob('pilots-*.json')))
    plan = load(C/'calendar.json')['plan']
    prior = load(folder/'review-counts.json')
    compiler = [x if x != '-O3' else '-O1' for x in GCC]
    for family in 'ATF':
        names = sorted(vector[side][family])
        normalized = folder/'review-counts'/(family+'.c')
        require(digest(normalized.read_bytes()) == prior['programs'][family]['checked'], 'C con contadores')
        text = annotate(normalized.read_text(), names, bank['inspection'][family]['regions'])
        path = dest/(family+'.c')
        path.write_text(text)
        subprocess.run([*compiler, path.name, '-o', family, '-lm', '-ldl'], cwd=dest, check=True)
        result['files'][family] = dict(source=digest(path.read_bytes()), binary=digest((dest/family).read_bytes()))
        for key, n, expected in zip(NAME, N0, prior['rows'], strict=True):
            if key[0] != family:
                continue
            trace = dest/(key+'.txt')
            os.environ['NX_REVIEW_TRACE'] = str(trace)
            observed = run_job(folder, dest, plan, controls, key, n)
            require(observed == expected, key)
            lines = trace.read_text().splitlines()
            require(len(lines) == (2 if family == 'A' else 1), key)
            invocations = []
            for row in lines:
                parsed = [tuple(map(int, pair.split('='))) for pair in row.split()]
                require(parsed and all(index >= 0 and value > 0 for index, value in parsed), key)
                invocations.append({names[index]: value for index, value in parsed})
            result['rows'][key] = dict(cycles=n, phases=invocations, control=digest(line(observed)))
        print(side, family, len(names), 'funciones anotadas', flush=True)
    return result


def verify(data, vector):
    previous = json.loads(gzip.decompress((HERE/'observations.json.gz').read_bytes()))
    for side, entry in data.items():
        require(set(entry['rows']) == set(NAME), 'Claves')
        for key, n, known in zip(NAME, N0, previous[side]['counts']['rows'], strict=True):
            row = entry['rows'][key]
            require(n == row['cycles'] and row['control'] == digest(line(known)), key)
            require(len(row['phases']) == (2 if key[0] == 'A' else 1), key)
            for fn in row['phases']:
                require(fn and set(fn) <= set(vector[side][key[0]]) and all(v > 0 for v in fn.values()), key)
            measured = row['phases'][-1]
            if key[0] == 'T':
                require(measured.get('f187_Repeat', 0) == (n if key == 'Tg' else 0), key)
    require(set(data) == {'L', 'R'}, 'Lados')
    changed_paths = set()
    for key in NAME:
        left, right = [data[s]['rows'][key]['phases'] for s in 'LR']
        for a, b in zip(left, right, strict=True):
            require(set(b) <= set(a) and all(a[k] == b[k] for k in b), ('Número de llamadas', key))
            removed = set(a) - set(b)
            require(all(k.endswith(('_limits', '_policy', '_intent')) for k in removed), ('Auxiliar', key))
        if left[-1] != right[-1]:
            changed_paths.add(key)
    require(changed_paths == set('A2 A3 A5 A6 A7 Tc Ta Tk Tu Tt Tx'.split()) |
            {k for k in NAME if k.startswith('F')}, 'Caminos con distinta cuenta')
    for key, name, count in [
        ('A2', 'f110_ExpandRow', 33024), ('A6', 'f110_ExpandRow', 4), ('A7', 'f110_ExpandRow', 33024),
        ('Tg', 'f131_Nearest', 5760), ('Ta', 'f198_Reduce', 8), ('Ta', 'f155_Half', 1036800),
        ('Fh', 'f932_Encoder_Rgb8_Feed', 8640), ('Fj', 'f960_Encoder_Rgba8_Feed', 265111),
        ('Fl', 'f932_Encoder_Rgb8_Feed', 1536),
    ]:
        for side in 'LR':
            require(data[side]['rows'][key]['phases'][-1][name] == count, (side, key, name))
    for family in 'ATF':
        a, b = [vector[side][family] for side in 'LR']
        require(a.keys() == b.keys(), family)
        changed = {k for k in a if a[k]['c'] != b[k]['c']}
        print(family, 'cuerpos distintos', len(changed))
        for key in NAME:
            if key[0] != family:
                continue
            x, y = [data[s]['rows'][key]['phases'][-1] for s in 'LR']
            diff = sorted(k for k in x.keys() | y.keys() if x.get(k) != y.get(k))
            if diff:
                print(key, 'distintas llamadas', [(k, x.get(k), y.get(k)) for k in diff])
            active = sorted(changed & (x.keys() | y.keys()))
            print(key, 'cuerpos distintos usados por el lote', ', '.join(active) or 'ninguno')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--save', type=Path)
    args = parser.parse_args()
    vector = json.loads(gzip.decompress((HERE.parent/'vector.json.gz').read_bytes()))
    if args.save:
        root = args.save.resolve()
        records = {s: prepare(root/s, s, vector) for s in 'LR'}
        with args.output.open('xb') as result:
            with gzip.GzipFile(filename='', mode='wb', fileobj=result, mtime=0) as output:
                output.write(line(records))
    verify(json.loads(gzip.decompress(args.output.read_bytes())), vector)
