# Verificaciones adicionales de D para la migración de Compression

Los programas de esta carpeta son herramientas de prueba. Se ejecutan desde la raíz de Nexo.Compression con Python 3.12 sin optimización, en un clon con historial completo y con una carpeta temporal privada. Se conservan por separado los inventarios y los dictámenes de C y de D. El proceso no escribe en los árboles de los compiladores ni ejecuta las campañas históricas.

## Volver a leer los resultados originales

```sh
d=bench/independent
data=bench/migration/results-d
(cd "$data" && sha256sum --check --quiet SHA256SUMS)
(cd "$d/original" && sha256sum --check --quiet SHA256SUMS)
python3 -B "$d/archive_o.py"
```

[El lector](archive_o.py) extrae el banco de [la primera comparación](../../docs/comparacion-migracion.md) en una carpeta temporal para que se comprueben los bloqueos de O contra O. Invoca el verificador y sus negativos sobre ambos revisores. Cualquier exceso repetido ha de reaparecer con su código de salida 1. Alterar el dictamen, perder ese fallo o interrumpir el verificador en otra comprobación hace fallar la relectura. Por eso una relectura terminada solo acredita la integridad del dictamen.

[La comprobación de contratos](controls.py) verifica los 175 archivos, la interfaz, las promesas de coste, los informes de confianza, los mapas, los casos dirigidos y los cruces. [Otro lector](readback_api.py) coteja los consumidores, cierres, archivos y resultados de los binarios con las referencias. [El analizador de bits](decisions.py) reconstruye desde los datos las causas de las discrepancias. Los casos negativos y las explicaciones identifican el cursor de cada operación. [El recálculo del reloj](tables.py) reconstruye los grupos, los dos órdenes de ejecución por par, el encadenamiento, los cocientes y sus intervalos, los campos de memoria y las decisiones. Rechaza también contadores en coma flotante y listas de control nulas, cortas, vacías o demasiado largas. Estos últimos controles actúan en memoria y se suman a las alteraciones reencadenadas del verificador original.

## Preparar una comparación propia de O

Requiere los compiladores, oráculos, versiones, entradas, permisos de lectura de procesos y herramientas de [la guía del banco](../migration/README.md) y de [la guía de diagnóstico](../diagnostico/README.md). Se necesitan además GCC con ASan y UBSan, GNU Binutils, strace, prlimit, Valgrind 3.24.0 y enlaces duros en la misma partición. La comprobación específica de las rutas ELF de esta campaña requiere el emplazamiento señalado más abajo. Para revisar la campaña publicada bastan el historial y el entorno de lectura. Instalar las fuentes de prueba de Cargo bloqueadas en las dos cachés privadas antes de trabajar sin red. No utilizar los ejecutables del informe de otro revisor.

Partir de un directorio absoluto nuevo fuera del repositorio, fijar `work`, `cpu`, `NEXO_REF_A`, `NEXO_REF_B`, `NEXO_EXE_A`, `NEXO_EXE_B` y `ARCHIVES` como en la guía. La primera letra identifica el compilador de referencia. La segunda identifica 07ac8865. El control de cada uno se realiza con ruta, huella SHA-256, versión JSON y revisión Git exacta. Los procesos de prueba comparten las mismas entradas por clave. La preparación se puede separar por compilador. El reloj requiere una ventana exclusiva y el mismo procesador lógico en las dos series.

