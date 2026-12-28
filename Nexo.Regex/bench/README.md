# Medidas de Nexo.Regex

[main.n](main.n) y [operations.n](operations.n) importan `regex` por su nombre de paquete. El primero ejecuta dos programas completos de [LangArena 644f217](https://github.com/kostya/LangArena/tree/644f21748789036a9b8fd11322396fffa8b86d93), con su [licencia MIT](LICENSE-LangArena). El segundo aísla operaciones de la biblioteca. Los comparadores de [C++](native.cc) y [Python](python_ref.py) se usan solo en desarrollo.

## Reproducción

Ejecutar desde `Nexo.Regex/` en Linux. Se necesitan Nexo 0.9.0, CPython 3.12, gcc, g++, `taskset`, `pkg-config`, RE2 y PCRE2 de 8 bits con UTF‑8 y JIT. La variante `--functional` solo necesita Python, GCC, `taskset` y Nexo. Las variables de procedencia son opcionales. Indicar la revisión y el paquete que correspondan a la instalación local. Los siguientes valores describen la usada para la entrega.

```sh
export NEXO_BENCH_REVISION=b87b8031c08f1e1afec119aa438cf64d5ae7d989
export NEXO_BENCH_RE2_VERSION=20240702-3+b1
nexo --version
pkg-config --modversion re2 libpcre2-8
mkdir -p bench/.work
nexo build --no-hot bench/main.n -o bench/.work/nexo-regex
python3 bench/run.py --suite langarena --mode test
python3 bench/run.py --suite langarena --mode run
python3 bench/run.py --suite operations --samples 9
```

El [controlador](run.py) recompila los consumidores y genera los datos en `bench/.work/`. De manera predeterminada fija la afinidad al primer procesador disponible. Para elegir otro añadir `--cpu N` a cada ejecución. En este estudio se usó `--cpu 3`. Ejecutar las órdenes en serie. Un trabajador por motor permanece a la espera y solo un proceso ejecuta trabajo medido en cada momento. [measure.c](measure.c) usa `wait4` en un lanzador pequeño para leer el RSS máximo del proceso completo en KiB sin arrastrar la marca de agua del generador Python.

Para verificar solo el control funcional, añadir `--functional` al modo de LangArena deseado. Para comprobar todas las operaciones una sola vez sin publicar medianas usar `--suite operations --pilot`. Para repetir una parte usar por ejemplo `--suite operations --case '^count\.log\.' --samples 9`. El piloto y el subconjunto tienen directorios propios. Tras una interrupción usar `--resume` en el mismo comando de operaciones. Se validan el entorno, las huellas de fuentes y la matriz antes de recuperar series completas.

## LangArena

[corpora.py](corpora.py) genera una referencia independiente. [patterns.tsv](patterns.tsv) conserva las catorce expresiones, incluidos los espacios del patrón de estados HTTP. Nexo genera documentos y mapa en el propio programa. C++ carga esos datos de referencia y Python los genera antes de medir. Todos compilan las expresiones una sola vez fuera del cronómetro.

En cada vuelta de `Etc::LogParser`, `Count` recorre el documento por separado con cada una de las trece expresiones. Python usa `len(p.findall(doc))` como el programa de referencia. En `Template::Regex`, `ReplaceWith` recorta la captura 1 mediante `Trim`, la consulta en el mapa y usa cadena vacía cuando falta. Se conservan literalmente las llaves simples de comentarios y balances.

| Caso | Escala | Calentamiento | Medidas | Control final |
|---|---:|---:|---:|---:|
| Registros | 10 líneas | 1 | 2 | 117 |
| Registros | 52 000 líneas | 2 | 10 | 2 439 432 |
| Plantilla | 12 filas | 1 | 2 | 1 554 169 905 |
| Plantilla | 50 000 filas | 10 | 50 | 3 554 506 535 |

`test` ejecuta una ronda por motor y `run` tres, cada una en un proceso nuevo con los calentamientos indicados. Se alterna el orden entre rondas y entre casos. El control incluye las vueltas de calentamiento. La medición excluye preparación, calentamiento, comprobación de huellas, DJB2, recuento de sustituciones y E/S. Fuera del cronómetro se comparan los documentos completos byte a byte, sus huellas SHA‑256 y la suma de control.

`test/results.json` y `run/results.json` contienen el entorno y las vueltas. En registros, `values` conserva cada uno de los trece recuentos por vuelta. En plantilla, `values` guarda las longitudes. `ns` es el total de las vueltas medidas y `ns_per_op` la mediana por vuelta completa. El denominador de `mib_s` es el tiempo por documento. En registros, `mib_s_13` usa trece veces el tamaño de entrada por el mismo tiempo. La serie corta sirve como control funcional.

## Operaciones

[cases.py](cases.py) genera 215 casos y sus expectativas. Los bloques repetidos tienen objetivos de 4 KiB, 64 KiB, 1 MiB y 8 MiB. Se descarta la última fracción de bloque. Los tamaños de `cases.csv` son los bytes reales del documento o los bytes del patrón al medir compilación. `input_sha256` siempre corresponde al documento, incluso si es solo un control posterior a la compilación.

| Filas | Trabajo y control |
|---|---|
| `compile` | Las catorce expresiones, clase de 256 escalares y 8, 64 o 512 ramas. Se compila desde argumentos en cada repetición. Se suman grupos incluido el 0 y se busca con el último programa tras detener el reloj. Python usa `re._compiler.compile` para evitar ambas cachés. |
| `exists`, `find` | `abc[0-9]+` al principio, al final o ausente. Existencia devuelve 0 o 1. El primer rango usa bytes y el par `(-1,-1)` si falta. |
| `count`, `ranges`, `list` | Cada una de las trece expresiones del registro y los patrones ASCII y UTF‑8. Se comprueban el recuento, la suma de inicios y finales y el número de rangos. Solo `list` crea la colección completa antes de sumar. |
| `captures` | Parejas `k=123 ` y plantilla completa. Suma de inicios, finales y cantidad de grupos presentes, incluido el 0. |
| `literal`, `constant`, `format`, `map` | Cadena literal `$1`, valor constante `$1` con capturas, plantilla `$2:$1` para las parejas y consulta de mapa. Se construye toda la cadena, se suma su longitud en cada vuelta y se compara el último resultado de cada lote byte a byte al terminar. |
| `validate` | Coste PCRE2 de verificar el sujeto UTF‑8 mediante una búsqueda anclada `\A` desde cero sin JIT. |
| `adverse`, `quadratic` | Cuatro rechazos con `a` repetida y `!`, y un recuento de `.*[^A-Z]\|[A-Z]` en `A` repetida con `MaxWork = 100000`. Se comprueba `WorkLimit`, que se publica sin cociente. |

Todos los patrones de iteración cronometrados tienen anchura positiva. En `ranges` y `captures` se repite la búsqueda sobre el documento intacto, reanudando en el final previo. En `ranges` de 8 MiB con `[A-Za-z]+`, `.` y `[^ ]+` se exige también, antes de medir, `ResultLimit` de `FindAll` sin límite voluntario. Esas tres materializaciones se excluyen porque el máximo es un millón. Los patrones adversos usan 12 letras con todos los motores y las once potencias de dos de 2¹⁰ a 2²⁰ únicamente con los motores acotados. El límite de la operación global es específico de Nexo.

`general` cambia solo la constante privada `Optimize` a `false` en una copia del paquete. C++ usa `-std=c++17 -O3 -DNDEBUG` con los indicadores de `pkg-config`. RE2 trabaja en UTF‑8. PCRE2 usa `PCRE2_UTF | PCRE2_DOLLAR_ENDONLY`. Antes de cada serie valida el documento completo. En el intervalo caliente se usa `PCRE2_NO_UTF_CHECK`, con `PCRE2_NO_JIT` para la serie ordinaria o `pcre2_jit_match` explícito tras verificar el código generado para `pcre2-jit`. La fila de compilación JIT incluye su generación. La memoria para pares de PCRE2 se reutiliza en el proceso. Python aplica `re.ASCII` y prepara de antemano una tabla para convertir posiciones de escalares a bytes cuando hace falta. Los casos de plegado consumen documentos ASCII.

En C++, los bucles de sustitución construyen la salida con tramos y grupos, traducen la plantilla a las inserciones correspondientes e integran directamente el valor constante o la consulta de mapa. En Nexo y Python se pasan funciones para `constant` y `map`. La comparación incluye los costes propios de cada API. Los cocientes de sustitución expresan el coste completo de producir la misma cadena.

## Lotes y archivos

[runner.py](runner.py) usa `std.time.Ticks`, `steady_clock` y `perf_counter_ns`. Tras una calibración por motor y caso fija el tamaño del lote con objetivo de 140 ms. Se alterna el orden de los trabajadores entre rondas. Se calientan dos lotes y se conservan nueve muestras. Si un calentamiento o una muestra dura menos de 100 ms se invalida la serie de ese motor y se repite entera con un tamaño mayor, incluidos los dos calentamientos. Los intentos permanecen registrados. Se aplican tiempos máximos de 90 segundos por respuesta de operación y 300 por ejecución completa de LangArena.

[reports.py](reports.py) calcula la mediana de `ns / reps` y la mediana de las desviaciones absolutas respecto de ella en nanosegundos. `mib_s` divide los bytes de entrada por 2²⁰ y por el tiempo mediano en segundos. Las búsquedas que terminan al principio pueden dar una tasa aparente muy alta porque el denominador de tamaño es todo el documento. Para esas filas conviene consultar la latencia.

Los archivos de operaciones se guardan en `bench/.work/operations-run/`.

- `environment.json` registra versiones, afinidad, opciones, límites y huellas de las fuentes medidas y del compilador.
- `cases.csv` identifica patrones, tamaños, huellas, motores y tres valores de control por operación. `raw.csv` conserva los estados de calibración, calentamientos y muestras con sus resultados totales, ronda, orden e intento (`epoch`). En compilación, el par de control se obtiene una vez por lote.
- `status.csv` identifica el último intento, el máximo RSS del trabajador y su estado. Los errores se conservan fuera de los cocientes. El RSS incluye entrada, ejecutable, preparación, salidas, validaciones y calentamiento.
- `summary.csv` reúne medianas y dispersión. `ratios.csv` expresa el tiempo de Nexo dividido por el del motor de la columna. Un valor de dos indica que Nexo tardó el doble. `investigate.csv` localiza diferencias mayores de cinco veces para su estudio.

Se puede recalcular cada resumen con `python3 bench/reports.py bench/.work/operations-run` o con `bench/.work/run` y `bench/.work/test` como directorio. El cálculo se realiza a partir de los datos brutos sin volver a cronometrar.
