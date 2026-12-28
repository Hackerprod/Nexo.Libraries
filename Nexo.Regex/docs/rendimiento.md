# Rendimiento de Nexo.Regex 0.1.0

En este equipo, Nexo tardó una mediana de **397,49 ms** en procesar el documento grande de registros con las trece expresiones. Con la máquina general fueron 1 851,13 ms. Para la plantilla con 150 001 sustituciones, las medianas fueron **134,39 ms** y 167,35 ms. RE2 tardó 137,32 ms y 163,51 ms respectivamente. Los resultados dependen de la operación, de la frecuencia de coincidencias y de si se materializa la salida.

El [protocolo de reproducción](../bench/README.md) separa los programas completos de las operaciones aisladas. La [validación funcional](validacion-funcional.md) detalla los controles previos y posteriores a los cambios. Los consumidores de expresiones regulares y el motor medidos corresponden a `5ca76c9`. Las pruebas de primitivas y los resultados se conservan en `7d958b6`. Las huellas SHA‑256 identifican las fuentes exactas incluidas en cada ejecución.

## Entorno

Linux 6.18.64 x86‑64 sobre Debian 13, CPU AMD EPYC 9V74, afinidad al procesador lógico 3. Nexo 0.9.0 [b87b803](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador) con `build --no-hot`, GCC y G++ 14.2.0, C++17 con `-O3 -DNDEBUG`, CPython 3.12.14. Un proceso de trabajo por motor y caso, una sola medición activa. La afinidad evita migraciones del proceso. La frecuencia del procesador y la carga del anfitrión pueden variar.

RE2 de Debian 20240702 (`pkg-config` 11.0.0) tiene un presupuesto predeterminado de 8 388 608 bytes. PCRE2 de 8 bits 10.46 con UTF‑8 tiene JIT disponible, límites configurados de 10 000 000 para coincidencia y profundidad, y de 20 000 000 KiB para el montón. Las [fuentes de C++](../bench/native.cc) consultan la configuración. Los límites efectivos dependen del modo de PCRE2. El sujeto se valida por separado antes de usar `PCRE2_NO_UTF_CHECK`. Se informa tanto el motor ordinario sin JIT como el JIT explícito. Python usa `re.ASCII`. En este informe, «general» es una compilación del mismo paquete con `Optimize = false`.

## LangArena

Los seis motores completaron las [pruebas cortas](../bench/results/langarena-test/results.json) y las [tres rondas grandes](../bench/results/langarena-run/results.json). Coincidieron los cuatro controles, los 26 componentes de registro en todas las vueltas y las seis huellas de los documentos. Cada ronda grande ejecutó dos calentamientos y diez vueltas de registro, o diez calentamientos y cincuenta vueltas de plantilla. La tabla expresa el tiempo por documento y la desviación absoluta mediana (MAD). El RSS incluye la preparación de entrada y salida. Para registros se presentan los caudales por documento y por los trece recorridos.

| Programa | Motor | Mediana en ms | MAD en ms | MiB/s | MiB/s × 13 | RSS máximo en KiB |
|---|---|---:|---:|---:|---:|---:|
| Registros | Nexo | 397,49 | 12,14 | 17,16 | 223,10 | 10 432 |
| Registros | General | 1 851,13 | 30,88 | 3,69 | 47,91 | 10 432 |
| Registros | RE2 | 137,32 | 9,49 | 49,68 | 645,78 | 11 088 |
| Registros | PCRE2 | 467,92 | 16,34 | 14,58 | 189,52 | 10 320 |
| Registros | PCRE2 JIT | 57,95 | 2,89 | 117,70 | 1 530,15 | 10 320 |
| Registros | Python | 921,13 | 8,35 | 7,41 | 96,27 | 26 880 |
| Plantilla | Nexo | 134,39 | 0,58 | 42,66 | — | 33 340 |
| Plantilla | General | 167,35 | 18,90 | 34,26 | — | 33 336 |
| Plantilla | RE2 | 163,51 | 17,09 | 35,06 | — | 39 988 |
| Plantilla | PCRE2 | 108,65 | 5,76 | 52,77 | — | 38 832 |
| Plantilla | PCRE2 JIT | 62,99 | 1,63 | 91,01 | — | 38 980 |
| Plantilla | Python | 120,45 | 6,36 | 47,60 | — | 61 168 |

