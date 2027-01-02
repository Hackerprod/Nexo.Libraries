"""Lee el C y el desensamblado del mismo ejecutable que participó en cada lote."""
from collections import Counter
from pathlib import Path
import re

from instrument import bodies
from origin import TARGET, digest, read, require, signature

FOCUS = {
    'A': r'(?:FillRow|ExpandRow|Copy|Layout_\w+_CopyWithin|Transfer_\w+|Run_\w+)',
    'T': r'(?:Gray|Line|Kernel|Repeat|ApplyLocal|View_\w+_Run|Batch_\w+|Copy)',
    'F': r'(?:Repeat|Palette|Swap32|Nibbles|Owned|State_\w+|(?:De|En)coder_Rgb\w+_Advance|'
         r'Make_\w+|Inspect|Read|Write|Once_\w+|Next|Batch_\w+)',
}


def assembly(text):
    groups = {}
    for chunk in text.split('\n\n'):
        lines = chunk.splitlines()
        if not lines:
            continue
        header = re.fullmatch(r'[0-9a-f]+ <(f\d+_\w+)([^>]*)>:', lines[0])
        if not header:
            continue
        label, suffix = header.groups()
        code = [l.split('\t', 2)[2] for l in lines[1:] if l.count('\t') == 2]
        require(code and suffix not in groups.get(label, {}), label)
        calls = Counter(re.findall(r'^call\s+.*?<([^>]+)>', '\n'.join(code), re.M))
        words = [s for s in code if re.match(r'mov\s+%(?:e\w+|r\d+d),[-+x0-9a-f]*\(', s)]
        groups.setdefault(label, {})[suffix] = dict(
            lines=len(code), calls=calls, sha256=signature(code), word_stores=words,
            divsd=sum(s.startswith('divsd ') for s in code),
            rep_mov=sum(s.startswith('rep mov') for s in code),
            opcodes=Counter(s.split()[0] for s in code))
    return groups


def inspect(folder):
    metadata = read(folder/'bank.json')
    new = metadata['tools']['compiler']['version']['revision'] == TARGET
    output = {}
    for family, pattern in FOCUS.items():
        group = {}
        for extension in ('c', 's'):
            name = f'{family}.{extension}'
            path = folder/'bank'/name
            require(digest(path) == metadata['binaries'][name], name)
            group[extension] = digest(path)
        text = (folder/'bank'/(family+'.c')).read_text()
        functions = bodies(text)
        asm = assembly((folder/'bank'/(family+'.s')).read_text())
        word_copy = 'memcpy(p, &w, 4);' in text
        calls = {n: Counter(re.findall(r'\b(f\d+_\w+)\(', code)) for n, code in functions.items()}
        entries = {}
        for name, body in functions.items():
            if not re.fullmatch('f[0-9]+_'+pattern, name):
                continue
            callers = {n: called[name] for n, called in calls.items() if name in called}
            tables = Counter(re.findall(r'\bsk\d+\b', body))
            entries[name] = dict(c=signature(body), asm=asm.get(name, {}), callers=callers,
                                 calls=calls[name], put4=body.count('nx_put4('), tables=tables,
                                 copy=Counter(re.findall(r'\b(?:memcpy|memmove|nx_\w*copy\w*)\(', body)))
        needed = {'A': ('FillRow', 'ExpandRow', 'CopyWithin'),
                  'T': ('Line', 'Kernel', 'Repeat', 'Gray'),
                  'F': ('Palette', 'Nibbles', 'Repeat', 'Swap32', 'Advance')}[family]
        for name in needed:
            require(any(n.endswith('_'+name) for n in entries), name)
        if family == 'A' and not new:
            require(all(v['asm'] for k, v in entries.items() if k.endswith(('_FillRow', '_ExpandRow'))),
                    'Faltan los símbolos de las filas del ejecutable base')
        group['word_copy_pattern'] = word_copy
        group['assembly_available'] = any(v['asm'] for v in entries.values())
        group['assembly_source'] = 'own-optimized-relocatable' if new else 'gcc-primary-executable'
        group['primary_elf'] = metadata['binaries'][family]
        group['primary_elf_readelf_sha256'] = digest(folder/'bank'/(family+'.elf.txt'))
        group['primary_elf_inspection'] = 'readelf-header-and-program-headers-only' if new else 'objdump-primary-elf'
        group['assembly_role'] = 'auxiliary-relocatable-object; not primary ELF' if new else 'primary-ELF-disassembly'
        group['assembly_file_sha256'] = digest(folder/'bank'/(family+'.s'))
        group['assembly_object_sha256'] = metadata['binaries'].get(family+'.own.o') if new else None
        group['c_role'] = 'diagnostic-emitted-C; not primary machine code'
        group['functions'] = entries
        output[family] = group
    return output