```bash
set -euo pipefail
umask 077
export LC_ALL=C.UTF-8 TZ=UTC PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export GOTELEMETRY=off GOTOOLCHAIN=local GOFLAGS=-p=1 GOMAXPROCS=1
export CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true GIT_OPTIONAL_LOCKS=0
unset PYTHONPATH PYTHONOPTIMIZE CPATH LIBRARY_PATH LD_LIBRARY_PATH PKG_CONFIG_PATH
unset MALLOC_ARENA_MAX MALLOC_MMAP_THRESHOLD_ RUSTFLAGS GIT_DIR GIT_WORK_TREE
m=bench/migration
d=bench/independent
extra="$work/../support-o"
mkdir -p "$work" "$extra"
basepath=$PATH
choose_compiler() {
    case "$1" in
        A) export NEXO_REF="$NEXO_REF_A" NEXO_EXE="$NEXO_EXE_A" ;;
        B) export NEXO_REF="$NEXO_REF_B" NEXO_EXE="$NEXO_EXE_B" ;;
        *) return 1 ;;
    esac
    export PATH="$(dirname "$NEXO_EXE"):$basepath"
    export TMPDIR="$work/tmp-$1" NEXO_CACHE="$work/nexo-$1" WORK="$work"
    export CARGO_HOME="$work/cargo-$1" CARGO_TARGET_DIR="$work/target-$1"
    export GOCACHE="$work/go-$1" GOPATH="$work/path-$1"
    mkdir -p "$TMPDIR" "$GOCACHE" "$GOPATH" "$CARGO_TARGET_DIR"
    test "$(command -v nexo)" = "$NEXO_EXE"
    git -C "$NEXO_REF" rev-parse HEAD
    nexo version --json
    sha256sum "$NEXO_EXE"
}
for side in A B; do
    choose_compiler "$side"
    python3 -B "$m/stage.py" "$work" create "$side"
done
choose_compiler A
python3 -B "$m/stage.py" "$work" assets A --archives "$ARCHIVES"
python3 -B "$m/functional.py" "$work" A history
for side in A B; do
    choose_compiler "$side"
    python3 -B "$m/stage.py" "$work" check "$side"
    python3 -B "$m/stage.py" "$work" init "$side"
    python3 -B "$m/functional.py" "$work" "$side" routine
    python3 -B "$m/functional.py" "$work" "$side" compat
    python3 -B "$m/probes.py" "$work" "$side" contracts arithmetic cases
    for script in stdio extra limits files emitted; do
        python3 -B "$m/$script.py" "$work" "$side"
    done
    python3 -B "$m/functional.py" "$work" "$side" cross --archives "$ARCHIVES"
    python3 -B "$d/exercise.py" "$work" "$side" "$extra" states cross proof
    python3 -B "$d/arithmetic.py" "$work" "$side" "$extra"
done
choose_compiler A
python3 -B "$d/original.py" finalize_checks "$work"
python3 -B "$m/test_measure.py" "$work"
python3 -B "$d/controls.py" "$work/report" "$extra" O
taskset -c "$cpu" python3 -B "$d/original.py" measure "$work" --owner D --cpu "$cpu"
```

[La adaptación para O](original.py) coteja los 23 instrumentos contra Git y los 175 archivos de cada extracción. Mantiene las consultas Git en el repositorio y dirige únicamente la raíz de lectura del comprobador de bloqueos al paquete O ya cotejado. La preparación y la medición usan `runpy` sobre los archivos originales.

[El control de E/S](control_io.py) contrasta las compilaciones del auxiliar de RSS. Para que esta reproducción dé también las huellas ELF completas de la campaña se necesita el mismo emplazamiento físico y un árbol con el sufijo `-d`. GCC inserta en los mensajes de `assert` la ruta de `io_control.c`. Se vuelve a compilar en un directorio temporal con una etiqueta alternativa que termina en `-c`, sin leer otro árbol ni ejecutar la copia. Se comprueban su huella, la sección de instrucciones y todos los bytes salvo la letra del nombre y el identificador ELF. La relectura del informe ya publicado sirve en cualquier clon completo y comprueba ambos inventarios contra ese certificado.

[El auditor de estados](states.c) incluye el trabajador emitido sin editar y usa el mismo fichero de alias que el auditor histórico. Comprueba después de cada llamada las direcciones de las listas, el ancho, la longitud y la capacidad, las reservas contadas por `NX_AUDIT` y dos bordes de 37 bytes. Guarda una tabla por flujo y calcula en tránsito una huella SHA-256 de los registros completos para evitar retener varios GiB. Cada registro usa doce enteros de 64 bits en el orden del host, Linux x86-64. Incluye número de caso, indicador de fin, longitudes, relleno, clase de resultado, cursor, miembro, consumo, producción y estado. Le sigue todo el destino, incluido el espacio no escrito. En la prueba de máximos reales se comprueban los ceros por tramos y se incluyen solo los doce enteros en la huella.

[El controlador](exercise.py) exige igualdad de huellas y tablas entre las dos familias, la compilación optimizada y la instrumentada. Los 900 flujos se ensayan con entradas preparadas mediante zlib 1.3.2 de Python y de nuevo con la biblioteca C 1.4. Las 132 operaciones largas usan la segunda. Las dos versiones de zlib cuentan como una sola familia de referencia. Se exigen al menos 287.359 llamadas por lote corto y 305.498 por lote largo. Los máximos de 64 y 256 MiB se prueban aparte con 96 MiB de espacio de direcciones y sin sanitizadores. [El control aritmético](arithmetic.c) se aplica al C generado de `tests/stream`. Verifica cada orden de bytes con un modelo local, calcula cotas con enteros de 128 bits, suma ISIZE módulo 2³², y contrasta CRC-32 y Adler-32 por cortes. La semilla adicional `0xd1951207` usa los mismos límites y clientes directo y emparejado que los dos cruces del banco. Los oráculos provienen de las compilaciones propias.

