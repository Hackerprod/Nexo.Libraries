# Ensayo de salida de archivos de Compression 0.2.0

El [apéndice](../../docs/propuesta-correccion-constructores.md) y el [dictamen de B](../../docs/validacion-propuesta-correccion-constructores.md) fijan la selección y las condiciones del ensayo en Linux con Nexo 0.9.0, revisión `07ac8865adada732f82f264d90a5fce9d33709a0`. La [primera comparación](../../docs/comparacion-migracion.md) y el [cierre de los constructores](../../docs/correccion-constructores.md) conservan sus fuentes, decisiones y datos. El nuevo ensayo mantiene las 175 rutas de cada extracción en carpetas privadas. Los clientes de referencia se toman de Git, con independencia de la versión instalada o del contenido posterior de las rutas activas.

## Qué se compara

| Rama | Trabajador | Ejemplo |
|---|---|---|
| O | Entrega original `21d0767` | Original |
| K | Núcleo `5409fb7` con los tres bloqueos regenerados | Mismo cambio de núcleo |
| V | [Prefijos de la lista por vista](candidates/V-worker.n.in) | [Vista al añadir](candidates/V-example.n.in) |
| W | [Un escritor por operación](candidates/W-worker.n.in) | [Un escritor hasta Finish](candidates/W-example.n.in) |
| G | Mismo binario, mismo C y misma fuente que W | [Guardas y primer error](candidates/G-example.n.in) |

De K a V o W, solo difieren `bench/nexo/main.n` y `examples/consumer/main.n`. De W a G solo difiere el ejemplo. [clients.py](clients.py) comprueba los objetos originales, las once diferencias de K y las cinco entradas completas de los clientes. Los constructores, sus estados, sus límites, la lógica de avance, las entradas y los bloqueos de K permanecen idénticos a lo validado en `187edd234b09d03e07ab1c09031115cc637dbe48`. Las pruebas de presión, direcciones, costes, límites, cruces, divergencias y ambos compiladores siguen disponibles en el [banco de construcción](../correction/README.md). Validar primero ese corte.

El trabajador procesa 78 claves generales, incluidas 28 de archivo y 12 de RAM, más 16 sumideros. Para cada clave se contrastan K/O, V/O, V/K, W/O, W/K y W/V. Para los tres procesos del ejemplo se añaden G/O, G/K, G/V y G/W. Son 594 contrastes entre ramas por serie completa, 522 de ellos sujetos a la puerta de tiempo. Las variantes intermedias preservan anomalías conocidas y se usan solo en directorios desechables. Incluirlas permite atribuir por separado los efectos del núcleo, las vistas, el escritor y las consultas del ejemplo.

Los modos de memoria completa y mensajes, y el ejemplo, mantienen límites de 64 MiB de entrada y 256 MiB de salida. El trabajador usa 512 MiB por sentido al ejecutar `Work`, excepto el sumidero, que termina antes de construir un estado. En un archivo se cuentan ambas aperturas de datos. En una captura del flujo solo se cuenta la escritura, con entrada residente. El flujo medido calcula su huella sin escribir el archivo de comprobación.

## Leer una entrega

Ejecutar desde la raíz del paquete con el historial completo y Python 3.12, sin `-O`. Para D, usar su carpeta y su identificador. El segundo programa trabaja en una copia temporal del informe.

```sh
set -eu
d=bench/fileio
report="$d/results-c"
(cd "$report" && sha256sum --check --quiet SHA256SUMS && sha256sum SHA256SUMS)
python3 -B bench/verify_fileio.py "$report" --owner C
python3 -B bench/test_verify_fileio.py "$report" --owner C
python3 -B "$d/resident_io.py" "$report" "$d/memory-c" --owner C
```

[verify_fileio.py](../verify_fileio.py) reconstruye desde el historial la selección y los acumuladores. Recalcula el orden a partir de las rotaciones explícitas de cuatro y cinco posiciones sin importar el planificador. Exige longitudes y tipos de los controles, identidades, índices, sellos, referencias y eventos. Vuelve a recorrer las entregas de los ejemplos y todas las alertas. [test_verify_fileio.py](../test_verify_fileio.py) altera referencias, comparadores, controles, muestras, diagnósticos, reinicios, tablas y perfiles. Recalcula los sellos y el manifiesto. Una excepción imprevista hace fallar la prueba negativa. Cualquier exceso de tiempo repetido produce salida de fallo en el verificador. Leer siempre el análisis de memoria antes de decidir.

## Crear preparativos independientes

