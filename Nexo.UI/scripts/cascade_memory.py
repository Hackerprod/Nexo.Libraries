"""Verificar generaciones, propiedad, capacidades y bytes de cascada."""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys

from media_memory import ids
from text_memory import MIB, ROOT, Text, check
from text_probe import inject, instrument
import text_process

TESTS = ROOT/"tests"
CONTROL = "NEXO_UI_CASCADE_MUTATION"

# Solo en la copia instrumentada. Las cuatro referencias permanecen
# identificadas por generación, incluso si se reutiliza una dirección.
SHARED = r'''
static void *cascade_owned[4];
static int cascade_gen[4], generation;
static int mutation(int n) {
    const char *v = getenv("NEXO_UI_CASCADE_MUTATION");
    return v && atoi(v) == n;
}
static int witness(int slot, void *p) {
    if(!p || cascade_owned[slot]) exit(3);
    cascade_owned[slot] = p;
    cascade_gen[slot] = ++generation;
    return generation;
}
static void last_object(int slot, void *p) {
    if(p == cascade_owned[slot]) {
        fprintf(stderr,"D %d\n",cascade_gen[slot]);
        cascade_owned[slot] = NULL;
    }
}
static void field_record(int i, nx_t_Declaration *d) {
    record_text(i,&d->f0);
    record_text(i+1,&d->f1);
    if(d->f2.tag == 1) record_text(i+2,&d->f2.u.v1.f0);
}
'''
BEGIN = r'''
 if(l0->n!=2 || l0->p[0].f2.n!=1 || l0->p[1].f2.n!=1) exit(7);
 int sel=witness(0,l0->p[0].f0.f0);
 int media=witness(1,l0->p[0].f2.p[0].f0);
 fprintf(stderr,"B %d %d\n",sel,media);
'''
RULES = r'''
 nx_t_List_Group *v=&l0->f0->v;
 if(v->n!=2) exit(4);
 nx_t_Group *a=&v->p[0], *b=&v->p[1];
 if(a->f4.n!=1 || b->f4.n!=1 || a->f1.n!=1 || b->f1.n!=1 ||
    a->f0.f0!=b->f0.f0 || a->f1.p[0].f0!=b->f1.p[0].f0) exit(5);
 if(a->f0.f0!=cascade_owned[0] || a->f1.p[0].f0!=cascade_owned[1]) exit(8);
 int rules=witness(2,l0->f0);
 fprintf(stderr,"R %d %lld %lld %lld %lld %lld\n",rules,
     (long long)v->c,(long long)a->f1.c,(long long)b->f1.c,
     (long long)a->f4.c,(long long)b->f4.c);
 field_record(50,&a->f4.p[0].f0);
 field_record(60,&b->f4.p[0].f0);
 if(b->f5.tag==1) field_record(70,&b->f5.u.v1.f0.f0);
'''
WINNERS = r'''
 nx_t_Selection *a=&l0->f0->v;
 if(a->f0.n!=1 || a->f2.f0.n!=1) exit(6);
 int result=witness(3,l0->f0);
 fprintf(stderr,"W %d %lld %lld %lld\n",result,(long long)a->f0.c,
    (long long)a->f2.f0.c,(long long)a->f2.f1.c);
 field_record(80,&a->f0.p[0].f0);
 if(a->f1.tag==1) field_record(90,&a->f1.u.v1.f0.f0);
 record_text(99,&a->f2.f0.p[0].f0.f1);
 if(mutation(6) && nx_str_n(&a->f0.p[0].f0.f1)==24) {
     nx_strbuf *b=nx_str_buf(&a->f0.p[0].f0.f1);
     b->data[0]='Z';
 }
'''


