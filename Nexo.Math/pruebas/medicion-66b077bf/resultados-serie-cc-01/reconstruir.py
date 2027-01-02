#!/usr/bin/env python3
"""Reconstruye diagnóstico e índice de la serie 66/66_gcc desde sus JSONL."""
import argparse, csv, json, statistics
from pathlib import Path


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input-dir',type=Path,default=Path(__file__).resolve().parent)
    ap.add_argument('--output-dir',type=Path,default=None)
    a=ap.parse_args(); src=a.input_dir.resolve(); out=(a.output_dir or src).resolve(); out.mkdir(parents=True,exist_ok=True)
    def load(n):
        return [json.loads(x) for x in (src/n).read_text(encoding='utf-8').splitlines() if x.strip()]
    rows,ctx,sums=load('muestras.jsonl'),load('contexto.jsonl'),load('resumenes.jsonl')
    useful=[r for r in rows if r['fase']=='útil']; keys=('user','nice','system','idle','iowait','irq','softirq','steal')
    def stat(s):
        d={}
        for l in (s or '').splitlines():
            p=l.split()
            if len(p)==2:
                try:d[p[0]]=int(p[1])
                except ValueError: pass
        return d
    blocks=[]
    if len(ctx)%2: raise ValueError('contexto sin pareja completa')
    for i in range(0,len(ctx),2):
        x,y=ctx[i:i+2]; k=(x['caso'],x['serie'],x['ronda'])
        if (x['momento'],y['momento'],k)==('inicio','fin',(y['caso'],y['serie'],y['ronda'])) is False: raise ValueError(f'contexto desordenado {i//2}')
        d={n:y['ticks'][n]-x['ticks'][n] for n in keys}; total=sum(d.values()); c0,c1=stat(x.get('cpu.stat')),stat(y.get('cpu.stat'))
        gg=[r for r in useful if (r['caso'],r['serie'],r['ronda'])==k]
        ps={}
        for r in gg:
            cpu=r['user_us']+r['system_us']; ps[r['programa']]={'ns':r['ns'],'user_us':r['user_us'],'system_us':r['system_us'],'rss_kib':r['rss_kib'],'wall_over_user_system':r['ns']/(cpu*1000) if cpu else None}
        blocks.append({'caso':k[0],'ronda':k[2],'delta_ticks':d,'delta_total_ticks':total,'delta_steal_ticks':d['steal'],'steal_over_total':d['steal']/total if total else None,'wall_context_ns':y['monotonic_ns']-x['monotonic_ns'],'throttling_delta':{n:c1.get(n,0)-c0.get(n,0) for n in ('nr_periods','nr_throttled','throttled_usec')},'programas':ps})
    sm={s['caso']:s for s in sums}; case=[]
    for name in sorted(sm):
        s=sm[name]; x=s['programas']['66_gcc']; y=s['programas']['66']; bb=[b for b in blocks if b['caso']==name]
        short=[r for r in useful if r['caso']==name and r['ns']<100_000_000]
        case.append({'caso':name,'t66/t66_gcc':s['razones']['t66/t66_gcc'],'mediana_razon_pareada':s['razones']['mediana_razon_pareada'],'medianas_posiciones_par':[x for x in s['razones']['medianas_dos_ordenes']],'MAD_rel':{'66_gcc':x['MAD_rel'],'66':y['MAD_rel']},'muestra_corta':s['muestra_corta'],'min_ns_util':min(r['ns'] for r in useful if r['caso']==name),'muestras_menores_100ms':len(short),'rss_max_kib':{'66_gcc':x['rss_kib_max'],'66':y['rss_kib_max']},'estado':s['estado'],'razones_pareadas_por_bloque':s['razones']['razones_pareadas_por_bloque'],'razones_pareadas':s['razones']['razones_pareadas']})
    by=[]
    for n in sorted(sm):
        bb=[b for b in blocks if b['caso']==n]; total=sum(b['delta_total_ticks'] for b in bb); names=('66_gcc','66')
        ratios={p:[b['programas'][p]['wall_over_user_system'] for b in bb if b['programas'].get(p,{}).get('wall_over_user_system') is not None] for p in names}
        by.append({'caso':n,'bloques':len(bb),'delta_steal_ticks':sum(b['delta_steal_ticks'] for b in bb),'delta_total_ticks':total,'steal_over_total_weighted':sum(b['delta_steal_ticks'] for b in bb)/total if total else None,'bloques_con_steal':sum(b['delta_steal_ticks']>0 for b in bb),'delta_nr_throttled':sum(b['throttling_delta']['nr_throttled'] for b in bb),'delta_throttled_usec':sum(b['throttling_delta']['throttled_usec'] for b in bb),'wall_over_user_system_median':{p:statistics.median(v) for p,v in ratios.items() if v}})
    result={'summary':{'rows':len(rows),'useful':len(useful),'contexts':len(ctx),'blocks':len(blocks),'return_codes':{str(k):sum(r['estado']==k for r in rows) for k in sorted({r['estado'] for r in rows})},'bad_controls':sum(not r.get('control_correcto',False) for r in rows),'series':len(sums),'MAD_over_5_pct':sum(s['MAD_supera_5_pct'] for s in sums),'short_series':sum(bool(s['muestra_corta']) for s in sums),'short_useful_samples':sum(r['ns']<100_000_000 for r in useful),'all_summary_states':sorted({s['estado'] for s in sums})},'cases':case,'block_context':blocks,'case_context':by}
    (out/'diagnostico.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with (out/'indice-casos.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f); w.writerow(['caso','t66/t66_gcc','mediana_razon_pareada','mad_rel_66_gcc','mad_rel_66','min_ns_util','n_muestras_lt_100ms','estado'])
        for c in case:w.writerow([c['caso'],c['t66/t66_gcc'],c['mediana_razon_pareada'],c['MAD_rel']['66_gcc'],c['MAD_rel']['66'],c['min_ns_util'],c['muestras_menores_100ms'],c['estado']])
    print(json.dumps(result['summary'],ensure_ascii=False))
if __name__=='__main__':main()
