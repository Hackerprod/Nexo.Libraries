"""Distinguir los cambios de numeración en el C emitido de los cambios de construcción."""
import gzip
import json
import re

import baseline as b
from common import digest, dump, load, sha
import emitted

WRAPPERS = {'TryNew' + name for name in b.INIT.values()}
PLAIN = {'NewDecoder', 'NewEncoder', 'Validate', 'Work'}
PLAIN |= {prefix + name for prefix in ('New', 'Init') for name in b.INIT.values()}
PLAIN |= {prefix + '_' + name for name in ('U8', 'I64', 'U32') for prefix in ('TryFill', 'FillList')}
RECOVERABLE = {'TryNewEncoder', 'TryNewDecoder'}


def normalize(body):
    # Las posiciones cambian por las líneas retiradas. Se conserva la
    # operación que comprueba la pila y se retira solo su posición de origen.
    body = re.sub(r'\bf\d+_', 'f_', body)
    body = re.sub(r'\b(nx_drop_|nx_t_Result_|nx_t_Option_)\d+\b', r'\1N', body)
    # nx_caller y nx_fail codifican origen, línea y columna de diagnóstico.
    # Se conserva la columna y la identidad del archivo, además del C crudo.
    def location(m):
        pos = int(m[2])
        return m[1] + f'UINT64_C({pos >> 48}:LINE:{pos & 0xfffff})'
    return re.sub(r'(nx_fail(?:_str)?\(|nx_caller=)UINT64_C\((\d+)\)', location, body)


def get(work, name):
    for product in 'OK':
        raw = work / product / 'report' / name
        builds = load(raw / 'init-build.json')
        for family in b.FAMILIES.values():
            path = work / product / name / family / 'worker.c'
            assert digest(path) == builds[family + '/worker.c']
            text = path.read_text()
            expected = PLAIN | RECOVERABLE
            if product == 'O':
                expected |= WRAPPERS
            else:
                for wrapper in WRAPPERS:
                    assert not re.search(r'\bf\d+_' + wrapper + r'\(', text)
            bodies = emitted.bodies(text, sorted(expected))
            data = json.dumps(bodies, sort_keys=True).encode()
            (raw / (family + '.c.json.gz')).write_bytes(gzip.compress(data, mtime=0))


def compare(work, name, write=False):
    data = {}
    for label, family in b.FAMILIES.items():
        for product in 'OK':
            src = work / product / 'report' / name / (family + '.c.json.gz')
            key = product + label
            data[key] = json.loads(gzip.decompress(src.read_bytes()))
            required = PLAIN | RECOVERABLE | (WRAPPERS if product == 'O' else set())
            assert set(data[key]) == required
        for item in PLAIN:
            before = normalize(data['O' + label][item])
            after = normalize(data['K' + label][item])
            assert before == after, (name, family, item)
        for item, requested, calls in [
            ('TryNewDecoder', ['U8', 'I64', 'I64', 'I64', 'U8'], ['Tree', 'Tree', 'Tree', 'Tables', 'Raw', 'Reader']),
            ('TryNewEncoder', ['U8', 'U32', 'I64', 'U8'], ['Block', 'Queue', 'Writer']),
        ]:
            current = data['K' + label][item]
            seen = re.findall(r'\bf\d+_(Validate|TryFill_\w+|Init\w+)\(', current)
            assert seen == ['Validate', *('TryFill_' + t for t in requested), *('Init' + t for t in calls)], seen
            assert not re.search(r'=f\d+_TryNew', current)
            assert len(re.findall(r'\.tag=0;\w+\.u\.v0\.f0=', current)) == 1
    metadata = {}
    for variant, contents in data.items():
        metadata[variant] = {}
        for function, code in contents.items():
            metadata[variant][function] = dict(
                body=sha(code.encode()), normalized=sha(normalize(code).encode()),
                calls=re.findall(r'\bf\d+_(\w+)\(', code)[1:],
                extractions=len(re.findall(r'=l\d+\.u\.v0\.f0;', code)),
                transfers=len(re.findall(r'\.u\.v0\.f0=l\d+;', code)))
    target = work / 'mechanism' / name / 'emitted.json'
    if write:
        dump(target, metadata)
    assert metadata == load(target)
