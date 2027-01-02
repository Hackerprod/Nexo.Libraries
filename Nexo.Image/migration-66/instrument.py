"""Construye los tres adaptadores en una copia. No modifica los clientes originales."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys

from origin import (FLAGS, HERE, QOI, TARGET, activate, check, digest, inventory, read,
                    require, signature, write)
from jobs import FOLDERS, MARKS, load

PIXELS = ('Gray8', 'GrayAlpha8', 'Rgb8', 'Rgba8')
CLOCK = 'let start = time.Ticks();'
END = 'let elapsed = time.Ticks() - start;'
RAW = '{startCpu} {start} {end} {endCpu}'
FLUSH = 'test.Value(console.Flush());'
LOOP = r'goto (B\d+);'


def replace(src, before, after, count=1):
    require(src.count(before) == count, ('Ancla', before, src.count(before), count))
    return src.replace(before, after)


def clocks(src, count, storage):
    def start(m):
        indent = m[1]
        return indent+'let startCpu = time.CpuTicks();\n'+indent+CLOCK

    def end(m):
        indent = m[1]
        tail = '\n'+indent+'let elapsed = end - start;' if storage else ''
        return indent+'let end = time.Ticks();\n'+indent+'let endCpu = time.CpuTicks();'+tail

    for anchor, repl in [(CLOCK, start), (END, end)]:
        src, n = re.subn(r'^( +)'+re.escape(anchor)+'$', repl, src, flags=re.M)
        require(n == count, (anchor, n))
    return src


def barrier(src):
    first = '        test.Value(console.Println(mark));\n'
    last = '        AssertEq(test.Value(console.ReadLine()), Some("GO"));'
    return replace(src, first+last, first+'        '+FLUSH+'\n'+last)


def phases(image):
    # Se comprueba la transformación de 0.1 sobre las fuentes exportadas,
    # no el banco ni el inventario de resultados de aquella versión.
    base = image/FOLDERS['A']
    phases = load('historical_phases', image/'bench/fases/instrument.py')
    main = phases.entries()['bench/nexo/main.n'].decode()
    main = barrier(main)
    require(re.findall(r'Barrier\(mode, "(.)"\)', main) == list(MARKS), 'Señales A')
    main = replace(main, 'model.Output(elapsed, 0,', 'model.Output(elapsed, 0, 0, 0, 0, 0,')
    work = (base/'work.n').read_text()
    begin = work.index('fn Transfer<')
    last = work.index('pub fn Run<')
    work = work[:begin]+clocks(work[begin:last], 1, True)+clocks(work[last:], 5, True)
    work = replace(work, 'Output(elapsed, total,', 'Output(elapsed, startCpu, start, end, endCpu, total,', 6)
    model = (base/'model.n').read_text()
    fields = ('Elapsed', 'CpuStart', 'WallStart', 'WallEnd', 'CpuEnd')
    model = replace(model, '    pub Elapsed: I64;', '\n'.join(f'    pub {k}: I64;' for k in fields))
    model = replace(model, '{result.Elapsed}', ' '.join('{result.'+k+'}' for k in fields[1:]))
    return {'main.n': main, 'work.n': work, 'model.n': model}


def transform(image):
    src = (image/FOLDERS['T']/'main.n').read_text()
    src = barrier(src)
    for name, last, sample in [('Local', 'Destination', 'sum += U64(line[index % Len(line)])'),
                               ('Batch', 'WithInput', 'sum += Sample(j, data, tensor, 31 * i + 7)')]:
        begin = src.index('fn '+name)
        stop = src.index('fn '+last, begin)
        part = src[begin:stop]
        require(re.findall(r'Barrier\("(.)", check\)', part) == list('PWESF'), name)
        require(part.index('Barrier("S"') < part.index(CLOCK) < part.index(sample) <
                part.index(END) < part.index('Barrier("F"'), name)
        src = src[:begin]+clocks(part, 1, False)+src[stop:]
    return {'main.n': replace(src, '{n} {elapsed}', '{n} '+RAW, 2)}


def codec(image):
    src = (image/FOLDERS['F']/'main.n').read_text()
    require(src.count('test.Value(console.Println(name));\n    '+FLUSH+
                      '\n    AssertEq(test.Value(console.ReadLine()), Some("GO"));') == 1, 'Señal F')
    require(re.findall(r'Signal\("(.)"\)', src) == list('PWESFAB'), 'Señales F')
    return {'main.n': src}


def changed(image):
    return {f'Nexo.Image/{FOLDERS[group]}/{k}': v for group, app in
            zip('ATF', (phases, transform, codec), strict=True) for k, v in app(image).items()}


def instrument(image, target):
    source = image.parent
    for pattern in ('*.n', 'nexo.toml', 'nexo.lock'):
        for path in source.rglob(pattern):
            name = path.relative_to(source)
            if name.parts[0] == 'Nexo.UI':
                continue
            out = target/name
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, out)
    delta = {}
    for name, src in changed(image).items():
        out = target/name
        before = digest(out)
        out.write_text(src)
        delta[name] = [before, digest(out)]
    require(sum(a != b for a, b in delta.values()) == 4, 'Ficheros instrumentados')
    return delta


def launcher(image, folder):
    text = (image/'bench/launch.c').read_text()
    for old, new in [
        ('long kib = number(argv[3], 0, 1L << 30);',
         'long kib = 0;\n    int pipefd = (int)number(argv[3], 3, 1L << 30);'),
        ('if (pid == 0) {', 'if (pid == 0) {\n        close(pipefd);'),
        ('    alarm(seconds);',
         '    alarm(seconds);\n    if (dprintf(pipefd, "%d\\n", (int)pid)<0) kill(pid,SIGKILL);\n    close(pipefd);'),
        ('    fprintf(stderr, "@usage',
         '    fprintf(stderr, "@context %ld %ld\\n", usage.ru_nvcsw, usage.ru_nivcsw);\n    fprintf(stderr, "@usage'),
    ]:
        text = replace(text, old, new)
    (folder/'launch.c').write_text(text)
    sp.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
            folder/'launch.c', '-o', folder/'launch'], check=True)


def bodies(text):
    rx = re.compile(r'^static [^\n]+ (f\d+_\w+)\([^\n;]*\)\{\n(.*?)\n\}', re.S | re.M)
    return {m[1]: m[2] for m in rx.finditer(text)}


def backedge(code):
    return any(code.index(label+':') < code.rindex('goto '+label+';')
               for label in re.findall(LOOP, code) if label+':' in code)


def inspect(path, group):
    text = path.read_text()
    require('#define NX_STACK_BYTES 8388608' in text, 'Pila de Nexo')
    functions = bodies(text)
    regions = {}
    expected = {'T': ['Local', *('Batch_'+p for p in PIXELS)],
                'A': [k+'_'+p for p in PIXELS for k in ('Transfer', 'Run')],
                'F': ['Batch_Rgb8', 'Batch_Rgba8']}[group]
    for label in expected:
        found = [name for name in functions if re.fullmatch(r'f\d+_'+label, name) and
                 (label != 'Local' or name+'(nx_t_Job*' in text)]
        require(len(found) == 1, (group, label, found))
        name = found[0]
        body = functions[name]
        count = 5 if label.startswith('Run_') else 1
        regions[name] = []
        parts = body.split('nx_time_cpu_ticks()')
        require(len(parts) == 2*count+1, (name, len(parts)))
        for part in parts[1::2]:
            clocks = part.split('nx_time_ticks()')
            require(len(clocks) == 3, (group, name))
            interval = clocks[1]
            calls = re.findall(r'(f\d+_\w+)\(', interval)
            require('_Barrier(' not in interval and '_Signal(' not in interval and calls, name)
            if group in 'TF':
                require(backedge(interval) and '31' in interval and '7' in interval, name)
                targets = (['_ApplyLocal('] if label == 'Local' else ['_Once_'] if group == 'F'
                           else ['_Run(', '_Destination_', '_Sample('])
                require(all(token in interval for token in targets), (name, calls))
            elif not backedge(interval):
                delegated = [f for f in calls if re.search(r'_(BytesControl|Borrowed|Owned|Create)(_|$)', f)]
                require(len(delegated) == 1 and backedge(functions[delegated[0]]), (name, calls))
            regions[name].append(dict(calls=calls, loop=backedge(interval), hash=signature(interval)))
    return dict(regions=regions,
                put4={k: v.count('nx_put4(') for k, v in functions.items() if 'nx_put4(' in v},
                inspected={k: signature(v) for k, v in functions.items()
                           if re.search(r'_(FillRow|ExpandRow|Repeat|Swap32|Gray|Nibbles|Header|Advance|Palette)(_|$)', k)})


def build(folder, header):
    image = activate(folder)
    source = check(folder)
    bank = folder/'bank'
    bank.mkdir()
    copy = folder/'instrument'
    delta = instrument(image, copy)
    files = inventory(copy)
    launcher(image, bank)
    require(header.name == 'qoi.h' and digest(header) == QOI, 'Cabecera QOI')
    sp.run(['gcc', '-O3', '-DNDEBUG', '-I', header.parent, image/'codecs/bench/reference.c',
            '-o', bank/'Q'], check=True)
    sys.modules['design'] = load('bench_formats', image/'codecs/bench/design.py')
    inputs = load('bench_inputs', image/'codecs/bench/inputs.py')
    data = inputs.generate(bank)
    require(data == read(image/'codecs/bench/oracle.json'), 'Entradas de formatos')
    metadata = dict(source=source['sha256'], tools=read(folder/'tools.json'), commit=source['commit'],
                    delta=delta, instrument=files, data=inventory(bank/'data'), qoi=QOI,
                    inspection={}, binaries={})
    require(len(metadata['data']) == 17, 'Cantidad de ficheros')
    for group, location in FOLDERS.items():
        cwd = copy/'Nexo.Image'/location
        for cmd in (['lock', '--check'], ['check']):
            sp.run(['nexo', *cmd], cwd=cwd, check=True)
        for flags, filename in [(['--emit-c'], group+'.c'), ([], group)]:
            sp.run(['nexo', *FLAGS, f'{copy}=project', *flags, '-o', bank/filename],
                   cwd=cwd, check=True, timeout=180)
        with (bank/(group+'.elf.txt')).open('wb') as file:
            sp.run(['readelf', '-h', '-l', group], cwd=bank, stdout=file, check=True)
        if read(folder/'tools.json')['compiler']['version']['revision'] == TARGET:
            # El ELF principal de 66 no tiene secciones que objdump pueda desensamblar.
            # Conservamos su cabecera y desensamblamos aparte el objeto propio optimizado.
            native = bank/(group+'.own')
            sp.run(['nexo', 'interno', 'propio', 'main.n', native, 'opt'], cwd=cwd,
                   env={**os.environ, 'NEXO_INTERNO': '1'}, check=True, timeout=180)
            with (bank/(group+'.s')).open('wb') as file:
                sp.run(['objdump', '-d', str(native)+'.o'], cwd=bank, stdout=file, check=True)
        else:
            with (bank/(group+'.s')).open('wb') as file:
                sp.run(['objdump', '-d', group], cwd=bank, stdout=file, check=True)
    require(files == inventory(copy) and check(folder) == source, 'Mutación durante la construcción')
    metadata['binaries'] = {k: v for k, v in inventory(bank).items() if not k.startswith('data/')}
    inspect_all(folder, metadata)


def inspect_all(folder, metadata=None):
    if metadata is None:
        metadata = read(folder/'bank.json')
    for group in FOLDERS:
        metadata['inspection'][group] = inspect(folder/'bank'/(group+'.c'), group)
        put4 = metadata['inspection'][group]['put4']
        if metadata['tools']['compiler']['version']['revision'] != TARGET:
            require(sum(put4.values()) == 0, (put4, 'base C esperado'))
    write(folder/'bank.json', metadata)
    print('Adaptadores', signature(metadata), flush=True)


def recheck(folder):
    meta = read(folder/'bank.json')
    require(meta['source'] == signature(inventory(folder/'source')), 'Origen')
    require(meta['instrument'] == inventory(folder/'instrument'), 'Fuentes')
    require(meta['delta'] == {k: [digest(folder/'source'/k), sha256(v.encode()).hexdigest()]
                              for k, v in changed(folder/'source/Nexo.Image').items()}, 'Adaptadores')
    require(meta['binaries'] | {'data/'+k: v for k, v in meta['data'].items()} ==
            inventory(folder/'bank'), 'Ejecutables y datos')
    for group in FOLDERS:
        require(meta['inspection'][group] == inspect(folder/'bank'/(group+'.c'), group), 'Región medida')
    return meta


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--header', type=Path, required=True)
    args = p.parse_args()
    build(args.folder.resolve(), args.header.resolve())
    recheck(args.folder.resolve())
