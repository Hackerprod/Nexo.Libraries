# Verificación del motor

Desde `Nexo.Regex/`, con Nexo 0.9.0, Python 3.12, GCC y pkg-config para RE2 y PCRE2 de 8 bits.

```sh
nexo test
nexo test --doc
python3 tests/differential.py --seed 20261228
python3 tests/prefixes.py
python3 tests/verify.py
```

[api.n](api.n) cubre la API, prioridades, grupos, vacíos, diagnóstico y límites en el intérprete. Las pruebas internas contrastan el ancho y coste de los nodos con las instrucciones emitidas, comprueban la pila de la máquina y ejercitan la lectura UTF‑8. El proyecto [consumer](../examples/consumer) verifica también la dependencia local.

## Contratos de compilación

Un consumidor no puede entrar al módulo privado del motor.

```nexo compile_fail NX-E1308
use regex;

fn Main() {
    Print(regex.engine.Rune);
}
```

El cierre de `ReplaceWith` debe cumplir `no_io, no_block, no_suspend` al ejecutarse. El compilador rechaza este intento de escribir en la consola. La creación, copia y destrucción del cierre quedan sin restricciones.

```nexo compile_fail NX-E0415
use regex;

fn Main() -> Result<(), regex.Error> {
    let r = regex.Compile(".")?;
    let s = r.ReplaceWith("a", fn(doc: view String, c: view regex.Captures) -> String {
        Print(doc);
        return doc;
    })?;
    return Ok(());
}
```

## Contraste por lotes

[differential.py](differential.py) produce 10 000 parejas sorteadas, 11 casos dirigidos, 2 000 mutaciones inválidas y 400 mutaciones válidas. El generador 2 añade al final 85 rechazos de operadores de conjuntos, 17 casos literales y 12 casos de fronteras UTF‑8. Así se mantienen los identificadores del sorteo original. Usa árboles de profundidad máxima 4, cuantificadores de 0 a 4 y textos de hasta 64 escalares. Una de cada cuatro entradas aleatorias incluye al menos un escalar multibyte. Las repeticiones de cuerpos anulables se fijan por separado por sus reglas de captura. El protocolo transmite bytes en hexadecimal para conservar los espacios, el NUL y los saltos de línea.

- [probe.n](probe.n) se compila con `--no-hot` en dos variantes. La segunda es una copia del mismo paquete con `Optimize` a `false`. Las pruebas comprueban existencia, coincidencia total, primer rango, recuento, cada grupo de cada coincidencia, límites de escalar, orden, identidad de `Replace(s, "$0")` y las salidas de las tres modalidades de sustitución.
- [oracle.cc](oracle.cc) ejecuta RE2 y PCRE2 en procesos independientes. RE2 resuelve la prioridad y distingue grupos no participantes por el puntero nulo. Se consulta `ANCHOR_START` en cada frontera de escalar admisible, incluido el final, y `ANCHOR_BOTH` para la coincidencia completa. Así `\B` sobre `añ` devuelve `[3,3)` aunque el modo `UNANCHORED` de esta versión de RE2 también pueda iniciar un vacío en el byte de continuación. Ambos oráculos nativos comprueban las fronteras de cada grupo presente. PCRE2 usa los pares de bytes de su vector de resultados con `PCRE2_UTF`, `PCRE2_DOLLAR_ENDONLY` y `PCRE2_ALT_CIRCUMFLEX`. Si se agota el límite de retroceso, se conserva el error y se intenta resolver el rechazo o la existencia de una coincidencia completa con `pcre2_dfa_match`. El DFA no aporta grupos.
- La referencia Python se ejecuta en otro proceso con `re.ASCII` y traduce los intervalos mediante una tabla de prefijos UTF‑8. Cada caso dispone de un segundo. Los tres oráculos buscan sobre el documento original y aplican el avance global de Nexo.Regex entre búsquedas. La reconstrucción de las sustituciones utiliza cada conjunto de grupos por separado. Las reglas de `$` ante LF final, `\s` ante tabulación vertical, `\B` en vacío y capturas anulables tienen expectativas explícitas.
- Las mutaciones inválidas tienen código de error propio. Se exige que ambas variantes Nexo lo devuelvan con origen `Source.Pattern` y una posición en bytes dentro del intervalo del patrón. Para los operadores dobles se comprueba la posición exacta del primer byte. Los casos literales y de fronteras tienen expectativas explícitas además de los oráculos. Las mutaciones válidas se contrastan igual que las demás expresiones.

El programa guarda en `tests/.work/` los lotes `inputs.jsonl` y `answers.jsonl` por identificador. La respuesta válida codifica en orden existencia, aceptación completa, número de grupos, pares planos por coincidencia empezando en el grupo 0, sustitución con plantilla y sustitución literal. `[-1,-1]` marca la ausencia. Los errores de la sonda contienen código, posición y origen. [regressions.jsonl](../docs/evidencia/regressions.jsonl) conserva las 114 regresiones con sus expectativas y las respuestas de las dos variantes. `dialects.jsonl` conserva los casos dirigidos con semántica distinta, `reference-limits.jsonl` los topes externos y `divergences.jsonl` cualquier discrepancia pendiente. El código de salida falla si hay discrepancias o abortos. Las [huellas publicadas](../docs/evidencia/lotes.sha256) permiten comprobar los lotes reproducidos con el entorno registrado.

```sh
(cd tests/.work && sha256sum -c ../../docs/evidencia/lotes.sha256)
```

## Prefijos y alternativas

[prefixes.py](prefixes.py) contrasta 51 patrones con las dos variantes y RE2. Recorre todas las cadenas de cero a tres escalares de un alfabeto de nueve elementos, con NUL, espacio, mayúsculas, `ñ` y emoji. Incorpora doce entradas más largas para un total de 832 textos y 42 432 parejas. Las familias cubren bytes obligatorios, delimitadores de clases, alternativas ambiguas, capturas, anclas, plegado, repeticiones y caminos anulables. La comparación incluye la coincidencia total, los grupos, los rangos y las sustituciones.

Las [huellas por patrón](../docs/evidencia/prefixes.jsonl) corresponden a las respuestas de RE2 en orden de generación. Las diferencias se guardan con la entrada, la variante y la respuesta en `tests/.work/prefix-divergences.jsonl`. El programa falla si aparece alguna y conserva los lotes anteriores de la semilla 20261228.

```sh
cmp tests/.work/prefixes.jsonl docs/evidencia/prefixes.jsonl
```

## Estrés, escalado y reservas

[verify.py](verify.py) ejecuta [stress.n](stress.n) optimizado y comprueba los contratos JSON de `--costs` y `--trust`. Añade [metrics.n.in](metrics.n.in) a una copia local de la raíz para leer los contadores privados de búsquedas. El programa comprueba por separado el máximo de visitas por búsqueda, la razón al duplicar el tamaño y el agotamiento exacto del caso global.

La auditoría activa `NX_AUDIT` en una copia temporal del C que emite Nexo. Inserta lecturas del contador `nx_allocs` antes y después de `Search`, `Next` y `Tally`. Compara cada línea de la salida funcional con el binario ordinario y exige cero reservas en esas llamadas. El instrumento depende del formato que emite la revisión b87b803 y falla si cambian las firmas. Los binarios de la biblioteca y de los ensayos de tiempo se construyen directamente con Nexo. El informe queda en `tests/.work/verify/verified.json`.
