# Construcción recuperable de Compression 0.2.0

Este ensayo comprueba la corrección K del [apéndice de A](../../docs/propuesta-correccion-constructores.md), con las [condiciones de B](../../docs/validacion-propuesta-correccion-constructores.md). Conserva el [FAIL del primer corte](../../docs/comparacion-migracion.md). La referencia de tiempo se obtiene de ejecuciones contemporáneas de O. Las series cerradas aportan entradas, comprobaciones y diagnósticos.

Cada identificación de tres letras se lee en orden de izquierda a derecha.

| Posición | Primera opción | Segunda opción |
|---|---|---|
| Familia | L, clásica | R, recuperable |
| Producto | O, entrega original `21d076782fa7366942353c1609618c8b67202fbd` | K, corrección fijada en [baseline.py](baseline.py) |
| Compilador | A, `bc58b9b20bae1bdea09893579591d61b54f5f867` | B, `07ac8865adada732f82f264d90a5fce9d33709a0` |

Por ejemplo, RKB/LKB compara en 07ac8865 la construcción recuperable con la clásica del mismo producto corregido. En RKB/LOB se mantiene el numerador y se usa el clásico de la entrega original.

## Recalcular un corte publicado

Desde la raíz de Nexo.Compression, en Linux con Python 3.12, historial completo y aserciones activas. Sustituir `C` por `D` y elegir su carpeta para una auditoría de ese propietario.

```sh
evidence=bench/correction/results-c
(cd "$evidence" && sha256sum --check --quiet SHA256SUMS && sha256sum SHA256SUMS)
python3 -B bench/verify_correction.py "$evidence" --owner C
python3 -B bench/test_verify_correction.py "$evidence" --owner C
```

El [verificador](../verify_correction.py) comprueba la preparación contra el inventario publicado antes del reloj. Reconstruye la selección desde la entrega original. Genera el orden con una tabla de cuatro permutaciones que se invierten según clave, ronda y serie. Calcula las catorce comparaciones por tarea sin importar el planificador. También exige el orden de los eventos, las muestras completas, los perfiles y las tablas. Devuelve estado 1 si detecta un exceso bloqueante o si hay un encarecimiento persistente del clásico que requiere investigación. La causa concreta figura en la salida y en `decision.json`. Una aserción fallida supone un error de auditoría.

[Las alteraciones deliberadas](../test_verify_correction.py) se aplican a una copia privada. Cada alteración de una serie se vuelve a encadenar. Si cambia la identidad, se encadenan de nuevo ambas series. Siempre se recalcula el manifiesto y se exige que la copia restaurada supere la auditoría. La comprobación de [history.py](history.py) incluye los 27 controles de la primera comparación y confirma expresamente sus cuatro excesos repetidos.

## Preparación de una campaña nueva

