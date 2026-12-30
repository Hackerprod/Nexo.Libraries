"""Compilación de referencia e instrumentación de una copia desechable de --emit-c."""
from hashlib import sha256
from pathlib import Path
import json
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FLAGS = ['-std=gnu11','-w','-fno-strict-aliasing','-ffp-contract=off','-O3','-DNDEBUG']
NEXO = ['nexo','build','--no-hot','--stack','8','--map-path',f'{ROOT.parent}=project']


def trace(text):
    assert '#define NX_STACK_BYTES 8388608' in text
    assert 'nx_array_zeros(' in text and '_List_U8_TryReserve(' in text and '_List_U8_Push(' in text
    text,n = re.subn(r'(static nx_bool nx_array_try\([^\n]+\) \{)',
                    'static long requests, last;\\n'+r'\1'+'\\n requests++; last = extra;',text)
    assert n == 1
    mark = re.search(r'static (?:inline )?nx_unit f\d+_Trace\(nx_i64 l0\)\{',text)
    assert mark
    code = r'fprintf(stderr,"@trace %lld %llu %ld %ld\n",(long long)l0,(unsigned long long)nx_allocs,requests,last);'
    text = text[:mark.end()]+code+text[mark.end():]
    owned = re.search(r'static (?:inline )?nx_t_Result_\d+ f\d+_Owned\([^;\n]+\)\{', text)
    assert owned
    call = re.compile(r' (l\d+)=f\d+_List_U8_TryReserve\(&([a-z0-9]+),l0\);').search(text,owned.end())
    assert call
    note = r'fprintf(stderr,"@capacity %lld %lld\n",(long long)l0,(long long)LIST.c);'
    return text[:call.end()]+note.replace('LIST',call.group(2))+text[call.end():]


def instrument(out):
    copy = out/'counter.c'
    copy.write_text(trace((out/'space.c').read_text()))
    subprocess.run(['gcc',*FLAGS,'-DNX_AUDIT',copy,'-o',out/'counter','-pthread','-lm','-ldl'],check=True)


def build(out):
    for args in [['lock','--check'], ['check'], ['fmt','.','--check'], ['test']]:
        subprocess.run(['nexo',*args],cwd=HERE,check=True)
    subprocess.run(['gcc','-O2',ROOT/'bench/launch.c','-o',out/'launch'],check=True)
    subprocess.run([*NEXO,'-o',out/'space'],cwd=HERE,check=True)
    subprocess.run([*NEXO,'--emit-c','-o',out/'space.c'],cwd=HERE,check=True)
    instrument(out)
    subprocess.run(['gcc',*FLAGS,'-fstack-usage','-fcallgraph-info=su','-pthread','-c','space.c','-o','stack.o'],
                   cwd=out,check=True)
    meta = {name:sha256((out/name).read_bytes()).hexdigest() for name in
            ('launch','space','space.c','counter','counter.c','stack.su','stack.ci')}
    (out/'build.json').write_text(json.dumps(meta,indent=2)+'\n')


def counters(stderr,mode):
    marks = [tuple(map(int,x.split())) for x in re.findall(r'^@trace (.+)$',stderr,re.M)]
    capacities = [tuple(map(int,x.split())) for x in re.findall(r'^@capacity (.+)$',stderr,re.M)]
    if mode == 'pair':
        assert len(marks)==4 and [x[0] for x in marks]==[11,12,13,14]
        assert marks[0][1:]==marks[1][1:] and marks[2][1:]==marks[3][1:] and not capacities
        return marks
    assert len(marks) == (20 if mode=='small' else 22)
    other = marks[-20:]
    for i in range(4):
        a,b,c,d,e = other[5*i:5*i+5]
        assert [x[0] for x in (a,b,c,d,e)] == [101,102,103,104,105]
        assert b[1]==a[1]+1 and c[1]==b[1]+1 and d[1]==e[1]
        assert b[2]==a[2]+1 and c[2]==b[2]+1 and d[2]==e[2]
        assert b[3] == 27+i%2 and c[3] == 17*(i+1)
    expected = [x for i in range(4) for x in [27+i%2,17*(i+1)]]
    expected = [(x,x) for x in expected]
    if mode!='small':
        a,b = marks[:2]
        assert (a[0],b[0])==(1,2) and a[1]==b[1],(a,b)
        attempt = dict(as_=67108864,decode=67108864,write=67109002,control=100687872,prior=67108864)
        k = attempt.get('as_' if mode=='as' else mode,0)
        assert b[2]-a[2]==int(k>0) and (not k or b[3]==k)
        if mode in ('as','decode','write'):
            expected.insert(0,(k,0))
    assert capacities == expected,(capacities,expected)
    return dict(marks=marks,capacities=capacities)


def stack(out):
    """Cota de suma de marcos conocidos, desde el hilo de programa emitido."""
    graph = (out/'stack.ci').read_text()
    sizes = {}
    edges = {}
    for line in graph.splitlines():
        node = re.match(r'node: \{ title: "([^"]+)".*?\\n(\d+) bytes \(([^)]+)\)',line)
        if node:
            name, size, kind = node.groups()
            sizes[name] = (int(size),kind)
        edge = re.match(r'edge: \{ sourcename: "([^"]+)" targetname: "([^"]+)"',line)
        if edge:
            edges.setdefault(edge[1],set()).add(edge[2])
    paths = {}
    seen = set()
    external = set()

    def depth(name):
        if name in paths:
            return paths[name]
        if name not in sizes:
            external.add(name)
            return (0, [])
        assert name not in seen, name
        seen.add(name)
        size,kind = sizes[name]
        assert kind in ('static','dynamic,bounded'),(name,size,kind)
        count, path = max((depth(n) for n in edges.get(name,set())), default=(0,[]))
        paths[name] = (count+size, [[name,size]]+path)
        seen.remove(name)
        return paths[name]

    total, route = depth('space.c:nx_thread')
    assert any('_Main' in name for name,_ in route)
    pairs = {name:path for name,path in paths.items() if '_Pair_' in name}
    assert len(pairs)==2
    return dict(total=total,route=route,pairs=pairs,external=sorted(external),visited=len(paths))
