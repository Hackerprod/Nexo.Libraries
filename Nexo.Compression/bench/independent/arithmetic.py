"""Probar enteros, semillas y cotas en el C emitido del consumidor de lotes con un oráculo propio."""
import argparse
from pathlib import Path
import re
import subprocess

from exercise import BUILD, HERE, compiler, digest, dump, load


def declarations(code):
    aliases = dict(AdvanceSize='AdvanceSize', Bound='EncodedBound', CheckCrc='Crc32', CheckAdler='Adler32')
    for op in ('Read', 'Write'):
        for order in ('Big', 'Little'):
            for width in ('U16', 'U32'):
                key = op + order + width
                aliases[key] = key
    lines = []
    for alias, function in aliases.items():
        name, = set(re.findall(r'\bf\d+_' + function + r'(?=\()', code))
        lines.append(f'#define {alias} {name}')
    return '\n'.join(lines) + '\n'


def trial(work, side, output):
    assert __debug__ and compiler(side) == load(work / 'report' / side / 'compiler.json')
    zlib = (work.parent / 'O' if work.name == 'K' else work) / 'assets/bin'
    assert digest(zlib / 'zlib.a') == load(work / 'report/assets.json')['workers']['zlib.a']
    builds = load(work / "report" / side / "binaries.json")
    report = {}
    answers = set()
    family = "bin"
    folder = work / side / family
    source = folder / 'stream.c'
    assert digest(source) == builds[family + '/stream.c']
    store = work / side / 'math-d' / family
    store.mkdir(exist_ok=True, parents=True)
    header = declarations(source.read_text())
    (store / 'arithmetic.h').write_text(header)
    for variant in ('opt', 'san'):
        key = family + '-' + variant
        binary = store / variant
        args = ['gcc', '-std=gnu11', '-DNX_AUDIT', *BUILD[variant], '-I', store, '-I', folder,
                '-I', zlib / 'zlib-1.4', HERE / 'arithmetic.c', zlib / 'zlib.a',
                '-lm', '-pthread', '-o', binary]
        subprocess.run(args, timeout=180, check=True)
        p = subprocess.run(['prlimit', '--core=0', '--', binary], text=True,
                           capture_output=True, timeout=90)
        assert not p.returncode and not p.stderr, (p.returncode,p.stderr)
        assert re.fullmatch(r'10000 80000 80000 20000 10000 30000 0 [0-9a-f]{8}\n', p.stdout)
        answers.add(p.stdout)
        report[key] = dict(result=p.stdout, stream_c=digest(source), harness=digest(HERE / 'arithmetic.c'),
                           program=digest(binary), flags=BUILD[variant], aliases=header)
        dump(output / side / 'arithmetic.json', report)
    assert len(answers) == 1
    print(side, sorted(answers))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Se necesitan las aserciones')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('side', choices=['A', 'B'])
    p.add_argument('output', type=Path)
    args = p.parse_args()
    trial(args.work.resolve(), args.side, args.output.resolve())