Los [cocientes](../bench/results/langarena-run/ratios.csv) dividen el tiempo de Nexo entre el tiempo del comparador. En el registro, Nexo empleó 2,89 veces el tiempo de RE2, 0,85 el de PCRE2 ordinario y 6,86 el de PCRE2 JIT. En plantilla, las razones fueron 0,82, 1,24 y 2,13. La comparación incluye los mapas, los tramos copiados y la construcción de la salida de cada implementación. En Python, el programa de registro reproduce el uso de `findall` de LangArena. Las operaciones aisladas miden el recuento sin guardar la lista.

## Qué se cambió

Antes del paso 4 se validaron las dos variantes del motor. Después se hizo una pasada piloto con los mismos documentos sobre las 197 operaciones de Nexo. Se registraron los [resultados anteriores](../bench/results/pilot/before.csv) y [posteriores](../bench/results/pilot/after.csv). Cada fila corresponde a **una sola ejecución sin calentamiento**. El piloto sirve para escoger rutas de trabajo y comprobar los controles. Las conclusiones de velocidad usan los lotes repetidos que se detallan más abajo.

| Operación del piloto | Observación inicial en ms | Observación posterior en ms | Cambio general |
|---|---:|---:|---|
| `exists.missing.8388608` | 20,24 | 0,23 | Búsqueda del primer byte ASCII obligatorio |
| `count.log.emails` | 147,82 | 30,19 | Descarte de rachas de clase sin delimitador |
| `count.log.bots` | 75,36 | 44,63 | Selección de rama si un solo literal puede empezar |
| `ranges.dot.8388608` | 206,77 | 116,36 | Omisión de colas para un átomo de consumo directo |

Los archivos [before.json](../bench/results/pilot/before.json) y [after.json](../bench/results/pilot/after.json) identifican las fuentes por huella. Para recrear la variante inicial se puede usar el mismo consumidor con `engine/prefix.n` y `engine/vm.n` de `7d8ba03`. El motor decide las mejoras a partir de las instrucciones del programa. No depende de nombres de casos ni de los documentos de LangArena.

## Operaciones aisladas

Se han separado la [matriz de cargas](../bench/results/operations/cases.csv), el [entorno](../bench/results/operations/environment.json), los [lotes brutos](../bench/results/operations/raw.csv), los [estados](../bench/results/operations/status.csv), las [medianas y MAD](../bench/results/operations/summary.csv) y los [cocientes](../bench/results/operations/ratios.csv).

De **1 024 series** sobre 215 casos, 1 002 terminaron con el resultado ordinario y 22 devolvieron el error `WorkLimit` exigido. Hubo cero fallos y cero tiempos agotados en esta matriz. Se conservan 2 048 lotes de calentamiento y **9 216 muestras válidas**. El lote aceptado más corto duró 101 116 090 ns. Se repitieron 36 series completas al observar al menos un lote por debajo del mínimo. Los datos brutos también conservan los 2 222 lotes de calibración y, en los intentos descartados, 54 calentamientos y 51 muestras.

Los 186 casos con resultados comparables incluyen el coste de completar la operación solicitada. Hay además 18 validaciones independientes de PCRE2 y 11 casos con presupuesto reducido en las dos variantes de Nexo. Estos dos últimos grupos se publican sin cocientes. Cada cociente divide el tiempo mediano de Nexo entre el del otro motor.

### Compilación

Microsegundos por compilación a partir de datos recibidos en ejecución. Se excluye la búsqueda posterior de control. La columna JIT incluye la generación del código. Las otras trece expresiones del registro figuran por separado en los datos brutos.

| Caso | Nexo | General | RE2 | PCRE2 | PCRE2 JIT | Python |
|---|---:|---:|---:|---:|---:|---:|
| `compile.template` | 0,83 | 0,78 | 3,48 | 0,36 | 4,99 | 32,84 |
| `compile.class256` | 3,98 | 4,09 | 9,82 | 7,71 | 10,29 | 133,76 |
| `compile.alt8` | 3,75 | 3,52 | 3,57 | 1,58 | 7,93 | 54,26 |
| `compile.alt64` | 27,77 | 26,34 | 19,42 | 13,13 | 42,68 | 533,27 |
| `compile.alt512` | 213,26 | 196,56 | 162,57 | 96,55 | 430,13 | 4 310,92 |

