"""D5–D6. Verificación de los ejecutables del banco principal frente a la campaña de 100e811."""
from hashlib import sha256
import json
import struct
import sys

from distribucion import external, require

COMMIT = "100e8116db4e9efee190b48b4a743cc26a5c68f6"


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def elf(data, changed):
    """Identifica .strtab y todas las páginas de archivo que respaldan PT_LOAD."""
    header = struct.unpack_from("<16sHHIQQQIHHHHHH",data)
    require(header[0][:6] == b"\x7fELF\x02\x01" and header[2] == 62, "se esperaba ELF64 x86-64")
    ph, sh = header[5:7]
    ps, pn, ss, sn, names = header[9:]
    require((ps,ss)==(56,64) and names<sn, "tablas ELF")
    sections = [struct.unpack_from("<IIQQQQIIQQ",data,sh+ss*i) for i in range(sn)]
    table = sections[names][4]
    by_name = {data[table+s[0]:].split(b"\0",1)[0]:s for s in sections}
    _, kind, flags, _, start, size, *_ = by_name[b".strtab"]
    require(kind==3 and flags==0 and start+size <= len(data), "tabla estática sin SHF_ALLOC")
    text, length = by_name[b".text"][4:6]
    loads = []
    for i in range(pn):
        entry = struct.unpack_from("<IIQQQQQQ",data,ph+ps*i)
        if entry[0] == 1:
            offset, count = entry[2], entry[5]
            require(entry[7]==4096 and offset+count <= len(data), "segmento de carga")
            require(not changed or (offset+count+4095)//4096*4096 <= start or offset//4096*4096 >= start+size,
                    "la tabla comparte una página de 4 KiB con un segmento de carga")
            loads.append([offset,count,digest(data[offset:offset+count])])
    require(loads and length>0 and text+length<=len(data), "faltan segmentos o código")
    return dict(strtab=[start,size], text=digest(data[text:text+length]), PT_LOAD=loads)


def prove(data, measured, candidate, changes):
    """Solo se admite cambiar cifras de nombres locales en la tabla estática."""
    require(digest(data)==candidate, "huella del candidato")
    old = bytearray(data)
    ranges = elf(data, changes)
    start, size = ranges["strtab"]
    last = start
    for pos, before, after in changes:
        end = pos+len(before)
        require(last<=pos<end<=start+size and len(before)==len(after), "desplazamientos en .strtab")
        require(before!=after and before.isascii() and before.isdigit() and data[pos:end]==after.encode()
                and after.isdigit(), "cifras de símbolo")
        old[pos:end] = before.encode()
        last = end
    require(digest(old)==measured and elf(bytes(old), changes)==ranges, "la imagen de la campaña no coincide")
    return dict(medido=measured,candidato=candidate,**ranges,cambios=changes)


