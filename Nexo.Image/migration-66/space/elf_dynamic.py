"""Lista DT_NEEDED e símbolos importados de ELF64 little-endian x86-64 usando PT_DYNAMIC."""
import argparse
import json
from pathlib import Path
import struct

PT_LOAD, PT_DYNAMIC = 1, 2
DT_NULL, DT_NEEDED, DT_HASH, DT_STRTAB, DT_SYMTAB = 0, 1, 4, 5, 6
DT_STRSZ, DT_SYMENT, DT_VERSYM = 10, 11, 0x6ffffff0
DT_VERNEED, DT_VERNEEDNUM = 0x6ffffffe, 0x6fffffff


def inspect(path):
    data = Path(path).read_bytes()
    if data[:4] != b'\x7fELF' or data[4:6] != b'\x02\x01':
        raise ValueError('Se requiere ELF64 little-endian')
    eh = struct.unpack_from('<16sHHIQQQIHHHHHH', data)
    machine, phoff, phentsize, phnum = eh[2], eh[5], eh[9], eh[10]
    if machine != 62:
        raise ValueError('Se requiere x86-64')
    loads, dynamics = [], []
    for i in range(phnum):
        typ, flags, off, va, pa, filesz, memsz, align = struct.unpack_from('<IIQQQQQQ', data, phoff+i*phentsize)
        if typ == PT_LOAD:
            loads.append((va, filesz, off))
        elif typ == PT_DYNAMIC:
            dynamics.append((off, filesz))
    def file_at(va, size=1):
        for start, length, offset in loads:
            if start <= va and va + size <= start + length:
                return offset + va - start
        raise ValueError(f'VA no cubierta por PT_LOAD: {va:#x}+{size}')
    if not dynamics:
        return {'dynamic_segment': False, 'needed': [], 'undefined_symbols': [], 'version_requirements': []}
    off, size = dynamics[0]
    entries = {}
    for at in range(off, off+size, 16):
        tag, val = struct.unpack_from('<qQ', data, at)
        if tag == DT_NULL:
            break
        entries.setdefault(tag, []).append(val)
    strtab, strsz = entries.get(DT_STRTAB, [0])[0], entries.get(DT_STRSZ, [0])[0]
    strings = data[file_at(strtab, strsz):file_at(strtab, strsz)+strsz] if strtab else b''
    def cstr(index):
        end = strings.find(b'\0', index)
        return strings[index:end].decode('utf-8', 'replace') if 0 <= index < len(strings) and end >= 0 else ''
    needed = [cstr(x) for x in entries.get(DT_NEEDED, [])]
    imports, versions = [], {}
    import_table_complete = DT_HASH in entries and DT_SYMTAB in entries
    if DT_HASH in entries and DT_SYMTAB in entries:
        h = file_at(entries[DT_HASH][0], 8)
        buckets, count = struct.unpack_from('<II', data, h)
        symva = entries[DT_SYMTAB][0]
        syment = entries.get(DT_SYMENT, [24])[0]
        symoff = file_at(symva, count*syment)
        versym = entries.get(DT_VERSYM, [None])[0]
        voff = file_at(versym, count*2) if versym is not None else None
        for i in range(count):
            name, info, other, shndx, value, length = struct.unpack_from('<IBBHQQ', data, symoff+i*syment)
            if name and shndx == 0:
                version = struct.unpack_from('<H', data, voff+i*2)[0] & 0x7fff if voff is not None else None
                imports.append({'name': cstr(name), 'version_index': version})
    if DT_VERNEED in entries:
        cursor = file_at(entries[DT_VERNEED][0], 16)
        for _ in range(entries.get(DT_VERNEEDNUM, [0])[0]):
            version, count, file_name, aux_rel, next_rel = struct.unpack_from('<HHIII', data, cursor)
            library = cstr(file_name)
            aux = cursor + aux_rel
            for _ in range(count):
                hsh, flags, other, name, next_aux = struct.unpack_from('<IHHII', data, aux)
                versions[other & 0x7fff] = {'library': library, 'version': cstr(name)}
                if next_aux == 0:
                    break
                aux += next_aux
            if next_rel == 0:
                break
            cursor += next_rel
    for item in imports:
        requirement = versions.get(item.pop('version_index'), {})
        item['version'] = requirement.get('version')
        item['version_library'] = requirement.get('library')
    return {'dynamic_segment': True, 'needed': needed,
            'import_table_complete': import_table_complete,
            'undefined_symbols': imports if import_table_complete else None,
            'version_requirements': sorted(versions.values(), key=lambda x:(x['library'],x['version']))}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('images',nargs='+',help='label=ELF')
    args=p.parse_args()
    print(json.dumps({label:inspect(path) for label,path in (x.split('=',1) for x in args.images)},ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
