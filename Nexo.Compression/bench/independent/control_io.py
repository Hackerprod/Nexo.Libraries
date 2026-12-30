"""Aislar la ruta de assert en el control de E/S. No se leen ni se ejecutan binarios ajenos."""
from pathlib import Path
import re
import subprocess
import tempfile

from exercise import MIGRATION, digest, dump, load, sha


def sections(binary):
    rows=subprocess.check_output(['readelf','-SW',binary],text=True).splitlines()
    table={}
    for name in ['.note.gnu.build-id','.text','.rodata']:
        fields,=[line.split('] ',1)[1].split() for line in rows if '] '+name+' ' in line]
        off,size=[int(x,16) for x in fields[3:5]]
        assert off>=0 and size>0
        table[name]=[off,size]
    return table


def reference(path, side):
    return load(path/side/'binaries.json')['bin/control']


def get(report, support, product, work=None):
    base=MIGRATION/'results-c' if product=='O' else MIGRATION.parent/'correction/results-c/preparation/K/report'
    c,d=[reference(folder,'A') for folder in [base,report]]
    assert [c,d]==[reference(folder,'B') for folder in [base,report]]
    name='io_control.c'
    source=MIGRATION/name
    dest=support/'io-control.json'
    if work:
        package=Path.cwd()
        tree=package.parent
        assert tree.name.endswith('-d')
        label=tree.with_name(tree.name[:-1]+'c')/package.name
        actual=work/'A/bin/control'
        assert d==digest(actual)==digest(work/'B/bin/control')
        with tempfile.TemporaryDirectory() as directory:
            copy=Path(directory)/'label-c'
            subprocess.run(['gcc','-O2','-std=gnu11','-Wall','-Wextra',
                            f'-fmacro-prefix-map={package}={label}',
                            '-I',work/'A/Nexo.Compression/bench',source,'-o',copy],check=True)
            assert digest(copy)==c
            shape=sections(actual)
            assert shape==sections(copy)
            normalized=[bytearray(prog.read_bytes()) for prog in (copy,actual)]
        offset,size=shape['.note.gnu.build-id']
        assert size==36
        note=offset+16
        within=shape['.rodata']
        text=shape['.text']
        assert len(set(map(len,normalized)))==1
        lengths=[]
        codes=[]
        slots=[]
        for payload,root,tag in zip(normalized,[label,package],b'cd',strict=True):
            file=str(root/'bench/migration'/name).encode()+b'\0'
            assert payload.count(file)==1
            start=payload.index(file)
            assert within[0]<=start<=start+len(file)<=sum(within)
            index=start+len(str(root.parent).encode())-1
            assert payload[index]==tag
            slots.append(index)
            assert payload[note-4:note]==b'GNU\0'
            lengths.append(payload[note:note+20].hex())
            codes.append(sha(payload[text[0]:sum(text)]))
            payload[note:note+20]=bytes(20)
            payload[index]=0
        assert slots[0]==slots[1] and codes[0]==codes[1]
        assert normalized[0]==normalized[1]
        dump(dest,dict(source=digest(source), c=c, d=d, executable_text=codes[0], layout=shape,
                       build_ids=lengths, byte_offset=slots[0], normalized=sha(normalized[0])))
    record=load(dest)
    assert record['source']==digest(source) and [record['c'],record['d']]==[c,d]
    assert len(set(record['build_ids']))==2
    assert all(re.fullmatch('[a-f0-9]{40}',n) for n in record['build_ids'])
    assert all(re.fullmatch('[a-f0-9]{64}',record[k]) for k in ['executable_text','normalized','c','d'])
    pos,n=record['layout']['.rodata']
    assert pos<=record['byte_offset']<pos+n and record['layout']['.note.gnu.build-id'][1]==36
    return record