El patrón de 512 ramas tiene 3 071 bytes. El prefiltro añade trabajo de compilación respecto a la vía general. Se paga una sola vez si se reutiliza la expresión. Las tres escalas de alternativas no bastan para extrapolar el tiempo a cualquier patrón.

### Primera coincidencia

Las búsquedas que terminan en el primer `abc123` sirven para medir latencia. Suponer que se examina el documento completo inflaría artificialmente el caudal. En 1 MiB, `IsMatch` tarda 148 ns y `Find` 170 ns. El JIT tarda 29 y 30 ns. La vía general tarda 134 y 148 ns. Cuando el primer byte ya coincide, comprobar el prefijo añade trabajo y no ahorra recorrido.

Con el patrón ausente, `IsMatch` tarda 12,38 µs en Nexo, 12,42 µs en RE2 y 11,85 µs en PCRE2 ordinario sobre el mismo MiB. La ruta general necesita 9,20 ms. La búsqueda desde cero puede usar `IndexOf` y cargar el trabajo por bytes descartados sin activar la máquina en cada frontera.

En **8 MiB**, las medianas se expresan en **ns por llamada** para distinguir el acierto inmediato de los recorridos completos.

| Caso | Nexo | General | RE2 | PCRE2 | PCRE2 JIT | Python |
|---|---:|---:|---:|---:|---:|---:|
| `exists.begin.8388608` | 149 | 125 | 71 | 56 | 41 | 165 |
| `exists.end.8388608` | 100 207 | 73 908 160 | 97 741 | 98 724 | 331 554 | 3 772 321 |
| `exists.missing.8388608` | 99 268 | 71 899 587 | 96 968 | 91 838 | 304 912 | 3 566 133 |
| `find.begin.8388608` | 172 | 153 | 149 | 59 | 27 | 215 |
| `find.end.8388608` | 103 984 | 75 635 014 | 97 168 | 103 860 | 323 436 | 3 801 718 |
| `find.missing.8388608` | 93 515 | 72 368 342 | 90 579 | 92 626 | 307 429 | 3 504 128 |

### Recuento y rangos

En los bloques de tamaño objetivo **8 MiB** se midieron el recuento y el recorrido completo con `Find(s, from)`. La tabla expresa milisegundos por operación. `letters` es `[A-Za-z]+` sobre ASCII, `dot` es `.` y `words` es `[^ ]+` sobre el bloque UTF‑8 `ñ 漢 🙂 `. La entrada ASCII tiene 8 388 608 bytes. La UTF‑8 tiene 8 388 600.

| Caso | Nexo | General | RE2 | PCRE2 | PCRE2 JIT | Python |
|---|---:|---:|---:|---:|---:|---:|
| `count.letters.8388608` | 54,73 | 140,81 | 142,45 | 55,08 | 32,78 | 182,34 |
| `ranges.letters.8388608` | 73,64 | 166,53 | 138,46 | 55,12 | 31,70 | 330,65 |
| `count.dot.8388608` | 39,13 | 112,61 | 526,26 | 212,05 | 132,43 | 404,09 |
| `ranges.dot.8388608` | 119,03 | 309,70 | 545,40 | 234,97 | 188,89 | 1 225,79 |
| `count.words.8388608` | 48,96 | 101,03 | 269,47 | 146,08 | 64,34 | 233,90 |
| `ranges.words.8388608` | 93,12 | 185,24 | 273,76 | 156,99 | 68,23 | 650,18 |

Se comprobaron 1 048 576 rangos ASCII, 4 194 300 de punto y 2 097 150 de palabras UTF‑8, junto con las sumas de posiciones en bytes. En los tres casos `FindAll` sin límite voluntario dio `ResultLimit` antes de medir. A tamaño objetivo de 1 MiB el punto sí cabe en una lista de 524 286 rangos. Nexo tardó 4,95 ms en contar, 6,19 ms en crear y sumar la lista y 14,76 ms en repetir `Find` hasta el final. Una llamada global comparte la preparación y evita el coste de repetir la comprobación de longitud y de la frontera inicial de cada consulta.

