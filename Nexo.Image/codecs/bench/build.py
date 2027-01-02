"""Compilación fijada, sin escribir en el árbol de producto."""
import argparse
from hashlib import sha1
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tomllib

from design import HERE,ROOT,REPO,VERSION,QOI,calendar,digest,inventory,manifest,read,require,signature,write
import inputs
import diagnosis

TREES = ('Nexo.Image','Nexo.UI','Nexo.Compression')
FLAGS = {
    'N':['build','--no-hot','--stack','8','--map-path','<raíz>=project'],
    'Q':['-O3','-DNDEBUG','-I','<externo>'],
    'R':['build','--release','--locked','--bin','imagebench','--target-dir','<destino>'],
    'launch':['-std=c11','-O2','-Wall','-Wextra','-Werror'],
}
DEPS = {'image':('0.3.0','053fbac89aab3f56641e707e94ff3002117da59d9236f799dfb7647aec7e4642'),
        'compression':('0.1.0','54c736cf21fbd4bf568565d8e184796f1d4e77a0884f30487e4d75ee76f3d4e9'),
        'codecs':('0.3.0','7a7efa794b893b8b4a26fb314e7aada5bb446d3feb4d093ca175f41f64897ab7')}
ARTIFACTS = ['N','R','Q','launch','launch.c','nexo.c']
CLEAN = ('RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER',
         'CARGO_PROFILE_RELEASE_OPT_LEVEL','CARGO_BUILD_TARGET','LD_PRELOAD','CFLAGS','CPPFLAGS','LDFLAGS')


def capture(*args,cwd=REPO):
    return subprocess.check_output(args,cwd=cwd,text=True).strip()


def sources():
    areas=[ROOT/'bench/launch.c',ROOT/'codecs/tests/vectors.py']
    for dep in [REPO/'Nexo.Compression',ROOT,ROOT/'codecs',HERE/'nexo']:
        for child in dep.rglob('*.n'):
            parents = [p for p in child.parents if p!=dep and dep in p.parents]
            if not any((d/'nexo.toml').is_file() for d in parents):
                areas.append(child)
        areas.append(dep/'nexo.toml')
        if (dep/'nexo.lock').exists():
            areas.append(dep/'nexo.lock')
    areas.extend(HERE.glob('*.py'))
    areas.extend([HERE/'reference.c',HERE/'oracle.json'])
    areas.extend(HERE/'rust'/name for name in ('Cargo.toml','Cargo.lock','src/main.rs'))
    require(all(p.is_file() and not p.is_symlink() for p in areas),'Fuente ausente o enlazada')
    return {p.relative_to(REPO).as_posix():digest(p) for p in sorted(set(areas))}


def git_snapshot(revision):
    require(bool(re.fullmatch('[0-9a-f]{40}',revision)),'Se requiere SHA completo de instrumentos')
    require(capture('git','rev-parse','--verify',revision+'^{commit}')==revision,'Objeto de publicación')
    tree=capture('git','ls-tree','-r',revision,'--',*TREES)
    lines = {}
    for row in tree.splitlines():
        fields,name=row.split('\t',1)
        mode,kind,oid=fields.split()
        require(mode in ('100644','100755') and kind=='blob',name)
        lines[name]=oid
    return lines


def check_commit(revision,active):
    # Se aceptan resultados y documentación posteriores, nunca una fuente ejecutada distinta.
    tree=git_snapshot(revision)
    for name in active:
        data=(REPO/name).read_bytes()
        oid=sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        require(tree.get(name)==oid,('Fuente fuera de la revisión',name))
    return dict(revision=revision,count=len(tree),git_inventory=signature(tree))


def compiler():
    require('NEXO_REF' in os.environ,'Falta NEXO_REF')
    tree=Path(os.environ['NEXO_REF']).resolve()
    info=json.loads(capture('nexo','version','--json'))
    require(info==dict(version='0.9.0',revision=VERSION,dirty=False),'Identidad de Nexo')
    require(capture('git','rev-parse','HEAD',cwd=tree)==VERSION and
            not capture('git','status','--porcelain',cwd=tree),'Revisión o limpieza del compilador')
    return dict(info=info,tree=str(tree),std=manifest(tree/'compilador/std'),runtime=manifest(tree/'compilador/rt'))


def tool(path,version):
    executable=Path(shutil.which(path)).resolve()
    return dict(path=str(executable),sha256=digest(executable),version=version)


def dependencies():
    packages=tomllib.loads((HERE/'nexo/nexo.lock').read_text())['package']
    got = {p['name']:(p['version'],p['checksum'].removeprefix('sha256:')) for p in packages}
    require(got==DEPS and len(packages)==3,'Bloqueos de imagen')
    rust=tomllib.loads((HERE/'rust/Cargo.lock').read_text())['package']
    crates={p['name']:p['version'] for p in rust}
    require(crates['image']=='0.25.10' and crates['qoi']=='0.4.1','Dependencias Rust')
    return dict(nexo=packages,rust=rust)


