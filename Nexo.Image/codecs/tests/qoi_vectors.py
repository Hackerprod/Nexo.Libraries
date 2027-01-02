"""Oráculo de QOI por secuencia de píxeles. No comparte fases ni cursores con Nexo."""
from itertools import groupby
from random import Random
from struct import pack

from vectors import Case, err, rgba

MARK = b'\0'*7+b'\1'
BLACK = (0,0,0,255)
EMPTY = (0,)*4


def qoi(w,h,body,channels=4,space=0):
    return pack('>4sIIBB',b'qoif',w,h,channels,space)+body+MARK


def hash4(px):
    return sum(x*w for x,w in zip(px,(3,5,7,11)))%64


def code(px,prev,cache):
    slot = hash4(px)
    if cache[slot] == px:
        return bytes((slot,))
    if prev[3] != px[3]:
        return b'\xff'+bytes(px)
    dr,dg,db = ((a-b+128)%256-128 for a,b in zip(px[:3],prev))
    if min(dr,dg,db)>=-2 and max(dr,dg,db)<2:
        return bytes((64 | (dr+2)<<4 | (dg+2)<<2 | (db+2),))
    if -32<=dg<=31 and -8<=dr-dg<=7 and -8<=db-dg<=7:
        return bytes((128|(dg+32),(dr-dg+8)<<4 | (db-dg+8)))
    return b'\xfe'+bytes(px[:3])


def encode(raw,w,h,b,space=0):
    seq = (rgba(raw[i:i+b]) for i in range(0,len(raw),b))
    cache = [EMPTY]*64
    prev = BLACK
    body = bytearray()
    for px,group in groupby(seq):
        body.extend(code(px,prev,cache))
        cache[hash4(px)] = prev = px
        full,tail = divmod(sum(1 for _ in group)-1,62)
        body.extend(b'\xfd'*full)
        if tail:
            body.append(191+tail)
    return qoi(w,h,body,4-b%2,space)


