#!/usr/bin/env python3
"""Cuenta instrucciones bajo Callgrind para 66 propio y GCC, con una repetición."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--config',type=Path,required=True)
 p.add_argument('--gcc-main',type=Path,required=True)
 p.add_argument('--gcc-qr',type=Path,required=True)
 p.add_argument('--symbols',type=Path,required=True)
 p.add_argument('--out',type=Path,required=True)
 p.add_argument('--only-case',default=None,help='solo para inspección del instrumento')
 a=p.parse_args(); cfg=json.loads(a.config.read_text()); a.out.mkdir(parents=True,exist_ok=False)
 rows=[]
 for i,c in enumerate(cfg['casos'],1):
  if a.only_case and c['nombre']!=a.only_case: continue
  qr=bool(c.get('qr')); own=Path(cfg['programas']['66_QR' if qr else '66']['path']); gcc=a.gcc_qr if qr else a.gcc_main
  args=[str(Path(c['entrada'])),*(str(x) for x in c['args']),'1']
  pair={}
  for label,binary in (('66',own),('66_gcc',gcc)):
   stem=f'{i:02d}-{c["nombre"]}-{label}'
   profile=a.out/(stem+'.callgrind')
   cmd=['valgrind','--tool=callgrind','--enable-debuginfod=no',f'--extra-debuginfo-path={a.symbols}',
        '--cache-sim=no','--branch-sim=no','--collect-jumps=no',f'--callgrind-out-file={profile}',str(binary),*args]
   proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
   (a.out/(stem+'.stdout')).write_bytes(proc.stdout)
   (a.out/(stem+'.stderr')).write_bytes(proc.stderr)
   text=profile.read_text(errors='replace') if profile.exists() else ''
   event=re.search(r'^events:\s*(.*)$',text,re.M); summary=re.search(r'^summary:\s*(.*)$',text,re.M)
   if event and summary:
    names=event.group(1).split(); vals=summary.group(1).split()
    counts=dict(zip(names,vals))
   else: counts={}
   # The benchmark prints an internal elapsed field. Keep stdout intact but omit that field from all summaries.
   parts=proc.stdout.decode('ascii','replace').strip().split()
   pair[label]={'returncode':proc.returncode,'stdout_sha256':sha(proc.stdout),'stderr_sha256':sha(proc.stderr),
                'control_tokens':parts[-1:] if parts else [],'callgrind_sha256':sha(profile.read_bytes()) if profile.exists() else None,
                'instruction_counts':counts}
  rows.append({'case':c['nombre'],'input_sha256':c['entrada_sha256'],'qr':qr,'rep':1,'pair':pair,
               'control_equal':pair['66']['control_tokens']==pair['66_gcc']['control_tokens'],
               'returncode_equal':pair['66']['returncode']==pair['66_gcc']['returncode']})
 meta={'config_sha256':sha(a.config.read_bytes()),'nexo_own_and_gcc_paths_excluded':True,
       'units':'Callgrind event counts for complete process, one benchmark repetition, not time or RSS',
       'cases':rows}
 (a.out/'callgrind.json').write_text(json.dumps(meta,indent=2)+'\n')
 print(json.dumps({'cases':len(rows),'control_mismatches':sum(not r['control_equal'] for r in rows),
                   'returncode_mismatches':sum(not r['returncode_equal'] for r in rows)}))
if __name__=='__main__': main()
