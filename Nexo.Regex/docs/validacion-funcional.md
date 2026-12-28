# Verificación funcional de Nexo.Regex 0.1.0

Este informe cubre los pasos 1 a 3 de la [propuesta](propuesta.md). Se ejecutaron Nexo 0.9.0 [b87b803](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador), GCC 14.2.0, CPython 3.12.14, RE2 de Debian 20240702 (`pkg-config` 11.0.0) y PCRE2 de 8 bits 10.46 en Linux x86‑64. Los registros de LangArena documentan una ejecución funcional completa por tamaño. El [informe de rendimiento del paso 4](rendimiento.md) presenta los lotes cronometrados y otra auditoría sobre las cargas reales.

## Resultados observados

| Comprobación | Resultado |
|---|---|
| `nexo check`, `--costs`, `--trust` y `fmt . --check` | Pasan. Solo se declaran primitivas de memoria de la biblioteca estándar. |
| `nexo test` | 21 pruebas correctas, incluidas las de los módulos privados |
| `nexo test --doc` | 5 ejemplos correctos. Los dos negativos comprueban privacidad y efectos. |
| Consumidor local, intérprete y binario `--no-hot` | Coinciden las comprobaciones de todos los métodos y la salida `hola $1` |
| Comparación diferencial | 10 440 parejas válidas, incluidas 400 mutaciones válidas. 10 440 sustituciones por variante. Cero divergencias sin justificar. |
| [Prefijos y alternativas](evidencia/prefixes.jsonl) | 51 patrones × 832 textos, 42 432 parejas. Las dos variantes coincidieron con RE2 en todas las respuestas. |
| Entradas inválidas | 2 085 por variante con el código esperado, cero abortos |
| Programa máximo | 16 384 instrucciones y 32 grupos. 17 695 840 bytes lógicos de trabajo con capturas. |
| Entradas adversas de 1 MiB más `!` | Rechazo sin desbordar la pila en `IsMatch`, `Find` y `Captures` |
| Expansión de una captura de 1 MiB | 64 copias caben. 65 devuelven `OutputLimit`. |
| Iteración de vacíos | 1 000 001 coincidencias en `Count`. `FindAll` sin límite voluntario devuelve `ResultLimit`. |

Las [instrucciones de reproducción](../tests/README.md) generan las entradas y respuestas completas. Se incluyen [huellas de los lotes](evidencia/lotes.sha256), [resumen](evidencia/summary.json), [diferencias de dialecto](evidencia/dialects.jsonl) y [límites de los oráculos](evidencia/reference-limits.jsonl).

**Dos mutaciones exigieron controles adicionales.** En los identificadores 12212 y 12410 de la semilla 20261228, Python superó su segundo por caso y PCRE2 agotó el límite de retroceso. Se conservaron ambas entradas. La verificación de PCRE2 recurrió a su DFA para resolver la consulta sin retroceso que alcanzó el límite. Los grupos siguen procediendo del modo normal. RE2 y ambas variantes de Nexo coincidieron. La comparación con Python en esas dos entradas queda registrada como tiempo agotado.

## Regresiones de operadores de conjunto y fronteras UTF‑8

El [informe de revisión](validacion-implementacion.md) identificó dos errores de clasificación en la primera entrega. La lectura de cada elemento ahora reconoce `&&`, `--`, `||` y `~~` antes de decidir si un guion interior es inválido. Un guion seguido de otro queda para esa lectura, incluso tras un rango. Los escapes se consumen individualmente. En ambas variantes compiladas se reprodujeron los diagnósticos `Unsupported` de origen `Pattern` en el byte 2 de `[a||b]`, el 4 de `[a-z--b]` y el 3 de `[ñ||漢]`. `[a|b]` y `[a\|\|b]` aceptaron la barra vertical.