def tools(header):
    require(sys.version_info[:3]==(3,12,14) and platform.machine()=='x86_64' and sys.platform=='linux',
            'Se requiere Python 3.12.14 en Linux x86-64')
    require(header.name=='qoi.h' and digest(header)==QOI,'Referencia C distinta')
    require(not [k for k in CLEAN if os.getenv(k)],'Opciones adicionales de compilación')
    gcc=capture('gcc','-dumpfullversion')
    rust=capture('rustc','-vV')
    require(gcc=='14.2.0' and rust.startswith('rustc 1.99.1 ') and 'x86_64-unknown-linux-gnu' in rust,
            'Versiones de compiladores')
    nex=compiler()
    result={'nexo':tool('nexo',nex['info']),'compiler':nex,
            'python':tool(sys.executable,sys.version),'gcc':tool('gcc',capture('gcc','--version')),
            'gcc_target':capture('gcc','-dumpmachine'),'gcc_version':gcc,
            'rustc':tool('rustc',rust),'cargo':tool('cargo',capture('cargo','--version')),
            'linker':tool('ld',capture('ld','--version')),
            'libc':platform.libc_ver()[1],'qoi':dict(path=str(header),sha256=digest(header))}
    if shutil.which('rustup'):
        for key in ('rustc','cargo'):
            real=capture('rustup','which',key)
            result[key]['actual']={'path':real,'sha256':digest(real)}
    return result


def launcher(out):
    # Protocolo de 0.2.0. Comunicar PID por un descriptor privado permite medir
    # incluso en kernels sin /proc/PID/task/PID/children.
    text=(ROOT/'bench/launch.c').read_text()
    for before,after in [
        ('long kib = number(argv[3], 0, 1L << 30);',
         'long kib = 0;\n    int pipefd = (int)number(argv[3], 3, 1L << 30);'),
        ('if (pid == 0) {','if (pid == 0) {\n        close(pipefd);'),
        ('    alarm(seconds);',
         '    alarm(seconds);\n    if (dprintf(pipefd, "%d\\n", (int)pid)<0) kill(pid,SIGKILL);\n    close(pipefd);')
    ]:
        require(text.count(before)==1,before)
        text=text.replace(before,after)
    (out/'launch.c').write_text(text)
    subprocess.run(['gcc',*FLAGS['launch'],out/'launch.c','-o',out/'launch'],check=True)


def inspect(path):
    text=path.read_text()
    require('#define NX_STACK_BYTES 8388608' in text,'Pila de Nexo')
    findings={}
    for pixel in ('Rgb8','Rgba8'):
        match=re.search(r'static [^\n]+ f\d+_Batch_'+pixel+r'\([^\n;]+\)\{\n(.*?)\n\}',text,re.S)
        require(match,'No se encontró el lote emitido')
        body=match[1]
        parts=body.split('nx_time_cpu_ticks()')
        require(len(parts)==3 and parts[1].count('nx_time_ticks()')==2,'Intervalos de CPU y pared')
        measured=parts[1].split('nx_time_ticks()')[1]
        call=re.findall(r'f\d+_Once_'+pixel+r'\(',measured)
        require(len(call)==1 and 'goto ' in measured and '31' in measured and '7' in measured,'Bucle interno')
        findings[pixel]=dict(interval_hash=signature(measured),once=call[0],
                             branches=measured.count('goto '),lines=len(measured.splitlines()))
    return findings


def compile_all(out,header,revision=None):
    out.mkdir(parents=True)
    active=sources()
    commit=check_commit(revision,active) if revision else None
    identity=tools(header)
    packages=dependencies()
    launcher(out)
    for cmd in [['lock','--check'],['fmt','.','--check'],['check'],['test']]:
        subprocess.run(['nexo',*cmd],cwd=HERE/'nexo',check=True)
    nexo=['nexo',*FLAGS['N'][:-1],f'{REPO}=project']
    for name,extra in [('N',[]),('nexo.c',['--emit-c'])]:
        subprocess.run([*nexo,*extra,'-o',out/name],cwd=HERE/'nexo',check=True)
    audit=inspect(out/'nexo.c')
    subprocess.run(['gcc',*FLAGS['Q'][:-1],header.parent,HERE/'reference.c','-o',out/'Q'],check=True)
    subprocess.run(['cargo',*FLAGS['R'][:-1],out/'cargo'],cwd=HERE/'rust',check=True)
    shutil.copy2(out/'cargo/release/imagebench',out/'R')
    model=inputs.generate(out)
    require(model==read(HERE/'oracle.json'),'Oráculo de referencia')
    routes=diagnosis.probe(out,model)
    require(active==sources() and tools(header)==identity,'Cambios durante la construcción')
    metadata=dict(commit=commit,paths=routes,tools=identity,packages=packages,flags=FLAGS,sources=active,
                  inputs=model,data=inventory(out/'data'),calendar=calendar(),audit=audit,
                  products={p:digest(out/p) for p in ARTIFACTS},folder=str(out))
    write(out/'build.json',metadata)
    return metadata


def recheck(folder):
    meta=read(folder/'build.json')
    diagnosis.validate(meta['paths'])
    require(meta['paths']['source']==digest(folder/'probe.c') and meta['paths']['binary']==digest(folder/'probe'),
            'Instrumentación alterada')
    require(meta['folder']==str(folder),'Ruta de ejecutables e instrumentos')
    header=Path(meta['tools']['qoi']['path'])
    require(meta['tools']==tools(header) and meta['flags']==FLAGS and
            meta['packages']==dependencies(),'Herramientas y dependencias')
    require(meta['sources']==sources() and meta['calendar']==calendar(),'Fuentes y calendario')
    if meta['commit']:
        require(meta['commit']==check_commit(meta['commit']['revision'],meta['sources']),'Revisión de entrega')
    require(meta['products']=={p:digest(folder/p) for p in ARTIFACTS} and
            meta['audit']==inspect(folder/'nexo.c') and meta['data']==inventory(folder/'data'),
            'Binarios, datos o bucles alterados')
    return meta


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--header',type=Path,required=True)
    parser.add_argument('--revision')
    args=parser.parse_args()
    compile_all(args.folder.resolve(),args.header.resolve(),args.revision)
    print('Verificación de las identidades',signature(recheck(args.folder.resolve())))
