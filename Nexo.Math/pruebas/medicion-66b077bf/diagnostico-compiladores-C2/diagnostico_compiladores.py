#!/usr/bin/env python3
"""Contraste sin reloj de salidas 66 propio y GCC para los 23 casos congelados."""
import argparse, hashlib, json, subprocess
from pathlib import Path

def sha(data): return hashlib.sha256(data).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--config',type=Path,required=True)
    ap.add_argument('--gcc-main',type=Path,required=True)
    ap.add_argument('--gcc-qr',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args(); cfg=json.loads(a.config.read_text())
    a.out.mkdir(parents=True,exist_ok=False)
    records=[]
    for i,c in enumerate(cfg['casos'],1):
        qr=bool(c.get('qr')); pair=(('66_QR',a.gcc_qr) if qr else ('66',a.gcc_main))
        input_path=Path(c['entrada'])
        args=[str(input_path),*(str(x) for x in c['args']),'0']
        rec={'caso':c['nombre'],'entrada_sha256':c['entrada_sha256'],'qr':qr,'argumentos':args[1:]}
        outputs={}
        for label,binary in (('66',Path(cfg['programas'][pair[0]]['path'])),('66_gcc',pair[1])):
            proc=subprocess.run([str(binary),*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
            stem=f'{i:02d}-{c["nombre"]}-{label}'
            (a.out/(stem+'.stdout')).write_bytes(proc.stdout)
            (a.out/(stem+'.stderr')).write_bytes(proc.stderr)
            outputs[label]={'returncode':proc.returncode,'stdout_sha256':sha(proc.stdout),'stderr_sha256':sha(proc.stderr)}
        rec['salidas']=outputs
        rec['stdout_iguales']=outputs['66']['stdout_sha256']==outputs['66_gcc']['stdout_sha256']
        rec['codigos_iguales']=outputs['66']['returncode']==outputs['66_gcc']['returncode']
        records.append(rec)
    with (a.out/'contraste.json').open('w') as f: json.dump({'config_sha256':sha(a.config.read_bytes()),'casos':records},f,indent=2); f.write('\n')
    print(json.dumps({'casos':len(records),'diferencias_stdout':sum(not r['stdout_iguales'] for r in records),'diferencias_codigo':sum(not r['codigos_iguales'] for r in records)}))
if __name__=='__main__': main()