La validación completa del documento UTF‑8 grande con PCRE2 y `\A` sin JIT tardó 6,02 ms. En el documento ASCII de bloques tardó 4,94 ms. En el registro y la plantilla las medianas de validación fueron 4,63 y 3,65 ms. Las filas `validate` permiten separar este coste, que se paga una vez por sujeto en el ensayo y se excluye de las búsquedas calientes.

#### Cada expresión de registro

Milisegundos para contar sobre el mismo documento de 7 152 839 bytes. Son medianas tomadas en procesos separados. La suma de esas medianas no equivale a la mediana de una vuelta completa de LangArena. Por ejemplo, en Nexo las cifras aisladas suman 349,58 ms y el programa completo mide 397,49 ms. En la matriz se repite una misma expresión por lote. En LangArena se alternan las trece al recorrer cada documento.

| Caso | Nexo | General | RE2 | PCRE2 | PCRE2 JIT | Python |
|---|---:|---:|---:|---:|---:|---:|
| `count.log.errors` | 27,82 | 112,38 | 8,11 | 20,50 | 1,67 | 11,02 |
| `count.log.bots` | 43,28 | 343,89 | 16,00 | 52,45 | 8,75 | 305,64 |
| `count.log.suspicious` | 30,76 | 151,05 | 13,90 | 29,70 | 8,17 | 121,80 |
| `count.log.ips` | 52,83 | 120,75 | 12,37 | 74,06 | 8,16 | 100,70 |
| `count.log.api_calls` | 21,87 | 72,18 | 5,08 | 10,11 | 1,04 | 7,02 |
| `count.log.post_requests` | 19,33 | 71,65 | 4,57 | 3,04 | 1,13 | 4,70 |
| `count.log.auth_attempts` | 18,65 | 104,33 | 6,48 | 14,68 | 3,24 | 10,24 |
| `count.log.methods` | 26,56 | 150,21 | 17,45 | 18,14 | 7,37 | 148,27 |
| `count.log.emails` | 29,99 | 133,23 | 14,93 | 161,73 | 9,98 | 110,88 |
| `count.log.passwords` | 15,63 | 65,89 | 4,26 | 4,96 | 1,12 | 6,21 |
| `count.log.tokens` | 28,61 | 106,08 | 12,94 | 18,96 | 0,94 | 35,96 |
| `count.log.sessions` | 10,87 | 67,44 | 1,79 | 3,39 | 0,77 | 3,93 |
| `count.log.peak_hours` | 23,37 | 73,05 | 2,56 | 3,80 | 1,28 | 6,81 |

La mayor diferencia **relativa** en estos trece recuentos frente al JIT corresponde a `tokens`, con un cociente de 30,42. La mayor diferencia **absoluta** es la de `ips`, con 44,67 ms adicionales por documento. `bots` añade 34,53 ms. Esas dos expresiones contribuyen más al tiempo de la vuelta que la búsqueda de sesiones, pese al cociente de 14,18 de esta última. En `emails`, Nexo necesita una quinta parte del tiempo de PCRE2 ordinario, pero el JIT resulta más rápido.

### Capturas y sustitución

Cada fila procesa 8 388 606 bytes, 1 398 101 parejas `k=123 ` y el patrón `([A-Za-z]+)=([0-9]+)`. El tiempo se expresa en milisegundos por documento. La fila de capturas suma los 4 194 303 rangos de los grupos 0, 1 y 2. En las otras cuatro filas se construye la salida completa.

| Caso | Nexo | General | RE2 | PCRE2 | PCRE2 JIT | Python |
|---|---:|---:|---:|---:|---:|---:|
| `captures.pairs.8388608` | 364,52 | 345,52 | 229,17 | 134,04 | 54,23 | 792,91 |
| `literal.pairs.8388608` | 233,40 | 229,39 | 204,47 | 129,01 | 79,39 | 158,53 |
| `constant.pairs.8388608` | 318,99 | 313,98 | 241,37 | 137,85 | 77,38 | 241,56 |
| `format.pairs.8388608` | 423,40 | 415,34 | 250,54 | 143,07 | 74,32 | 312,22 |
| `map.pairs.8388608` | 418,45 | 404,59 | 268,17 | 164,36 | 96,48 | 301,41 |

