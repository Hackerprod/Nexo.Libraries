# Reproducir la comparación de Nexo.Data 0.1.0

El [plan de medición](propuesta-migracion.md#6-nueva-comparación-pareada) y su [revisión técnica](validacion-propuesta-migracion.md) separan dos preguntas. Primero se mide el efecto de recompilar las mismas fuentes. Solo tras publicar y confirmar ese corte se comparan dos implementaciones con el mismo compilador. Cada ejecución usa un espacio de trabajo nuevo. Las entradas de 6.400, 640.000 y 6.400.000 filas son sintéticas. No se dispone del ZIP privado.

| Fase | A | B | Control de la aplicación mixta |
|---|---|---|---|
| `compiler` | Data `142e0be` con Nexo `4badaa41` | Data `142e0be` con Nexo `07ac8865` | Aplicación original por cada compilador, en series separadas de la integración |
| `implementation` | Data `142e0be` con Nexo `07ac8865` | Candidato con Nexo `07ac8865` | Aplicación original de A, recompilada con `07ac8865` y rotada durante cada serie |

## Entorno y datos

Se requiere el historial de Git, Linux con `pidfd_open`, `wait4`, pseudoterminales y `strace`, CPython 3.12.14 y las [versiones del banco](../bench/requirements.txt). Usar un entorno virtual privado. Instalar las dependencias del banco solo en ese entorno. Los paquetes de Data y de sus consumidores siguen sin dependencias externas de ejecución.

Partir de un repositorio que contenga la revisión `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` y las fuentes del banco. Desde `Nexo.Data/`, preparar las rutas siguientes. `SRC1` y `SRC2` son las extracciones limpias de [4badaa41](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680) y [07ac8865](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0). `BIN1` y `BIN2` son sus ejecutables absolutos llamados `nexo`. `DATASETS` apunta a las cinco carpetas de datos. `BANK` es el SHA completo del corte del banco utilizado para la medición.

```sh
set -eu
export NEXO_SRC_BASE="$SRC1" NEXO_SRC_DEST="$SRC2"
export NEXO_BASE="$BIN1" NEXO_DEST="$BIN2"
export NEXO_DATA_INPUTS="$DATASETS" NEXO_DATA_PROTOCOL="$BANK"
export PYTHONDONTWRITEBYTECODE=1 NEXO_CACHE=no
space=$(mktemp -d)
export NEXO_DATA_WORK="$space/work" NEXO_DATA_RESULTS="$space/results"
export TMPDIR="$space/tmp" CARGO_TARGET_DIR="$space/cargo"
mkdir -p "$TMPDIR" "$CARGO_TARGET_DIR"
```

[common.py](../migration/common.py) verifica el SHA-256 de cada binario, la revisión y limpieza de sus fuentes, `command -v nexo` y la ruta que resuelve Python al ejecutar órdenes. También exige el informe de versión con revisión completa y `dirty=false` en destino. Activa el intérprete de Python antes de elegir Nexo. El banco exige las dos huellas de la campaña. Una construcción propia con otra huella obliga a identificar ese binario y registrar una réplica separada. Se conserva el compilador de C, la afinidad, las cuotas de CPU y memoria y las dependencias de comparación. La versión `0.9.0` sola no distingue ambos compiladores.

Si faltan los datos, se pueden generar **solo en una carpeta privada nueva** con las [reglas del perfil sintético](propuesta.md#6-banco-reproducible). Esta preparación no ejecuta ningún motor. Si ya se dispone de las entradas, omitir este paso y mantenerlas en solo lectura.

```sh
(
  export NEXO_DATA_WORK="$NEXO_DATA_INPUTS"
  mkdir "$NEXO_DATA_INPUTS"
  for item in csv-6400 csv-640000 csv-6400000 mixed-6400 mixed-6400000
  do
    profile=$(printf %s "$item" | cut -d- -f1)
    rows=$(printf %s "$item" | cut -d- -f2)
    python3 -B bench/fixtures.py --profile "$profile" --rows "$rows"
    python3 -B bench/oracle.py --profile "$profile" --rows "$rows"
    if test "$profile" = csv
    then
      LC_ALL=C
      export LC_ALL
      {
        head -n 1 "$NEXO_DATA_INPUTS/$item/shards/shard000.csv"
        for f in "$NEXO_DATA_INPUTS/$item"/shards/*.csv
        do
          tail -n +2 "$f"
        done
      } > "$NEXO_DATA_INPUTS/$item/one.csv"
    fi
  done
)
```

Mandatos de comprobación comunes a ambas fases, una vez por espacio de trabajo.

```sh
python3 -B migration/history.py
python3 -B migration/corpus.py
```

[history.py](../migration/history.py) exporta el árbol original por `git archive`. Sobre la copia ejecuta el verificador de pilotos y series grandes, las 48 mutaciones del paquete y 13 más, y los dos perfiles históricos en modo `--check`. Reconstruye el resumen sobre la copia y exige identidad de todos los ficheros con [el archivo histórico](../bench/results/). Para comprobar una versión previa de Data desde la rama migrada se usa esta orden. La comprobación directa de los verificadores antiguos en el candidato detectaría el cambio legítimo de fuentes.

[corpus.py](../migration/corpus.py) compara las filas, bytes y SHA-256 de cada uno de los 448 fragmentos, las concatenaciones lexicográficas por formato, las consultas, los tres archivos con cabecera única, manifiestos, recortes y salidas. Regenera un fragmento a la vez en memoria y ejecuta [los oráculos tipados de Python y SQLite](../bench/oracle.py) en un temporal que solo referencia los fragmentos para lectura. Coteja también las constantes independientes del [generador](../bench/fixtures.py) y los resultados publicados. Las cinco verificaciones se pueden ejecutar por separado indicando, por ejemplo, `python3 -B migration/corpus.py mixed-6400000`.

## Compilar y contrastar

[build.py](../migration/build.py) extrae el producto de cada SHA y comprueba la huella de todos sus ficheros. Genera la integración M una sola vez en la fase de compiladores. La otra compilación recibe una copia idéntica que incluye manifiesto, lock, control y diferencia. Conserva `otra.n` y `medir.py` de `4badaa41`. Incluye la comprobación `TestDataOffsets`, los locks, el informe de confianza, costes y API, el formato y las pruebas de Nexo, la regresión de 256 errores, las fuentes del ejemplo y el oráculo de 2.073 entradas compiladas y 2.069 interpretadas. Los informes guardan las órdenes y los resultados, con huellas para las salidas largas. En las rutas de los informes, `$WORK`, `$INPUT`, `$RESULTS` y `$DATA` designan el trabajo privado, las entradas comunes, los resultados privados y el paquete. `$PY` es el intérprete y `$METER` es `medir.py`. `$A` y `$B` son los directorios `out` de la fase y el lado correspondiente.

```sh
python3 -B migration/build.py compiler
python3 -B migration/probes.py compiler functional
```

[probes.py](../migration/probes.py) trabaja en copias. Las pruebas funcionales son independientes del cronómetro de las series.

- [vectors.py](../migration/vectors.py) interpreta bytes, no solo valores ya decodificados. Verifica el primer error, su texto y coordenadas por campo. Enumera todas las cadenas de cero a seis bytes sobre `61 2c 22 0a 0d 80`. Añade 29.952 entradas léxicas, 36.350 conversiones y 5.100 casos I64 con semilla 1568808. Para las entradas de hasta 512 bytes el binario recorre todos los cortes en dos, fragmentos unitarios, entradas vacías y particiones pseudoaleatorias. El intérprete repite una muestra sistemática adicional.
- El [consumidor externo](../migration/client.n.in) y su [oráculo](../migration/client.py) sobrescriben cada prefijo antes de observar los bloques. Comparan 298 respuestas de 257 filas en 50 bloques, los bits de 1.034 reales finitos antes y después de escribirlos y las fronteras de nulos, límites y cuotas. El binario compara además 308 órdenes por bloques de enteros y 132 errores de cuota. El archivo [capacity.n.in](../migration/capacity.n.in) registra la capacidad real antes y después de cada lectura y al llegar a EOF por archivo y por tubería.
- [faults.py](../migration/faults.py) contrasta estado, diagnóstico íntegro y ausencia de salida en otras 522 ejecuciones, con rutas Unicode y errores enfrentados. Comprueba aparte el truncado, la salida preexistente tras error de entrada, las escrituras, los cierres, `/dev/full` y la tubería sin lector. En grande, traza los tamaños y aperturas de C3, la lectura única de C2 y los bytes CSV de la integración M por archivo. Reutiliza en una copia la instrumentación de cada inserción y cada fila del montículo de C4.

### Salida por una tubería cerrada

La [prueba de consola](../migration/pipe.n.in) usa `07ac8865`. Cierra el extremo de lectura antes de crear el proceso. Para `console.Print`, `console.Println`, `console.WriteBytes` y el `Print` incorporado compara intérprete y binario, con y sin `console.Flush()`. Usa mensajes de 1, 65.535, 65.536, 65.537, 131.072 y 1.000.000 de bytes. Son 96 ejecuciones por variante en destino.

Las operaciones de [`std.console`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/console.n#L25-L36) devuelven `Result`. Si se agota el búfer al escribir, la llamada puede comunicar el fallo inmediatamente. Si quedan bytes retenidos, el programa debe comprobar el resultado de `Flush()` antes de devolver el control. Un fallo en el vaciado automático al terminar `Main` puede acabar el proceso mediante SIGPIPE. El `Print` incorporado carece de retorno de error y puede recibir esa señal dentro de la propia llamada ([#80](https://github.com/Hackerprod/Nexo/issues/80)).

El control recoge como observación de esta revisión que `console.Print` y `WriteBytes` con exactamente 65.536 bytes y sin vaciado explícito producen SIGPIPE en el binario y `-9002` en el intérprete. La aplicación debe tolerar distintos umbrales de vaciado. Con `Flush()` y propagando los dos resultados de `std.console` se exige en todos los tamaños el diagnóstico `-9002` y estado 1.

## Medición y verificación

Reservar la CPU en exclusiva para cada ventana. Usar un proceso por muestra y un motor a la vez. No compartir los temporales, el resultado ni el espacio de una reproducción con otra.

```sh
python3 -B migration/matrix.py compiler
python3 -B migration/probes.py compiler resources
python3 -B migration/verify.py compiler --write --work "$NEXO_DATA_WORK/compiler"
python3 -B migration/verify_probes.py compiler --write
python3 -B migration/rejections.py compiler
```

[matrix.py](../migration/matrix.py) ejecuta los pilotos de funcionalidad y después las series completas. Admite `--only pilot`, `--only csv` y `--only mixed` en ventanas distintas. Al reanudar en la misma carpeta preserva los intentos y no repite las series válidas. Escribe cada muestra antes de iniciar la siguiente y rechaza una campaña ya cerrada. La opción `--reverse` invierte el orden del par para una réplica independiente. Las series incluyen una vuelta de calentamiento por variante y seis pares medidos que alternan AB y BA. En M con un solo control O se usan OAB, BOA, ABO, OBA, AOB y BAO. La segunda fase incluye la calibración contemporánea de Polars, DuckDB y Arrow en C2 y C3 grandes de un trabajador. Los motores externos se rotan sin cambiar el orden relativo de A y B.

La comprobación de bytes queda fuera de los relojes. En C se mide la operación desde antes de crear el plan hasta cerrar la salida. El [lanzador](../bench/launch.py) añade duración de proceso, CPU y RSS absoluto de `wait4`, con `pidfd_open` y una sola recogida. En M, el medidor original por tubería proporciona tiempo total, CPU y GiB. Se conservan sus campos originales. Sus dos fases pueden desplazarse por el búfer, por lo que la carga y las consultas se miden por pseudoterminal crudo entre lanzamiento, primer LF y último LF. EOF y fin del proceso quedan registrados aparte. Cada serie por terminal incluye una comprobación previa por FIFO con los 76 bytes mínimos antes de iniciar la serie, además de la comprobación de todos los bytes por tubería y de los controles de dominio.

Los controles `/bin/true` siguen la misma ruta antes y después de cada serie, con un máximo de 24 MiB y una diferencia absoluta máxima de 4 MiB. Si el RSS no supera el mayor control en más de 2 MiB, se marca la muestra y se omiten los cocientes afectados. Los máximos absolutos incluyen los calentamientos. C1, C2 y C4 deben quedar por debajo de 256 MiB. C3, por debajo de 1,5 GiB. A un hilo C1, C2 y C4 deben crecer menos de 64 MiB de pico entre escalas. El banco limita cada proceso grande a 300 segundos y comprueba un uso de archivos de hasta 8 GiB incluyendo todas las entradas activas.

El bloque de recursos repite las [pruebas de capacidad](../tests/resources.py) y las [dos pasadas de reserva](../tests/reserve.py). Añade [lotes de agrupación](../migration/aggregate.n.in) calibrados fuera de la serie. Cada operación crea, alimenta y termina los grupos de 8.192 filas. La preparación de la entrada y el contraste de todos los grupos en la primera y la última iteración de cada lote quedan fuera del reloj. Se miden lotes idénticos de al menos 100 ms en nueve distribuciones, con y sin la reserva acotada de enteros.

Para la segunda fase usar otro espacio de trabajo y de resultados y el nuevo corte de las herramientas si cambió. Repetir los pasos comunes de `history.py` y `corpus.py` o conservar sus resultados verificados si no cambiaron los datos ni los programas. En las órdenes de medida y verificación sustituir `compiler` por `implementation`. En `build.py`, `verify.py` y `rejections.py` añadir `--product "$CANDIDATE"`, donde `CANDIDATE` identifica el commit completo del candidato. El contraste reúne las dos versiones de Data con el compilador de destino.

[verify.py](../migration/verify.py) verifica la procedencia, los comandos, las entradas, los motores y la cobertura, recalcula las tasas y distribuciones y compara el resumen. [verify_probes.py](../migration/verify_probes.py) reconstruye los vectores y salidas adicionales, comprueba las cuotas y recalcula los lotes. [rejections.py](../migration/rejections.py) altera solo copias y vuelve a calcular sus huellas para que el rechazo dependa también del contenido. Exige 62 rechazos en `compiler` y 64 en `implementation`, incluidos cambios de oráculo, orden, unidad, duración y fichero de salida.

Para verificar un archivo de resultados sin ejecutables locales, usar `--folder RUTA` en ambos verificadores y omitir `--write` y `--work`. El cotejo de binarios en disco exige también `--work` en el primero. Los informes permiten revisar las huellas de las muestras, pero no reconstruir un ejecutable a partir de una huella.

Los efectos pareados se expresan como B/A y B−A en cada uno de los seis pares, con mediana, MAD, extremos y resultados separados por orden. Se marca el contraste como incierto si el intervalo de extremos contiene la unidad, los órdenes discrepan o la MAD del cociente alcanza su distancia a la unidad. Con pares independientes y una distribución continua común sin deriva, dicho intervalo cubre la mediana al menos el 96,875 % de las veces. Con probabilidad de mejora de 0,8 por par, la probabilidad de que mejoren los seis solo alcanza el 26,2 %. No hay ajuste por comparaciones múltiples. Las metas de ingeniería se calculan por cociente de medianas y se publican también cuando no se alcanzan.
