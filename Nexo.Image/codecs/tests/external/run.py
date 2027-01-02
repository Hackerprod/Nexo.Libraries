"""Interoperabilidad binaria en hijos independientes y 30 discrepancias de perfil."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
from importlib.metadata import version
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUST = ROOT/'codecs/bench/rust'
sys.path.insert(0,str(HERE.parent))
QOI_HEADER = '7de6fca1a285b1c20d38f2723dec8b774eb9f144edb9710800a95feeea09375a'


def pillow(args):
    from PIL import Image
    mode,kind,src,dst,w,h,b=args
    w,h,b = int(w),int(h),int(b)
    layout = {1:'L',3:'RGB',4:'RGBA'}[b]
    if mode=='write':
        im = Image.frombytes(layout,(w,h),Path(src).read_bytes())
        im.save(dst,format=kind.upper())
    else:
        try:
            with Image.open(src) as im:
                assert im.size==(w,h) and im.format==kind.upper()
                Path(dst).write_bytes(im.convert(layout).tobytes())
        except (OSError,ValueError,SyntaxError) as error:
            print(type(error).__name__,str(error),file=sys.stderr)
            sys.exit(42)


def vips(args):
    try:
        import pyvips
    except (ImportError,OSError):
        print('pyvips no disponible')
        return
    pyvips.cache_set_max(0)
    import mutation
    for source in args:
        data = Path(source).read_bytes()
        try:
            im = pyvips.Image.new_from_buffer(data,'',access='random')
        except pyvips.Error as error:
            print(Path(source).name,'sin cargador',str(error).strip())
            continue
        assert im.bands in (3,4) and im.format=='uchar'
        expected = mutation.model(data)
        if im.bands==3:
            expected=bytes(v for i,v in enumerate(expected) if i%4!=3)
        assert bytes(im.write_to_memory())==expected
        assert bytes(im.crop(1,0,2,1).write_to_memory())==expected[im.bands:3*im.bands]
        print(Path(source).name,'imagen y región verificadas')


def restrict():
    for key,cap in ((resource.RLIMIT_CORE,0),(resource.RLIMIT_AS,2**30),
                    (resource.RLIMIT_FSIZE,2**23),(resource.RLIMIT_CPU,5)):
        resource.setrlimit(key,(cap,cap))


def generate(w,h,b,depth=None):
    result = bytearray()
    for i in range(w*h):
        x,y = i%w,i//w
        if depth:
            result.append((x+3*y)%(1<<depth))
        else:
            r = [((17*x+53*c+37*y+11)%256) for c in range(b)]
            if b == 4:
                r[-1] = [0,1,73,128,254,255][i%6]
            result.extend(r)
    return bytes(result)


def invoke(command,mode,kind,src,dst,w,h,b,*rest):
    assert src.is_file() and not dst.exists()
    completed = subprocess.run([*command,mode,kind,src,dst,str(w),str(h),str(b),*rest],
        capture_output=True,timeout=12,preexec_fn=restrict,
        env={**os.environ,'GOMAXPROCS':'1','MALLOC_ARENA_MAX':'1'})
    return completed


def build(out,header):
    assert sha256(header.read_bytes()).hexdigest()==QOI_HEADER and header.name=='qoi.h'
    subprocess.run(['nexo','lock','--check'],cwd=HERE,check=True)
    subprocess.run(['nexo','check'],cwd=HERE,check=True)
    subprocess.run(['nexo','fmt','.','--check'],cwd=HERE,check=True)
    subprocess.run(['nexo','build','--no-hot','--stack','8','--map-path',f'{ROOT.parent}=project',
                    '-o',out/'client'],cwd=HERE,check=True)
    subprocess.run(['gcc','-O3','-DNDEBUG',HERE/'qoi.c','-I',header.parent,'-o',out/'qoi'],check=True)
    subprocess.run(['go','build','-mod=readonly','-o',out/'go','.'],cwd=HERE/'go',check=True)
    subprocess.run(['cargo','build','--release','--locked','--bin','interop','--target-dir',out/'cargo'],
                   cwd=RUST,check=True)


def engines(out):
    return {'N':[out/'client'],'R':[out/'cargo/release/interop'],'C':[out/'qoi'],
            'P':[sys.executable,'-B',HERE/'run.py','--pillow'],'G':[out/'go']}


def produced():
    for order in ['top','bottom']:
        w,h=33,3
        for kind in ['bgr24','bgrx32','bgra32','1','4','8','rgb555','rgb565']:
            b = 1 if kind.isdigit() else 4 if kind=='bgra32' else 3
            raw = generate(w,h,b,int(kind) if kind.isdigit() else None)
            yield f'{kind}-{order}',kind,'bmp',raw,w,h,b,order
        for kind in ('rgb555','rgb565'):
            raw = bytes((255 if (i//3)%(1<<(1+i%3)) >= 1<<(i%3) else 0) for i in range(w*h*3))
            yield f'{kind}-primary-{order}',kind,'bmp',raw,w,h,3,order
    for kind in ['srgb','linear']:
        for b in (3,4):
            raw = generate(13,3,b)
            initial = bytes((0,0,0,255)[:b])
            raw = initial*63+raw+initial*68
            yield f'{kind}-{b}',kind,'qoi',raw,17,10,b,'top'


def verify_nexo(kind,raw,w,h,b,order,wire):
    import vectors
    import qoi_vectors
    if kind in ('srgb','linear'):
        wanted = qoi_vectors.encode(raw,w,h,b,int(kind=='linear'))
    elif kind.isdigit():
        depth = int(kind)
        palette = [tuple((17*i+53*c+11)%256 for c in range(3)) for i in range(1<<depth)]
        rows = [vectors.indexed(raw[i:i+w],depth) for i in range(0,w*h,w)]
        body = b''.join(row+bytes((-len(row))%4) for row in (rows if order=='top' else reversed(rows)))
        wanted = vectors.bmp(w,h,depth,body,colors=palette,top=order=='top')
    else:
        op={'bgr24':3,'bgrx32':4,'bgra32':5,'rgb555':7,'rgb565':9}[kind]
        wanted=vectors.bmp_write(raw,w,h,b,op,order=='top')
    assert wire==wanted,(kind,len(wire),len(wanted))


def execute(out,build_dir):
    import mutation
    import cases
    cmds = engines(build_dir)
    report = {}
    for name,kind,fmt,raw,w,h,b,order in produced():
        source,wire = [out/(name+'.'+suffix) for suffix in ('raw',fmt)]
        source.write_bytes(raw)
        r = invoke(cmds['N'],'write',kind,source,wire,w,h,b,order)
        assert r.returncode==0,r
        verify_nexo(kind,raw,w,h,b,order,wire.read_bytes())
        expected = mutation.model(wire.read_bytes())
        assert len(expected)==w*h*4
        row = {'bytes':wire.stat().st_size,'sha256':sha256(wire.read_bytes()).hexdigest()}
        for engine in ('PRG' if fmt=='bmp' else 'PRC'):
            target = out/(name+'.'+engine)
            result = invoke(cmds[engine],'read',fmt,wire,target,w,h,4)
            if engine=='G' and kind in ('rgb555','rgb565'):
                assert result.returncode==42 and b'bmp: unsupported BMP image' in result.stderr,result
                row[engine]='unsupported-16'
                continue
            assert result.returncode==0 and not result.stdout and not result.stderr,result
            actual = target.read_bytes()
            if engine=='P' and kind in ('rgb555','rgb565'):
                assert actual==cases.floor16(w,h,kind,order=='top',wire.read_bytes())
                assert (actual==expected)==('primary' in name)
            else:
                assert actual==expected,(name,engine)
            row[engine]='floor' if actual!=expected else 'ok'
        assert list(row.values()).count('ok')>= (1 if 'floor' in row.values() else 2)
        report[name] = row
    for fmt in ['bmp','qoi']:
        for engine in ('PRG' if fmt=='bmp' else 'PRC'):
            for b in [1,3,4] if fmt=='bmp' and engine!='G' else [3,4]:
                w,h = 33,3
                raw = generate(w,h,b)
                name = f'{engine}-{fmt}-{b}'
                source,wire,target = [out/(name+'.'+suffix) for suffix in ('raw',fmt,'rgba')]
                source.write_bytes(raw)
                result = invoke(cmds[engine],'write',fmt,source,wire,w,h,b)
                assert result.returncode==0,result
                result = invoke(cmds['N'],'read',fmt,wire,target,w,h,4)
                row = {'bytes':wire.stat().st_size,'sha256':sha256(wire.read_bytes()).hexdigest()}
                encoded = wire.read_bytes()
                expected = mutation.model(encoded)
                assert result.returncode==0 and not result.stdout and target.read_bytes()==expected,result
                uses_alpha = b==4 and (fmt=='qoi' or engine=='R')
                actual = bytearray()
                for i in range(0,len(raw),b):
                    actual.extend(raw[i:i+3] if b>=3 else raw[i:i+1]*3)
                    actual.append(raw[i+3] if uses_alpha else 255)
                assert actual==expected,name
                if fmt=='qoi':
                    assert encoded[12:14]==bytes((b,int(engine=='P')))
                else:
                    assert int.from_bytes(encoded[14:18],'little')==(108 if uses_alpha else 40)
                    assert int.from_bytes(encoded[28:30],'little')==b*8
                row['N']='ok'
                report[name] = row
    diff = {}
    for name,w,h,data in cases.table():
        fmt = 'bmp' if data[:2]==b'BM' else 'qoi'
        source=out/('case-'+name+'.'+fmt)
        source.write_bytes(data)
        row={'wire':data.hex()}
        try:
            expected = mutation.model(data).hex()
        except mutation.Reject as error:
            expected = str(error)
        for engine in ('NPRG' if fmt=='bmp' else 'NPRC'):
            target=out/('case-'+name+'.'+engine)
            result=invoke(cmds[engine],'read',fmt,source,target,w,h,4)
            if engine=='N' and result.stdout:
                assert result.returncode==0 and not result.stderr and not target.exists()
                actual = result.stdout.decode().strip().replace('Kind.','').replace('Field.','')
            elif result.returncode==42 and engine in 'PRG':
                assert not target.exists() and result.stderr
                actual = 'error '+result.stderr.decode().strip().replace(str(source),'<archivo>')
            else:
                assert result.returncode==0 and not result.stderr and not result.stdout,result
                actual = target.read_bytes().hex()
            row[engine]=actual
        assert row['N']==expected,(name,row['N'],expected)
        diff[name]=row
    assert len(report)==38 and len(diff)==30
    return dict(files=report,probes=diff,pillow=version('Pillow'))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Se requieren aserciones activas.')
    if sys.argv[1:2]==['--vips']:
        vips(sys.argv[2:])
        sys.exit(0)
    if sys.argv[1:2]==['--pillow']:
        pillow(sys.argv[2:])
        sys.exit(0)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--built',type=Path)
    p.add_argument('--header',type=Path)
    args = p.parse_args()
    folder = args.work.resolve()
    folder.mkdir(parents=True)
    tools = args.built.resolve() if args.built else folder
    if not args.built:
        if not args.header:
            p.error('Falta --header con la ruta de qoi.h')
        build(tools,args.header.resolve())
    report = execute(folder,tools)
    (folder/'interop.json').write_text(json.dumps(report,indent=2)+'\n')
    assert report==json.loads((HERE/'interop.json').read_text()),'Consultar los dos informes antes de aceptar un cambio de motor.'
    subprocess.run([sys.executable,'-B',HERE/'run.py','--vips',folder/'bgr24-top.bmp',
                    folder/'bgra32-top.bmp',folder/'srgb-4.qoi'],check=True,preexec_fn=restrict,
                   timeout=12,env={**os.environ,'VIPS_CONCURRENCY':'1'})
    print(len(report['files']),'archivos comprobados y',len(report['probes']),'sondas adicionales')
