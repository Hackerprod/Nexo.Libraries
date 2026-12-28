# Revisión independiente de Nexo.Regex 0.1.0

**FAIL funcional en `972c84b`.** Hay un bloqueo en el reconocimiento de operadores de conjunto dentro de una clase. Las demás comprobaciones de los pasos 1 a 3 del [apartado 7](propuesta.md#7-secuencia-de-entrega-para-la-revisión) pasaron. Las comparaciones de rendimiento del paso 4 quedan pendientes de cerrar este punto.

Revisé una copia limpia de `972c84b56e33a80a6d046e461f1f6163e09b25c3` frente a la [propuesta](propuesta.md), su [validación](validacion-propuesta.md) y el [informe funcional](validacion-funcional.md). Utilicé Linux x86‑64, Nexo 0.9.0 [b87b803](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador), GCC 14.2.0, Python 3.12.14, RE2 20240702 de Debian (`pkg-config` 11.0.0) y PCRE2 de 8 bits 10.46.

## Bloqueo y condición de cierre

El [apartado 4](propuesta.md#4-dialecto-definido) exige rechazar la sintaxis de conjuntos no admitida y distinguir extensiones de sintaxis inválida. El [README](../README.md#dialecto) excluye las operaciones de conjuntos. La [sintaxis ilustrativa de UTS #18, revisión 25, RL1.3](https://www.unicode.org/reports/tr18/tr18-25.html#Subtraction_and_Intersection) identifica cuatro operadores dobles. [`Item`](../engine/classes.n#L214) reconoce `&&`, `--` y `~~`, pero omite `||`. La expresión `[a-z||A-Z]` acepta el carácter `|`. Un consumidor que intenta expresar la unión de dos rangos recibe un patrón válido que también acepta un símbolo ajeno a ambos.

El mismo diagnóstico es inconsistente después de un rango. En `[a-z--b]`, la comprobación de guion interior de [`Parse`](../engine/classes.n#L275) precede al reconocimiento de la resta. El patrón se rechaza con `BadRange`, mientras que `[a--b]` produce `Unsupported`.

Reproduje los resultados con un consumidor externo en el intérprete y en su ejecutable `--no-hot`, y con las dos variantes de la sonda. Tras ejecutar `tests/differential.py`, esta reproducción desde `Nexo.Regex/` pasa cuatro patrones, el texto `|` y la plantilla `$0` en hexadecimal.

```sh
for program in probe probe-general
do
    printf '5b617c7c625d\t7c\t2430\n5b612d7a2d2d625d\t7c\t2430\n5b617c625d\t7c\t2430\n5b615c7c5c7c625d\t7c\t2430\n' |
        tests/.work/"$program"
done
```

| Patrón | Resultado observado | Resultado requerido |
|---|---|---|
| `[a\|\|b]` | `FullMatch` verdadero | `Unsupported`, origen `Pattern`, byte 2 |
| `[a-z--b]` | `BadRange`, byte 4 | `Unsupported`, origen `Pattern`, byte 4 |
| `[a\|b]` | `FullMatch` verdadero | Conservar la barra simple literal |
| `[a\\\|\\\|b]` | `FullMatch` verdadero | Conservar las barras escapadas |

Para cerrar el bloqueo, detectar los operadores dobles sin escapar en el primer byte del operador, también tras un rango. Añadir las regresiones anteriores y `[ñ||漢]` en el byte 3, comprobar ambas variantes y repetir la validación funcional. Basta rechazar la construcción. El dialecto no requiere implementar álgebra de conjuntos.

## API, semántica y límites

- Pasaron `nexo check`, `--costs`, `--trust`, `nexo fmt . --check`, las 18 pruebas y los cinco ejemplos, incluidos los errores de privacidad y de efectos del cierre. El [consumidor](../examples/consumer/main.n) pasó `nexo lock --check`, las aserciones y la salida `hola $1` en el intérprete y el binario. La raíz carga `engine.n` de forma privada. No hay módulos de confianza propios ni dependencias de C en la biblioteca.
- El [lote oficial](../tests/README.md) con semilla `20261228` reprodujo las [cinco huellas](evidencia/lotes.sha256), incluidos 10 411 casos válidos con sustituciones y 2 000 inválidos por variante. Se reprodujeron las diez comprobaciones de dialecto y los [límites de referencia](evidencia/reference-limits.jsonl) de los casos 12212 y 12410. Python agotó el segundo por caso. PCRE2 recurrió al DFA para resolver la consulta limitada. Las discrepancias pendientes del lote fueron cero.
- Un segundo consumidor contrastó `FullMatch`, `Find` y cada grupo de `Captures` frente a RE2 sobre el documento original. Probé 47 520 combinaciones de 24 cuerpos anulables, 22 repeticiones, seis sufijos y 15 textos, y 50 000 árboles adicionales de hasta cuatro niveles con semilla `741001`. En las 97 520 parejas se contrastaron 414 718 inicios de escalar, incluido el final, y se rechazaron 102 255 posiciones interiores. Se cubrieron cierres anidados, grupos ausentes frente a vacíos, alternativas con aserciones, NUL y texto multibyte.
- Intercalé símbolos de grupo y clase, escapes, cuantificadores y Unicode en 100 000 entradas adicionales con semilla `120309`. Las dos sondas coincidieron en 84 573 rechazos con posición válida y 15 427 compilaciones aceptadas, sin abortos. Este contraste comprueba estabilidad y concordancia entre variantes. El caso de los operadores dobles se evaluó por separado contra el contrato.
- Recorrí 1 112 064 escalares válidos en bloques de hasta 4 096. Por bloque comprobé `FullMatch` tras `Escape`, la clase desde NUL hasta U+10FFFF, las cuentas de `Alphabetic` y su complemento frente a `std.text.IsLetter`, la unión de ambas propiedades, su negación y el plegado ASCII. También pasaron 128 niveles, 8 192 elementos, una plantilla de 65 536 bytes y una entrada de 64 MiB. Un byte extra en la entrada produjo `InputLimit` aun con `FindAll(..., 0)`.
- Para `(a*)` sobre `a🙂bñaa`, un contador atómico confirmó cuatro llamadas de `ReplaceWith` con los intervalos `[0,1)`, `[5,5)`, `[6,6)` y `[8,10)`. El retorno con `$1` se conservó literalmente. Con límites 0 y 1 hubo cero y una llamadas, respectivamente. Al alternar grupos nombrados se mantuvo la ausencia del grupo que no participó.
- `Captures("a")` con `(a)` agotó `MaxWork` en 15 unidades y tuvo éxito con 16 y 17. Las 16 unidades corresponden a dos fronteras, cuatro instrucciones, cuatro copias y restauraciones de etiquetas, dos registros en la cola y cuatro en la captura final. La matriz de umbrales de [`api.n`](../tests/api.n) y los casos de [`stress.n`](../tests/stress.n) pasaron.

### Precaución al contrastar con RE2

El modo `UNANCHORED` de RE2 puede devolver un vacío en mitad de un escalar. En `\B` sobre `añ`, el primer intervalo de RE2 fue `[2,2)`, en el byte de continuación de `ñ`. Nexo y PCRE2 dieron `[3,3)`, conforme al contrato. En las 457 parejas discrepantes de la primera pasada aparecía `\B`. Al repetir las 97 520 parejas con `RE2::ANCHOR_START` en cada inicio admisible sucesivo, sin cortar el documento, hubo cero diferencias. Para ampliar el oráculo conviene comprobar la frontera antes de admitir una respuesta de RE2. Este caso no afecta a los lotes publicados.

```sh
printf '5c42\t61c3b1\t2430\n' | tests/.work/oracle re2
printf '5c42\t61c3b1\t2430\n' | tests/.work/oracle pcre2
printf '5c42\t61c3b1\t2430\n' | tests/.work/probe
```

## Coste y memoria comprobados

El analizador y el emisor usan pilas explícitas. La emisión conserva el cierre positivo final en `{n,}` con `n ≥ 1`. Las clases se ordenan con `Sort` por bloques y mezcla. En la máquina la marca precede a la expansión, se restauran las etiquetas entre ramas y la aceptación provisional conserva las ramas anteriores. La ruta directa solo admite un átomo de consumo o su cierre positivo codicioso. La preparación comprueba `8 × (12 + 7M + (2M + 2) × 2G)` bytes lógicos antes de reservar.

Regeneré [`verified.json`](evidencia/verified.json) idéntico byte a byte. Las 44 mediciones de visitas quedaron dentro de `M × (N + 1)`. Al duplicar las letras desde 65 536, las cuatro series crecieron menos de 2 veces. El caso global cuadrático agotó dos veces sus 100 000 unidades en el byte 681, con 24 982 fronteras y 75 018 visitas. Los tres patrones adversos con 1 MiB de `a` y un `!` final se rechazaron sin desbordar la pila.

El compilador verificó `no_alloc` en `Search`, `Next`, `Direct` y `Tally`. La auditoría registró cero reservas en 1 056 868 llamadas a `Search`, 1 056 820 a `Next` y cuatro a `Tally`. Con `[A-Za-z]+`, `Count` presupuestó 264 bytes tanto para 64 KiB como para 8 MiB. Con 16 384 instrucciones y 32 capturas se calcularon 17 695 840 bytes. Los tres recorridos grandes mediante `Find` reprodujeron las sumas de la [validación de diseño](validacion-propuesta.md), y `FindAll` devolvió `ResultLimit` en los tres.

## LangArena

Ejecuté las cuatro pruebas completas de [`bench/run.py`](../bench/run.py) con opciones predeterminadas y repetí las vueltas con `LogParser` y `TemplateRegex` originales de [LangArena 644f217](https://github.com/kostya/LangArena/tree/644f21748789036a9b8fd11322396fffa8b86d93). Verifiqué los trece patrones de Go, la licencia MIT y los seis flujos de bytes contra el original de Python y las huellas del apartado 1.

| Caso | Vueltas | Entrada en bytes | Coincidencias por vuelta | Control |
|---|---:|---:|---:|---:|
| Registros cortos | 1 + 2 | 1 344 | 39 | 117 |
| Registros grandes | 2 + 10 | 7 152 839 | 203 286 | 2 439 432 |
| Plantilla corta | 1 + 2 | 1 500 | 37 | 1 554 169 905 |
| Plantilla grande | 10 + 50 | 6 011 872 | 150 001 | 3 554 506 535 |

Los 26 componentes de recuento coincidieron en cada vuelta. En una pasada independiente cotejé cada intervalo de `FindAll` de los registros y los grupos 0 y 1 de cada `Captures` de la plantilla frente a `finditer` en Python. Coincidieron los 203 325 intervalos de registros y las 150 038 parejas de grupos de plantilla. Las salidas midieron 1 198 y 4 199 375 bytes, con DJB2 de 1 554 166 311 y 3 302 544 035.

## Reproducción del lote de aceptación

Desde `Nexo.Regex/` con las versiones indicadas, además de los comandos de [integración](../README.md#reproducir-las-pruebas), ejecuté lo siguiente.

```sh
(cd examples/consumer && nexo lock --check)
python3 tests/differential.py --seed 20261228
(cd tests/.work && sha256sum -c ../../docs/evidencia/lotes.sha256)
python3 tests/verify.py
cmp tests/.work/verify/verified.json docs/evidencia/verified.json
python3 bench/run.py --suite langarena --mode test
python3 bench/run.py --suite langarena --mode run
```

Los contrastes suplementarios se ejecutaron en copias temporales. Las reproducciones mínimas anteriores usan las sondas distribuidas. No se identificaron carencias nuevas del compilador o de su biblioteca estándar.