def probe(src):
    src = instrument(src)
    src = inject(src, r"^static void nx_drop_144\(P144\* a\);", lambda s: SHARED+s)
    for slot, shared in enumerate((71, 126, 144, 150)):
        src = inject(src, rf"^static void nx_drop_{shared}\(P{shared}\* a\)\{{.*nx_free\(s\);.*$",
                     lambda s: s.replace("nx_free(s);", f"last_object({slot},s);nx_free(s);"))
    src = inject(src, r"^static .* f\d+_RuleStorage\(nx_t_Rules\* l0\)\{", lambda s: s + RULES)
    src = inject(src, r"^static .* f\d+_SelectedStorage\(nx_t_Winners\* l0\)\{", lambda s: s + WINNERS)
    src = inject(src, r"^ l5=f\d+_CompactName\(&\(\*l1\)\);$", lambda s: s + "record_text(100,&l5);")

    src = inject(src, r"^static .* f\d+_Prepare\(nx_t_List_Rule\* l0\)\{", lambda s: s + BEGIN)
    src = inject(src, r"^static .* f\d+_Offer\(nx_t_Selection\* l0,nx_t_Winner\* l1\)\{",
                 lambda s: s+" if(l1->f2)field_record(101,&l1->f0);")
    src = inject(src, r"^static .* f\d+_Detach\(nx_t_Local\* l0\)\{[^#]*?\n return 0;",
                 lambda s: s.replace(" return 0;", " field_record(120,&l0->f0);return 0;"))

    # Cinco cambios reales con bytes iguales. 1 conserva la primera clave de
    # Offer. 2 y 3 conservan reservas enteras. 4 mantiene el corte estricto.
    # 5 reserva la lista publicada por todos los descartes. 6 cambia un byte.
    src = inject(src, r"^ nx_drop_148\(&l15.f2\);l15.f2.f0.p=.*\n l15.f2=l44;.*$",
                 lambda s: " if(!mutation(1)){\n"+s+"\n } else nx_drop_148(&l44);")
    src = inject(src, r"^ l4=f\d+_String_Concat\(&l3,&\(\*l0\).f0.f1\);$",
                 lambda s: r''' nx_str *candidate=&l0->f0.f1;
 nx_strbuf *buffer=nx_str_buf(candidate);
 if(buffer && nx_str_n(candidate)==24 && ((mutation(2) && buffer->used==24 && buffer->cap>1000000)
    || (mutation(4) && buffer->used>1000000))) l4=nx_str_copy(candidate);
 else '''+s)
    src = inject(src, r"^ l11=f\d+_String_Concat\(&l10,&\(\*l9\)\);$",
                 lambda s: r''' if(mutation(3) && nx_str_buf(l9) && nx_str_buf(l9)->used==24 &&
 nx_str_buf(l9)->cap>1000000) l11=nx_str_copy(l9);
 else '''+s)
    return inject(src, r"^ l3.p=0;l3.n=l3.c=0;\n l4.tag=0;\n l5=f\d+_List_Declaration_Len\(&\(\*l0\).f1.f5\);$",
                  lambda s: s+r'''
 if(mutation(5) && l5>1000) {
    l3.p=(nx_t_Local*)nx_alloc(nx_bytes(l5,sizeof(nx_t_Local)));
    l3.c=l5;
 }''')


def catalogue():
    for n in (0, 1, 22, 23, 24, 25, 4096):
        for shape in range(3):
            for keep in range(1, 8):
                yield "manual", n, shape, keep
                if keep != 6:
                    yield "absent", n, shape, keep
        for path in ("parsed", "inline", "mask", "inline-mask"):
            if n >= 22 or "mask" not in path:
                yield path, n, 0, 7
    for n in (0, 100, 10000):
        yield "duplicates", n, 0, 1
        yield "ordinary", n, 0, 1
    yield "invalid", 25, 1, 0
    yield "limit", 25, 1, 0
    yield "huge", 36, 0, 7
    yield "huge-inline", 36, 0, 7


def layout(path, n):
    if path.startswith("huge"):
        return [30, 36, 36]
    if path in ("duplicates", "ordinary"):
        return [3, 1]
    return [max(3, n), n] + ([n] if path in ("manual", "invalid", "mask", "inline-mask") else [])


