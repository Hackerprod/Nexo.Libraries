"""Ensayos Linux separados de los costes de producto. Requiere strace y /proc."""
from hashlib import sha256
import argparse
import os
from pathlib import Path
import resource
import select
import signal
import struct
import subprocess
import time

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FLOW = ROOT/'examples/flow'
INTERPRETER = ['nexo','run','--no-hot','--']
DATA = b'\x00\xff\x0a\x0dA'
OK = b'Ok(())\n'
ERROR = b'Err(-9299)\n'
PHOTO = Path('/usr/share/matplotlib/mpl-data/sample_data/grace_hopper.jpg')


def execute(command,*args,cwd=HERE,**kw):
    return subprocess.run([*command,*args],cwd=cwd,stdin=subprocess.DEVNULL,
                          capture_output=True,timeout=30,**kw)


def expect(command,*args,stdout=OK,stderr=b'',**kw):
    result = execute(command,*args,**kw)
    assert result.returncode==0 and result.stdout==stdout and result.stderr==stderr,result
    return result.stdout


def restrict(size=None,fds=None):
    def before():
        if size is not None:
            signal.signal(signal.SIGXFSZ,signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE,(size,size))
        if fds is not None:
            resource.setrlimit(resource.RLIMIT_NOFILE,(fds,fds))
    return before


def build(path,target):
    for cmd in (['check'],['fmt','.','--check'],['test'],['test','--doc']):
        subprocess.run(['nexo',*cmd],cwd=path,check=True)
    if (path/'nexo.lock').is_file():
        subprocess.run(['nexo','lock','--check'],cwd=path,check=True)
    subprocess.run(['nexo','build','--no-hot','--stack','8','--map-path',f'{ROOT.parent}=project',
                    '-o',target],cwd=path,check=True)


def files(out,command):
    sink = out/'sink.bin'
    sink.write_bytes(bytes(79))
    expect(command,'write',sink)
    assert sink.read_bytes()==DATA
    expect(command,'early',sink,stdout=b'Err(-1)\n')
    assert sink.read_bytes()==b''
    expect(command,'parts',sink)
    assert sink.read_bytes()==DATA
    expect(command,'stdout',stdout=DATA,stderr=OK)
    payload = bytes(range(256))*513+b'x\0'
    assert len(payload)==131330
    src = out/'payload.bin'
    src.write_bytes(payload)
    expect(command,'copy',src,sink)
    assert sink.read_bytes()==payload


def closed(out,command,default):
    r,w = os.pipe()
    os.close(r)
    try:
        result = subprocess.run([*command,'stdout'],cwd=HERE,stdout=w,stderr=subprocess.PIPE,
                                timeout=30,restore_signals=default)
    finally:
        os.close(w)
    sig = default and command!=INTERPRETER
    if sig:
        assert result.returncode==-signal.SIGPIPE,result
    else:
        assert result.returncode==1 and b'Err(-9002)' in result.stderr,result
    fifo = out/'no-reader'
    os.mkfifo(fifo)
    fd = os.open(fifo,os.O_NONBLOCK|os.O_RDONLY)
    with subprocess.Popen([*command,'pipe',fifo],cwd=HERE,restore_signals=default,
                          stdout=subprocess.PIPE,stdin=subprocess.PIPE,stderr=subprocess.PIPE) as p:
        ready = select.select([p.stdout],[],[],15)[0]
        os.close(fd)
        if not ready or p.stdout.readline()!=b'P\n':
            p.kill()
            raise AssertionError(p.communicate())
        stdout,stderr = p.communicate(b'GO\n',timeout=10)
        if sig:
            assert p.returncode==-signal.SIGPIPE and not stdout and not stderr
        else:
            assert p.returncode==0 and stdout==ERROR and not stderr
    fifo.unlink()
    print('Sin lectores',command[0],'predeterminada' if default else 'ignorada',
          result.returncode,result.stderr.splitlines()[:1],p.returncode,stdout)


