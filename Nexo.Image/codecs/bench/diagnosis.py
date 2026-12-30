"""Conteo de rutas en otra compilación, descartando toda lectura de tiempo."""
from pathlib import Path
import re
import subprocess
import tempfile

from design import JOBS,MARKS,arguments,digest,require
import record

FLAGS=['-std=gnu11','-w','-fno-strict-aliasing','-ffp-contract=off','-O3','-DNDEBUG']
WATCH=('State_Next','Batch','Hash','Apply','Sample','Different','Run','Repeat','DryRead','ReadInto',
       'Count','Write','List_U8_Push','Owned','Next','Once','Accept','Close','Encode','DecodeAs')


def instrument(text):
    head=re.compile(r'^static (?:inline )?\w+ (f\d+_(?:'+'|'.join(WATCH)+
                    r')(?:_Rgba?8)?)\([^;\n]+\)\{',re.M)
    names=[]
    def observe(match):
        names.append(match[1])
        return match[0]+f' calls[{len(names)-1}]++;'
    text=head.sub(observe,text)
    require(len(names)==len(set(names))>20,'Funciones de diagnóstico')
    text,n=re.subn(r'(static nx_bool nx_array_zeros\([^;\n]+\) \{)',lambda m:m[0]+f' calls[{len(names)}]+=extra;',text)
    require(n==1,'Inicialización de la lista')
    names.append('nx_array_zeros_elements')
    clocks=[]
    def bracket(match):
        clocks.append(match[0])
        if len(clocks)%2==1:
            return ' memset(calls, 0, sizeof calls);'+match[0]
        return match[0]+r' for(int j=0;j<(int)(sizeof(calls)/sizeof(*calls));j++) fprintf(stderr,"%llu ",calls[j]);'
    text=re.sub(r' l\d+=nx_time_cpu_ticks\(\);',bracket,text)
    require(len(clocks)==4,'Dos lotes genéricos')
    return f'static unsigned long long calls[{len(names)}];\n'+text,names


def validate(info):
    require(set(info['jobs'])==set(JOBS),'Cobertura de diagnóstico')
    for key,j in JOBS.items():
        stats=info['jobs'][key]
        require(all(type(x) is int and x>0 for x in stats.values()),'Contador de llamadas')
        def count(name):
            return sum(v for fn,v in stats.items() if re.fullmatch('f[0-9]+_'+name+'(?:_Rgba?8)?',fn))
        require(count('Once')==1 and count('Owned')==int(j.owned),('Reserva por operación',key))
        require(count('List_U8_Push')+stats.get('nx_array_zeros_elements',0)==(j.output if j.owned else 0),('Inicialización exacta',key))
        if j.owned and j.write:
            require(count('Count')==1 and count('Encode')==1 and count('Write')==2,'Dos escrituras')
        if j.owned and not j.write:
            require(count('DecodeAs')==1 and count('DryRead')==count('ReadInto')==1,'Dos lecturas')
        if j.owned:
            require(count('State_Next')>=2*j.h,'Avance en las dos pasadas')
        if key in 'ij':
            require(count('State_Next')>=j.output,'Límite de un byte')


def probe(out,model):
    source,names=instrument((out/'nexo.c').read_text())
    (out/'probe.c').write_text(source)
    subprocess.run(['gcc',*FLAGS,out/'probe.c','-o',out/'probe','-pthread','-lm','-ldl'],check=True)
    result=dict(source=digest(out/'probe.c'),binary=digest(out/'probe'),flags=FLAGS,jobs={})
    for key in JOBS:
        with tempfile.TemporaryDirectory(dir=out) as work:
            p=subprocess.run([out/'probe',*arguments(key,1,out)],input=b'GO\n'*len(MARKS),capture_output=True,
                             cwd=work,timeout=20,check=True)
            expected=record.expected_dumps(dict(inputs=model),key)
            require(all(digest(Path(work)/name)==v for name,v in expected.items()),'Contenido con contadores')
            values=map(int,p.stderr.split())
            result['jobs'][key]={name:value for name,value in zip(names,values,strict=True) if value}
    validate(result)
    return result