La sustitución literal y la función constante producen los mismos 4 194 303 bytes. En Nexo pedir las capturas e invocar el cierre constante aumenta la mediana de 233,40 a 318,99 ms. La plantilla `$2:$1` produce 8 388 606 bytes. La búsqueda de `k` en el mapa produce 9 786 707 bytes. La diferencia entre esas dos últimas filas combina el coste de transformar los datos con la cantidad emitida.

Es una carga densa. Hay una coincidencia por cada seis bytes. El prefiltro tiene poco que descartar y en estas cinco filas la vía general resulta entre un 1 % y un 6 % más rápida. Los cocientes de 6,72 y 5,70 frente a PCRE2 JIT corresponden, respectivamente, a extraer todos los grupos y a expandir una plantilla por cada coincidencia. En C++ la expansión está escrita como una secuencia de tramos y el separador literal. Nexo interpreta una plantilla recibida por la API y recorre las piezas validadas.

#### La plantilla completa como operación aislada

Milisegundos sobre 6 011 872 bytes. La captura incluye los rangos del grupo 0 y del grupo 1 en las 150 001 coincidencias. La fila `map` realiza la misma tarea de transformación que LangArena, ahora con los lotes independientes de la matriz de operaciones.

| Caso | Nexo | General | RE2 | PCRE2 | PCRE2 JIT | Python |
|---|---:|---:|---:|---:|---:|---:|
| `captures.template` | 100,06 | 119,34 | 82,56 | 50,71 | 7,02 | 91,13 |
| `literal.template` | 81,17 | 100,76 | 38,63 | 50,92 | 9,56 | 39,89 |
| `constant.template` | 91,87 | 119,59 | 89,51 | 54,01 | 9,12 | 49,78 |
| `map.template` | 126,61 | 149,03 | 144,16 | 99,95 | 48,66 | 105,50 |

La combinación de recorte, consulta y copia eleva el tiempo de PCRE2 JIT de 9,12 ms con valor constante a 48,66 ms al usar el mapa. En Nexo el cambio va de 91,87 a 126,61 ms. Al incluir la transformación completa, el cociente frente al JIT baja de 10,08 a 2,60. Las cifras no aíslan por sí solas el precio de una consulta porque cambia la salida producida.

### Escala y límites

Los seis programas rechazaron las cuatro entradas pequeñas de doce letras `a` seguidas de `!`. En las once escalas de 2¹⁰ a 2²⁰ letras se ejecutaron únicamente los motores de coste acotado. Estas son las medianas en milisegundos de `IsMatch` sobre 1 048 577 bytes.

| Caso | Nexo | General | RE2 | PCRE2 | PCRE2 JIT | Python |
|---|---:|---:|---:|---:|---:|---:|
| `adverse.nested.1048576` | 32,20 | 30,24 | 2,10 | — | — | — |
| `adverse.alt.1048576` | 45,43 | 39,91 | 1,99 | — | — | — |
| `adverse.empty.1048576` | 28,80 | 27,03 | 1,70 | — | — | — |
| `adverse.suffix.1048576` | 26,59 | 24,54 | 1,74 | — | — | — |

Las filas corresponden por orden a `^(a+)+$`, `^(a|aa)+$`, `^(a?)*b$` y `(a+)+b`. Para cada patrón el tiempo de Nexo crece con el documento porque un camino iniciado al principio sigue activo hasta el rechazo. En 1 MiB ambas rutas de Nexo son mucho más lentas que RE2. El prefiltro apenas evita trabajo en estas entradas. Los [contadores](../bench/results/visits.csv) permiten distinguir este coste por frontera de un crecimiento exponencial.

En las dos variantes hubo 7 340 036, 9 437 190, 7 340 041 y 6 291 460 visitas respectivamente. El máximo de las razones de visitas entre tamaños consecutivos desde 64 KiB fue 1,999999 redondeado a seis decimales. Ninguna búsqueda rebasó `M × (N+1)` visitas, con `M` instrucciones y `N` bytes de entrada.

Para el recuento global de `.*[^A-Z]|[A-Z]` sobre mayúsculas se configuraron 100 000 unidades. Las dos variantes devolvieron `WorkLimit` en cada escala al consumir exactamente ese presupuesto. En Nexo el tiempo mediano hasta el error fue 0,49 ms en 1 024 bytes y 0,46 ms en 1 MiB. Es el coste de interrumpir la operación, sin estimar cuánto habría tardado la enumeración completa.