class Monitor:
    def __init__(self, out, trace):
        self.stdout = iter(out.decode().splitlines())
        self.trace = iter(trace.decode().splitlines())
        self.live, self.refs = set(), set()
        self.objects = self.generation = 0
        self.count = Counter()
        self.capacities = set()

    def expect(self, line):
        actual = next(self.stdout, "")
        check(actual == line, f"salida {actual} frente a {line}")

    def event(self, code):
        row = next(self.trace, "")
        while row.startswith(("F ", "D ")):
            key, value = row.split()
            v = int(value)
            live = self.live if key == "F" else self.refs
            check(v in live, f"liberación inválida {row}")
            live.remove(v)
            self.count[key] += 1
            row = next(self.trace, "")
        check(row.startswith(code+" "), f"suceso {code} frente a {row}")
        self.count[code] += 1
        return list(map(int, row.split()[1:]))

    def text(self, tag, n):
        if tag < 50 or 110 <= tag < 120:
            self.expect(f"S {tag} {n}")
        actual, size, gen, *info = self.event("S")
        check((tag, n) == (actual, size) and len(info) == (3 if gen else 0),
              f"observación inválida {tag} {n}, se leyó {actual} {size}")
        t = Text(size, gen, *info)
        if gen:
            check(0 <= t.offset <= t.used-size and t.used <= t.cap, f"reserva incorrecta {t}")
            if gen not in self.live:
                self.generation += 1
                check(self.generation == gen, f"generación incorrecta {gen}")
                self.live.add(gen)
        return t

    def fields(self, tag, sizes, exact=True):
        result = [self.text(tag+i, n) for i, n in enumerate(sizes)]
        if exact:
            for i, x in enumerate(result):
                check(x.exact(), f"campo sin compactar {tag+i}, {x}")
        return result

    def storage(self, kind):
        self.expect("R" if kind == "R" else "W 1")
        values = self.event(kind)
        length = 1
        refs, caps = values[:length], values[length:]
        check(refs == list(range(self.objects+1, self.objects+1+length)), "generaciones compartidas")
        self.objects += length
        self.refs.update(refs)
        # Una plaza lógica por lista salvo dos grupos. Permitir margen
        # constante sin exigir una razón o un patrón de crecimiento.
        low = [2, 1, 1, 1, 1] if kind == "R" else [1, 1, 1]
        check(len(caps) == len(low) and all(n <= c <= 32*n for n, c in zip(low, caps)),
              f"capacidad por descartes {kind} {caps}")
        self.capacities.add((kind, *caps))
        return set(refs)

    def phase(self, step, texts, refs):
        self.expect(f"P {step}")
        check(self.event("P") == [step], f"fase incorrecta {step}")
        check(self.live == ids(texts), f"vida en fase {step}, {self.live} frente a {ids(texts)}")
        check(self.refs == refs, f"compilaciones en fase {step}, {self.refs} frente a {refs}")
        self.count[f"P{step}"] += 1
        self.count[f"vivos{step}"] += len(self.live)

    def manual(self, sizes, shape):
        lengths = [sizes[0], *sizes, 7, *sizes[1:]]
        raw = [self.text(1, MIB+x+int(shape == 0)) for x in lengths]
        for item in raw:
            check(item.gen and item.used == item.n and item.offset == 0, "origen manual")
        return raw

    def origins(self, raw, fields, shape):
        for src, value in zip(raw, fields, strict=True):
            if shape:
                check(value.gen and value.gen != src.gen and not value.offset and value.used == value.n and
                      value.cap == src.n, f"reserva tras Replace {value}")
            elif value.n <= 23:
                check(value.exact(), f"corte breve {value}")
            else:
                check(value == Text(value.n, src.gen, src.used, src.cap, 1), f"corte estricto {value}")

    def run(self, path, n, shape, keep):
        self.count["T"] += 1
        self.expect(f"T {path} {n} {shape} {keep}")
        sizes = layout(path, n)
        key = sizes[0]
        content = [7, *sizes[1:]]
        manual = path in ("manual", "absent", "invalid")
        attr = path in ("inline", "inline-mask", "huge-inline")
        fallback = attr or path == "limit"
        repeated = path in ("duplicates", "ordinary")
        source_len = 16*MIB if path.startswith("huge") else 2*key+7+n
        diagnostic = self.text(5, 50)
        check(diagnostic.gen and diagnostic.offset == 0 and diagnostic.cap <= 100, "diagnóstico de medios")
        if manual:
            raw = self.manual(sizes, shape)
        elif not fallback and not repeated:
            self.text(6, source_len)
        old = self.fields(10, [key, 128])
        last = [key, 9] if fallback else sizes
        if manual:
            first = self.fields(20, [key, 65536, 65536], False)
            body = self.fields(30, content, False)
            custom = self.fields(40, sizes, False)
            self.origins(raw, [first[0], *custom, *body], shape)
            check(all(t.exact() for t in first[1:]), "valores desplazados")
        else:
            name = 5 if path == "ordinary" and n else key
            value = MIB if path == "huge" else 1 if repeated else 8 if fallback else 3
            first = self.fields(20, [name, value])
            custom = self.fields(30, last)
            body = []
        inputs = [diagnostic, *old, *first, *custom, *body]
        held = first[:1] if path == "manual" and shape == 2 and n == 25 else []
        shared = self.event("B")
        check(shared == [self.objects+1, self.objects+2], "referencias de entrada")
        self.objects += 2
        self.refs.update(shared)
        rules, prepared = set(), []
        detached = self.fields(120, [key, 128])
        self.fields(120, [7, 3])
        self.count["compactaciones"] += 2
        if path != "invalid":
            detached += self.fields(120, last)
            self.count["compactaciones"] += 1
            if manual:
                detached += self.fields(120, content)
                self.count["compactaciones"] += 1
            rules = self.storage("R") | set(shared)
            lost = self.fields(50, [key, 128])
            selected = self.fields(60, last)
            pseudo = self.fields(70, content) if manual else []
            prepared = lost + selected + pseudo
            check(detached == prepared, "se duplicó la reducción")
            check(not ids(prepared) & ids(inputs), "respaldo manual en versión")
            check(len(ids(prepared)) == sum(bool(t.gen) for t in prepared), "campos de origen distintos")
        self.phase(1, inputs+prepared, rules | set(shared))
        self.phase(2, held+prepared, rules)
        if held:
            check(self.text(7, key) == held[0], "alias deliberado")
            self.count["alias"] += 1
        if fallback:
            self.text(6, source_len if attr else 16*MIB+1)
        if path in ("limit", "invalid"):
            for i in (3, 4, 5):
                self.phase(i, [], set())
            return
        if attr:
            before = self.fields(101, [key, MIB if path == "huge-inline" else 3])
            after = self.fields(101, sizes)
            check(not ids(before) & ids(after), "perdedor y ganador de atributo")
        result = self.storage("W")
        winning = self.fields(80, sizes)
        extra = self.fields(90, content) if keep == 3 else []
        index = self.text(99, key)
        check(index == winning[0], f"clave del perdedor {index} frente a {winning[0]}")
        if attr:
            check(winning == after, "se duplicó el atributo")
            check(not ids(winning) & ids(prepared), "origen del atributo")
        else:
            check(winning == selected and (not extra or extra == pseudo), "se duplicó el ganador")
        self.phase(3, winning+extra, result)
        if keep == 7:
            compact = self.fields(100, [key])
            check(not ids(compact) & ids(winning), "clave de Collect sin independizar")
            self.count["collect"] += 1
            self.phase(4, compact, set())
            self.fields(110, [sizes[1], sizes[-1]])
        else:
            saved = winning if keep <= 2 else extra if keep == 3 else [winning[keep-4]]
            self.phase(4, saved, result if keep == 1 else set())
            check(self.fields(110, [x.n for x in saved]) == saved, "alias del resultado")
        self.phase(5, [], set())

    def analyse(self):
        for case in catalogue():
            self.run(*case)
        self.expect("FIN")
        check(next(self.stdout, None) is None and next(self.trace, None) is None, "restos de la sonda")
        return self.count