def good():
    for name,body,out in [
        ('cache','c0 7f 35','000000ff 010101ff 000000ff'),
        ('diff-cache','6a 7f 35','000000ff 010101ff 000000ff'),
        ('diff','40 7f','fefefeff ffffffff'),
        ('luma','80 00 bf ff','d8e0d8ff fefffeff'),
        ('hidden','ff 12 34 56 00 fe 01 02 03','12345600 01020300'),
        ('hash','fe 19 00 00 01 00','190000ff 00000000 00000000'),
        ('index','3f','00000000'),
        ('rgb','fe 01 02 03','010203ff'),
        ('rgba','ff 01 02 03 04','01020304')]:
        pixels = bytes.fromhex(out)
        n = len(pixels)//4
        yield Case(name,qoi(n,1,bytes.fromhex(body)),pixels,n,deep=True)
    yield Case('rows',qoi(2,2,b'\xc3'),bytes(BLACK)*4,2,2,deep=True)
    hidden = qoi(1,1,bytes.fromhex('ff 11 33 55 00'),3)
    yield Case('three-alpha',hidden,bytes.fromhex('11 33 55 00'),deep=True)
    yield Case('three-loss',hidden,b=3,error=err('Unrepresentable',19,'Raster',0,fmt=2),deep=True)
    first = (255,0,255,16)
    for op in ('diff','luma'):
        data,out = bytearray(),bytearray()
        for n in range(64 if op=='diff' else 16384):
            data.extend(b'\xff'+bytes(first))
            out.extend(first)
            if op == 'diff':
                data.append(64+n)
                shifts = [((n>>k)&3)-2 for k in (4,2,0)]
            else:
                data.extend((128+n//256,n%256))
                g = n//256-32
                shifts = [g+n//16%16-8,g,g+n%16-8]
            out.extend((a+b)%256 for a,b in zip(first,shifts+[0]))
        n = len(out)//4
        yield Case('all-'+op,qoi(2,n//2,data),bytes(out),2,n//2)
        raw = bytes(out)
        # Evitar que un límite por eje influya en esta prueba de códigos.
        yield Case('encode-'+op,raw,encode(raw,2,n//2,4),2,n//2,4,13,True)
    for n in range(1,63):
        for start in (True,False):
            prefix = b'' if start else b'\xff'+bytes(first)
            body = prefix+bytes((191+n,))
            h = n+int(not start)
            out = bytes(BLACK if start else first)*h
            yield Case(f'run-{n}-{start}',qoi(1,h,body),out,1,h,deep=n in (1,61,62))
    for index in range(64):
        yield Case(f'empty-{index}',qoi(1,1,bytes([index])),bytes(4))
    for offset in (0,64):
        table = [(r,13,10,128) for r in range(64)]
        changed = [(r+offset,13,10,128) for r in range(64)]
        pixels = table+changed
        body = b''.join(b'\xff'+bytes(p) for p in pixels)
        lookup = sorted(changed,key=hash4)
        assert list(map(hash4,lookup)) == list(range(64))
        seq = b''.join(bytes(p) for p in pixels+lookup)
        yield Case(f'collision-{offset}',qoi(192,1,body+bytes(range(64))),seq,192)
        yield Case(f'collision-write-{offset}',seq,encode(seq,192,1,4),192,1,4,13,True)


def damaged():
    for name,body,n,kind,p,i in [
        ('duplicate',b'\0\0',2,'InvalidIndex',16,1),
        ('run',b'\xc4',4,'InvalidRun',15,0),
        ('late',b'\x6a\xfc',3,'InvalidRun',16,1)]:
        yield Case(name,qoi(n,1,body),w=n,error=err(kind,p,'Operation',i,fmt=2),deep=True)
    for first,extra in [(254,3),(255,4),(128,1)]:
        for length in range(extra):
            data = qoi(1,1,bytes([first])+bytes(length))[:-8]
            yield Case(f'partial-{first}-{length}',data,error=err('Truncated',len(data),'Operation',0,fmt=2),deep=True)
    for i in range(8):
        data = bytearray(qoi(1,1,b'\xc0'))
        data[15+i] ^= 1
        yield Case(f'marker-{i}',bytes(data),error=err('InvalidMarker',16+i,'Marker',fmt=2),deep=True)
    yield Case('missing-op',qoi(1,1,b''),error=err('InvalidMarker',22,'Marker',fmt=2),deep=True)
    for w,h,ch,space,field in [(0,1,4,0,'Width'),(1,0,4,0,'Height'),(1,1,1,0,'Channels'),(1,1,3,2,'ColorSpace')]:
        yield Case('bad-'+field,qoi(w,h,b'\xc0',ch,space),error=err('InvalidHeader',14,field,fmt=2))
    yield Case('extra',qoi(1,1,b'\xc0')+b'\0',error=err('TrailingData',23,fmt=2),deep=True)
    for b in (1,4):
        yield Case(f'indices-{b}',qoi(2,1,b'\xc1'),w=2,b=b,op=1,error=err('InvalidArgument',14,'Palette',fmt=2))
    for word,n in [(b'q.',2),(b'qou',3),(b'qoib',4)]:
        yield Case(f'magic-{n}',word,error=err('UnknownFormat',n,'Signature',fmt=0))


def writers():
    rng = Random(411)
    for b in (1,2,3,4):
        for space in (0,1):
            for n in (1,2,61,62,63,64,124,125):
                color = bytes([0]*(b-1)+[255 if b%2 == 0 else 0])
                raw = color*n
                yield Case(f'black-{b}-{space}-{n}',raw,encode(raw,1,n,b,space),1,n,b,13+space,True,deep=n in (1,2))
                for reading in (True,False):
                    if reading:
                        body = b'\xfd'*(n//62)+(bytes((191+n%62,)) if n%62 else b'')
                        data = qoi(1,n,body,4-b%2,space)
                    else:
                        data = encode(raw,1,n,b,space)
                    yield Case(f'min-{reading}-{b}-{space}-{n}',data,raw,1,n,b)
            for w,h in [(5,2),(27,3),(129,13)]:
                raw = rng.randbytes(w*h*b)
                coded = encode(raw,w,h,b,space)
                yield Case(f'noise-{b}-{space}-{w}',raw,coded,w,h,b,13+space,True,deep=w==5)
                yield Case(f'read-{b}-{space}-{w}',coded,raw,w,h,b,deep=w==5)


def cases():
    yield from good()
    yield from damaged()
    yield from writers()
