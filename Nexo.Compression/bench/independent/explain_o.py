"""Contrastar cada subida de O y conservar los controles y la fase del mapa observado."""
import argparse
import csv
from fractions import Fraction
import io
import json
from pathlib import Path
import re
import sys
from statistics import median

from tables import read, plain
from datetime import datetime

FIELDS = ['wait4','VmHWM','VmRSS','RssAnon','RssFile','resident','anonymous','file',
          'thread','main','heap','program','libraries','end_minus_peak','peak_minus_current',
          'current_minus_maps','anon_gap','file_gap']
KINDS = ['rss','idle','empty']
ORIGIN = Path('bench/migration/results-c')


def tsv(table):
    buf=io.StringIO()
    csv.writer(buf, delimiter='\t', lineterminator='\n').writerows(table)
    return buf.getvalue().encode()


def requests(report):
    specs=read(report/'selection.json')
    a,b=[{tuple(x) for x in read(report/(file+'.json'))['rss']} for file in ('alerts','again')]
    prior={tuple(x) for x in read(ORIGIN/'decision.json')['persistent_rss']}
    assert sorted(a&b)==sorted(tuple(x) for x in read(report/'decision.json')['persistent_rss'])
    all_growth={(key,'growth',side,key.replace('128.','8.'),side)
                for key in specs if key.startswith('ram.') and '128.' in key for side in 'AB'}
    assert len(all_growth)==12
    result={}
    for key,x,i,y,j in sorted(a|b|prior|all_growth):
        mark=(key,x,i,y,j)
        pair=((y,'main',i),(key,'main',j)) if x=='growth' else ((key,x,i),(key,y,j))
        assert pair not in result and key==pair[1][0]
        result[pair]=[int(mark in v) for v in (a,b,a&b,prior,all_growth)]
    return result


def measured(report):
    data={}
    for series in ['main','repeat']:
        with (report/(series+'.jsonl')).open() as stream:
            for line in stream:
                group=json.loads(line)
                if group['round']<2:
                    continue
                for sample in group['pairs']:
                    index=(series,group['key'],sample['family'],sample['side'])
                    data.setdefault(index,[]).append(tuple(sample[x] for x in KINDS))
    table={}
    for index,values in data.items():
        assert len(values)==16
        table[index]=[int(median(line)) for line in zip(*values,strict=True)]
        assert all(median(line)==num for line,num in zip(zip(*values,strict=True),table[index],strict=True))
    return table


def snapshots(support):
    items={}
    with (support/'memory/pages.tsv').open() as stream:
        for row in csv.DictReader(stream,delimiter='\t'):
            index=(row['key'],row['family'],row['side'],int(row['round']),row['mode'],row['phase'])
            assert index not in items
            item={name:int(row[name]) for name in FIELDS}
            item['pid']=int(row['pid'])
            assert item['resident']==sum(item[k] for k in ['thread','main','heap','program','libraries'])
            assert item['resident']==item['anonymous']+item['file']
            assert item['current_minus_maps']==item['anon_gap']+item['file_gap']
            assert item['wait4']==sum(item[k] for k in ['resident','end_minus_peak','peak_minus_current','current_minus_maps'])
            items[index]=item
    return items


def pairs(report,support):
    selected=requests(report)
    measured_data=measured(report)
    maps=snapshots(support)
    flags=['main_alert','repeat_alert','persistent','persistent_C','growth']
    trace=[['reference','from','test','to','round','mode','phase','pid_ref','pid_test',*FIELDS]]
    header=['reference','from','test','to',*flags]
    header += [f'{series}_{name}_{slot}' for series in ['main','repeat'] for name in KINDS
               for slot in ['reference','test','delta']]
    stats=[header]
    for (ref,test),marks in selected.items():
        descriptor=[ref[0],'/'.join(ref[1:]),test[0],'/'.join(test[1:])]
        combined=[*descriptor,*marks]
        for pos,series in enumerate(['main','repeat']):
            left,right=[measured_data.get((series,*key)) for key in [ref,test]]
            if left is None or right is None:
                assert left is right is None and series=='repeat' and not marks[0] and not marks[1]
                combined+=['-']*9
            else:
                assert int(right[0]>left[0])==marks[pos]
                for x,y in zip(left,right,strict=True):
                    combined.extend([x,y,y-x])
        stats.append(combined)
        for r in (0,1):
            for mode in ('idle','operation'):
                seen=[]
                for phase in ['index','large','output','input','release','exit']:
                    left,right=[maps.get((*key,r,mode,phase)) for key in [ref,test]]
                    if left is None or right is None:
                        continue
                    seen.append(phase)
                    deltas={name:right[name]-left[name] for name in FIELDS}
                    assert deltas['wait4']==sum(deltas[k] for k in ['thread','main','heap','program','libraries',
                        'end_minus_peak','peak_minus_current','current_minus_maps'])
                    trace.append([*descriptor,r,mode,phase,left['pid'],right['pid'],*deltas.values()])
                assert 'release' in seen or 'exit' in seen
    return {'rss.tsv':tsv(stats),'maps.tsv':tsv(trace)}


