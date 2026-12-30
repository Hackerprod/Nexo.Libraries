"""Controles previos, fuera del intervalo de tiempo y del proceso de medida."""
from pathlib import Path
import os
import re
import subprocess

HERE = Path(__file__).resolve().parent
MAP_KIB = {'D': [36, 12, 4, 4, 4], 'S': [36, 36], 'F': [68, 132, 516, 36]}


def compile_auditors(folder, checked):
    # Los números de las funciones los asigna el compilador. El C
    # generado se incluye tal cual. Solo se crean alias para esta sonda.
    source = (folder / 'worker.c').read_text()
    names = []
    for alias in ('MakeDecoder', 'MakeEncoder', 'DefaultLimits', 'Work',
                  'Decoder_Feed', 'Decoder_Finish', 'Encoder_Feed', 'Encoder_Finish'):
        name = alias.replace('Make', 'TryNew' if checked else 'New')
        ident, = set(re.findall(r'\bf\d+_' + name + r'(?=\()', source))
        names.append(f'#define {alias} {ident}')
    for state in ('Decoder', 'Encoder'):
        ident, = set(re.findall(r'\b(nx_drop_\d+)\(nx_t_' + state + r'\*', source))
        names.append(f'#define Drop{state} {ident}')
    (folder / 'names.h').write_text('\n'.join(names) + '\n')
    for program, flags in (('audit', ['-O2']), ('sanitize', ['-O1', '-fsanitize=address,undefined',
                                                            '-fno-sanitize-recover=all', '-fno-omit-frame-pointer'])):
        subprocess.run(['gcc', '-std=gnu11', *flags, '-DNX_AUDIT', '-I', '.', HERE / 'audit.c',
                        '-o', program, '-lm', '-pthread'], cwd=folder, check=True, timeout=240)


def trace_three(folder, state, task, expected):
    # Verificar en el ejecutable que se va a medir tres secuencias
    # contiguas de concesión y liberación. -2 omite el reloj y la captura.
    path = folder / f'{state}-{task}.trace'
    args = ['strace', '-f', '-e', 'trace=mmap,munmap,mremap,brk', '-o', path, 'prlimit',
            '--as=536870912', '--core=0', '--', './worker', state, task, '-2',
            str(expected['made']), str(expected['fnv'])]
    proc = subprocess.run(args, env=dict(os.environ, MALLOC_ARENA_MAX='1', MALLOC_MMAP_THRESHOLD_='1'),
                          cwd=folder, check=True, capture_output=True, text=True, timeout=10)
    assert not proc.stderr and proc.stdout.startswith('0 3 ')
    events = []
    for line in path.read_text().splitlines():
        if m := re.search(r'mmap\(NULL, (\d+), .*?\)\s+= (0x\w+)$', line):
            events.append((int(m[1]), m[2]))
        elif m := re.search(r'munmap\((0x\w+), (\d+)\)\s+= 0$', line):
            events.append((-int(m[2]), m[1]))
        else:
            events.append((0, ''))
    sizes = [1024 * n for n in MAP_KIB[state]]
    block = sizes + [-n for n in reversed(sizes)]
    lengths = [size for size, _ in events]
    start, = [i for i, n in enumerate(lengths) if n == sizes[0] and lengths[i:i+3*len(block)] == 3*block]
    for i in range(start, start + 3 * len(block), len(block)):
        owned = [addr for _, addr in events[i:i+len(sizes)]]
        assert len(set(owned)) == len(sizes)
        assert owned[::-1] == [addr for _, addr in events[i+len(sizes):i+len(block)]]


def examine(folder, state, task, case, table):
    trace_three(folder, state, task, case)
    for width in ([4096, 7] if task == 'P' else [4096]):
        results = []
        for program in ('audit', 'sanitize'):
            proc = subprocess.run([folder / program, state, task, str(width)], cwd=folder,
                                  check=True, text=True, capture_output=True, timeout=30)
            assert not proc.stderr, proc.stderr
            results.append(list(map(int, proc.stdout.split())))
        assert results[0] == results[1]
        count, calls, used, made, fnv, inline = results[0]
        assert count == len(MAP_KIB[state]) and inline == (504 if state == 'D' else 248)
        assert (used, made, fnv) == (case['used'], case['made'], case['fnv'])
        assert width == 7 or calls == case['steps']
        print(folder.name, state, task, width, count, calls, used, made, fnv, inline,
              sep='\t', file=table, flush=True)
