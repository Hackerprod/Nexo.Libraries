#!/usr/bin/env python3
"""Functional target=0 comparison. It never calls the measurement protocol."""
import argparse, filecmp, hashlib, json, os, pathlib, shutil, subprocess, sys
P=argparse.ArgumentParser()
P.add_argument('--package',type=pathlib.Path,required=True)
P.add_argument('--base-compiler',type=pathlib.Path,required=True)
P.add_argument('--target-compiler',type=pathlib.Path,required=True)
P.add_argument('--base-ref',type=pathlib.Path,required=True)
P.add_argument('--target-ref',type=pathlib.Path,required=True)
P.add_argument('--output',type=pathlib.Path,required=True)
P.add_argument('--archives',type=pathlib.Path,required=True)
P.add_argument('--cpu',type=int,default=4)
P.add_argument('--source-commit',default='21d076782fa7366942353c1609618c8b67202fbd')
P.add_argument('--source-tree',default='ccfea930d10c9d0f1ac21b13c909d3853d2548ec')
a=P.parse_args()
ROOT=a.package.resolve(); OUT=a.output.resolve(); OUT.mkdir(parents=True,exist_ok=True)
os.sched_setaffinity(0,{a.cpu}); os.environ['NEXO_CACHE']='no'; os.environ['LC_ALL']='C'
for key in ('NEXO_PROPIO','NEXO_UNIT','NEXO_RELOAD'): os.environ.pop(key,None)
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'tests')]
import run as bench
from plan import plan,source_name
from corpus import corpus
from blockscan import inspect,summary
from readers import python_read

def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def env_for(ref):
 e=os.environ.copy(); e['NEXO_CACHE']='no'; e['NEXO_REF']=str(ref); e['LC_ALL']='C'
 for k in ('NEXO_PROPIO','NEXO_UNIT','NEXO_RELOAD'): e.pop(k,None)
 return e

