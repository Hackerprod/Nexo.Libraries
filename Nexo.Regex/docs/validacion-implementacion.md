# Revisión independiente de Nexo.Regex 0.1.0

**PASS final en `2742ca1`.** Se cumplen los cuatro pasos del [apartado 7](propuesta.md#7-secuencia-de-entrega-para-la-revisión) y los cinco criterios de aceptación del apartado 6. No quedan bloqueos ni divergencias funcionales sin explicar. La ventaja de los prefijos depende del patrón y de la entrada. En las mediciones publicadas, Nexo tardó 2,89 veces lo que tardó RE2 en los registros grandes y 0,82 veces en la plantilla grande.

## Verificación final

Utilicé una extracción limpia de `2742ca123bb97ad049b15aa88c7731eea825adc9` en Debian 13 x86‑64 sobre AMD EPYC 9V74, con las versiones de la revisión inicial y afinidad al procesador lógico 3 para el banco. Contrasté las huellas del compilador y de las fuentes del [informe de rendimiento](rendimiento.md) con las de los archivos ejecutados y las revisiones indicadas en el informe.

### Regresiones, prefijos y límites

Pasaron `check`, `--costs`, `--trust`, formato, 21 pruebas, cinco ejemplos y el consumidor externo en intérprete y binario. La biblioteca sigue sin módulos de confianza propios ni dependencias de C. Reproduje los 12 525 casos diferenciales y los [42 432 casos de prefijos](evidencia/prefixes.jsonl) en las dos variantes, con las huellas publicadas. Se mantienen los dos tiempos agotados de Python y los dos límites de PCRE2 descritos en el [informe funcional](validacion-funcional.md). Repetí los contrastes propios de 97 520 parejas de capturas y 100 000 entradas mixtas, el recorrido de todos los escalares, las llamadas al cierre y los límites de entrada. No encontré regresiones.

Desde `8614da3`, los cambios del motor se concentran en [la selección de prefijos](../engine/prefix.n) y [la búsqueda](../engine/vm.n). Un inicio anulable desactiva el filtro. El salto de byte obligatorio limita el tramo al presupuesto disponible y devuelve el crédito sobrante. La tabla de alternativas remite al inicio original cuando compiten dos ramas. En `C+L`, el salto de rachas exige que el literal ASCII `L` quede fuera de la clase `C`. Si aparece un carácter de varios bytes, se conserva el inicio de la racha para que decida la máquina.

- Generé 17 920 parejas por cada una de esas tres familias con los 128 bytes ASCII, diez variantes y catorce textos. Incluí casos que impiden el atajo, NUL, aserciones, alternativas ambiguas, plegado, clases negadas, cierres perezosos y escalares suplementarios. Añadí 20 000 mezclas con semilla `740110`. En las 73 760 parejas, `FullMatch`, `Find` y todos los grupos de `Captures` coincidieron con RE2 anclado sucesivamente en las fronteras del documento original. Hubo 683 059 inicios válidos y 216 115 posiciones interiores rechazadas. Las dos sondas coincidieron también en las operaciones globales y la sustitución `$0`.
- En diez búsquedas con tamaños de 4, 64, 1 024, 65 536 y 1 048 576 bytes de relleno comprobé el presupuesto mínimo, una unidad menos y una más. Los 50 umbrales dieron `WorkLimit` por debajo y el resultado esperado desde el umbral, con reutilización posterior del programa. Desde cero, `abc` ausente en `n` bytes de `x` o de `🙂` y `[0-9]+@` en `n` dígitos gastaron `n + 2` unidades. La búsqueda de `[a-z]+@` en `n` letras `x` seguidas de `@` gastó `5n + 5`.
- Regeneré [la validación de límites](evidencia/verified.json) y las [394 filas de visitas](../bench/results/visits.csv) byte a byte. Las 53 495 486 llamadas a `Search` registraron cero reservas interiores. En `IsMatch`, `Find` y `Count` las reservas se limitaron a la preparación. Se cumplieron la cota `M × (N + 1)` por búsqueda y el factor máximo 2,1 al duplicar las entradas adversas desde 64 KiB. Los 22 casos cuadráticos agotaron exactamente 100 000 unidades. Sobre 8 MiB sin el literal de `abc[0-9]+`, las visitas pasaron de 8 388 609 a una, con 8 388 610 unidades cobradas por el motor optimizado.

### Banco y evidencia

| Comprobación independiente | Resultado |
|---|---|
| LangArena | Ejecuté la ronda corta y las tres grandes con los seis motores y variantes. Coincidieron los 48 registros con los publicados salvo tiempo, caudal y RSS. Verifiqué las cuatro sumas, los 26 recuentos y las seis huellas. Frente al original de Python volvieron a coincidir 203 325 intervalos de registros y 150 038 parejas de grupos de plantilla. |
| [Operaciones](../bench/results/operations/raw.csv) | Repetí el piloto completo de 215 casos y 1 024 series. De los 13 591 lotes publicados, comprobé 2 222 calibraciones, 2 048 calentamientos válidos y 9 216 muestras válidas. Se descartaron 54 calentamientos y 51 muestras al repetir 36 series. El lote válido más corto duró 101,116 ms. |
| [Primitivas](../bench/results/primitives/raw.csv) | Repetí los controles de las 56 series autónomas. Comprobé los 789 lotes publicados, incluidos 112 calentamientos y 504 muestras válidas. El lote válido más corto duró 101,415 ms. |
| Resultados | Verifiqué por separado el orden alternado, las repeticiones, los controles y los reinicios. Recalculé medianas, desviaciones absolutas medianas, caudales y cocientes. Comprobé el RSS contra los registros y 341 valores de las tablas del informe dentro del redondeo. |

Para operaciones y primitivas recalculé los resúmenes a partir de las nueve muestras publicadas de cada serie. En mis propias ejecuciones repetí los controles funcionales sin volver a cronometrar las nueve muestras. Las [186 filas de cocientes](../bench/results/operations/ratios.csv) mantienen fuera los límites esperados y la validación UTF‑8 de PCRE2. Confirmé las [112 diferencias de más de cinco veces](../bench/results/operations/investigate.csv) en 70 casos de tamaño objetivo de al menos 1 MiB. El informe analiza las diez familias y separa las siete diferencias del ensayo de primitivas.

Los cocientes comparan operaciones con la misma salida observable. PCRE2 valida el documento aparte y distingue ejecución ordinaria y JIT. Python usa `findall` para el registro de LangArena. C++ construye las sustituciones con tramos y grupos. Las mediciones incluyen los costes propios de cada API. Las entradas adversas grandes se limitan a Nexo, su máquina general y RE2. La cota de espacio auxiliar es lógica y el RSS abarca el proceso. La afinidad no controla la frecuencia ni la carga del anfitrión.

Reproduje en Nexo `b87b803` los diagnósticos `NX-E0111` al pasar un origen a `IndexOf`, `NX-E1402` al usar `FindByte` y `NX-E0412` para `SliceBytes` bajo `no_alloc`. La carencia de búsqueda acotada ya figura en [Hackerprod/Nexo#16](https://github.com/Hackerprod/Nexo/issues/16). El factor 56,27 frente a `memchr` en 8 MiB corresponde a la primitiva aislada. Entre bucles escalares la diferencia es del 0,15 %. No encontré otra carencia del lenguaje.

### Reproducción de la revisión final

Además del [lote de aceptación](#reproducción-del-lote-de-aceptación), ejecuté desde la raíz del paquete los siguientes controles. El [protocolo del banco](../bench/README.md) detalla las variables de procedencia, la afinidad y las órdenes para volver a medir las nueve muestras.

```sh
python3 tests/prefixes.py
cmp tests/.work/prefixes.jsonl docs/evidencia/prefixes.jsonl
python3 bench/verify_results.py
python3 bench/run.py --suite operations --pilot --cpu 3
python3 bench/audit.py
cmp bench/.work/audit/visits.csv bench/results/visits.csv
```

## Historial de la revalidación de `8614da3`

**PASS funcional en `8614da3`.** Queda cerrado el bloqueo de operadores de conjuntos de `972c84b`. Están verificados los pasos 1 a 3 del [apartado 7](propuesta.md#7-secuencia-de-entrega-para-la-revisión). Puede comenzar el paso 4, que requiere medir y comparar el rendimiento.

Ejecuté las comprobaciones en una extracción limpia de `8614da37a3046b75baf0f569fbee21a6eca91d93` con las versiones indicadas en la revisión inicial. El único cambio del motor está en [`classes.n`](../engine/classes.n#L214). La detección de operadores dobles precede al diagnóstico de guion interior. El lector de rangos deja los dos guiones de una resta para la lectura del elemento siguiente. El [dialecto publicado](../README.md#dialecto) ya precisa los cuatro operadores y sus formas literales.

- **Cierre del bloqueo.** En intérprete, ejecutable del consumidor independiente y ambas sondas, `[a||b]` dio `Unsupported` en el byte 2, `[a-z||A-Z]` y `[a-z--b]` en el 4 y `[ñ||漢]` en el 3. El origen fue `Pattern`. `[a|b]` y `[a\|\|b]` aceptaron `|`. Los patrones `[a||b&&c]` y `[^a||b]` señalaron el primer operador en los bytes 2 y 3.
- **Cobertura suplementaria.** Crucé los cuatro operadores con 20 prefijos y diez sufijos. Las 800 combinaciones devolvieron el diagnóstico esperado en el byte calculado a partir del prefijo. Incluí rangos Unicode, negaciones, clases escapadas, indicadores y operadores consecutivos. Otras 60 clases literales combinaron un carácter simple, su escape y las dos notaciones hexadecimales, excluyendo la pareja sin escapar. Las dos variantes aceptaron el símbolo previsto en las 60.
- **Oráculo reparado.** El [comparador](../tests/oracle.cc#L66) mantiene el documento original y ancla RE2 en cada frontera de escalar. Verifica también las posiciones de los grupos de ambos motores. En el caso reducido `\B` sobre `añ`, las dos referencias nativas y las dos sondas devolvieron únicamente `[3,3)`. Repetí los 97 520 contrastes independientes de capturas en 414 718 inicios admisibles sin divergencias. Las 102 255 posiciones interiores dieron error.
- **Regresiones.** Comprobé que los 12 411 casos del generador anterior se mantienen en idéntico orden con los mismos datos e identificadores, salvo la versión del generador. Verifiqué las expectativas y respuestas de los [114 casos añadidos](evidencia/regressions.jsonl), repartidos en 85 diagnósticos exactos, 17 clases literales y 12 casos de fronteras. El lote completo dio 10 440 casos válidos con sustituciones y 2 085 inválidos por variante, sin abortos ni discrepancias pendientes. Se reprodujeron las [seis huellas](evidencia/lotes.sha256) y el [resumen](evidencia/summary.json). Persisten los dos tiempos agotados de Python y los dos límites de PCRE2 documentados.
- **Entradas mixtas.** Repetí los 100 000 patrones de la semilla `120309`. Las dos sondas coincidieron en 15 404 aceptaciones y 84 596 rechazos. Al comparar con la revisión anterior, descontando el nuevo campo de origen, los 947 resultados modificados señalaron `||` con `Unsupported`. Entre ellos había 23 patrones antes aceptados. No hubo otros cambios en el lote.

### Repetición de las pruebas de aceptación

| Comprobación | Resultado de la nueva ejecución |
|---|---|
| Compilador y consumidor | Pasaron `check`, `--costs`, `--trust`, formato, 20 pruebas, cinco ejemplos y `lock --check`. El intérprete y el binario produjeron `hola $1`. |
| Escalares y sustitución | Pasaron los bloques con 1 112 064 escalares, los recuentos de llamadas al cierre, las capturas alternas y las pruebas adicionales de umbral. |
| Límites, visitas y reservas | [`verified.json`](evidencia/verified.json) se reprodujo byte a byte. Se conservaron las 44 cotas de visitas, el agotamiento exacto de 100 000 unidades, los 264 bytes lógicos de `Count` y la ausencia de reservas en los tres bucles auditados. |
| LangArena | Las cuatro sumas de control fueron 117, 2 439 432, 1 554 169 905 y 3 554 506 535. Coincidieron las seis huellas y los 26 componentes en todas las vueltas. |
| Contraste del original | Volví a ejecutar los dos tamaños de `LogParser` y `TemplateRegex` de Python. Coincidieron el contenido de los seis documentos, los 203 325 intervalos de registros y las 150 038 parejas de grupos de plantilla en una pasada adicional. |

Los [comandos de reproducción](#reproducción-del-lote-de-aceptación) sirven para ambas revisiones. El historial conserva las observaciones iniciales. En `8614da3` las reproducciones mínimas del historial producen los resultados corregidos indicados arriba.

## Historial de la revisión de `972c84b`

**FAIL funcional en `972c84b`.** Hay un bloqueo en el reconocimiento de operadores de conjunto dentro de una clase. Las demás comprobaciones de los pasos 1 a 3 del [apartado 7](propuesta.md#7-secuencia-de-entrega-para-la-revisión) pasaron. Las comparaciones de rendimiento del paso 4 quedan pendientes de cerrar este punto.

Revisé una copia limpia de `972c84b56e33a80a6d046e461f1f6163e09b25c3` frente a la [propuesta](propuesta.md), su [validación](validacion-propuesta.md) y el [informe funcional](validacion-funcional.md). Utilicé Linux x86‑64, Nexo 0.9.0 [b87b803](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador), GCC 14.2.0, Python 3.12.14, RE2 20240702 de Debian (`pkg-config` 11.0.0) y PCRE2 de 8 bits 10.46.

### Bloqueo y condición de cierre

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

### API, semántica y límites

- Pasaron `nexo check`, `--costs`, `--trust`, `nexo fmt . --check`, las 18 pruebas y los cinco ejemplos, incluidos los errores de privacidad y de efectos del cierre. El [consumidor](../examples/consumer/main.n) pasó `nexo lock --check`, las aserciones y la salida `hola $1` en el intérprete y el binario. La raíz carga `engine.n` de forma privada. No hay módulos de confianza propios ni dependencias de C en la biblioteca.
- El [lote oficial](../tests/README.md) con semilla `20261228` reprodujo las [cinco huellas](evidencia/lotes.sha256), incluidos 10 411 casos válidos con sustituciones y 2 000 inválidos por variante. Se reprodujeron las diez comprobaciones de dialecto y los [límites de referencia](evidencia/reference-limits.jsonl) de los casos 12212 y 12410. Python agotó el segundo por caso. PCRE2 recurrió al DFA para resolver la consulta limitada. Las discrepancias pendientes del lote fueron cero.
- Un segundo consumidor contrastó `FullMatch`, `Find` y cada grupo de `Captures` frente a RE2 sobre el documento original. Probé 47 520 combinaciones de 24 cuerpos anulables, 22 repeticiones, seis sufijos y 15 textos, y 50 000 árboles adicionales de hasta cuatro niveles con semilla `741001`. En las 97 520 parejas se contrastaron 414 718 inicios de escalar, incluido el final, y se rechazaron 102 255 posiciones interiores. Se cubrieron cierres anidados, grupos ausentes frente a vacíos, alternativas con aserciones, NUL y texto multibyte.
- Intercalé símbolos de grupo y clase, escapes, cuantificadores y Unicode en 100 000 entradas adicionales con semilla `120309`. Las dos sondas coincidieron en 84 573 rechazos con posición válida y 15 427 compilaciones aceptadas, sin abortos. Este contraste comprueba estabilidad y concordancia entre variantes. El caso de los operadores dobles se evaluó por separado contra el contrato.
- Recorrí 1 112 064 escalares válidos en bloques de hasta 4 096. Por bloque comprobé `FullMatch` tras `Escape`, la clase desde NUL hasta U+10FFFF, las cuentas de `Alphabetic` y su complemento frente a `std.text.IsLetter`, la unión de ambas propiedades, su negación y el plegado ASCII. También pasaron 128 niveles, 8 192 elementos, una plantilla de 65 536 bytes y una entrada de 64 MiB. Un byte extra en la entrada produjo `InputLimit` aun con `FindAll(..., 0)`.
- Para `(a*)` sobre `a🙂bñaa`, un contador atómico confirmó cuatro llamadas de `ReplaceWith` con los intervalos `[0,1)`, `[5,5)`, `[6,6)` y `[8,10)`. El retorno con `$1` se conservó literalmente. Con límites 0 y 1 hubo cero y una llamadas, respectivamente. Al alternar grupos nombrados se mantuvo la ausencia del grupo que no participó.
- `Captures("a")` con `(a)` agotó `MaxWork` en 15 unidades y tuvo éxito con 16 y 17. Las 16 unidades corresponden a dos fronteras, cuatro instrucciones, cuatro copias y restauraciones de etiquetas, dos registros en la cola y cuatro en la captura final. La matriz de umbrales de [`api.n`](../tests/api.n) y los casos de [`stress.n`](../tests/stress.n) pasaron.

#### Precaución al contrastar con RE2

El modo `UNANCHORED` de RE2 puede devolver un vacío en mitad de un escalar. En `\B` sobre `añ`, el primer intervalo de RE2 fue `[2,2)`, en el byte de continuación de `ñ`. Nexo y PCRE2 dieron `[3,3)`, conforme al contrato. En las 457 parejas discrepantes de la primera pasada aparecía `\B`. Al repetir las 97 520 parejas con `RE2::ANCHOR_START` en cada inicio admisible sucesivo, sin cortar el documento, hubo cero diferencias. Para ampliar el oráculo conviene comprobar la frontera antes de admitir una respuesta de RE2. Este caso no afecta a los lotes publicados.

```sh
printf '5c42\t61c3b1\t2430\n' | tests/.work/oracle re2
printf '5c42\t61c3b1\t2430\n' | tests/.work/oracle pcre2
printf '5c42\t61c3b1\t2430\n' | tests/.work/probe
```

### Coste y memoria comprobados

El analizador y el emisor usan pilas explícitas. La emisión conserva el cierre positivo final en `{n,}` con `n ≥ 1`. Las clases se ordenan con `Sort` por bloques y mezcla. En la máquina la marca precede a la expansión, se restauran las etiquetas entre ramas y la aceptación provisional conserva las ramas anteriores. La ruta directa solo admite un átomo de consumo o su cierre positivo codicioso. La preparación comprueba `8 × (12 + 7M + (2M + 2) × 2G)` bytes lógicos antes de reservar.

Regeneré [`verified.json`](evidencia/verified.json) idéntico byte a byte. Las 44 mediciones de visitas quedaron dentro de `M × (N + 1)`. Al duplicar las letras desde 65 536, las cuatro series crecieron menos de 2 veces. El caso global cuadrático agotó dos veces sus 100 000 unidades en el byte 681, con 24 982 fronteras y 75 018 visitas. Los tres patrones adversos con 1 MiB de `a` y un `!` final se rechazaron sin desbordar la pila.

El compilador verificó `no_alloc` en `Search`, `Next`, `Direct` y `Tally`. La auditoría registró cero reservas en 1 056 868 llamadas a `Search`, 1 056 820 a `Next` y cuatro a `Tally`. Con `[A-Za-z]+`, `Count` presupuestó 264 bytes tanto para 64 KiB como para 8 MiB. Con 16 384 instrucciones y 32 capturas se calcularon 17 695 840 bytes. Los tres recorridos grandes mediante `Find` reprodujeron las sumas de la [validación de diseño](validacion-propuesta.md), y `FindAll` devolvió `ResultLimit` en los tres.

### LangArena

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
