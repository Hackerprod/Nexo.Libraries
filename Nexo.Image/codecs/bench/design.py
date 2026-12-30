"""Definición de las 25 rutas, calendario y aritmética de control de la propuesta 0.3."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import permutations
import json
from math import factorial
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPO = ROOT.parent
VERSION = 'bc58b9b20bae1bdea09893579591d61b54f5f867'
QOI = '7de6fca1a285b1c20d38f2723dec8b774eb9f144edb9710800a95feeea09375a'
MARKS = 'ABPWESF'
FIELDS = ('Rss','Anonymous','Swap')
LIMIT = 20_000_000_000
WAIT = 20_000_000
HASHES = (
    'aafb734a5e15b8c8b873ecc3900ff1c2ecc654e5e6b0bbd4aebc9a4bd39aeaf7',
    '5829fb6ff19f14fe1eae3b81691608973f52f33dd50b439ab0baf8d0fbaf2a54',
    '80f9c8fbbc8656e53efc8d5701fb6add742bba3f6ee23737d136024a9341955d',
)


def require(test,reason):
    if not test:
        raise ValueError(reason)


def digest(path):
    with Path(path).open('rb') as f:
        buf = sha256()
        for block in iter(lambda:f.read(1<<20),b''):
            buf.update(block)
        return buf.hexdigest()


def line(obj):
    return (json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()


def signature(obj):
    return sha256(line(obj)).hexdigest()


def write(path,obj):
    path.write_bytes(line(obj))


def read(path):
    obj = json.loads(path.read_bytes())
    require(line(obj)==path.read_bytes(),f'JSON no canónico {path.name}')
    return obj


@dataclass(frozen=True)
class Job:
    engines: str
    n: int
    w: int
    h: int
    b: int
    file: int
    sums: tuple
    base: str
    write: bool = False
    owned: bool = False

    @property
    def pixels(self):
        return self.w*self.h

    @property
    def raster(self):
        return self.pixels*self.b

    @property
    def source(self):
        return self.raster if self.write else self.file

    @property
    def output(self):
        return self.file if self.write else self.raster

    @property
    def guard(self):
        return 0 if self.owned else 16

    @property
    def path(self):
        return self.base+('.raw' if self.write else '.bin')


JOBS = {
    'a': Job('NR',4,1025,768,3,2362422,(98,422,886),'a'),
    'b': Job('NR',4,1025,768,3,2362422,(0,191,713),'a',True),
    'c': Job('NR',4,1001,513,3,258670,(98,374,630),'c'),
    'd': Job('NR',4,1024,768,4,3145866,(187,478,1016),'d'),
    'e': Job('NRQ',2,1024,768,4,3929057,(89,278,606),'e',False,True),
    'f': Job('NRQ',2,1024,768,4,3929057,(0,225,642),'e',True,True),
    'g': Job('NRQ',4,1920,1080,3,116847,(64,256,582),'g',False,True),
    'h': Job('NRQ',4,1920,1080,3,116847,(128,694,1459),'g',True,True),
    'i': Job('N',1,257,129,3,99642,(98,98,163),'i'),
    'j': Job('N',1,257,129,4,165660,(1,1,226),'j',True),
    'k': Job('NR',2,1020,768,3,8760,(47,147,444),'k'),
    'l': Job('N',2,1025,768,3,1576002,(0,0,479),'a',True),
}


def arguments(job,cycles,folder):
    j = JOBS[job]
    return [job,*map(str,(j.w,j.h,j.b,j.source,j.output,cycles,folder/'data'/j.path))]


def checksum(rows):
    return sha256(''.join(f'{r},{job},{engine},{cycles}\n' for r,job,engine,cycles in rows).encode('ascii')).hexdigest()


def schedule():
    plan = {}
    for index,(key,j) in enumerate(JOBS.items()):
        group = [(s,''.join(p)) for s in (1,2) for p in permutations(j.engines)]
        group *= 6//factorial(len(j.engines))
        Random(30300+index).shuffle(group)
        plan[key] = [(1,j.engines),(2,j.engines[::-1]),*group]
    data = []
    for r in range(14):
        names = list(JOBS)
        Random(30400+r).shuffle(names)
        for key in names:
            s,engines = plan[key][r]
            data.extend((r,key,engine,s*JOBS[key].n) for engine in engines)
    for rows,count,cycles,expected in zip([data,data[:50],data[50:]],[350,50,300],[1596,228,1368],HASHES,strict=True):
        require(len(rows)==count and sum(row[3] for row in rows)==cycles and checksum(rows)==expected,
                'Calendario de §9')
    return data


def calendar():
    return dict(hashes=list(HASHES),schedule=[list(row) for row in schedule()])


def inventory(folder):
    records={}
    for p in sorted(folder.rglob('*')):
        require(not p.is_symlink(),f'Enlace {p}')
        if p.is_file():
            records[p.relative_to(folder).as_posix()]=digest(p)
    return records


def manifest(folder):
    files = inventory(folder)
    text = ''.join(f'{v}  {k}\n' for k,v in files.items())
    return dict(count=len(files),sha256=sha256(text.encode()).hexdigest())


if __name__=='__main__':
    print(len(schedule()),'hijos',HASHES[0])
