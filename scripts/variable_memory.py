"""Comprobar los búferes vivos de variablememory.n en una copia de --emit-c."""
from pathlib import Path
import re
import sys


def replace_once(src, pattern, replacement):
    modified, count = re.subn(pattern, lambda m: replacement(m.group()), src, flags=re.M)
    if count != 1:
        raise SystemExit(f"Revisar la instrumentación de memoria de esta revisión de Nexo ({pattern})")
    return modified


code = Path(sys.argv[1]).read_text()
# Las únicas direcciones observadas son las de los argumentos grandes de la
# prueba. Se registran antes de Collect/Prepare y se borran al liberar el
# último propietario. No se recorren ni se modifican los índices de ui.
declarations = r'''
static nx_strbuf* origins[12];
static int inputs, released, whole, checkpoints, results;
static void require_memory(int ok, const char* reason) {
    if (!ok) { fprintf(stderr, "%s\n", reason); exit(1); }
}
static void observe_drop(nx_strbuf* b) {
    for (int i = 0; i < inputs; ++i) {
        if (origins[i] == b) {
            origins[i] = NULL;
            ++released;
        }
    }
}
'''
code = replace_once(code, r"^NX_INLINE void nx_str_drop\(nx_str\* s\) \{.*nx_free\(s->b\); \}$",
                    lambda s: declarations + s.replace("nx_free(s->b);", "{ observe_drop(s->b); nx_free(s->b); }"))
probes = {
    r"Input\(nx_str\* l0,nx_bool l1\)": r'''
    nx_strbuf* origin = nx_str_buf(l0);
    require_memory(inputs < 12 && origin && nx_str_n(l0) == 24 && origin->cap >= 16777216
                   && origin->used == (l1 ? 24 : 16777240), "Falta la reserva grande de entrada");
    origins[inputs++] = origin;
    whole += l1;
''',
    r"Checkpoint\(nx_t_Saved\* l0\)": r'''
    ++checkpoints;
    require_memory(inputs == 3 * checkpoints && inputs == released,
                   "Una clave o resultado conserva un origen de 16 MiB");
''',
    r"Result\(nx_str\* l0,nx_str\* l1\)": r'''
    nx_strbuf* kept = nx_str_buf(l0);
    require_memory(kept && nx_str_n(l0) == 24 && kept->used == 24 && kept->cap == 24,
                   "Un resultado de 24 bytes conserva capacidad sobrante");
    require_memory(++results <= 36, "Sobran resultados");
    if (results == 36) {
        require_memory(checkpoints == 4 && inputs == 12 && released == 12 && whole == 6,
                       "Faltan rutas de compactación");
        fprintf(stderr, "PASS 12 orígenes liberados y 36 resultados compactos\n");
    }
''',
}
for signature, probe in probes.items():
    code = replace_once(code, r"^static [^\n]* f[0-9]+_Memory" + signature + r"\{", lambda s: s + probe)
Path(sys.argv[2]).write_text(code)
