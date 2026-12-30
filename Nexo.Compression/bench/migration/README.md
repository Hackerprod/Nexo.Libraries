# Comparar compiladores sobre Compression 0.2.0

Este banco implementa la [propuesta de migración](../../docs/propuesta-migracion.md) con las [precisiones de B](../../docs/validacion-propuesta-migracion.md). No sustituye al [banco histórico](../README.md) ni al [de constructores](../init/README.md). Parte exclusivamente de dos extracciones de `21d076782fa7366942353c1609618c8b67202fbd`. Su objetivo es atribuir diferencias al compilador, conservando los clientes, las opciones y los datos de partida.

## Preparación

Trabajar desde la raíz del paquete, en Linux x86-64, con historial completo y Python 3.12 sin `-O`. Se necesitan los dos árboles en sus revisiones exactas y los ejecutables indicados en la [tabla de identidad](../../docs/propuesta-migracion.md#1-puntos-de-comparación). Definir `NEXO_REF_A` y `NEXO_EXE_A` con las rutas absolutas del árbol y del ejecutable de bc58b9b. Usar `NEXO_REF_B` y `NEXO_EXE_B` para 07ac8865. Los cuatro valores deben estar exportados. [common.py](common.py) comprueba ruta, huella, versión JSON y revisión del árbol. Una reconstrucción con binarios de huella diferente requiere identificarla, documentar la procedencia y congelar un banco independiente con esas huellas.

Definir `work` como una carpeta nueva, absoluta, en un solo sistema de archivos, ajena al repositorio. Exportar `ARCHIVES` con el directorio de [las dos distribuciones C](../../tests/README.md#escritura-y-cruces-con-versiones-fijadas). Preparar GCC 14.2.0, GNU ar, GNU gzip 1.13, strace 6.13, Go 1.27.5, Rust 1.99.1, zlib de Python 1.3.2 y la caché de Cargo de las pruebas. Se usan las dependencias bloqueadas de Rust sin acceso a red. Mantener una carpeta de temporales, caché y destino de compilación de cada herramienta por revisión.

```sh
set -eu
export LC_ALL=C.UTF-8 TZ=UTC PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export GOTELEMETRY=off GOTOOLCHAIN=local GOFLAGS=-p=1 GOMAXPROCS=1 CARGO_BUILD_JOBS=1
basepath=$PATH
select_compiler() {
    case $1 in
        A) export NEXO_REF=$NEXO_REF_A NEXO_EXE=$NEXO_EXE_A ;;
        B) export NEXO_REF=$NEXO_REF_B NEXO_EXE=$NEXO_EXE_B ;;
        *) return 1 ;;
    esac
    export PATH="$(dirname "$NEXO_EXE"):$basepath"
    export TMPDIR="$work/tmp-$1" NEXO_CACHE="$work/nexo-$1"
    export CARGO_TARGET_DIR="$work/target-$1" GOCACHE="$work/go-$1" GOPATH="$work/path-$1"
    mkdir -p "$TMPDIR"
    command -v nexo
    nexo version --json
}
m=bench/migration
for side in A B; do
    select_compiler "$side"
    python3 -B "$m/stage.py" "$work" create "$side"
done
select_compiler A
python3 -B "$m/stage.py" "$work" assets A --archives "$ARCHIVES"
python3 -B "$m/functional.py" "$work" A history
for side in A B; do
    select_compiler "$side"
    python3 -B "$m/stage.py" "$work" check "$side"
    python3 -B "$m/stage.py" "$work" init "$side"
    python3 -B "$m/functional.py" "$work" "$side" routine
    python3 -B "$m/functional.py" "$work" "$side" compat
    python3 -B "$m/probes.py" "$work" "$side" contracts arithmetic cases
    for script in stdio extra limits files emitted; do
        python3 -B "$m/$script.py" "$work" "$side"
    done
    python3 -B "$m/functional.py" "$work" "$side" cross --archives "$ARCHIVES"
done
python3 -B "$m/finalize_checks.py" "$work"
python3 -B "$m/observations.py" "$work/report"
python3 -B "$m/test_measure.py" "$work"
python3 -B "$m/measure.py" "$work" --owner C --cpu "$cpu"
```

El último comando requiere definir `cpu` con un núcleo permitido. Comprueba la preparación sin cronometrar lotes de rendimiento. La campaña separa las dos preparaciones para evitar mezclar cachés y procesos. Se permite ejecutar los controles de revisiones distintas en dos núcleos antes de reservar la ventana.

- [stage.py](stage.py) emplea el constructor de corpus, el modelo de bloques, el lanzador y los 425 casos del plan original. Distribuye una sola entrada por clave. Conserva los resultados de la captura con objetivo cero en `captures.json`. Los campos, en orden, son nanosegundos internos de esa pasada, llamadas, consumo, producción, FNV, aperturas, listas parciales, bytes copiados, acumulador de prueba y RSS. No se usan esos tiempos como muestras. Las aperturas y copias de la captura de flujo incluyen el archivo de comprobación. El flujo cronometrado solo calcula FNV. `io.json` conserva las aperturas y la secuencia de lecturas y escrituras obtenida con strace.
- [functional.py](functional.py) conserva las comprobaciones originales de 0.1.0 y 0.2.0. Para el adaptador de B cambia en una copia solo el valor de `COMPILER` de [compat.py](../../tests/init/compat.py). [El registro de lotes](record/sitecustomize.py) observa los procesos sin cambiar clientes, entradas ni respuestas. Conserva las huellas y tamaños de `cases.bin`, `actual.bin`, entradas y salidas de oráculos, el texto completo de cada decisión y los casos divergentes. [observations.py](observations.py) contrasta las dos familias y ambos compiladores, identifica los bits decisivos y verifica distancias frente al historial acumulado.
- [addresses.c](addresses.c) se compila aparte con los mismos dos juegos de opciones que [audit.c](../init/audit.c). Cada fila de `addresses.tsv` representa dos ejecuciones de resultado idéntico. La anchura uno identifica los casos adicionales de reintento y error. [extra.py](extra.py) reutiliza el analizador original de mapas, calibra el binario generado y prueba con una lista viva de 65.537 bytes. [limits.py](limits.py) ensaya los límites públicos en nativo, con pila de 8 MiB y 128 MiB de espacio de direcciones. Los bytes de salida se verifican por tramos.
- [files.py](files.py) limita los fallos inducidos a copias privadas. Distingue la inyección de strace, que omite la llamada a `close`, de la [sonda](close.c) que ejecuta el cierre real y luego devuelve EIO. [emitted.py](emitted.py) compara cuerpos de C emitido sin editar y mide las reservas de `Save` fuera del reloj.

## Medición

Usar el SHA publicado del banco y una ventana exclusiva, sin más compilaciones o cargas. Conservar afinidad, los cuatro identificadores de árbol y ejecutable, el historial y la carpeta de trabajo. Para la réplica independiente sustituir `C` por `D` y usar otra carpeta desde el principio.

```sh
python3 -B "$m/measure.py" "$work" --owner C --cpu "$cpu" --measure
```

En [measure.py](measure.py) cada ronda baraja 106 grupos mediante la semilla de C `0x1951c307` o de D `0x1951d307` más la ronda. Se incluyen 78 casos del plan, tres del ejemplo, 16 controles de sumidero y nueve tareas con dos familias de constructor cada una. El índice estable es la posición del grupo en la lista completa ordenada. Su paridad sumada a la ronda alterna AB y BA. El orden entre familias se alterna y la recuperable invierte el orden del compilador dentro de la tarea. Cada rama tiene ocho pares de cada orden tras dos calentamientos. La réplica suma 1000 a la semilla e invierte el orden inicial, conservando el índice estable. El archivo JSONL se confirma por grupo completo, encadenando huellas a la identidad del banco. Si se interrumpe, repetir la misma orden. El registro de eventos conserva la interrupción, los fragmentos incompletos y los reinicios.

El proceso medido es nuevo en cada lote y hereda solo `PATH=/usr/bin:/bin`, `LC_ALL=C` y `TZ=UTC`. El reloj interno es `time.Ticks`. [El lanzador del ejemplo](launch_example.c) mide con `CLOCK_MONOTONIC` cada hijo completo hasta reunir al menos 250 ms, sin incluir la verificación de bytes y el borrado entre hijos. Se usa caché del sistema sin sincronización física explícita. Cada lote registra máximo residente de `wait4` en KiB, control vacío y control sin códec. [El control de E/S](io_control.c) usa los mismos tamaños de lectura y escritura del ejemplo, dos búferes, salida de ceros, temporal y publicación. Al ser un programa C carece de la inicialización del runtime Nexo. No se restan los máximos de procesos distintos.

Se repiten los grupos con mediana del cociente pareado superior a 1,10 y los aumentos de mediana de RSS. Se incluyen ambas escalas de RAM si hay una alerta de memoria en cualquiera de ellas. RAM no clasifica velocidad. El exceso de tiempo repetido para el mismo par y caso impide el PASS. Cerrar la ventana antes de ejecutar los perfiles instrumentados.

```sh
python3 -B "$m/profile.py" "$work"
```

[profile.py](profile.py) aplica `-pg` sobre el C emitido y conserva perfiles separados de las ramas con alerta de tiempo. En el ejemplo, cada hijo reemplaza su propio archivo de instrumentación y el perfil corresponde al último. Las comprobaciones de cada salida y la serie ordinaria permanecen independientes de esa instrumentación.