## Investigación de diferencias

El [listado de diferencias](../bench/results/operations/investigate.csv) recoge todos los cocientes estrictamente mayores de 5 o menores de 0,2 en los tamaños objetivo de al menos 1 MiB. Se incluyen también las entradas de 1 048 572 bytes que pierden una fracción del último bloque. Son **112 comparaciones de 70 casos**. En 56 tarda más Nexo y en otras 56 tarda menos. Frente a los tres modos nativos hay 68 diferencias, 56 con más tiempo de Nexo y 12 con menos. Las otras 44 corresponden a la vía general o a Python.

Los [contadores de desarrollo](../bench/results/visits.csv) proceden de una repetición separada de los 197 casos de Nexo en ambas variantes. Se comprobaron los mismos resultados. **Ninguna de las 53 495 486 llamadas a `Search` hizo reservas de memoria**. Las preparaciones de cada llamada pública sí pueden reservar. La columna `search_work` suma el trabajo descontado dentro de la búsqueda, incluidos los saltos y las copias de registros. Las piezas de sustitución tienen su propio coste posterior.

| Familia en el listado | Diferencias | Observación comprobada |
|---|---:|---|
| `first-hit` | 3 | Con `abc123` al inicio hay tres reservas de preparación y solo 10 visitas en `IsMatch` o 16 en `Find`. La vía general realiza las mismas visitas. El atajo añade una comprobación. Los tres cocientes comparan con el JIT. |
| `byte-search` | 16 | En ausencia del literal sobre 8 MiB, el motor optimizado llega al final con una visita de instrucción. El general hace 8 388 609. Se cobra todo el recorrido de bytes. Estas diferencias son favorables a Nexo frente a la ruta general y Python. |
| `single-atom` | 19 | `.` y `[^ ]+` ejecutan el recorrido directo sin colas. Al contar 4 194 300 puntos hay una preparación, 4 194 301 búsquedas y cero reservas totales. Al sumar los rangos con `Find` se hacen otras tantas preparaciones. Las referencias nativas usan una llamada de búsqueda general por coincidencia. |
| `class-delimiter` | 4 | El registro contiene 17 334 arrobas, frente a 5 403 656 bytes admitidos por la clase inicial de correo. El filtro reduce las visitas de 18 601 510 a 1 557 028. En `ips` hay 348 276 puntos para 204 coincidencias. El descarte aún deja 5 080 325 visitas. |
| `alternatives` | 11 | En `bots` el despacho y el descarte reducen las visitas de 108 475 602 a 6 211 132. En `tokens`, 440 350 bytes son `t` o `a`, pero solo hay 6 933 coincidencias. Aunque se baja de 21 988 505 a 1 563 127 visitas, el filtro debe recorrer el resto del documento. |
| `prefix-candidates` | 26 | Hay 572 000 espacios para el inicio de `errors` y 392 723 barras para `api_calls`. Estas expresiones hacen 2 926 181 y 2 157 234 visitas. En `peak_hours` los 52 000 corchetes disparan verificaciones de una secuencia más larga que suma 2 478 360 visitas. El salto rápido con `IndexOf` solo se puede usar desde cero. |
| `repeated-find` | 21 | En `errors` se conservan exactamente las mismas 2 926 181 visitas con `Count`, `Find` repetido y `FindAll`. Las reservas totales cambian de 3 a 99 270 y a 18 respectivamente. La causa de esa diferencia de reservas está en las 33 090 preparaciones del recorrido público repetido. |
| `capture-scan` | 5 | Extraer los grupos de las parejas grandes prepara 1 398 102 veces y hace 6 990 510 reservas. El formato con los mismos grupos prepara una vez y hace 25 reservas en total. Ambos recorren 32 156 325 instrucciones y descuentan 117 440 489 unidades en las búsquedas. |
| `template` | 3 | Las cuatro variantes hacen 13 583 403 visitas. Pedir las capturas separadamente hace 750 010 reservas frente a 18 en reemplazo literal. Calcular grupos para el cierre aumenta el trabajo de búsqueda de 19 745 277 a 32 445 343 unidades. |
| `bounded-nfa` | 4 | En los rechazos grandes coinciden exactamente las visitas de ambas variantes. La prioridad de la máquina se mantiene hasta el rechazo. Los cuatro cocientes comparan con RE2. |

