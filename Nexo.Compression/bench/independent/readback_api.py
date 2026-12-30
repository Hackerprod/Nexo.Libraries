"""Volver a contar cierres, consumidores, límites y reservas sobre informes ya preservados."""
import csv
import gzip
import json
from pathlib import Path
import re
import signal
import zlib

from exercise import BUILD, FAMILIES, HERE, digest, load, sha
from tables import encode



def compare_stream_inputs(support):
    def rows(name):
        path=support/'states'/(name+'.tsv.gz')
        return list(csv.DictReader(gzip.decompress(path.read_bytes()).decode().splitlines(),delimiter='\t'))
    modified=[]
    another=[]
    for c,python in zip(rows('short'),rows('python'),strict=True):
        if c==python:
            continue
        for field in ('id','data','format','writer','option','profile','test','raw','allocs','kind','member','bit'):
            assert c[field]==python[field],(field,c['id'])
        assert c['writer']==c['profile']=='0' and c['data'] in ('3','4')
        assert c['crc_source']!=python['crc_source']
        length_delta=int(python['input'])-int(c['input'])
        assert length_delta==(5 if c['data']=='3' else 0)
        if c['kind']=='24':
            assert c['made']==python['made']==c['raw'] and c['crc_steps']==python['crc_steps']
        if c['steps']!=python['steps']:
            assert int(python['steps'])==int(c['steps'])+1 and c['kind']=='5'
            assert int(python['byte'])==int(c['byte'])+length_delta
            another.append([c['id'],c['byte'],python['byte']])
        modified.append(int(c['data']))
    assert sorted(modified)==[3]*42+[4]*42
    assert another==[['511','98332','98337']]
    return dict(level_zero_inputs_changed=len(modified),extra_step=another)

def check_math(report, support):
    builds=load(report/'init-build.json')
    certificates=load(support/'arithmetic.json')
    assert set(certificates)=={"bin-opt","bin-san"}
    output=set()
    for key,item in certificates.items():
        family,mode=key.split('-')
        assert item["stream_c"]==load(report/"binaries.json")["bin/stream.c"]
        assert item['harness']==digest(HERE/'arithmetic.c') and item['flags']==BUILD[mode]
        assert re.fullmatch(r'[0-9a-f]{64}',item['program'])
        aliases=item['aliases'].splitlines()
        assert len(aliases)==12
        for line in aliases:
            directive,alias,target=line.split()
            assert directive=='#define' and re.fullmatch(r'f\d+_\w+',target)
            label=dict(CheckAdler='Adler32',CheckCrc='Crc32',Bound='EncodedBound').get(alias,alias)
            assert target.endswith('_'+label)
        assert re.fullmatch(r'10000 80000 80000 20000 10000 30000 0 [0-9a-f]{8}\n', item['result'])
        output.add(item['result'])
    for key,item in load(support/'states/checks.json').items():
        family=key.split('-')[0]
        assert item['sources']=={n:builds[family+'/'+n] for n in ('worker','names.h','worker.c')}
        assert item['zlib']==load(report.parent/'assets.json')['workers']['zlib.a']
        assert re.fullmatch(r'[0-9a-f]{64}',item['executable'])
    answer,=output
    return answer.strip()


