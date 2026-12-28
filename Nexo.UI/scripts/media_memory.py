"""Comprobar en un consumidor aislado la capacidad y la vida de los resultados de medios."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tomllib

from text_memory import ROOT, MIB, Text, check, execute
from text_probe import inject, instrument
import text_process


def probe(src):
    """En el C de esta revisión se observa la máscara justo al entrar en Build."""
    src = instrument(src)
    names = re.findall(r'^static const nx_str (s\d+)=\{"Invalid media query syntax\.",27,0\};$', src, re.M)
    check(len(names) == 1, f"Revisar literal AUIMED006, {names}")
    src = inject(src, r"^static .* f\d+_TextObserve\(nx_i64 l0,nx_str\* l1\)\{", lambda s: s +
                 f"\n if(l0>=100 && (nx_str_buf(l1) || nx_str_p(l1)!=nx_str_p(&{names[0]}))) exit(2);")
    src = inject(src, r"^static nx_t_Report f\d+_Build\(nx_t_Input(?:_\d+)?\* l0,nx_i64 l1,nx_bool l2\)\{",
                 lambda s: s + "\n record_text(3,&l0->f0);")
    return inject(src, r"^static .* f\d+_Storage\(nx_t_Condition\* l0,nx_t_Truth\* l1\)\{", lambda s: s + r'''
 fprintf(stderr,"C %lld %lld %lld %lld\n",
         (long long)l0->f0->v.f1.n,(long long)l0->f0->v.f1.c,
         (long long)l0->f0->v.f2.n,(long long)l0->f0->v.f2.c);''')


def build(root, dest):
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "tests/mediamemory.n", dest / "mediamemory.n")
    (dest / "nexo.toml").write_text(
        '[package]\nname = "mediamemory"\nversion = "0.1.0"\nroot = "mediamemory.n"\n\n'
        '[dependencies]\nui = { path = ' + json.dumps(os.path.relpath(root, dest)) + ' }\n')
    path = dest / "nexo.lock"
    check(not path.exists(), "Usa una carpeta temporal nueva")
    result = subprocess.run(["nexo", "lock", "--check"], cwd=dest, capture_output=True)
    check((result.returncode, result.stdout, result.stderr) == (1, b"falta nexo.lock\n", b"")
          and not path.exists(), "Bloqueo inicial inesperado")
    result = subprocess.run(["nexo", "lock"], cwd=dest, check=True, capture_output=True)
    check((result.stdout, result.stderr) == (b"ui 0.1.0: fijado\n", b""), "Fallo al escribir el bloqueo")
    saved = path.read_bytes()
    dependency, = tomllib.loads(saved.decode())["package"]
    expected = tomllib.loads((ROOT / "tests/nexo.lock").read_text())["package"][0]
    check(dependency == dict(expected, path=os.path.relpath(root, dest), checksum=dependency["checksum"])
          and bool(re.fullmatch(r"sha256:[0-9a-f]{64}", dependency["checksum"]))
          and (root == ROOT) == (dependency["checksum"] == expected["checksum"]), "Dependencia inesperada")
    subprocess.run(["nexo", "lock", "--check"], cwd=dest, check=True)
    check(saved == path.read_bytes(), "Cambió el bloqueo de la sonda")
    subprocess.run(["nexo", "build", "--no-hot", "--emit-c", "-o", "consumer.c"], cwd=dest, check=True)
    (dest / "observed.c").write_text(probe((dest / "consumer.c").read_text()))
    subprocess.run([os.environ.get("CC", "gcc"), "-std=gnu11", "-O2", "-fno-strict-aliasing",
                    "-ffp-contract=off", "-pthread", "observed.c", "-lm", "-ldl", "-o", "observed"],
                   cwd=dest, check=True)
    return execute(dest, "observed", ["./observed"])


def catalogue():
    for shape in range(9):
        for path in ("empty", "screen", "valid", "syntax"):
            for keep in range(7 if path in ("empty", "syntax") else 2):
                yield path, 0, False, shape, keep
    for wide in (False, True):
        for n in (0, 1, 22, 23, 24, 25, 4096):
            if wide and n < 22:
                continue
            for path in ("missing", "value", "name", "upper", "enum"):
                for keep in range(7):
                    yield path, n, wide, (n + keep) % 9, keep
    for path in ("mask", "implicit", "double"):
        for keep in range(7):
            yield path, 24, True, 5, keep
    for path in ("padding", "padded-mask"):
        yield path, 24, True, 0, 5
    for path in ("fold", "tiny"):
        yield path, 0, False, 0, 1
    for path in ("reports", "diagnostics"):
        yield path, 10, False, 9, 0


def layout(path, n):
    # El consumidor comprueba el texto íntegro. Aquí se calculan además
    # tamaños, etiquetas, capacidades de listas y fases sin leer su salida.
    if path in ("empty", "syntax"):
        return 0 if path == "empty" else 14, [9, 0, 0, 27]
    if path in ("screen", "valid", "fold", "tiny"):
        return {"screen": 6, "valid": 17, "fold": 180003, "tiny": 220045}[path], []
    if path == "missing":
        return 2 + n, [9, n, 0, n + len("Media feature '' requires a value.")]
    if path in ("name", "upper"):
        return 4 + n, [9, n, 0, n + len("Unsupported media feature ''.")]
    if path == "enum":
        return 10 + n, [9, 7, n, n + len("Invalid value '' for media feature 'pointer'.")]
    size = {"implicit": 11 + n, "mask": 15 + n, "double": 17 + 2 * n,
            "padding": MIB + 8 + n, "padded-mask": MIB + 14 + n,
            "reports": 4 * MIB + 36, "diagnostics": 4 * MIB + 36}.get(path, 8 + n)
    value = {"implicit": n + 5, "mask": n + 7, "reports": 26, "diagnostics": 26}.get(path, n)
    fields = [9, 5, value, value + len("Invalid media length ''.")]
    return size, fields * (2 if path == "double" else 1)


def ids(items):
    return {item.gen for item in items if item.gen}


class Monitor:
    """Leer en paralelo las marcas del consumidor y los sucesos de la sonda."""

    def __init__(self, output, trace):
        self.stdout = iter(output.decode().splitlines())
        self.trace = iter(trace.decode().splitlines())
        self.stats = {}
        self.live = set()
        self.generation = 0
        self.maximum = 0
        self.oversized = Counter()

    def expect(self, row):
        actual = next(self.stdout, "")
        check(actual == row, f"{self.case}, esperaba {row}, recibí {actual}")

    def event(self, kind):
        actual = next(self.trace, "")
        while actual.startswith("F "):
            gen = int(actual[2:])
            check(gen in self.live, f"{self.case}, liberación desconocida {gen}")
            self.live.remove(gen)
            self.count["F"] += 1
            actual = next(self.trace, "")
        check(actual.startswith(kind + " "), f"{self.case}, esperaba {kind}, recibí {actual}")
        return actual

    def text(self, tag, n):
        row = f"S {tag} {n}"
        if tag != 3:
            self.expect(row)
        actual = self.event("S")
        check(actual.startswith(row + " "), f"{self.case}, observación {row}, recibí {actual}")
        gen, *data = map(int, actual.split()[3:])
        check(len(data) == (3 if gen else 0), f"{self.case}, descriptor {actual}")
        item = Text(n, gen, *data)
        self.count["S"] += 1
        if gen:
            check(0 <= item.offset <= item.used - n and item.used <= item.cap, f"{self.case}, límites {actual}")
            if gen not in self.live:
                self.generation += 1
                check(self.generation == gen, f"{self.case}, generación reutilizada {actual}")
                self.live.add(gen)
                self.maximum = max(self.maximum, len(self.live))
                check(self.maximum <= 128, "Demasiados búferes vivos")
        return item

    def phase(self, number, wanted):
        row = f"P {number}"
        self.expect(row)
        check(self.event("P") == row, f"{self.case}, fase {number}")
        check(self.live == wanted, f"{self.case}, vida en fase {number}, {self.live} frente a {wanted}")
        self.count[f"P{number}"] += 1

    def storage(self, path):
        truth = "True" if path in ("screen", "valid", "fold", "tiny") else (
            "False" if path in ("empty", "syntax") else "Unknown")
        self.expect(f"C Truth.{truth}")
        expected = "C 1 4 1 4" if path in ("valid", "tiny") else "C 0 0 0 0"
        check(self.event("C") == expected, f"{self.case}, capacidad de ramas y rasgos")
        self.count["C"] += 1

    def source(self, path, size, shape, retained):
        extra = {3: 1, 6: 1, 7: 2, 8: 1}.get(shape, 0)
        if 1 <= shape <= 8:
            raw = self.text(0, size + MIB + extra)
            check(raw.gen and raw.offset == 0 and raw.used == raw.n, f"{self.case}, origen")
            parent = raw
            if shape >= 6:
                parent = self.text(1, size + extra)
                check(parent.gen and parent.gen != raw.gen and parent.offset == 0 and
                      parent.used == parent.n and parent.cap == raw.n, f"{self.case}, reducción")
        arg = self.text(2, size)
        if shape == 0:
            check(arg.exact(), f"{self.case}, argumento compacto")
        elif shape == 9:
            check(arg.gen and arg.used == size and arg.offset == 0, f"{self.case}, cola")
        elif shape in (1, 5):
            check(arg.gen and arg.gen != raw.gen and arg.offset == 0 and
                  arg.used == size and arg.cap == raw.n, f"{self.case}, reserva de Replace")
            if shape == 5 and size in (0, 24):
                check(not arg.exact(), f"{self.case}, no se vio la reserva excesiva")
                self.oversized[size] += 1
        elif size <= 23:
            check(not arg.gen, f"{self.case}, corte breve")
        else:
            offset = {2: 0, 3: 1, 4: MIB, 6: 0, 7: 1, 8: 1}[shape]
            check(arg == Text(size, parent.gen, parent.used, parent.cap, offset), f"{self.case}, corte largo")
        self.phase(1, retained | ids([arg]))
        effective = 34 if shape == 9 else size + 2 * int(path == "implicit")
        working = self.text(3, effective)
        if path in ("mask", "padded-mask", "implicit"):
            check(working.exact() and working.gen != arg.gen, f"{self.case}, máscara")
        else:
            check(working == Text(effective, arg.gen, arg.used, arg.cap, arg.offset),
                  f"{self.case}, fuente de compilación")
        self.phase(2, retained)

    def fields(self, path, sizes, tag, first=0):
        result = []
        for j, n in enumerate(sizes):
            index = (first + j) % 4
            literal = path in ("empty", "syntax") and index == 3
            item = self.text(tag + j + 100 * literal, n)
            if literal or n <= 23:
                check(not item.gen, f"{self.case}, literal o campo breve con reserva")
            elif index == 3:
                check(item.gen and item.offset == 0 and item.used == item.n and item.cap <= max(64, n * 2),
                      f"{self.case}, capacidad de mensaje {item}")
            else:
                check(item.exact(), f"{self.case}, capacidad de campo {index}, {item}")
            result.append(item)
        return result

    def run(self, case):
        self.case = case
        path, n, wide, shape, keep = case
        self.count = self.stats.setdefault(path, Counter())
        self.count["T"] += 1
        self.expect(f"T {path} {n} {str(wide).lower()} {shape} {keep}")
        size, fields = layout(path, n)
        saved = []
        for _ in range(10 if shape == 9 else 1):
            self.source(path, size, shape, ids(saved))
            if shape != 9:
                self.storage(path)
            saved += self.fields(path, fields, 10)
        if keep == 1:
            saved = []
        elif keep == 2:
            saved = saved[:4]
        elif keep >= 3:
            saved = [saved[keep - 3]]
        self.phase(3, ids(saved))
        if shape != 9 and keep <= 1:
            self.storage(path)
        for i in range(0, len(saved), len(fields) or 1):
            group = saved[i:i + len(fields)]
            again = self.fields(path, [item.n for item in group], 20, max(0, keep - 3))
            check(group == again, f"{case}, cambio de respaldo")
        self.phase(4, set())

    def analyse(self):
        for case in catalogue():
            self.run(case)
        self.expect("FIN")
        check(next(self.stdout, None) is None and next(self.trace, None) is None, "Registros sobrantes")
        return self.stats


# Casos, textos, consultas, fases 1 y 2 (cada una), liberaciones.
# Las fases 3 y 4 se dan una vez por caso, también con diez colas.
COUNTS = {
    ("empty", "syntax"): (63, 563, 81, 63, 91),
    ("screen", "valid"): (18, 58, 36, 18, 26),
    ("missing", "value", "name", "upper", "enum"): (84, 752, 108, 84, 258),
    ("mask", "implicit"): (7, 61, 9, 7, 35),
    ("double",): (7, 93, 9, 7, 42),
    ("padding",): (1, 7, 1, 1, 3),
    ("padded-mask",): (1, 7, 1, 1, 4),
    ("fold", "tiny"): (1, 2, 2, 1, 1),
    ("reports", "diagnostics"): (1, 100, 0, 10, 30),
}


def verify(out, trace):
    monitor = Monitor(out, trace)
    counts = monitor.analyse()
    for paths, (cases, texts, queries, phases, released) in COUNTS.items():
        for path in paths:
            expected = Counter(T=cases, S=texts, C=queries, P1=phases, P2=phases, P3=cases, P4=cases, F=released)
            check(counts[path] == expected, f"{path}, recuentos incorrectos {counts[path]}")
    total = sum(counts.values(), Counter())
    check(total == Counter(T=609, S=5435, C=807, P1=627, P2=627, P3=609, P4=609, F=1705), f"Total {total}")
    check(monitor.oversized == {0: 7, 24: 2} and monitor.maximum == 20, "Controles de capacidad")
    print("Medios, run y build, 609 casos. Sonda del binario", dict(total),
          "máximo 20 búferes. SHA-256 de la salida", sha256(out).hexdigest(), flush=True)


def reject(out, trace, reason):
    try:
        Monitor(out, trace).analyse()
    except ValueError as error:
        check(reason in str(error), f"Rechazo imprevisto, {error}")
        print(f"Medios, rechazo esperado, {error}", flush=True)
    else:
        raise ValueError(f"No se detectó el cambio de {reason}")


def negatives(dest, out, trace):
    reject(out, trace.replace(b"F 1\n", b"F 2\n", 1), "liberación desconocida")
    reject(out, trace.replace(b"S 10 9 0\n", b"S 10 8 0\n", 1), "observación S 10")
    # Introducir un defecto por copia, manteniendo los bytes de los textos.
    prop = "let property = compact.Part(body);"
    value = "let value = compact.Part(s);"
    oversized = ('let tail = "~".Repeat(1048576);\n                '
                 'let value = if s.ByteLen() == 24 then s.Concat(tail).Replace(tail, "") else compact.Part(s);')
    for name, old, new, reason in (
        ("property", prop, "let property = body;", "vida en fase 2"),
        ("value", value, "let value = s;", "vida en fase 2"),
        ("replace", value, oversized, "capacidad de campo 2"),
    ):
        copy = dest / name / "ui"
        for src in [ROOT / "nexo.toml", *ROOT.rglob("*.n")]:
            path = src.relative_to(ROOT)
            if path.parts[0] != "tests":
                (copy / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, copy / path)
        feature = copy / "media/feature.n"
        src = feature.read_text()
        check(src.count(old) == (1 if old == prop else 2), f"Revisar control {name}")
        feature.write_text(src.replace(old, new, 1))
        program = dest / name / "program"
        check(build(copy, program) == out, f"{name}, cambiaron los bytes")
        reject(out, (program / "observed.err").read_bytes(), reason)
    print("Medios, tres defectos de retención y dos registros inválidos rechazados", flush=True)


def snapshot(pid):
    values = {}
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        key, _, value = line.partition(":")
        if key in ("VmData", "VmSize", "VmRSS"):
            count, unit = value.split()
            check(unit == "kB", "Revisar unidades de /proc")
            values[key] = int(count)
    check(len(values) == 3, "Estado de memoria incompleto")
    return values


def resident(dest):
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O2", ROOT / "tests/textmeasure.cpp",
                    "-o", "launch"], cwd=dest, check=True)
    text_process.control(dest)
    results = []
    for mode, command in (("run", ["nexo", "run", "--no-hot", "mediamemory.n", "--"]), ("build", ["./normal"])):
        for kind in ("reports", "diagnostics", "sources"):
            for count, padding in ((1, 0), (10, 0), (1, 4 * MIB), (10, 4 * MIB)):
                if kind == "sources" and (count, padding) != (10, 4 * MIB):
                    continue
                args = [*command, "--resident", kind, str(count), str(padding)]
                with (dest / f"{mode}-{kind}-{count}-{padding}.err").open("wb") as err:
                    lines, record = text_process.execute(dest, dest, args, err, snapshot)
                check(lines == [f"OK {kind} {count} {padding}"] and len(record["snapshots"]) == 3,
                      f"{args}, faltan medidas")
                print("Medios, KiB", mode, kind, count, padding, record["peak"],
                      *["/".join(str(row[key]) for key in ("VmData", "VmSize", "VmRSS"))
                        for row in record["snapshots"]], flush=True)
                results.append(dict(mode=mode, args=args, result=record))
    (dest / "resident.json").write_text(json.dumps(results, indent=1))


def run(dest):
    check(dest != ROOT and ROOT not in dest.parents, "Indica una carpeta temporal externa")
    observed = build(ROOT, dest)
    direct = execute(dest, "run", ["nexo", "run", "--no-hot"])
    subprocess.run(["nexo", "build", "--no-hot", "-o", "normal"], cwd=dest, check=True)
    compiled = execute(dest, "build", ["./normal"])
    check(observed == direct == compiled, "Diferencias de bytes entre los tres consumidores de memoria")
    trace = (dest / "observed.err").read_bytes()
    verify(observed, trace)
    negatives(dest, observed, trace)
    resident(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path, help="directorio temporal externo")
    args = parser.parse_args()
    run(args.dest.resolve())