Definir `NEXO_REF_B` con la ruta del árbol limpio de `07ac8865` y `NEXO_EXE_B` con el ejecutable construido a partir de ese árbol. Se cotejan ambas identidades y la versión de la CLI. Se necesitan GCC, binutils, glibc 2.41, strace 6.13, el entorno Linux x86-64 con páginas de 4096 bytes y acceso a `/proc`. El corpus procede de la preparación previa de construcción de ese revisor. `previous` es la ruta absoluta de ese trabajo y `work` una carpeta nueva, absoluta y privada, fuera del paquete. `cpu` identifica un procesador lógico disponible. Los lanzadores ejecutan los hijos con `PATH=/usr/bin:/bin`, `LC_ALL=C` y `TZ=UTC`.

```sh
set -eu
umask 077
owner=C
d=bench/fileio
export NEXO_REF=$NEXO_REF_B NEXO_EXE=$NEXO_EXE_B WORK=$work
export PATH="$(dirname "$NEXO_EXE"):$PATH"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 LC_ALL=C.UTF-8 TZ=UTC
export TMPDIR="$work/tmp" NEXO_CACHE="$work/nexo"
mkdir -p "$TMPDIR" "$work/probes"
python3 -B "$d/prepare_io.py" "$work" assets "$previous/O/assets/sources"
for p in O K V W G
do
    python3 -B "$d/prepare_io.py" "$work" prepare "$p"
    python3 -B "$d/prepare_io.py" "$work" contracts "$p"
    python3 -B "$d/prepare_io.py" "$work" check "$p"
    python3 -B "$d/delivery.py" "$work" "$p"
    python3 -B "$d/controls.py" "$work" "$p"
done
python3 -B "$d/cli_examples.py"
python3 -B "$d/guards.py" "$work"
python3 -B "$d/guards.py" "$work" --verify
python3 -B "$d/worker_io.py" "$work"
python3 -B "$d/test_io.py"
taskset -c "$cpu" python3 -B "$d/resident_io.py" "$work" "$work/pilot" --owner "$owner" --collect "$work" --pilot
```

[prepare_io.py](prepare_io.py) compila con `nexo build --no-hot` y `--emit-c`, comprueba bloqueos, formato, pruebas, contratos y costes. Para los cuatro trabajadores coteja 425 capturas por ejecutable con la salida histórica, el consumo, límites y bloques, incluido el flujo de control de 8 y 128 MiB. En cada variante registra las entregas físicas y las llamadas de apertura, cierre y publicación. [delivery.py](delivery.py) conserva cuerpos relevantes del C y del desensamblado. Los ajustes explícitos de `rsp` y las llamadas directas ayudan a localizar diferencias. Puede haber funciones integradas, otras instrucciones que modifican la pila y rutas que nunca se ejecutan.

[write_view.c](write_view.c) incluye el C emitido sin editar con `-DNX_AUDIT`. Contrasta los tamaños 0, 1, 1024, 65.535 y 65.536, número de reservas, bytes y dirección entregada a `write`. Para O, K y V llama a `Save`. Para W y G abre un escritor, prueba sus vistas y comprueba el cierre. En estas ramas se inspecciona además el paso del puntero real de la lista a la vista en `Stream` y en ambas instancias de `Part`. El ensayo aislado no incluye la construcción del códec. Se separan sus resultados de las trazas de las operaciones completas.

Los [33 controles previos por rama](controls.md) conservan sus expectativas originales y los ordinales propios del escritor único. [worker_io.py](worker_io.py) prueba archivo y captura de flujo con W, incluso sin producir bytes, con fallos al abrir, leer, escribir y cerrar. Un error del trabajador debe impedir la emisión de estadísticas de éxito. El banco usa archivos desechables. La publicación del ejemplo tiene un contrato adicional.