def check_eio(report):
    side=report.name
    data=load(report/'files.json')
    seen=set()
    def ok(key,payload):
        seen.add(key)
        entry=data[key]
        assert entry['output']==sha(payload) and entry['stdout']==f'bytes={len(payload)} crc32={zlib.crc32(payload)}\n'
        if key=='fifo':
            assert entry['held']==len(payload) and entry['unpublished'] is True
        else:
            assert entry['rc']==0 and entry['part'] is None
    def error(key,text=None,left=None):
        seen.add(key)
        entry=data[key]
        assert entry['rc']==1 and not entry['stdout']
        if text:
            assert text in entry['stderr']
        assert entry['part']==(sha(left) if left is not None else None)
        assert entry['output']==(sha(b'no reemplazar') if key=='dst-exists' else None)
    ok('fifo', bytes(range(256))*3)
    ok('multi',b'AA')
    for n in [0,1,65535,65536,65537,202041]:
        body=bytes((71*j+j//256)%256 for j in range(n))
        k='valid-'+str(n)
        assert data[k]['input']==sha(zlib.compress(body))
        ok(k,body)
    for k in ('empty','multi-broken'):
        error(k,'Truncated')
    for k in ('trailing','gzip-extra'):
        error(k,'TrailingData')
    error('missing')
    error('part-exists','ya existen',b'no reemplazar')
    error('dst-exists','ya existen')
    error('opening')
    error('delete-failed','-9299',b'A')
    for k in ['reading','writing','renaming','native-partial','interp-partial']:
        error(k,'-9299')
    for engine in ['native','interp']:
        ok(engine+'-valid',b'A')
    names={}
    for op in ['strace-close-','native-after-close-','interp-after-close-']:
        for n in [1,2,3]:
            key=op+str(n)
            rec=data[key]
            try_fail=n<3
            code=1 if side=='B' and try_fail else 0
            if op.startswith('strace'):
                injected=[ln for ln in rec['trace'] if 'INJECTED' in ln]
                assert len(injected)==int(try_fail)
                if try_fail:
                    assert 'close(' in injected[0] and 'out.part>' in injected[0] and 'EIO' in injected[0]
            else:
                assert rec['stderr'].count('EIO\n')==int(try_fail)
                assert rec['stderr'].count('close ok')>=(1 if n==3 else n)
            if code:
                error(key,'-9299',b'' if n==1 else None)
            else:
                ok(key,b'A')
            names[key]=dict(rc=code,remaining=rec['part'],published=rec['output'])
    assert len(data)==len(seen)==33
    defects={k:v for k,v in names.items() if v['remaining']}
    assert len(defects)==(3 if side=='B' else 0)
    return dict(cases=len(seen),closures=names)


def check_stdio(report):
    side=report.name
    data=load(report/'stdio.json')
    assert len(data)==18 and data["under_1GiB"]=="nexo 0.9.0"
    observed={}
    for key in ('read','official','pipe','pipe-closed','view','full'):
        native,interp=(data[engine+'-'+key] for engine in ('native','interp'))
        for case in [native,interp]:
            if case is native and key=="pipe-closed" and side=="A":
                assert case==dict(status=-signal.SIGPIPE,stderr="",stdout=sha(b""))
                continue
            assert case['status']==int(key in ('pipe-closed','full'))
            if key=='pipe':
                assert case['stdout']==sha(bytes(range(256)))
            if key=='pipe-closed':
                assert case['stdout']==sha(b'') and '-9002' in case['stderr']
            if key=='full':
                assert '-9207' in case['stderr'] and not case['stdout']
        if key in ('read','official'):
            assert 'false' not in native['stdout']
            assert (interp==native)==(side=='B')
            assert interp['stdout'].replace('false','true')==native['stdout']
            observed[key]=interp['stdout'].count('false')
    assert observed==({'read':8,'official':12} if side=='A' else {'read':0,'official':0})
    return dict(tests=12,mismatches=observed,native_closed=data["native-pipe-closed"]["status"])


def check_clients(report,product):
    cases=load(report/'routine/log.json')
    assert all(item['rc']==0 for item in cases)
    # La evidencia original de C en B contiene dos pasadas de la raíz.
    # Solo para ese registro, demostrar que ambas produjeron el mismo
    # resultado salvo la duración de nexo test y su propia huella.
    repeated = product=='O' and report.resolve()==Path('bench/migration/results-c/B').resolve()
    if repeated:
        assert len(cases)==40
        for left,right in zip(cases[:8],cases[8:16],strict=True):
            assert left['cwd'].endswith('/Nexo.Compression')
            if left['command'][:2]!=['nexo','test']:
                assert left==right
                continue
            def normalized(entry):
                row=entry.copy()
                assert row.pop('stdout_sha')==sha(row['stdout'].encode())
                row['stdout'],count=re.subn(r'\([0-9]+\.[0-9]+ s\)\n$', '', row['stdout'])
                assert count==1
                return row
            assert normalized(left)==normalized(right)
        cases=cases[8:]
    if product=='O':
        assert len(cases)==32
    clients=['tests/stream','examples/consumer','bench/nexo']
    for suffix in ('Nexo.Compression',*clients):
        records=[r for r in cases if r['cwd'].endswith('/'+suffix)]
        cmds=[r['command'] for r in records]
        for args in (['check'],['test'],['test','--doc'],['fmt','.','--check'],['check','--costs','--json'],
                     ['check','--trust','--json']):
            assert cmds.count(['nexo',*args])==1
        if suffix in clients:
            assert ['nexo','lock','--check'] in cmds
            assert any(c[:3]==['nexo','build','--no-hot'] for c in cmds)
    compat=load(report/'compat/log.json')
    lock_cases=[r for r in compat if r['command']==['nexo','lock','--check']]
    assert [r['rc'] for r in lock_cases]==[1]*3+[0]*3
    for client in clients:
        assert len([r for r in lock_cases if r['cwd'].endswith('/'+client)])==2
    check=[r for r in compat if r['command']==['nexo','check']]
    assert [r['rc'] for r in check]==[1,0]
    assert 'NX-E1311' in check[0]['stderr'] and '0.1.0' in check[0]['stderr']
    adapter=load(report/'compat/adapter.json')
    assert adapter['compiler']==load(report/'compiler.json')['tree_revision']
    assert (adapter['actual']==adapter['original'])==(report.name=='A')
    assert adapter['original']==load(report/'sources.json')['tests/init/compat.py']
    if product=='K':
        for client in clients:
            trace=[e for e in load(report/'locks.json') if e['client']==client]
            assert [r['status'] for r in trace]==[0,1,0,0]
            assert trace[0]['lock']==trace[1]['lock'] and trace[2]['lock']==trace[3]['lock']
            assert trace[1]['lock']!=trace[2]['lock']
            assert trace[2]['lock']==load(report/'sources.json')[client+'/nexo.lock']
    return dict(roots=4,locks=3,tests=len(cases),extra_package_run=repeated,compatibility=len(compat),adapter=adapter)


def cross_data(report, product):
    reference=Path('bench/migration/results-c') if product=='O' else Path('bench/correction/results-c/preparation/K/report')
    source=report.parent
    checks=['compiler.json','sources.json','cases.json','init.json','io.json',
            'addresses.tsv','capacity.tsv','stdio.json','limits.json','probes/idat.json',
            'compat/adapter.json','routine/package/doc.json','routine/package/trust.json','routine/package/costs.json']
    for rel in checks:
        assert digest(report/rel)==digest(reference/report.name/rel), (report.name,rel)
    # Los dos auxiliares de RSS se verifican byte a byte en control_io.
    for category in ['binaries.json','init-build.json']:
        lhs,rhs=[load(path/category) for path in [report,reference/report.name]]
        assert lhs.keys()==rhs.keys()
        if category=='binaries.json':
            for table in (lhs,rhs):
                assert re.fullmatch('[0-9a-f]{64}',table.pop('bin/control'))
            assert lhs==rhs
        else:
            for family in FAMILIES:
                for file in ('worker','worker.c','names.h','Nexo.Compression/bench/nexo/main.n'):
                    path=family+'/'+file
                    assert lhs[path]==rhs[path],path
    captures=load(report/'captures.json')
    baselines=load(reference/report.name/'captures.json')
    assert captures.keys()==baselines.keys() and len(captures)==425
    assert all(x[1:-1]==baselines[k][1:-1] and x[0]>0 and x[-1]>0 for k,x in captures.items())
    assert load(source/'assets.json')['sources']==load(reference/'assets.json')['sources']
    traces=load(report/'files.json')
    for key,row in load(reference/report.name/'files.json').items():
        saved={k:v for k,v in row.items() if k!='trace'}
        actual={k:v for k,v in traces[key].items() if k!='trace'}
        assert saved==actual, (key, saved, actual)
    now=load(report/"emitted.json")
    before=load(reference/report.name/"emitted.json")
    for role in ("example","worker"):
        for rec in (now,before):
            assert re.fullmatch("[0-9a-f]{64}",rec[role]["save"].pop("sha"))
    assert now==before
    for kind in ('example','worker'):
        assert load(report/'emitted.json')[kind]['save']['counts']==[[0,0],[1,5],[1024,5],[65535,5],[65536,4]]
    return dict(equivalent=checks,files=len(traces),captures=len(captures))


def control(report,support,product):
    return dict(math=check_math(report,support), inputs=compare_stream_inputs(support),
                files=check_eio(report),stdio=check_stdio(report),
                consumers=check_clients(report,product), comparisons=cross_data(report,product))