El oráculo de RE2 ahora ancla en cada comienzo de escalar sobre el documento original. Para `\B` sobre `añ`, RE2, PCRE2 y las dos sondas Nexo devuelven exclusivamente `[3,3)`. El generador 2 añade [114 casos dirigidos](evidencia/regressions.jsonl) al lote original. Son 85 rechazos con posición exacta, 17 clases literales y 12 pruebas de bordes junto a escalares de dos, tres y cuatro bytes. Las 12 525 entradas pasaron en ambas variantes. Se repitieron asimismo el estrés nativo, la auditoría y todas las vueltas de LangArena.

## Implementación y cotas

El [analizador](../engine/parser.n) utiliza una pila de grupos y un árbol plano. Cada nodo registra su anchura mínima y el coste del programa, con saturación en el máximo permitido. Así, una repetición externa de cero puede descartar una rama que por sí sola excedería el máximo sin emitir sus copias. Los límites se comprueban antes de expandir. El [emisor](../engine/emit.n) recorre tareas en postorden y enlaza por índice las salidas aún pendientes. Una estrella de cuerpo anulable equivale a un positivo opcional. Para `{n,}` con `n ≥ 1`, hay `n−1` copias y un cierre positivo final. Esto conserva el grupo 1 en `[0,1)` para `(a?){1,}` sobre `a`.

Las [clases](../engine/classes.n) reúnen dos máscaras ASCII de 64 bits, rangos no ASCII ordenados y fusionados, y los predicados de `Alphabetic`. Se comparten entre las copias de un mismo nodo. El coste de compilación es `O(P log(P+1) + M)` en el tamaño de patrón `P` y del programa `M`.

La [máquina](../engine/vm.n) alterna dos colas de hilos e incorpora un nuevo origen después de los anteriores. Marca cada instrucción antes de explorar sus sucesoras en profundidad. En una frontera solo se acepta el primer camino que llegue a cada instrucción. Una aceptación provisional corta los caminos posteriores y deja avanzar los anteriores. Para `FullMatch` solo se inyecta en cero y se acepta al final. La copia y restauración de registros mantiene separados los caminos hermanos.

El [prefiltro](../engine/prefix.n) solo adelanta el cursor si el patrón consume al menos un escalar y no quedan hilos activos. Una máscara descarta comienzos ASCII imposibles. Si el primer byte ha de ser siempre el mismo ASCII, se puede saltar directamente hasta él incluso a través de escalares multibyte, porque ningún byte ASCII puede ser una continuación de UTF‑8. Desde cero, con presupuesto para todo el tramo, se usa `String.IndexOf`. Desde otro origen o con presupuesto parcial se recorre el tramo sin crear un sufijo.

En una clase con cierre positivo codicioso seguida de un literal ASCII ajeno a ella, los inicios de una misma racha necesitan el mismo delimitador al final. Si falta, se descarta la racha completa. Ante un byte no ASCII se retoma la búsqueda desde el principio de esa racha. En alternativas que comienzan directamente por literales ASCII, cada nuevo hilo puede empezar en la única rama que consume su byte. Si hay más de una, se conserva la bifurcación original y su prioridad. Las aserciones y las marcas de captura anteriores al consumo impiden este atajo.

El recorrido directo exige que el programa equivalga a un único átomo de consumo o a su cierre positivo codicioso. En este caso se omite la reserva de colas y registros, manteniendo la misma comprobación conservadora del presupuesto lógico. Se verificaron los casos grandes con la máquina general antes de habilitar estas vías. Tras las mejoras se contrastaron de nuevo ambas variantes y se añadió `TestPrefixes` para cubrir ambigüedad, grupos, anclas, plegado, rachas, NUL, límites y UTF‑8.

Con `N` bytes e instrucciones con hasta `K` rangos, una consulta individual cuesta como máximo `O((N+1) M (1+G+log(K+1)))` con `G` grupos solicitados. La iteración global reemplaza `N+1` por el total de fronteras realmente inspeccionadas, incluidas las repetidas. El reemplazo añade los bytes emitidos, las piezas del plan y el coste del cierre externo.

