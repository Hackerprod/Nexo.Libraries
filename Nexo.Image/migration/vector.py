"""Diagnóstico estático de A6 y A7. No ejecuta ningún lote de la serie."""
import argparse
import gzip
import json
from collections import Counter
from pathlib import Path
import re
import shutil
import subprocess as sp

from instrument import bodies
from origin import FLAGS, HERE, INITIAL, activate, check, digest, read, require, signature, write


def prepare(folder):
    activate(folder)
    check(folder)
    out = folder/'diag'
    out.mkdir()
    source = out/'expansion.n'
    shutil.copyfile(HERE/'expansion.n.txt', source)
    for target, options in (('app', []), ('app.c', ['--emit-c'])):
        sp.run(['nexo', *FLAGS, f'{out}=project', *options, source.name, '-o', target], cwd=out, check=True)
    with (out/'app.s').open('wb') as stream:
        sp.run(['objdump', '-d', 'app'], stdout=stream, cwd=out, check=True)
    for name in ('A', 'T', 'F', 'app'):
        sp.run(['gcc', '-std=gnu11', '-w', '-fno-strict-aliasing', '-ffp-contract=off', '-O3',
                '-DNDEBUG', '-DNX_STACK_BYTES=8388608', '-pthread', '-fopt-info-vec-all='+str(out/(name+'.vec')),
                '-c', name+'.c', '-o', out/(name+'.o')], cwd=out if name == 'app' else folder/'bank', check=True)


def loops(text, role):
    matches = {}
    accepted = r'f\d+_ExpandRow\.' if role == 'A' else r'f\d+_Main\.'
    label, asm = '', {}
    for line in text.splitlines():
        start = re.match(r'^[0-9a-f]+ <([^>]+)>:', line)
        if start:
            label, asm = start[1], {}
            continue
        if not re.match(accepted, label) or line.count('\t') != 2:
            continue
        address, _, op = line.split('\t')
        asm[address.strip(' :')] = op
        edge = re.match(r'jne\s+([0-9a-f]+)\b', op)
        if not edge or edge[1] not in asm:
            continue
        first = edge[1]
        code = list(asm.values())[list(asm).index(first):]
        counts = Counter(x.split()[0] for x in code)
        if counts['movups'] != 4 or counts['movdqu'] not in (1, 2):
            continue
        key = 'A7' if counts['movdqu'] == 2 else 'A6'
        require(key not in matches and len(code) < 90, label)
        matches[key] = dict(function=label, first=first, last=address.strip(' :'),
                            length=len(code), opcodes=counts, assembly=code)
    return matches


def inspect(folder):
    out = folder/'diag'
    check(folder)
    require((out/'expansion.n').read_bytes() == (HERE/'expansion.n.txt').read_bytes(), 'Mínimo distinto')
    result = dict(files={k: digest(out/k) for k in ('expansion.n', 'app', 'app.c', 'app.s')})
    for cmd in (['nexo', 'run', '--no-hot', 'expansion.n'], ['./app']):
        for args, expected in (([], b'129\n'), (['test'], b'257\n')):
            require(sp.check_output([*cmd, *args], cwd=out) == expected, cmd)
    meta = read(folder/'bank.json')
    for k in ('A', 'T', 'F', 'app'):
        path = out if k == 'app' else folder/'bank'
        if k != 'app':
            require(all(digest(path/(k+ext)) == meta['binaries'][k+ext] for ext in ('.c', '.s')), k)
        text = (path/(k+'.c')).read_text()
        data = result[k] = {}
        start = {i: match[1] for i, s in enumerate(text.splitlines(), 1)
                 if (match := re.match(r'^static .+ (f\d+_\w+)\([^;]*\)\{$', s))}
        vector = {}
        for line in (out/(k+'.vec')).read_text().splitlines():
            match = re.match(r'^\w+\.c:(\d+):\d+: (optimized: loop vectorized .+|missed: couldn.t vectorize loop)$', line)
            if match:
                n = int(match[1])
                slot = max((i for i in start if i <= n), default=0)
                if slot:
                    vector.setdefault(start[slot], []).append([n, match[2]])
        for name, content in bodies(text).items():
            data[name] = dict(c=signature(content), vector=vector.get(name, []), put4=content.count('nx_put4('))
        if k in ('A', 'app'):
            matches = loops((path/(k+'.s')).read_text(), k)
            require('A7' in matches, k)
            result[k+'_loops'] = matches
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--prepare', action='store_true')
    p.add_argument('--verify', action='store_true')
    args = p.parse_args()
    folder = args.folder.resolve()
    if args.prepare:
        prepare(folder)
    else:
        activate(folder)
    data = inspect(folder)
    if args.verify:
        side = 'L' if read(folder/'local.json')['revision'] == INITIAL else 'R'
        expected = json.loads(gzip.decompress((HERE/'vector.json.gz').read_bytes()))
        require(data == expected[side], 'Código o vectorización distinta de la captura')
    write(folder/'diag/vector.json', data)
    print('Diagnóstico', signature(data), data['A_loops']['A7']['length'], data['app_loops']['A7']['length'])