[guards.py](guards.py) compara la CLI original, la protegida, la reproducción de [#88](https://github.com/Hackerprod/Nexo/issues/88) y una copia que imprime el entero devuelto por `Extract` y su detalle. Usa una carpeta privada distinta para cada proceso. Se registran identificadores de archivo, bytes, destinos de enlaces, salidas y trazas de las rutas absolutas. Se normaliza la raíz de cada caso. Los ordinales se cuentan entre las llamadas filtradas por `-P` de cada ejecución. Antes de provocar errores se comprueban los recorridos ordinarios. Debe aparecer `INJECTED` en la llamada y la ruta previstas, y debe faltar al usar el ordinal 99. Los ensayos con [after_close.c](after_close.c) alteran deliberadamente nombres privados solo después del cierre real y dejan una marca en la salida del control.

La protección de G cubre nombres ordinarios en una carpeta propia, sin escritores concurrentes ni enlaces no controlados. `Size` sigue enlaces. El caso de destino colgante puede reemplazar el enlace. Si el temporal es un enlace colgante puede crearse su referente y terminar publicado el enlace. La comprobación está separada de la creación y la sustitución. [#90](https://github.com/Hackerprod/Nexo/issues/90) sigue limitando la creación exclusiva y [#88](https://github.com/Hackerprod/Nexo/issues/88) las consultas internas al renombrar. El cierre no acredita persistencia física. Se distingue un borrado intentado de uno que realmente retiró la entrada.

## Fijación y ejecución

El [ensayo sintético](test_io.py) no ejecuta el producto. En carpetas efímeras contrasta las dos semillas, las dos escalas de RAM, el límite exacto, una interrupción y el rechazo de una copia añadida a un registro reencadenado. La preparación guarda los informes, las huellas de las fuentes expandidas y las de cada instrumento. [admission.py](admission.py) los verifica antes de la serie. La carpeta de candidatos se fija en un corte previo. Solo al crear un banco nuevo, sin manifiesto de ese propietario, ejecutar el cierre en ese corte.

```sh
python3 -B "$d/seal_io.py" "$work" --owner "$owner"
```

Para reproducir una entrega ya fijada, conservar sus datos y el manifiesto originales. Una medición independiente exige otro registro de preparación, con su propio propietario y corte de Git. El ejecutor exige que el SHA activo contenga el banco y que su padre sea el corte declarado. Tras publicar el banco y reservar una ventana sin otras cargas, ejecutar en una única CPU.

```sh
taskset -c "$cpu" python3 -B "$d/series_io.py" "$work" --owner "$owner" --cpu "$cpu"
taskset -c "$cpu" python3 -B "$d/series_io.py" "$work" --owner "$owner" --cpu "$cpu" --measure
```

La primera orden comprueba identidades y 391 controles de entrada y salida sin códec. La segunda inicia las series. Cada operación se ejecuta con el asignador ordinario, datos residentes y la caché de archivos del sistema, sin vaciarla entre lotes. La comparación mantiene procesos nuevos por lote. Antes del intervalo se enlaza y verifica el origen. Los trabajadores miden con `time.Ticks`. El ejemplo usa `CLOCK_MONOTONIC` en el padre por cada hijo y verifica y elimina el archivo entero fuera del intervalo. Se conservan hijos, bytes, contadores, sumas y máximos de memoria. El control de E/S del ejemplo reproduce la sucesión de lecturas y escrituras, creando una sola vez y añadiendo por entrega en las ramas antiguas o manteniendo un descriptor abierto en W y G.

La serie principal comprende 7038 lotes de al menos 250.000.000 ns. Incluye dos rondas de calentamiento y dieciséis medidas. En cada ronda se barajan las claves activas ordenadas con `random.Random(seed + r + 1000*t)`. C usa `0x1951c507` y D `0x1951d507`, con `t` igual a cero en la primera serie y uno en la réplica. El orden se rota a la izquierda `(i + r//2) % longitud` posiciones y se invierte si `(i + r + t) % 2` vale uno. El índice `i` pertenece siempre a la lista completa. Las variantes de una clave se mantienen contiguas. Cada orden relativo se observa ocho veces. La posición absoluta se publica por ronda.

Los grupos completos se encadenan desde el SHA de la identidad. Si se interrumpe una serie, conservar el registro y repetir la orden con `--measure`. Se vuelve a comprobar el prefijo, se guarda la cola truncada y se continúa desde el primer grupo incompleto. Los eventos y resultados parciales se conservan aparte. Ante una discrepancia de identidad o recuentos, detener la campaña.

Se calculan con fracciones exactas las latencias por operación y los cocientes de cada pareja dentro de una ronda. El umbral es estrictamente mayor que 11/10 para la mediana de los 16 cocientes. Los controles de RAM se deciden solo por memoria. Según la [precisión de A](../../docs/precision-memoria-archivos.md) y la [validación de B](../../docs/validacion-precision-memoria-archivos.md), cada subida estricta de mediana de `rss`, `idle` o `empty` activa la réplica de forma independiente. Se comparan las sumas de los puestos 8.º y 9.º en ambos lados. La igualdad no activa un motivo. Los 594 pares entre variantes y los 24 entre escalas suman 618 por campo, 1854 contrastes de memoria. Se conserva cada motivo de ambas series, con una sola réplica de la unión de claves iniciales. Para cada alerta se repite la clave entera con todas sus ramas, acoplando las escalas de 8 y 128 MiB si corresponde. Una mediana superior al límite en ambas series para el mismo par y la misma clave exige FAIL. Se conservan alertas aisladas y nuevas, las dos mitades, los dos órdenes, mediana, desviación absoluta mediana, extremos, MiB/s y posiciones. El intervalo entre el cuarto y decimotercer cociente tiene cobertura puntual del 97,87 % bajo independencia, continuidad y mediana común. Si contiene 1 no acredita mejora. Alcanzar 1,10 deja abierta esa pérdida.

Ante un fallo de la puerta de tiempo, conservar el estado de salida y completar igualmente los perfiles y el informe. Investigar por separado un exceso nuevo o un intervalo persistentemente por encima de 1. Los perfiles usan el mismo C, `-pg` y gprof. Para el ejemplo se acumulan todos los procesos instrumentados de un lote. Estos datos se guardan aparte.

```sh
taskset -c "$cpu" python3 -B "$d/profile_io.py" "$work"
python3 -B bench/verify_fileio.py "$work/evidence" --owner "$owner" --write
python3 -B bench/test_verify_fileio.py "$work/evidence" --owner "$owner"
```

## Diagnóstico separado de memoria

Para la serie ordinaria, `rss` es el máximo por hijo de `wait4` en KiB. En el ejemplo se conserva cada hijo y el máximo del lote. `idle` es el control sin códec y `empty` el control de proceso vacío. Se tabulan sin restarlos, con diferencias entre medianas y las dieciséis diferencias pareadas. Las subidas sin explicar o el crecimiento interno del códec impiden cerrar.

[resident_io.py](resident_io.py) ejecuta dos pasadas de las 97 claves, 391 operaciones y sus 391 controles sin códec por pasada y 40 procesos vacíos en total, ocho por variante fuera de las dos pasadas. Los 1604 hijos son independientes de las medidas. En el trabajador el objetivo de una sola operación es 1 ns para usar el flujo real sin escribir una captura. Se exige una sola llamada y se descarta el intervalo interno. Se comprueban los resultados y las huellas de los archivos. La sonda de aplicación usa el lanzador ordinario de memoria sin el reloj externo.

```sh
taskset -c "$cpu" python3 -B "$d/resident_io.py" "$work/evidence" "$work/memory" --owner "$owner" --collect "$work"
python3 -B "$d/resident_io.py" "$work/evidence" "$work/memory" --owner "$owner"
```

Se cotejan PID, padre, identidad del ejecutable y argumentos de los dos procesos. Se conservan la llamada y el retorno de `wait4`, los contadores de `status` y las regiones de `smaps` del mismo hijo en fases concretas. `release` precede a devolver páginas de la pila de trabajo. `exit` precede a salir. `index` precede a liberar el mapa del índice Fast. `large`, cuando existe, designa la primera devolución observada en el hilo de un mapa de al menos 1 MiB, sin adjudicarlo a una lista concreta. Se comprueba el número de llamada al sistema antes y después de cada captura. Las pausas de strace hacen que el ensayo solo sirva para diagnóstico. Las instantáneas parciales, los máximos notificados y la suma de mapas pueden discrepar. Una discrepancia medida no basta para atribuir su origen al núcleo Linux ni para corregir un máximo publicado.

## Controles de preparación de C

El registro de C conserva los [pilotos e incidencias](results-c/preparation/probes/report/pilots/README.md) por separado de las series. El piloto completo comprueba dieciséis hijos. La primera verificación del cliente G detectó cuatro dependencias adicionales en el informe de confianza, todas privadas de `std.prelude` y alcanzables desde `app.Report`. El control exige las fichas completas de `app_last`, `app_detail`, `app_exit_status` y `app_exit_text` de esta revisión y la igualdad del resto del informe con K. No cambian las dependencias de la biblioteca.

El piloto del trabajador compara identidades de programa, bloqueos y entregas reales. Para cotejar las trazas de O, K y V se normalizan la dirección impresa por una lectura fallida y el PID del emisor de SIGXFSZ. La traza de cada ejecución conserva ambos valores. Los [negativos de memoria](../test_verify_fileio.py) alteran copias reencadenadas para exigir rechazo de la omisión de una subida aislada de cada campo, de la equiparación de un empate con una subida, de una escala ausente y de la resta de controles. Figuran también en la comprobación sintética previa al reloj.
