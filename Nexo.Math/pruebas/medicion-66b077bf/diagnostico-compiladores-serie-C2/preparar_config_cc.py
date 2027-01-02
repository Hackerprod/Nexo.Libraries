#!/usr/bin/env python3
"""Genera una configuración de serie para 66 propio frente a 66 GCC."""
import argparse,hashlib,json
from pathlib import Path

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 a=argparse.ArgumentParser(description=__doc__)
 a.add_argument('--base-config',type=Path,required=True)
 a.add_argument('--contrast-rep0',type=Path,required=True)
 a.add_argument('--gcc-main',type=Path,required=True)
 a.add_argument('--gcc-qr',type=Path,required=True)
 a.add_argument('--out',type=Path,required=True)
 x=a.parse_args();cfg=json.loads(x.base_config.read_text());pair=json.loads(x.contrast_rep0.read_text())
 rows={r['caso']:r for r in pair['casos']}
 main=x.gcc_main.resolve();qr=x.gcc_qr.resolve()
 cfg['programas']={'66_gcc':{'path':str(main),'sha256':sha(main)},
                   '66':cfg['programas']['66'],
                   '66_gcc_QR':{'path':str(qr),'sha256':sha(qr)},
                   '66_QR':cfg['programas']['66_QR']}
 for c in cfg['casos']:
  r=rows[c['nombre']]
  if not r['stdout_iguales'] or not r['codigos_iguales']:
   raise SystemExit('rep0 control mismatch in '+c['nombre'])
  c['sumas']={'66_gcc':c['sumas']['66'],'66':c['sumas']['66']}
  c['salidas_sin_reloj_sha256']={'66_gcc':r['salidas']['66_gcc']['stdout_sha256'],
                                 '66':r['salidas']['66']['stdout_sha256']}
 x.out.parent.mkdir(parents=True,exist_ok=True)
 x.out.write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({'cases':len(cfg['casos']),'programs':sorted(cfg['programas']),
                   'config_sha256':sha(x.out),'base_config_sha256':sha(x.base_config)}))
if __name__=='__main__':main()
