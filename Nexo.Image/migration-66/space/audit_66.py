"""Adaptador de memoria para C emitido por Nexo 0.10.0."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parents[2]/'codecs/tests/space'
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import audit as base
FLAGS = ['-std=gnu11', '-w', '-fno-strict-aliasing', '-ffp-contract=off', '-O3', '-DNDEBUG']
NEXO = ['nexo', 'build', '--no-hot', '--stack', '8', '--map-path', f'{ROOT.parent}=project']


def trace(text):
    def need(ok, detail):
        if not ok:
            raise ValueError(detail)

    text = 'static long nx66_requests, nx66_last;\n' + text
    reserve = re.compile(
        r'(static inline nx_t_Result_\d+ f\d+_List_U8_TryReserve\('
        r'nx_u8s\* (l\d+),nx_i64 (l\d+)\)\{)(.*?)(\n\})', re.S)
    matches = list(reserve.finditer(text))
    need(len(matches) == 1, ('List_U8_TryReserve', len(matches)))
    match = matches[0]
    request = match[3]
    body = re.sub(r'(?=\s*nx_bool\s)',
                  f'\n nx66_requests++; nx66_last=(long){request};\n', match[4], count=1)
    need(body != match[4], 'Declaración de TryReserve')
    text = text[:match.start()] + match[1] + body + match[5] + text[match.end():]

    trace_rx = re.compile(r'(static inline nx_unit f\d+_Trace\(nx_i64 (?P<arg>l\d+)\)\{)')
    def mark(item):
        arg = item.group('arg')
        return item[1] + f'fprintf(stderr,"@trace %lld %llu %ld %ld\\n",(long long){arg},' + \
            '(unsigned long long)nx_allocs,nx66_requests,nx66_last);'
    text, count = trace_rx.subn(mark, text)
    need(count == 1, ('Trace', count))

    owned = re.compile(
        r'(static inline nx_t_Result_\d+ f\d+_Owned\(nx_i64 l0,nx_t_Error_\d+\* l\d+\)\{'
        r'.*?=f\d+_List_U8_TryReserve\(&(?P<list>l\d+),l0\);)', re.S)
    def capacity(item):
        return item[1] + f'fprintf(stderr,"@capacity %lld %lld\\n",(long long)l0,' + \
            f'(long long){item.group("list")}.c);'
    text, count = owned.subn(capacity, text)
    need(count == 1, ('Owned reserve', count))
    return text


def instrument(out):
    copy = out/'counter.c'
    copy.write_text(trace((out/'space.c').read_text()))
    subprocess.run(['gcc', *FLAGS, '-DNX_AUDIT', copy, '-o', out/'counter', '-pthread', '-lm', '-ldl'], check=True)


def build(out, cc=None):
    if not __debug__:
        raise SystemExit('Se requieren aserciones activas; no usar Python -O/-OO.')
    for args in [['lock', '--check'], ['check'], ['fmt', '.', '--check'], ['test']]:
        subprocess.run(['nexo', *args], cwd=HERE, check=True)
    subprocess.run(['gcc', '-O2', ROOT/'bench/launch.c', '-o', out/'launch'], check=True)
    compile_args = [*NEXO]
    if cc is not None:
        compile_args += ['--cc', cc]
    subprocess.run([*compile_args, '-o', out/'space'], cwd=HERE, check=True)
    subprocess.run([*NEXO, '--emit-c', '-o', out/'space.c'], cwd=HERE, check=True)
    instrument(out)
    subprocess.run(['gcc', *FLAGS, '-fstack-usage', '-fcallgraph-info=su', '-pthread', '-c', 'space.c', '-o', 'stack.o'], cwd=out, check=True)
    names = ('launch', 'space', 'space.c', 'counter', 'counter.c', 'stack.su', 'stack.ci')
    meta = {name: sha256((out/name).read_bytes()).hexdigest() for name in names}
    (out/'build.json').write_text(json.dumps(meta, indent=2)+'\n')
    (out/'build-profile.json').write_text(json.dumps({'cc': cc}, indent=2)+'\n')


def counters(stderr, mode):
    return base.counters(stderr, mode)


def stack(out):
    return base.stack(out)