def profiles(report):
    """Un listado por perfil. Un tiempo nulo puede significar falta de muestras."""
    index=read(report/'profiles/index.json')
    out=[['worker','own_seconds','self_percent','symbol','file','first_row']]
    for tag in sorted(index):
        assert index[tag]['stats']['ns']>=500_000_000
        f=report/'profiles'/(tag+'.txt')
        body=f.read_text()
        prefix='Each sample counts as 0.01 seconds.'
        assert prefix in body
        rows=[]
        for line in body.split(prefix,1)[1].splitlines():
            if not line.strip() and rows:
                break
            if re.match(r'^\s*\d+\.\d+\s+',line):
                fields=line.split()
                rows.append((fields[2],fields[0],fields[-1]))
        assert rows and all(Fraction(x[0])>=0 and 0<=Fraction(x[1])<=101 for x in rows)
        for i,(time,percentage,symbol) in enumerate(rows):
            out.append([tag,time,percentage,symbol,f.name,int(i==0)])
    return tsv(out)



def incident(report,support):
    # La reproducción de otra campaña no necesita un incidente artificial.
    if plain(report/'SHA256SUMS')!='c854ba048b404a8f2837e6f547b60618c49c25a3737a8130df71fd88ad21ba61':
        return
    path=support/'incidents/first-shell.json'
    assert plain(path)=='5beb8e36f1db69a971a9f28e17d4bd07338318a1bf5cbfb39e8f82bcc00db04a'
    data=read(path)
    before,after=data['initial'],data['final']
    assert after['bytes']-before['bytes']==len(data['tail'].encode())==16
    assert data['tail'].startswith('; exit 2;;')
    assert data['before_reconstructed'] and data['stage']=='extra' and data['owner']=='D'
    assert after['branch'].replace('preseal)', 'seal)').replace('    ;;\nseal)\n','')==before['branch']
    clock=datetime.fromisoformat(read_first(report/'events.jsonl')['stamp'])
    for side in 'AB':
        log=data['sides'][side]
        assert log['wrapper_exit']==2 and 'line 113: syntax error' in log['tail_error']
        state,arithmetic=log['subprocesses']
        assert state['exit']==arithmetic['exit']==0
        assert state['program'].endswith(' states cross proof') and 'arithmetic.py' in arithmetic['program']
        assert state['end']<=arithmetic['start'] and datetime.fromisoformat(arithmetic['end'])<clock
        for name,meta in data['inputs'].items():
            assert meta['sha256']==plain(Path(__file__).resolve().parent/name)
            assert datetime.fromisoformat(meta['last_modified_utc'])<datetime.fromisoformat(state['start'])
    assert set(data['next'])=={'preseal','seal'}
    for name,row in data['next'].items():
        assert row['wrapper_exit']==0 and len(row['subprocesses'])==2
        assert all(x['exit']==0 and datetime.fromisoformat(x['end'])<clock for x in row['subprocesses'])
    assert data['next']['preseal']['between']==dict(program='bench/migration/observations.py',exit=0)


def read_first(path):
    with path.open() as source:
        return json.loads(source.readline())



def generator_proof(report,support,write):
    # El registro previo de C identifica el generador de O del primer corte.
    path=Path('bench/correction/results-c/preparation/O/report/generator.json')
    old=read(path)['previous']
    instrument=Path('bench/correction/generator.py')
    target=support/'contrast/generator.json'
    if write:
        sys.path.insert(0,str(instrument.parent))
        from generator import observe
        data=dict(owner='D',current=observe(report.resolve().parent),tool=plain(instrument),
                  comparison=plain(path))
        with target.open('x') as output:
            print(json.dumps(data,sort_keys=True,indent=2),file=output)
    data=read(target)
    assert data['comparison']==plain(path) and data['tool']==plain(instrument) and data['owner']=='D'
    own=data['current']
    original=read(ORIGIN/'assets.json')
    actual=read(report/'assets.json')
    assert original['workers']['c-worker']==old['worker']
    assert actual==dict(original,workers=dict(original['workers'],**{'c-worker':own['worker']}))
    assert own['source']==read(report/'A/sources.json')['bench/worker.c']
    if plain(report/'SHA256SUMS')=='c854ba048b404a8f2837e6f547b60618c49c25a3737a8130df71fd88ad21ba61':
        differences={key for key,value in own.items() if old[key]!=value}
        assert differences=={'path_sha','build_id','worker'} and len(actual['sources'])==92
    return own['text']


def verify(report,support,write):
    print('Generador de entradas',generator_proof(report,support,write))
    incident(report,support)
    assert read(report/'decision.json')['owner']=='D'
    final=pairs(report,support)
    final['profiles.tsv']=profiles(report)
    for name,blob in final.items():
        f=support/'contrast'/name
        if write:
            with f.open('xb') as stream:
                stream.write(blob)
        assert f.read_bytes()==blob
        print(name,len(blob.splitlines())-1,'registros')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Se requieren aserciones')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=Path)
    p.add_argument('support',type=Path)
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    verify(args.report,args.support,args.write)
