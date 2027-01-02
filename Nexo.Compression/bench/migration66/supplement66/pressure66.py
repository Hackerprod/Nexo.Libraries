#!/usr/bin/env python3
"""Pressure-map audit adapted from tests/init/pressure.py (map-level evidence)."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

if not __debug__:
    raise SystemExit('Do not run this auditor with python -O or -OO; assertions in the imported historical pressure module are required.')

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--package', type=Path, required=True)
p.add_argument('--repository', type=Path, required=True)
p.add_argument('--legacy-commit', default='142e0be56c4ead06e9ec0c28fc455f3c37dfa58b')
p.add_argument('--base-compiler', type=Path, required=True)
p.add_argument('--target-compiler', type=Path, required=True)
p.add_argument('--base-ref', type=Path, required=True)
p.add_argument('--target-ref', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
p.add_argument('--cpu', type=int, default=4)
a = p.parse_args()
package, repo, output = a.package.resolve(), a.repository.resolve(), a.output.resolve()
if output.exists() and any(output.iterdir()):
    raise SystemExit(f'output must be new and empty: {output}')
output.mkdir(parents=True, exist_ok=True)
os.sched_setaffinity(0, {a.cpu})
sys.path.insert(0, str(package / 'tests/init'))
spec = importlib.util.spec_from_file_location('historical_pressure', package / 'tests/init/pressure.py')
pressure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pressure)

# Keep exact address/size ownership and complete release separate from the
# strict trace record; Resource Drop order is checked by the paired probes.
def release_any_order(events, maps):
    expected = {(size, addr) for size, addr in maps}
    assert len(expected) == len(maps), maps
    for _ in maps:
        kind, size, addr = events.popleft()
        assert kind == 'free' and (size, addr) in expected, (kind, size, addr, maps)
        expected.remove((size, addr))
    assert not expected, expected

pressure.release = release_any_order
records=[]
drop_order=[]
for label, compiler, ref in (('bc58b9b', a.base_compiler, a.base_ref), ('66b077bf', a.target_compiler, a.target_ref)):
    rootout=output/label; rootout.mkdir()
    env=os.environ.copy(); env.update({'NEXO_REF':str(ref),'NEXO_CACHE':'no','LC_ALL':'C'})
    for key in ('NEXO_PROPIO','NEXO_UNIT','NEXO_RELOAD'): env.pop(key,None)
    version=subprocess.run([str(compiler),'version','--verbose'],env=env,capture_output=True,check=True)
    (rootout/'version.txt').write_bytes(version.stdout+version.stderr)
    legacy_root=rootout/'legacy-tree'; legacy_root.mkdir()
    raw=subprocess.check_output(['git','-C',str(repo),'archive',a.legacy_commit,'--','Nexo.Compression'])
    with tarfile.open(fileobj=__import__('io').BytesIO(raw)) as tf: tf.extractall(legacy_root,filter='data')
    legacy=legacy_root/'Nexo.Compression'
    (legacy/'tests/init').mkdir(parents=True,exist_ok=True)
    shutil.copyfile(package/'tests/init/classic.n',legacy/'tests/init/classic.n')
    targets=[('base',legacy,'tests/init/classic.n',False),('classic',package,'tests/init/classic.n',False),('checked',package,'tests/init/pressure.n',True)]
    tsv=rootout/'pressure.tsv'
    with tsv.open('w') as f:
        print('ruta\testado\tcliente\tlista\ttope_KiB\tmapa_KiB\tintentos\tliberados\tsalida',file=f)
        for case, source_root, source, checked in targets:
            exe=rootout/f'{case}.worker'
            cmd=[str(compiler),'build','--no-hot','--stack','8',source,'-o',str(exe)]
            proc=subprocess.run(cmd,cwd=source_root,env=env,capture_output=True)
            (rootout/f'{case}.build.stdout').write_bytes(proc.stdout)
            (rootout/f'{case}.build.stderr').write_bytes(proc.stderr)
            rec={'compiler':label,'case':case,'argv':cmd,'cwd':str(source_root),'rc':proc.returncode,
                 'stdout_sha256':hashlib.sha256(proc.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(proc.stderr).hexdigest()}
            records.append(rec)
            if proc.returncode: raise RuntimeError((rec,proc.stderr.decode(errors='replace')))
            with tsv.open('a') as f:
                pressure.check(exe,checked,f)
            rec['worker_sha256']=hashlib.sha256(exe.read_bytes()).hexdigest()
            trace_mode='So' if checked else 'S'
            trace_path=exe.with_name(f'{exe.name}-{trace_mode}-65536.trace')
            events,held=pressure.trace(exe,trace_mode,65536)
            ordered=list(events)
            maps=[(size,addr) for kind,size,addr in ordered if kind=='map']
            frees=[(size,addr) for kind,size,addr in ordered if kind=='free' and size!=pressure.HELD]
            assert len(maps)==2 and len(frees)==2
            assert sorted(maps)==sorted(frees), (maps,frees)
            drop_order.append({'compiler':label,'case':case,'worker_sha256':rec['worker_sha256'],
                'mode':trace_mode,'limit_kib':65536,'map_order':[{'id':f'map{i}','size':n,'address':addr} for i,(n,addr) in enumerate(maps)],
                'free_order':[next(f'map{i}' for i,(_,a0) in enumerate(maps) if a0==addr) for _,addr in frees],
                'strict_lifo': [addr for _,addr in frees]==[addr for _,addr in reversed(maps)],
                'trace':trace_path.name,'trace_sha256':hashlib.sha256(trace_path.read_bytes()).hexdigest()})
        shutil.rmtree(legacy_root)
(output/'index.json').write_text(json.dumps(records,sort_keys=True,indent=2)+'\n')
(output/'drop-order.json').write_text(json.dumps(drop_order,sort_keys=True,indent=2)+'\n')
print(f'completed map pressure audit: {len(records)} binaries; no clock measurements')