def blocked(out,exe):
    # Sólo en la copia de diagnóstico se prueba la promesa indebida de #79.
    probe = out/'probe'
    probe.mkdir()
    (probe/'nexo.toml').write_bytes((HERE/'nexo.toml').read_bytes())
    src = (HERE/'main.n').read_text()
    assert src.count('with no_suspend')==1
    (probe/'main.n').write_text(src.replace('with no_suspend','with no_block, no_suspend'))
    subprocess.run(['nexo','check'],cwd=probe,check=True)
    with subprocess.Popen([exe,'full'],stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
        end = time.monotonic()+5
        while True:
            tasks = Path(f'/proc/{p.pid}/task')
            names = [(t/'wchan').read_text().strip() for t in tasks.iterdir()]
            if any('pipe_write' in name for name in names):
                break
            if time.monotonic()>end:
                p.kill()
                raise AssertionError(names)
            select.select([],[],[],0.005)
        stdout,stderr = p.communicate(timeout=10)
        assert p.returncode==0 and stdout==b'M'*1048576 and stderr==OK
    print('Espera de stdout',names,'bytes entregados',len(stdout))


def failures(out,exe):
    sink = out/'sink.bin'
    expect([exe],'file',sink,preexec_fn=restrict(size=3),stdout=ERROR)
    assert sink.read_bytes()==DATA[:3]
    expect([exe],'file',sink,preexec_fn=restrict(fds=4),stdout=ERROR)
    assert sink.read_bytes()==DATA
    for n,stdout in enumerate([ERROR,OK],1):
        args = ['strace','-f','-P',sink,'-e',f'inject=close:error=EIO:when={n}']
        r = execute(args,exe,'file',sink,env={**os.environ,'LC_ALL':'C'})
        assert r.returncode==0 and r.stdout==stdout and r.stderr.count(b'(INJECTED)')==1,r
        assert b'EIO' in r.stderr and sink.read_bytes()==DATA
        (out/f'close-{n}.log').write_bytes(r.stderr)
        print('EIO simulado',n,stdout)


def fifo_input(out,exe,raw,payload):
    fifo = out/'input'
    os.mkfifo(fifo)
    temp = out/'fifo.tmp'
    target = out/'fifo.qoi'
    # Abrir ambos extremos antes de escribir impide que la preparación bloquee
    # indefinidamente si falla la apertura en el consumidor.
    channel = os.open(fifo,os.O_RDWR|os.O_NONBLOCK)
    with subprocess.Popen([exe,fifo,temp,target],stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
        start = time.monotonic()
        index = pos = 0
        try:
            while pos<len(payload):
                canwrite = select.select([],[channel],[],.2)[1]
                assert time.monotonic()-start<25 and p.poll() is None
                if not canwrite:
                    continue
                count = [1,3,2,17,5,2011,65,4093][index%8]
                pos += os.write(channel,payload[pos:pos+count])
                if index<8:
                    select.select([],[],[],.003)
                index += 1
        finally:
            os.close(channel)
        stdout,stderr = p.communicate(timeout=25)
        assert p.returncode==0 and not stderr and not temp.exists(),(stdout,stderr)
    assert stdout==f'Ok({target.stat().st_size})\n'.encode()
    with Image.open(target) as im:
        np.testing.assert_array_equal(np.asarray(im.convert('RGB')),raw)
    fifo.unlink()
    return target.read_bytes()


def bitmap(w,h,top):
    y,x,c = np.ogrid[:h,:w,:3]
    raw = ((17*x+37*y+53*c+11)%256).astype('u1')
    rows = raw if top else raw[::-1]
    pad = bytes((-3*w)%4)
    body = b''.join(row[:,::-1].tobytes()+pad for row in rows)
    header = struct.pack('<2sIII IiiHHIIiiII',b'BM',54+len(body),0,54,40,w,-h if top else h,
                         1,24,0,len(body),0,0,0,0)
    return raw,header+body


def publish(out,exe):
    raw,bmp = bitmap(2141,11,True)
    qoi = fifo_input(out,exe,raw,bmp)
    print('FIFO',len(bmp),'bytes BMP a',len(qoi),'bytes QOI',sha256(qoi).hexdigest())
    source,temp,target = [out/name for name in ('source','private.tmp','new.qoi')]
    prior = out/'previous'
    old = b'contenido del documento anterior'
    prior.write_bytes(old)
    source.write_bytes(bitmap(3,2,True)[1])
    for command in (INTERPRETER,[exe]):
        result = execute(command,source,temp,target,cwd=FLOW)
        assert result.returncode==0 and not result.stderr and result.stdout.startswith(b'Ok('),result
        with Image.open(target) as im:
            np.testing.assert_array_equal(np.asarray(im.convert('RGB')),bitmap(3,2,True)[0])
        target.unlink()
    temp.write_bytes(old)
    expect([exe],source,temp,target,stdout=b'Err(Failure.Temporary)\n')
    assert temp.read_bytes()==old and not target.exists()
    temp.unlink()

    def invalid(content,msg,**opts):
        source.write_bytes(content)
        for dest in (target,prior):
            result = execute([exe],source,temp,dest,**opts)
            assert result.returncode==0 and not result.stderr and msg in result.stdout,result
            assert not temp.exists() and not target.exists() and prior.read_bytes()==old
        print('Rechazo preservado',msg,result.stdout.rstrip())

    invalid(b'xyz',b'Kind.UnknownFormat')
    invalid(bmp[:-1],b'Kind.Truncated')
    invalid(qoi[:-1]+b'\0',b'Kind.InvalidMarker')
    invalid(qoi+b'\x01',b'Kind.TrailingData')
    invalid(bmp,b'Failure.File(-9299)',preexec_fn=restrict(size=3))
    invalid(bmp,b'Failure.File(-9299)',preexec_fn=restrict(fds=5))
    source.write_bytes(qoi)
    result = execute([exe],source,temp,prior)
    assert b'Err(Failure.File(' in result.stdout and not temp.exists() and prior.read_bytes()==old,result
    source.write_bytes(bitmap(4,5,False)[1])
    trace = execute(['strace','-f','-e','trace=openat,creat'],exe,source,temp,target)
    assert trace.returncode==0 and trace.stdout==b'Err(Failure.Order)\n' and os.fsencode(temp) not in trace.stderr
    assert not temp.exists() and not target.exists()
    # BMP sintácticamente válido, desplazamiento superior a la cuota local de cabecera.
    gap = 65536
    too_long = bytearray(bmp[:54]+bytes(gap)+bmp[54:])
    struct.pack_into('<I',too_long,2,len(too_long))
    struct.pack_into('<I',too_long,10,54+gap)
    invalid(too_long,b'Kind.HeaderLimit')


def photo(out,exe,path):
    assert sha256(path.read_bytes()).hexdigest()=='a8ca6d734765703b09728ab47fe59f473d93ae3967fc24c7c0288c3c7adb7130'
    with Image.open(path) as im:
        rgb = im.convert('RGB')
        rgb.save(out/'photo.bmp')
        raw = np.asarray(rgb,np.float32)
    hwc = (raw-np.array([1,2,3],np.float32))*np.array([.25,-.5,1],np.float32)
    expected = b''.join((1024+4*t).astype('<u2').tobytes() for t in (hwc,hwc.transpose(2,0,1)))
    (out/'expected.bin').write_bytes(expected)
    expect([exe],'--photo',out/'photo.bmp',out/'expected.bin',stdout=b'Valores verificados 1843200\n')
    print('NumPy',np.__version__,raw.shape,len(expected)//2,sha256(expected).hexdigest())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--photo',type=Path,default=PHOTO)
    p.add_argument('--built',type=Path,help='Directorio con flow e iocheck ya compilados')
    args = p.parse_args()
    out = args.work.resolve()
    out.mkdir(parents=True,mode=0o700)
    path = args.built.resolve() if args.built else out
    io,flow = path/'iocheck',path/'flow'
    if not args.built:
        build(HERE,io)
        build(FLOW,flow)
    for command in (INTERPRETER,[io]):
        files(out,command)
        closed(out,command,True)
    closed(out,[io],False)
    blocked(out,io)
    failures(out,io)
    for cmd in (INTERPRETER,[flow]):
        expect(cmd,cwd=FLOW,stdout='Icono, atlas, índices, editor y tensor verificados\n'.encode())
    publish(out,flow)
    photo(out,flow,args.photo)
    print('E/S y aplicaciones verificadas')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Se requieren aserciones activas.')
    main()