COUNTS = Counter(T=307, S=11602, F=5189, B=307, D=1225, R=306, W=305, compactaciones=1193,
                 P=1535, P1=307, P2=307, P3=307, P4=307, P5=307,
                 vivos1=3589, vivos2=948, vivos3=360, vivos4=194, vivos5=0, collect=68, alias=7)
DIGEST = "c96091e2191289c6ca34e2c7ded188e861c3752b784637120a864c5d9d46942d"


def reject(output, trace, pattern):
    try:
        Monitor(output, trace).analyse()
    except ValueError as e:
        check(re.match(pattern, str(e)), f"Causa inesperada {e}, se esperaba {pattern}")
        print("Sonda de cascada, rechazo esperado", e)
        return
    raise ValueError(f"Se aceptó el cambio {pattern}")


def controls(dest, output, trace):
    changes = [r"clave del perdedor", r"campo sin compactar 121, .*used=24, cap=1048600, offset=0",
               r"campo sin compactar 122, .*used=24, cap=1048600, offset=0",
               r"campo sin compactar 121, .*used=1048601, cap=\d+, offset=1",
               r"capacidad por descartes R .*10001"]
    for i, pattern in enumerate(changes, 1):
        p = subprocess.run([dest/"observed"], env={**os.environ, CONTROL: str(i)}, capture_output=True)
        check(not p.returncode and p.stdout == output, f"Cambiaron los bytes en mutación {i}")
        reject(output, p.stderr, pattern)
    p = subprocess.run([dest/"observed"], env={**os.environ, CONTROL: "6"}, capture_output=True)
    check(p.returncode == 101 and re.fullmatch(r"fallo: AssertEq: Za{19}🙂 no es igual a a{20}🙂 "
          r"en cascadememory.n:[0-9]+:[0-9]+", p.stderr.decode().splitlines()[-1]), "Control de contenido")
    print("Sonda de cascada, cambio de contenido detectado en CheckWinner")
    reject(output, trace.replace(b"S 5 50 ", b"S 5 51 ", 1), "observación inválida")
    reject(output, trace.replace(b"F 2\n", b"F 0\n", 1), "liberación inválida")
    reject(output, trace.replace(b"D 3\n", b"", 1), "compilaciones en fase 3")
    reject(output, trace.replace(b"F 1\n", b"", 1), "vida en fase 2")
    print("PASS 5 cambios de propiedad y capacidad, 1 de contenido y 4 registros corruptos")