Los datos localizan trabajo que el motor realiza y que cambia entre variantes. Por sí solos no descomponen el tiempo interno de los comparadores. En el registro destacan el recorrido desde desplazamientos y el coste de mantener candidatos para números y alternativas. En la extracción de grupos destaca la preparación repetida.

## Controles sin expresiones regulares

Las [56 series de control](../bench/results/primitives/summary.csv) usan el mismo protocolo. Se publican [entradas y controles](../bench/results/primitives/cases.csv), [versiones](../bench/results/primitives/environment.json), [lotes](../bench/results/primitives/raw.csv), [estados](../bench/results/primitives/status.csv), [cocientes](../bench/results/primitives/ratios.csv) y [diferencias superiores a cinco veces](../bench/results/primitives/investigate.csv). La [reproducción mínima](../bench/README.md#diagnóstico-independiente) también funciona sin RE2 ni PCRE2.

Medianas en microsegundos por recorrido de **8 MiB**. Los dos bucles escalares comprueban sus índices. Los datos contienen una marca excluida en cero para `resume`, otra marca excluida al final del intervalo en `bounded` y marcas cada 1 024 bytes en `sparse`.

| Caso | Nexo en µs | C++ en µs | Nexo / C++ |
|---|---:|---:|---:|
| `plain.bytes` | 5 514,06 | 5 217,72 | 1,06 |
| `plain.native` | 100,91 | 99,74 | 1,01 |
| `resume.bytes` | 5 359,36 | 5 640,90 | 0,95 |
| `resume.native` | 5 357,41 | 102,60 | 52,22 |
| `bounded.bytes` | 5 361,49 | 5 353,46 | 1,00 |
| `bounded.native` | 6 157,02 | 109,42 | 56,27 |
| `sparse.bytes` | 5 474,13 | 5 523,91 | 0,99 |
| `sparse.native` | 5 417,40 | 141,14 | 38,38 |
| `resume.slice` | 98,91 | 451,23 | 0,22 |
| `list.read` | 5 168,42 | 5 757,94 | 0,90 |
| `list.write` | 7 815,23 | 6 850,44 | 1,14 |

En `bounded.bytes` los dos bucles escalares difieren un 0,15 %. Las filas `bounded.bytes` y `bounded.native` ejecutan el mismo bucle de Nexo en series independientes y cambian la referencia de C++. Las medianas de Nexo pueden variar entre ambas series. Desde cero, `IndexOf` usa la [primitiva nativa de búsqueda](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/rt/nx_std.h#L200-L204) y alcanza un tiempo cercano al de `memchr`. Al imponer un intervalo y `no_alloc`, la API pública obliga aquí al bucle con `ByteAt`. La diferencia frente a `memchr` acotado es de **56,27 veces en 8 MiB** y **53,59 veces en 1 MiB**. El caso de marcas dispersas muestra 38,38 y 35,01 respectivamente. Son controles de la primitiva aislada. No predicen ese factor para un patrón completo.

En b87b803, `s.IndexOf("a", at)` da `NX-E0111` y `s.FindByte(97, at)` da `NX-E1402`. El [preludio](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/std/prelude.n#L236-L281) mantiene privados los métodos con origen. `SliceBytes` seguido de `IndexOf` funciona bien en la prueba nativa porque el [corte largo comparte el almacenamiento](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/rt/nx_core.h#L725-L730). En esa fila `substr` de C++ construye una copia. El [intérprete de Nexo](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/src/rt.rs#L109-L112) crea una cadena propia. El contrato estático de `SliceBytes` impide su uso dentro de `Search` con `no_alloc`, con diagnóstico `NX-E0412`. La carencia de búsqueda acotada está registrada en [Hackerprod/Nexo#16](https://github.com/Hackerprod/Nexo/issues/16).

Las pruebas de lectura y actualización de 64 celdas dan cocientes de 0,90 y 1,14 en 8 MiB. Al preparar 16 384 enteros a cero, `core.FillList` tarda 1,37 µs frente a 1,34 µs del constructor de `vector` y 6,98 µs de una reserva con inserciones individuales de C++. Esta última comparación explica la séptima diferencia superior a cinco veces de los controles. Las otras seis corresponden al acceso a la búsqueda de byte con desplazamiento en los dos tamaños.