Reservar una carpeta privada para cada revisor y dos entornos de compilación dentro de ella. Se necesitan los [compiladores y oráculos del primer corte](../migration/README.md#preparación), el [entorno de diagnóstico](../diagnostico/README.md#generar-controles-desde-los-binarios-originales) y un sistema de archivos con enlaces duros. Definir `work` como una ruta absoluta nueva fuera del repositorio. Exportar `NEXO_REF_A`, `NEXO_REF_B`, `NEXO_EXE_A`, `NEXO_EXE_B` y `ARCHIVES`. Preparar dos cachés privadas de Cargo con las dependencias bloqueadas antes de usar el modo sin red. Si Valgrind está en un prefijo privado, incluir su directorio de programas en PATH y exportar VALGRIND_LIB como en la guía de diagnóstico.

```sh
set -eu
mkdir -p "$work"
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
    export CARGO_TARGET_DIR="$work/target-$1" CARGO_HOME="$work/cargo-$1"
    export GOCACHE="$work/go-$1" GOPATH="$work/path-$1"
    mkdir -p "$TMPDIR"
    command -v nexo
    nexo version --json
}
c=bench/correction
m=bench/migration
owner=C
select_compiler A
python3 -B "$c/test_plan.py"
python3 -B "$c/history.py" "$work"
for side in A B; do
    select_compiler "$side"
    python3 -B "$c/setup_core.py" "$work" K "$side"
    python3 -B "$c/contracts.py" "$work" "$side"
    python3 -B "$m/stage.py" "$work/K" init "$side"
    python3 -B "$c/setup_core.py" "$work" O "$side"
    python3 -B "$m/stage.py" "$work/O" init "$side"
    python3 -B "$c/mechanism.py" "$work" "$side"
    python3 -B "$c/footprint.py" "$work" "$side"
done
python3 -B "$c/mechanism.py" "$work" tables
python3 -B "$c/footprint.py" "$work" tables
```

[setup_core.py](setup_core.py) prueba la identidad correcta y la intercambiada antes de compilar. Extrae los 175 archivos originales para cada combinación. En K sustituye únicamente las ocho fuentes autorizadas y comprueba el rechazo de los tres bloqueos antes de regenerarlos con `nexo lock`. Contrasta los once resultados con los objetos de Git. Para el primer ensayo previo a publicar K se usó en ese paso `--private "$candidate"` con una carpeta que contenía solo las ocho fuentes. Tras publicar K se cotejan de nuevo los 175 objetos por SHA con los preparados, incluidas las fuentes de los ejecutables y sus clientes.

[contracts.py](contracts.py) conserva los informes completos de las cuatro raíces. Las únicas variaciones permitidas en el núcleo afectan a la visibilidad interna de los siete inicializadores, la retirada de siete envolturas y las cadenas directas de los dos constructores recuperables. Se excluyen las posiciones de la comparación y se comprueba la inaccesibilidad de `engine.Min` y de cada inicializador desde el cliente.

[emission.py](emission.py) guarda los cuerpos de C relevantes intactos y una huella auxiliar tras sustituir los números internos de funciones, tipos de resultado, destructores y líneas de origen de los diagnósticos de llamada y de pila. [mechanism.py](mechanism.py) combina el desensamblado real con las posiciones de Callgrind 3.24, el objetivo −2 de tres ciclos y dieciséis niveles de contexto. Los registros que siguen a `calls=` son inclusivos y quedan fuera de la suma de eventos propios. Esta suma debe coincidir con los tres totales de Callgrind. El recuento incluye las particiones frías identificadas por dirección.

- `work.tsv` reproduce las columnas históricas de `Work`. `frame_dr` y `frame_dw` indican operandos explícitos con desplazamiento negativo desde rbp. `xmm_dr` y `xmm_dw` son su subconjunto de 128 bits.
- `functions.tsv` y `groups.tsv` desglosan los eventos por símbolo, contexto y función del recorrido, con accesos directos desde rbp o rsp, indirectos, vectoriales e implícitos. `construction.tsv` reúne el trabajo de la construcción en el ejecutable. Las transferencias `rep movs` se cuentan por las lecturas y escrituras ejecutadas. Los bytes explícitos se estiman por ancho del operando y recuento de accesos. Se presentan por separado `rep stos`, el relleno con `memset` y el asignador. Las instrucciones, lecturas y escrituras incluyen también el resto de eventos del grupo. Estos contadores orientan el diagnóstico. La latencia se comprueba después en los ejecutables ordinarios.
- [footprint.py](footprint.py) captura las páginas de los ocho binarios justo antes de que el hilo entregue las páginas de su pila mediante `madvise`, con objetivos −1 y −2. `rss.tsv` muestra por separado la pila del hilo de Nexo, la principal, el ejecutable y las zonas anónimas. Esta captura al final del trabajo y el máximo del proceso completo que mide `wait4` corresponden a instantes distintos.

### Exactitud, presión y consumo

En C, `previous` apunta al directorio del primer ensayo ya cerrado. [generator.py](generator.py) registra el auxiliar de C que genera el corpus. Su macro `CHECK` incluye en el mensaje la ruta absoluta del archivo fuente. Por eso la huella del ejecutable completo depende del directorio de trabajo. Se conservan ambas huellas y se comprueba por separado la sección de código y cada intervalo situado fuera de la ruta con su relleno y de los veinte bytes del identificador de compilación. Los binarios originales se leen sin alterarlos. Cada revisor fija la huella completa del generador real y comprueba contra O todas las entradas, fuentes, versiones y bibliotecas.

```sh
select_compiler A
python3 -B "$m/stage.py" "$work/O" assets A --archives "$ARCHIVES"
mkdir -p "$work/K/assets"
cp -al "$work/O/assets/sources" "$work/K/assets/"
cp "$work/O/report/assets.json" "$work/K/report/assets.json"
if [ "$owner" = C ]; then
    python3 -B "$c/generator.py" "$work" --owner C --previous "$previous"
else
    python3 -B "$c/generator.py" "$work" --owner D
fi
for side in A B; do
    select_compiler "$side"
    python3 -B "$m/functional.py" "$work/K" "$side" compat
    python3 -B "$m/stage.py" "$work/O" check "$side"
    python3 -B "$m/stage.py" "$work/K" check "$side"
    python3 -B "$m/probes.py" "$work/K" "$side" contracts arithmetic cases
    for check in stdio extra limits files emitted; do
        python3 -B "$m/$check.py" "$work/K" "$side"
    done
    python3 -B "$m/functional.py" "$work/K" "$side" cross --archives "$ARCHIVES"
done
python3 -B "$c/review.py" "$work"
```

El corpus se genera una sola vez en O. Se comprueban los 425 resultados de cada producto en cada compilador. En K se repiten los controles funcionales del [banco original](../migration/README.md) y los cruces completos, incluido el adaptador de una sola revisión para `compat.py`. Se mantienen los 64 MiB de entrada y 256 MiB de salida predeterminados en los constructores, el ejemplo y `Own`. En el trabajador general `Work` emplea 512 MiB por sentido y el sumidero termina antes del códec.

[maps.py](maps.py) reproduce las trazas de cada petición y devolución por tamaño y dirección con la calibración de cada ejecutable. [review.py](review.py) usa las comprobaciones de `observations.py` sobre la proyección de K una vez comparada con Git. Se conservan los registros originales. Los bloqueos de K se cotejan con sus propios objetos.

### Cierre previo y reloj

El revisor prepara su inventario una sola vez. C publica `prepared-c.json` con los instrumentos de este banco en un hijo directo del corte del producto K. D usa sus propios directorios y un nuevo corte con `prepared-d.json`. Elegir la CPU permitida y conservar el mismo entorno durante las dos series. El primer comando del planificador comprueba las huellas y los controles sin códec.

```sh
python3 -B "$c/freeze.py" "$work" --owner "$owner"
# Publicar el banco y su inventario antes de continuar.
python3 -B "$c/constructors.py" "$work" --owner "$owner" --cpu "$cpu"
# Iniciar solo en la ventana exclusiva concedida.
python3 -B "$c/constructors.py" "$work" --owner "$owner" --cpu "$cpu" --measure
```

El [planificador](constructors.py) comienza una serie inicial y una réplica completa de 1296 lotes cada una. Cada tarea mantiene juntas sus ocho variantes. Se usan `0x1951c407` en C y `0x1951d407` en D, más la ronda y 1000 en la réplica. Los dos calentamientos y las 16 rondas útiles reúnen al menos 250 ms por lote, acumulando operaciones completas con `time.Ticks`. Cada lote se ejecuta en un hijo nuevo con el asignador ordinario, entrada residente, caché del sistema y sin instrumentación. El máximo en KiB, el control vacío y el control sin códec se registran por separado. Las interrupciones se conservan en `events.jsonl`. Reanudar con la misma orden en idénticas condiciones. Se verifica todo el prefijo encadenado y se guarda cualquier fragmento incompleto antes de reanudar desde el primer grupo pendiente.

Tras cerrar la ventana ordinaria, reservar los perfiles instrumentados por separado. Incluso si falla el umbral, conservar las dos series, sus perfiles y el dictamen.

```sh
python3 -B "$c/profiles.py" "$work"
python3 -B bench/verify_correction.py "$work/evidence" --owner "$owner" --write
python3 -B bench/test_verify_correction.py "$work/evidence" --owner "$owner"
(cd "$work/evidence" && sha256sum --check --quiet SHA256SUMS && sha256sum SHA256SUMS)
```

Los [perfiles](profiles.py) se obtienen con GCC y `-pg` sobre el C comprobado. Se cubren siempre crear Decoder, Decoder vacío y crear Store, además de cada alerta de ambas series y cada pérdida persistente con límite inferior superior a uno. Se conserva el texto íntegro de GNU gprof en gzip.

`summary.tsv` contiene latencias, tasas por MiB sin comprimir donde procede, tamaños, medianas, MAD, extremos y máximos residentes. `ratios.tsv` usa las 16 fracciones exactas de la misma ronda. Publica mediana, intervalo entre el cuarto y el decimotercer cociente ordenado, órdenes y mitades. `positions.tsv` enumera el orden real de las ocho variantes. `memory.tsv` diferencia las medianas y las diferencias pareadas de cada control y del hijo medido.

Una mediana superior a 11/10 en ambas series del mismo par de K y tarea bloquea la adopción. Las cuatro comparaciones de control de O se conservan aparte de las diez condiciones de K por tarea. La incertidumbre del intervalo se explica en el [apéndice](../../docs/propuesta-correccion-constructores.md#reglas-de-decisión). También se investiga una pérdida del clásico por debajo del umbral y cualquier incremento de memoria. El dictamen de este corte solo se refiere a la construcción. La publicación de archivos y la revisión independiente corresponden a fases posteriores.