def validate(dest, output, trace):
    check(sha256(output).hexdigest() == DIGEST, "Cambió el catálogo de vidas o su salida")
    m = Monitor(output, trace)
    counts = m.analyse()
    check(counts == COUNTS, f"Revisar recuentos {counts}")
    print("Cascada, recuentos", sorted(counts.items()), "capacidades", sorted(m.capacities))
    print(f"PASS {counts['T']} casos, {counts['S']} textos, {counts['F']} liberaciones, "
          f"{counts['D']} referencias compartidas, SHA-256 {DIGEST}")
    controls(dest, output, trace)


def study(dest):
    check(dest != ROOT and ROOT not in dest.parents, "Usa un directorio externo nuevo")
    check(CONTROL not in os.environ, f"Elimina {CONTROL} del entorno")
    dest.mkdir(parents=True)
    subprocess.run(["nexo", "lock", "--check"], cwd=TESTS, check=True)
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O2", TESTS/"textmeasure.cpp",
                    "-o", dest/"launch"], check=True)
    name = "cascadememory.n"
    subprocess.run(["nexo", "build", "--no-hot", name, "-o", dest/"binary"], cwd=TESTS, check=True)
    outputs = []
    for mode, cmd in [("run", ["nexo", "run", "--no-hot", name]), ("build", [str(dest/"binary")])]:
        p = subprocess.run(cmd, cwd=TESTS, capture_output=True)
        check(not p.returncode and not p.stderr, f"Fallo en {mode}, {p.stderr[-250:]!r}")
        outputs.append(p.stdout)
        (dest/(mode+".out")).write_bytes(p.stdout)
        lines, stats = text_process.execute(dest, TESTS, cmd, None)
        check(p.stdout == ("\n".join(lines)+"\n").encode(), f"Salida diferente con lanzador en {mode}")
        print("Consumidor de vidas", mode, stats["wall"], "ns de pared", stats["peak"], "KiB")
    subprocess.run(["nexo", "build", "--no-hot", "--emit-c", name, "-o", dest/"consumer.c"],
                   cwd=TESTS, check=True)
    (dest/"observed.c").write_text(probe((dest/"consumer.c").read_text()))
    subprocess.run([os.environ.get("CC", "gcc"), "-std=gnu11", "-O2", "-fno-strict-aliasing",
                    "-ffp-contract=off", "-pthread", "observed.c", "-lm", "-ldl", "-o", "observed"],
                   cwd=dest, check=True)
    p = subprocess.run([dest/"observed"], capture_output=True)
    check(p.returncode == 0 and p.stdout == outputs[0] == outputs[1], "Diferencia en la sonda de cascada")
    (dest/"observed.trace").write_bytes(p.stderr)
    validate(dest, p.stdout, p.stderr)
    subprocess.run(["nexo", "lock", "--check"], cwd=TESTS, check=True)


if __name__ == "__main__":
    study(Path(sys.argv[1]).resolve())
