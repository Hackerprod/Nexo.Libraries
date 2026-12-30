"""Generación independiente del ráster, del BMP y de las cantidades de referencia."""
from hashlib import sha256
from struct import pack
import subprocess
import sys

from design import HERE,JOBS,require

sys.path.insert(0,str(HERE.parent/'tests'))
from vectors import BGRA,RGB565,SRGB,bmp,rgb_table

FILES = 'd04bad58c4b8f9f37609208e2942dbf4b0c04acc67914506aa1073496714b643'
RASTERS = 'ae3fe56b001788d179134f30cf88bfcfeb717e0648ca2f3e1a5a4da6e468ea8a'
ROUND = '09a38bad6e3d5f475ba019b02f9e06b579132811b457d4d104ad8199b17c24f7'


def pattern(w,h,b):
    def row(y):
        unit = bytes((17*x+37*y+53*c+11)%256 for x in range(256) for c in range(b))
        return unit*(w//256)+unit[:b*(w%256)]
    lines = [row(y) for y in range(256)]
    return b''.join(lines[y%256] for y in range(h))


def bitmap(name):
    j=JOBS[name]
    w,h,b=j.w,j.h,j.b
    if name=='c':
        palette=rgb_table(16)
        compact=[]
        body=[]
        for y in range(h):
            row=[(x+3*y)%16 for x in range(w)]
            compact.append(b''.join(bytes(palette[i]) for i in row))
            row.append(0)
            encoded=bytes((a<<4)+b for a,b in zip(row[::2],row[1::2],strict=True))
            body.append(encoded+bytes((-len(encoded))%4))
        return b''.join(compact),bmp(w,h,4,b''.join(body),colors=palette,top=True)
    if name=='k':
        palette=rgb_table(256)
        rows=[]
        commands=bytearray()
        for y in range(h):
            indices=[(y+t)%256 for t in range(4)]
            rows.append(b''.join(bytes(palette[i])*255 for i in indices))
            for i in indices:
                commands.extend((255,i))
            commands.extend((0,0))
        commands.extend((0,1))
        return b''.join(reversed(rows)),bmp(w,h,8,commands,code=1,colors=palette)
    raster=pattern(w,h,b)
    if name=='l':
        q5=[(v*31*2+255)//510 for v in range(256)]
        q6=[(v*63*2+255)//510 for v in range(256)]
        body=bytearray()
        for y in reversed(range(h)):
            row=raster[y*w*3:(y+1)*w*3]
            for r,g,b in zip(row[::3],row[1::3],row[2::3],strict=True):
                body.extend(pack('<H',q5[r]*2048+q6[g]*32+q5[b]))
            body.extend(bytes(-2*w%4))
        return raster,bmp(w,h,16,body,code=3,masks=RGB565)
    order=range(h) if name=='d' else reversed(range(h))
    rows=[]
    for y in order:
        row=raster[y*w*b:(y+1)*w*b]
        converted=bytearray(row)
        converted[::b]=row[2::b]
        converted[2::b]=row[::b]
        rows.append(converted+bytes(-w*b%4))
    if name=='d':
        return raster,bmp(w,h,32,b''.join(rows),dib=124,code=3,masks=BGRA,
                          top=True,cs=SRGB,intent=4)
    return raster,bmp(w,h,24,b''.join(rows))


def qoi(name,folder):
    j=JOBS[name]
    if name=='g':
        colors=rgb_table(256)
        raster=b''.join(bytes(colors[i%256])*71 for i in range((j.pixels+70)//71))[:j.raster]
    else:
        data=bytearray(j.raster)
        state=731
        for i in range(j.raster):
            state=(1664525*state+1013904223)%2**32
            data[i]=state>>24
        raster=bytes(data)
    if name=='e':
        require(sum(raster)==401173833 and sum(raster[:65536])==8373751,'Suma de ruido')
    source=folder/'reference.raw'
    target=folder/'reference.qoi'
    source.write_bytes(raster)
    subprocess.run([folder/'Q','x',str(j.w),str(j.h),str(j.b),str(j.raster),str(j.file),'1',source],
                   cwd=folder,check=True,timeout=20)
    wire=target.read_bytes()
    source.unlink()
    target.unlink()
    return raster,wire


def generate(folder):
    files=sha256()
    rasters=sha256()
    data=folder/'data'
    data.mkdir()
    for key in 'acdegijkl':
        raster,wire=qoi(key,folder) if key in 'egj' else bitmap(key)
        j=JOBS[key]
        require(len(wire)==j.file and len(raster)==j.raster,(key,len(wire),len(raster)))
        if key!='l':
            files.update(wire)
            rasters.update(raster)
            (data/(key+'.raw')).write_bytes(raster)
        else:
            require(raster==(data/'a.raw').read_bytes() and sha256(wire).hexdigest()==ROUND,'RGB565')
        (data/(key+'.bin')).write_bytes(wire)
    require(files.hexdigest()==FILES and rasters.hexdigest()==RASTERS,(files.hexdigest(),rasters.hexdigest()))
    result={}
    for key,j in JOBS.items():
        src=(data/j.path).read_bytes()
        target='l.bin' if key=='l' else j.base+('.bin' if j.write else '.raw')
        dst=(data/target).read_bytes()
        checks=[sum(dst[(31*i+7)%len(dst)] for i in range(n)) for n in (1,j.n,j.n*2)]
        require(checks==list(j.sums) and len(src)==j.source and len(dst)==j.output,(key,checks))
        result[key]=dict(source=sha256(src).hexdigest(),output=sha256(dst).hexdigest(),checks=checks)
    return dict(files=FILES,rasters=RASTERS,jobs=result)