## Medición, perfiles y revisión

El último comando de preparación comprueba el entorno sin poner en marcha la comparación. La siguiente orden se ejecuta una vez concedida la ventana. Conservar el registro y el estado de salida. El planificador se detiene con una aserción al terminar si hay excesos repetidos. Confirmar que se han escrito las dos series y las dos listas de alertas. Una interrupción imprevista exige revisar el prefijo y las condiciones según [la guía de medida](../migration/README.md#medición).

```bash
taskset -c "$cpu" python3 -B "$d/original.py" measure "$work" --owner D --cpu "$cpu" --measure
```

Una vez finalizadas las dos series, obtener los perfiles por separado y aplicar el verificador a las muestras nuevas desde un directorio histórico. En la invocación de `verify_migration.py` conservar el estado y el error exacto además del JSON. Se admiten las dos salidas previstas, éxito o fallo por exceso repetido. Ante otro fallo hay que detener la comprobación. La salida de escritura y la de lectura tienen que coincidir.

```bash
python3 -B "$m/profile.py" "$work"
history=$(mktemp -d)
gitdir=$(git rev-parse --absolute-git-dir)
git -C .. archive eac86ce638547c506bbd1c55633185b41cb501ab -- Nexo.Compression |
    tar -xf - -C "$history"
review_o() (
    export GIT_DIR="$gitdir" GIT_WORK_TREE="$history"
    cd "$history/Nexo.Compression"
    python3 -B "$@"
)
audit_o() {
    local label=$1 data=$2 owner=$3 code=0
    shift 3
    review_o bench/verify_migration.py "$data" --owner "$owner" "$@" \
        > "$extra/verdict-$label.json" 2> "$extra/status-$label.txt" || code=$?
    if ((code)); then
        test "$code" = 1
        grep -Fx 'FAIL por exceso de tiempo repetido' "$extra/status-$label.txt"
    fi
    if [[ "$owner" == D ]]; then printf '%s\n' "$code" > "$extra/status-$label.code"; fi
}
audit_o c bench/migration/results-c C
audit_o write "$work/report" D --write
audit_o read "$work/report" D
review_o bench/test_verify_migration.py bench/migration/results-c --owner C > "$extra/negatives-c.txt"
review_o bench/test_verify_migration.py "$work/report" --owner D > "$extra/negatives-d.txt"
python3 -B "$d/diagnosis.py" "$work" "$extra/diagnosis" --collect
python3 -B "$d/memory.py" "$work/report" "$extra/memory" --collect "$work"
python3 -B "$d/tables.py" O "$m/results-c" "$work/report" "$extra/contrast" --write
python3 -B "$d/explain_o.py" "$work/report" "$extra" --write
python3 -B "$d/seal.py" O "$extra" --write
python3 -B "$d/archive_o.py" --report "$work/report" --support "$extra"
```

Los [contadores y mapas de O](diagnosis.py) vuelven a observar los diez casos históricos de Fast y el control grande. [La revisión de memoria propia](memory.py) parte de la unión de las subidas de las dos series de D y añade las diez claves anteriores, los constructores y la RAM. Usa los ejecutables preparados de D y las rutinas de captura de procesos en [el control de constructores](../check_correction_memory.py) y [el de archivos](../fileio/resident_io.py). Cada hijo de diagnóstico es nuevo. Las retenciones de llamadas permiten cotejar el PID, la espera y los mapas. Los controles, máximos y fotografías intermedias se mantienen separados. Los perfiles y las capturas se excluyen del cálculo de los tiempos publicados.


[El contraste](explain_o.py) reconstruye las tablas de perfiles, controles y diferencias de mapas. También identifica por separado el generador de entradas a partir del código del [inspector ELF](../correction/generator.py) y del registro previo de O. La primera publicación incluye la [incidencia de preparación](original/incidents/first-shell.json), exigida por la identidad de ese manifiesto. Una reproducción nueva no necesita provocar ese fallo.

El [dictamen](../../docs/validacion-comparacion-migracion.md) identifica las dos sumas externas de D, los incidentes y las limitaciones de interpretación. La relectura de los originales no modifica la evidencia. Los perfiles de gprof conservan íntegros los espacios finales de sus cabeceras.