`MaxWork` descuenta fronteras, visitas, comparaciones de rangos, copias de registros y piezas de la plantilla. Los saltos cobran por los bytes descartados. Para `.*[^A-Z]|[A-Z]` sobre 1 024 letras `A`, dos ejecuciones agotaron exactamente las 100 000 unidades en la misma posición, con 24 982 fronteras y 75 018 visitas.

## Contadores y memoria

El [registro nativo](evidencia/verified.json) incluye once escalas por expresión, desde 2¹⁰ hasta 2²⁰ letras `a` seguidas de `!`. Las filas `lineal` guardan patrón, bytes, instrucciones, fronteras, visitas y trabajo. Las visitas no superaron `M × (N+1)`. Al duplicar el número de letras desde 65 536, la razón fue inferior a 2,1 en todos los casos.

| Patrón | Instrucciones | Visitas con 1 048 577 bytes |
|---|---:|---:|
| `^(a+)+$` | 8 | 7 340 036 |
| `^(a\|aa)+$` | 10 | 9 437 190 |
| `^(a?)*b$` | 10 | 7 340 041 |
| `(a+)+b` | 7 | 6 291 460 |

El almacenamiento lógico presupuestado es `8 × (12 + 7M + (2M+2) × 2G)` bytes. Incluye ocho contadores, el rango, espacio para el par del grupo 0, dos hilos por instrucción, un marco, una marca, dos bancos de registros y las filas inicial y ganadora. Se reserva la cota del par del grupo 0 incluso si no se solicita. El cálculo excluye cabeceras del asignador, la entrada, el programa inmutable y la salida. Con `[A-Za-z]+` y `Count` se presupuestan los mismos 264 bytes para 64 KiB y 8 MiB. El RSS del proceso es una medida distinta.

La comprobación estática acredita `no_alloc` en `Search`, `Next`, `Direct` y `Tally`. La auditoría del contador nativo registró cero reservas en 1 056 868 llamadas a `Search`, 1 056 820 a `Next` y 4 a `Tally`. El espacio de trabajo se prepara al entrar en una operación.

A 8 MiB se repitió `Find` con `from = End` sobre patrones de anchura positiva. Se verificaron también `Count` y el error `ResultLimit` de `FindAll` en cada caso.

| Patrón | Bytes | Coincidencias | Suma de inicios | Suma de finales |
|---|---:|---:|---:|---:|
| `[A-Za-z]+` | 8 388 608 | 1 048 576 | 4 398 042 316 800 | 4 398 045 462 528 |
| `.` | 8 388 600 | 4 194 300 | 17 592 147 596 650 | 17 592 155 985 250 |
| `[^ ]+` | 8 388 600 | 2 097 150 | 8 796 070 652 600 | 8 796 076 944 050 |

## LangArena

El [controlador](../bench/README.md) ejecutó todas las vueltas con opciones predeterminadas. En cada vuelta de registros se compararon por separado los trece recuentos. Para la plantilla se comprobó la longitud de cada vuelta, el recuento de sustituciones sobre el original y el resultado final byte a byte. Las seis huellas SHA‑256 coinciden con la [referencia](propuesta.md). Los [datos cortos](evidencia/langarena-test.json) y [grandes](evidencia/langarena-run.json) contienen las series completas.

| Prueba | Entrada en bytes | Calentamiento + medidas | Coincidencias | Salida en bytes | DJB2 | Control |
|---|---:|---:|---:|---:|---:|---:|
| Registro corto | 1 344 | 1 + 2 | 39 | — | — | 117 |
| Registro grande | 7 152 839 | 2 + 10 | 203 286 | — | — | 2 439 432 |
| Plantilla corta | 1 500 | 1 + 2 | 37 | 1 198 | 1 554 166 311 | 1 554 169 905 |
| Plantilla grande | 6 011 872 | 10 + 50 | 150 001 | 4 199 375 | 3 302 544 035 | 3 554 506 535 |