def build(label,compiler,ref,work):
 (work/'bin').mkdir(parents=True,exist_ok=True); (work/'current').mkdir(exist_ok=True); (work/'sources').mkdir(exist_ok=True); (work/'sink').mkdir(exist_ok=True)
 env=env_for(ref); launch=work/'bin/launch'; worker=work/'bin/nexo-worker'
 subprocess.run(['gcc','-O3','-DNDEBUG','-std=gnu11',ROOT/'bench/launch.c','-o',launch],check=True,env=env)
 if label=='bc58b9b':
  from native import build_c,CFLAGS
  _,include,libs=build_c(work/'bin',a.archives.resolve())
  subprocess.run(['gcc',*CFLAGS,'-Wall','-Wextra',*include,ROOT/'bench/worker.c',*libs,'-o',work/'bin/c-worker'],check=True,env=env)
 trace=work/'build.trace'
 cmd=['strace','-f','-qq','-o',trace,'-e','trace=execve',str(compiler),'build','--no-hot','-o',worker]
 p=subprocess.run(cmd,cwd=ROOT/'bench/nexo',env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 (work/'build.stdout').write_bytes(p.stdout); (work/'build.stderr').write_bytes(p.stderr)
 if p.returncode: raise RuntimeError(f'{label} build rc={p.returncode}: {p.stderr.decode(errors="replace")}')
 version=subprocess.run([str(compiler),'version','--json'],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
 (work/'version.json').write_bytes(version.stdout)
 lines=trace.read_text(errors='replace').splitlines(); execs=[line for line in lines if 'execve(' in line]; external=[line for line in execs if any(x in line for x in ('/gcc','/cc1','/as','/ld'))]; return {'compiler':label,'revision':json.loads(version.stdout).get('revision'),'version_sha256':sha(compiler),'worker_sha256':sha(worker),'trace_sha256':sha(trace),'execve_count':len(execs),'external_c_compiler_execs':len(external),'generator':'C' if external else 'own'}

def materialize(label, work, references, outdir):
 records=[]; (work/'sources').mkdir(exist_ok=True); (work/'current').mkdir(exist_ok=True); (work/'sink').mkdir(exist_ok=True)
 for case in [c for c in plan() if c.engine=='nexo']:
  row=references[case.key]; source=work/'sources'/source_name(case); target=work/'current/output'
  if not source.exists(): raise RuntimeError(f'{label} missing source {case.key}')
  if sha(source)!=row['input_sha']: raise RuntimeError(f'{label} input SHA mismatch {case.key}')
  (work/'current/input').unlink(missing_ok=True); os.link(source,work/'current/input'); target.unlink(missing_ok=True)
  numbers=bench.worker(work,case,0,row['made'])
  ns,calls,used,made,fnv,opens,copies,copied,probe,peak=numbers
  if not target.exists(): raise RuntimeError(f'{label} no output {case.key}')
  raw=target.read_bytes()
  actual_sha=sha(target)
  content=outdir/'content'; content.mkdir(exist_ok=True)
  dst=content/(actual_sha+'.bin')
  if actual_sha!=row['output_sha']:
   shutil.copyfile(target,dst)
   raise RuntimeError(f'{label} output SHA mismatch {case.key} expected={row["output_sha"]} got={actual_sha}; saved {dst}')
  if label=='66b077bf-own':
   baseline=OUT/'captures/base/content'/(actual_sha+'.bin')
   if not baseline.exists() or not filecmp.cmp(target,baseline,shallow=False) or sha(target)!=sha(baseline):
    shutil.copyfile(target,dst)
    raise RuntimeError(f'{label} byte mismatch {case.key}; saved {dst}')
   dst=baseline
  elif dst.exists():
   if not filecmp.cmp(target,dst,shallow=False): raise RuntimeError(f'{label} duplicate differs {case.key}')
  else:
   shutil.copyfile(target,dst)
  if (used,made,fnv)!=(row['used'],row['made'],row['fnv']):
   raise RuntimeError(f'{label} logical counters mismatch {case.key} got={(used,made,fnv)}')
  if case.mode=='file' and (opens,copies,copied)!=(row['opens'],row['copies'],row['copied']):
   raise RuntimeError(f'{label} file counters mismatch {case.key} got={(opens,copies,copied)} expected={(row["opens"],row["copies"],row["copied"])}')
  if case.phase=='ram':
   bench.check_repeat(case,source,(work/'sources'/case.data[0]).read_bytes(),target)
   encoded=source.read_bytes() if case.operation=='d' else raw
   plain=(work/'sources'/case.data[0]).read_bytes()
  else:
   plain=(work/'sources'/case.data).read_bytes()
   encoded=raw if case.operation=='c' else source.read_bytes()
   if python_read(2*case.fmt+1,encoded)!=(len(encoded),plain): raise RuntimeError(f'{label} oracle mismatch {case.key}')
  blocks={} if case.phase=='ram' else summary(inspect(encoded,case.fmt,own=case.operation=='c'))
  if blocks!=row['blocks']: raise RuntimeError(f'{label} block structure mismatch {case.key} got={blocks} expected={row["blocks"]}')
  records.append({'key':case.key,'plan_entry':{'phase':case.phase,'mode':case.mode,'fmt':case.fmt,'data':case.data,'operation':case.operation,'variant':case.variant,'level':case.level,'chunk':case.chunk,'repeat':case.repeat},'target':0,'argv':{'mode':case.mode,'encode':int(case.operation=='c'),'fmt':case.fmt,'level':case.level,'chunk':case.chunk,'repeat':case.repeat,'expected_made':row['made']},'input_sha256':sha(source),'output_sha256':sha(dst),'output_bytes':len(raw),'counters':{'read':used,'made':made,'fnv':fnv,'opens':opens,'copies':copies,'copied':copied},'blocks':blocks,'oracle':'python/zlib 1.3.2 and pinned block scanner; byte output SHA compared to reference from exact 21d0767 base','output_content':actual_sha+'.bin'})
  target.unlink()
  if len(records)%50==0: print(label,len(records),case.key,flush=True)
 return records

basework=OUT/'base'; targetwork=OUT/'target'; baseout=OUT/'captures/base'; targetout=OUT/'captures/target'
for p in (baseout,targetout): p.mkdir(parents=True,exist_ok=True)
meta=[]
meta.append(build('bc58b9b',a.base_compiler.resolve(),a.base_ref.resolve(),basework))
# Run only the source-generation stage once, under the baseline compiler. It uses no clocks.
bench.initial(basework)
source_inventory={p.name:sha(p) for p in (basework/'sources').iterdir() if p.is_file()}
# The target receives byte-identical inputs generated before target results are executed.
targetwork.mkdir(exist_ok=True); (targetwork/'bin').mkdir(exist_ok=True); (targetwork/'current').mkdir(exist_ok=True); (targetwork/'sink').mkdir(exist_ok=True)
shutil.copytree(basework/'sources',targetwork/'sources',dirs_exist_ok=True)
if {p.name:sha(p) for p in (targetwork/'sources').iterdir() if p.is_file()}!=source_inventory: raise RuntimeError('target input copy differs from frozen baseline inputs')
meta.append(build('66b077bf-own',a.target_compiler.resolve(),a.target_ref.resolve(),targetwork))
refs=json.loads((ROOT/'bench/results/cases.json').read_text())
base=materialize('bc58b9b',basework,refs,baseout)
target=materialize('66b077bf-own',targetwork,refs,targetout)
if [r['key'] for r in base] != [r['key'] for r in target]: raise RuntimeError('case set mismatch')
# The target output was cmp-checked against baseline content before its temporary output was removed.
base_content=OUT/'captures/base/content'; target_content=OUT/'captures/target/content'
manifest={'schema':'compression-target0-functional-v1','formal_measurements_started':False,'target_regime':0,'affinity_cpu':a.cpu,'source_package_commit':a.source_commit,'source_package_tree':a.source_tree,'compiler_workers':meta,'shared_input_hashes':source_inventory,'case_count':len(base),'base_results':base,'target_results':target,'deduplicated_content_files':len(list(base_content.glob('*.bin')))}
(OUT/'manifest.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
print('COMPLETE',len(base),'base+target functional target=0; manifest',sha(OUT/'manifest.json'))