def validate(source, directory):
    """Compilar las tres variantes y validar 20+14 casos sin activar el cronómetro."""
    external(directory)
    sys.path.insert(0,str(source/"benchmarks"))
    from auditar import variants, check_inputs, tools, diagnostic, lu_pivots
    from confirmar import read_history, verify_history, document, provenance
    from diagnostico import compile_variants
    from informe import layout
    from datos import cases
    reference = source/"benchmarks/resultados"
    proof = read(source/"pruebas/resultados/equivalencia.json")
    files = {}
    recorded, current = [read(path/"entorno.json") for path in (reference,directory)]
    check_inputs(current)
    require(proof["referencia"]==COMMIT and proof["paquetes"]==[recorded["nexomath_lock"],
            current["nexomath_lock"]], "referencia de la campaña")
    require(proof["C"]==[recorded["C_sha256"],current["C_sha256"]], "huellas de C")
    for key in ("compilación","compiladores_sha256","nexo_sha256","cargo_lock","eigen_headers","hilos"):
        require(recorded[key]==current[key],key)
    contrast = read(reference/"contraste.json")
    require(tools(recorded)==contrast["herramientas_Rust"], "versiones de compiladores")
    sources = dict(current["fuentes"])
    require(proof["informe"]==[recorded["fuentes"]["informe.py"],sources["informe.py"]], "auxiliar D6")
    sources["informe.py"] = recorded["fuentes"]["informe.py"]
    require(recorded["fuentes"]==sources,"otras fuentes del banco")
    layout(directory,current["núcleo"])
    compile_variants(directory)
    old, new = [read(path/"diagnóstico/compilación.json") for path in (reference,directory)]
    for key in ("órdenes","MMTEST_FEATURE","RUSTFLAGS"):
        require(old[key]==new[key],key)
    for name in ("validación.json","entradas.json","disposición.json"):
        require((reference/name).read_bytes()==(directory/name).read_bytes(), name)
    for prefix, original, rebuilt in (("",recorded["ejecutables"],current["ejecutables"]),
                                       ("diagnóstico/",old["variantes"],new["variantes"])):
        require(set(original)==set(rebuilt)=={"Eigen","Nexo","nalgebra"}, "tres comparadores")
        for name in original:
            key = prefix+name
            expected = proof["archivos"][key]
            data = (directory/key).read_bytes()
            result = prove(data,original[name],rebuilt[name],expected["cambios"])
            require(result==expected, "segmentos de "+key)
            files[key] = result
    catalog = {c.name:c for c in cases()}
    grouped = read(reference/"diagnóstico/resumen.json")
    checked = variants(directory,directory,grouped,catalog)
    require(checked==contrast["variantes"], "salidas de las variantes")
    # Los tiempos siguen perteneciendo al paquete y al controlador de 100e811.
    # Volver a calcular la selección y los controles con las salidas ya cotejadas.
    plan = read(reference/"continuación.json")
    drivers = provenance(False)
    drivers["informe.py"] = proof["informe"][0]
    require(plan["fuentes"]==drivers and contrast["auditor_sha256"]==drivers["confirmar.py"],
            "controladores de la campaña principal")
    for key in ("entorno", "entradas", "validación"):
        require(digest((reference/(key+".json")).read_bytes())==plan[key], key)
    stages, selected = read_history(reference,catalog)
    for name,expected in plan["cortes"].items():
        partial = {}
        for phase,cpu,_,data in stages[:int(name[6:-5])]:
            for case,trials in data.items():
                partial[case] = dict(campaña=phase,núcleo=cpu,**trials[-1])
        require(read(reference/name)==partial and digest((reference/name).read_bytes())==expected, name)
    require(all(s["estado"]=="verificado" for s in selected.values()), "caso sin verificar")
    needed = {key for key,s in selected.items() if any(s["datos"]["Nexo/"+k]>2 for k in ("Eigen","nalgebra"))}
    require(set(grouped)==needed, "diagnósticos del banco principal")
    require(lu_pivots(directory,reference,catalog)==contrast["exponentes_LU"], "diagonales de LU")
    require(read(reference/"selección.json")==selected, "selección histórica")
    valid = read(directory/"validación.json")
    counts, attempts = verify_history(reference,catalog,valid,stages,selected)
    pairs = diagnostic(reference,valid,checked,grouped)
    require(counts==contrast["registros"] and pairs==contrast["registros_diagnóstico"], "registros históricos")
    audit = dict(estado="verificado", registros=sum(counts.values()), casos=len(catalog),
                 muestras_seleccionadas=45*len(catalog), intentos=attempts)
    require(audit==read(reference/"auditoría.json"), "auditoría histórica")
    report = document(recorded,catalog,selected,counts,attempts,grouped)
    require(report==(reference/"informe.md").read_text(), "informe histórico")
    print(COMMIT[:7], sum(counts.values()), "registros y", pairs, "controles históricos verificados")
    verified = dict(referencia=COMMIT,paquetes=[recorded["nexomath_lock"],current["nexomath_lock"]],
                    C=[recorded["C_sha256"],current["C_sha256"]],
                    informe=[recorded["fuentes"]["informe.py"],current["fuentes"]["informe.py"]],
                    archivos=files)
    require(proof==verified, "evidencia ELF distinta")
    external(directory/"equivalencia.json")
    (directory/"equivalencia.json").write_text(json.dumps(verified,ensure_ascii=False,indent=2)+"\n")
    print(len(catalog),"casos principales y", len(grouped),"de diagnóstico con la misma imagen de carga")
