# Banco histórico de Nexo.Compression 0.1.0

El [banco de 0.2.0](init/README.md) mide por separado el cambio en los constructores zlib. Para revisar esas mediciones desde la raíz del paquete ejecuta `python3 -B bench/init/verify.py`. El resto de esta página corresponde a 0.1.0.

Los [resultados](results/README.md) reúnen tamaños, latencias, rendimiento y memoria máxima. Para comparar una combinación concreta, buscar su clave en [medidas.tsv](results/medidas.tsv). Cada fila enlaza por esa clave con el [registro de entradas y salidas](results/cases.json) y las [muestras individuales](results/samples). Los códigos de los trabajadores y sus dependencias solo intervienen en las pruebas.

## Auditar sin compilar

El verificador histórico comprueba las fuentes y los bloqueos de 0.1.0. Desde la raíz del repositorio, con Python 3.12.14, extrae el paquete por SHA en un directorio vacío. No hace falta red ni regenerar los archivos de entrada.

```sh
dest=$(mktemp -d)
git archive 142e0be56c4ead06e9ec0c28fc455f3c37dfa58b -- Nexo.Compression | tar -xf - -C "$dest"
(cd "$dest/Nexo.Compression" && python3 -B bench/verify.py && cd bench/results && sha256sum --check SHA256SUMS)
```

El verificador genera de nuevo Z, R, L, P, los mensajes y el caso de colisiones C. Revisa las huellas de las fuentes de trabajo, el plan completo, los tamaños de referencia, la identidad de cada archivo entre lectores, los tipos de bloque, el uso de parejas, la cota de salida, los recuentos, los controles de memoria y las aperturas y copias de archivo. Reconstruye el orden exacto de las rondas y sus validaciones, aplica los dos calentamientos y recalcula las tablas y el resumen en memoria para contrastarlos byte por byte. Las huellas detectan cambios respecto de lo publicado. Repetir la preparación permite contrastar además el contenido de los archivos originales y comprimidos.

## Repetir el banco

Ejecuta los comandos siguientes desde `Nexo.Compression` en una copia de Git de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. Para el piloto A/B conserva el historial hasta `45c254a`. Usar Linux x86-64, una CPU lógica permitida y libre, Nexo 0.9.0 en la revisión [4badaa41](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680), Go 1.27.5, GCC, ar, Rust, Cargo, Python y GNU gzip. Las versiones completas y las instrucciones de CPU están en [system.json](results/system.json). Preparar las dos [distribuciones C verificadas](../tests/README.md#escritura-y-cruces-con-versiones-fijadas) en una carpeta externa. Se usan los nombres `zlib.tar.gz` y `libdeflate.tar.gz`.

```sh
export NEXO_REF=/ruta/al/repositorio/Nexo
export PATH="/ruta/al/directorio/del/ejecutable/nexo:$PATH"
archives=/ruta/a/las/distribuciones
work=$(mktemp -d)
export CARGO_TARGET_DIR="$work/cargo-target"
cargo fetch --locked --manifest-path bench/rust/Cargo.toml
python3 -B bench/run.py "$work" --cpu 2 --archives "$archives" --build --prepare
python3 -B bench/resume.py "$work"
python3 -B bench/verify.py --against "$work"
python3 -B bench/pilot.py "$work" "$work/pilot" --cpu 2
python3 -B bench/run.py "$work" --cpu 2 --measure
python3 -B bench/components.py "$work"
python3 -B bench/crosscheck.py "$work"
python3 -B bench/repeat_ram.py "$work"
python3 -B bench/verify.py "$work" --pilot "$work/pilot" --publish "$work/resultados"
python3 -B bench/verify.py "$work/resultados"
```

La ruta de `nexo` debe seleccionar el ejecutable de la revisión indicada. La serie publicada usó la CPU lógica 2. Para elegir otra, cambiar los tres argumentos `--cpu`. Los comandos de Cargo posteriores a `fetch` usan el bloqueo y la caché local. Si la caché ya se preparó, puede omitirse la descarga. El comparador `--against` exige que la preparación coincida exactamente con la publicada, incluido el zlib que utiliza Python. Guardar otra serie si cambian las versiones.

La preparación valida las 2.180 configuraciones antes de cronometrar. Para observar el avance, `python3 -B bench/verify.py "$work" --progress` comprueba las muestras disponibles sin escribir en el banco. Para repetir una fase individual se puede añadir, por ejemplo, `--phases flujo4` a `--measure`. Se necesitan todas las fases para publicar el informe. La duración conjunta es de decenas de minutos. El tiempo mínimo útil de los lotes principales y controles de flujo juntos ya supera los 37 minutos.

### Interrupciones

- Si una preparación se interrumpe después de guardar `system.json`, volver a ejecutar `run.py` con `--prepare` y la misma CPU. La compilación con `--build` necesita un destino nuevo.
- Para continuar una medida, ejecutar otra vez `python3 -B bench/run.py "$work" --cpu 2 --measure`. Mantener el entorno, el núcleo y la carpeta. El bloqueo de proceso impide que dos organizadores usen el mismo directorio a la vez.
- Antes de continuar se cotejan los binarios y las fuentes, las versiones, el núcleo, los límites, la CPU, la semilla, las entradas y los archivos de referencia del sumidero. Cada fila completa se identifica con SHA-256 de los campos y las huellas de los tres manifiestos. Una fila final truncada se vuelve a medir. Se rechazan filas completas con huella u orden alterados.
- Cada TSV se escribe por línea y se sincroniza cada 50 muestras y al cerrar la fase. [events.jsonl](results/samples/events.jsonl) registra inicio, posición de reinicio, fallo y fin de fase. Un fallo de trabajador detiene la serie. El verificador de publicación rechaza las series con errores. `resume.py` simula una interrupción, una escritura parcial y alteraciones en un directorio temporal ajeno a los datos oficiales.

## Qué mide cada fila

La clave tiene los campos `fase.operación.formato.datos.variante.motor.nivel`. La operación `c` comprime y `d` descomprime. El formato se fija sin detección automática. Los números de nivel solo tienen significado en su motor.

| Motor | Opciones de escritura | Ejecución |
|---|---|---|
| Nexo | 1 Fast, 0 Store | `nexo build --no-hot`. Sin dependencias externas del códec |
| zlib 1.4 | 11 identifica nivel 1 con Z_FIXED. También 1, 6 y 9 con estrategia normal | `deflateInit2` con memLevel 8. Ventanas −15, 15 y 31. Se contrastan encabezado y versión enlazada |
| libdeflate 1.27 | 1, 6 y 12 | Búfer completo. La cabecera verificada y el archivo estático proceden de la misma extracción |
| Go 1.27.5 | 1, −1 predeterminado y 9 | `go build`, `GOMAXPROCS=1`, paquetes `compress/flate`, `compress/zlib` y `compress/gzip` |
| Rust | 1, 6 predeterminado y 9 | `cargo build --offline --locked --release`, flate2 1.2.0 sin características predeterminadas y miniz_oxide 0.9.1 |
| GNU gzip 1.13 | 6 predeterminado | Referencia de archivo y proceso con `gzip -n -c` y `gzip -dc` |

Las dos referencias C se compilan con `gcc -O3 -DNDEBUG -std=gnu11` y se enlazan estáticamente, según [native.py](../tests/native.py). Cada motor conserva sus optimizaciones y su selección de instrucciones. Los datos de ejecución se registran por separado de la versión de zlib de Python 1.3.2, usada para la preparación.

### Entradas y referencias

[corpus.py](corpus.py) genera las cuatro entradas de la [propuesta](../docs/propuesta.md#7-banco-de-rendimiento-reproducible). Z tiene un MiB de ceros y R un MiB de ruido reproducible. L contiene registros de peticiones y P filas filtradas de grises. Los mensajes corresponden a prefijos de L desde cero hasta 65.536 bytes. C repite ABC seguido de un contador de cuatro bytes de menor a mayor peso, para agotar las cadenas de 16 candidatos.

Cada lectura usa una sola fuente común. `stored` procede de Python/zlib a nivel cero, `fixed` de zlib 1.4 a nivel 1 con Z_FIXED y `dynamic` del nivel 6. En R, ambos niveles eligieron almacenar. Por ello [run.py](run.py) genera en ese caso un bloque fijo y otro dinámico solo con literales. Las variantes `store` y `fast` proceden de Nexo. `multi` une dos miembros gzip generados independientemente a partir de las mitades de la entrada. `z6` es raw de Python/zlib a nivel 6 para los mensajes. La lectura completa incluye los dos miembros en `multi` y exige el fin del archivo.

[blockscan.py](../tests/blockscan.py) inspecciona las estructuras. El orden de `blocks.types` es almacenados, fijos y dinámicos. El control comprueba las 16 referencias de tamaño C, el contenido de todas las entradas y salidas con Python/zlib y los límites del escritor. [crosscheck.py](crosscheck.py) relee los flujos únicos con Go y Rust, o con GNU gzip para las salidas grandes de la serie incremental. En esta última verifica el flujo completo con una lectura por fragmentos, longitud y SHA-256. Los controles se ejecutan fuera del intervalo de medida y se guardan en [cross.tsv](results/cross.tsv).

## Protocolo de medida

El organizador usa un único núcleo y un proceso nuevo por motor, caso y ronda. La semilla `0x1951c3` ordena cada fase con el índice de la ronda y cien veces el índice de la fase. Se barajan claves ordenadas con `random.Random`. La ronda 0 y la 1 son de calentamiento. Las rondas 2 a 8 son las siete medidas. Cada proceso repite operaciones completas hasta acumular al menos 100.000.000 ns en `time.Ticks()`, `CLOCK_MONOTONIC`, `time.Since` o `Instant`. La creación del estado del códec, el cierre, las sumas del formato y la entrega de los bytes se incluyen en cada operación.

Las comparaciones externas quedan fuera del intervalo. En memoria se consume un byte de posición cambiante de cada resultado y se calcula FNV-1a sobre la última salida de cada lote. La columna `probe` suma esos bytes módulo 2³². El verificador reconstruye la suma a partir del original y, al comprimir, de las sumas de prefijo `longitud=valor` del archivo comprimido que guarda `cross.tsv`. Las salidas de los archivos también se verifican por SHA-256. Los flujos alimentan su sumidero durante cada operación. El contador de aperturas registra acciones del adaptador, sin incluir la carga inicial de la entrada residente ni las lecturas de control. No se reutiliza el estado del códec.

| Fase | Entrada, salida y trabajo incluido |
|---|---|
| `memoria` | Entrada residente. El inicio del intervalo precede a la creación del estado y la reserva del resultado. Nexo usa Encode o Decode, Go usa bytes.Buffer o io.ReadAll y Rust utiliza Vec. En compresión C reserva su cota. Para lectura zlib empieza en 8192 bytes y duplica cuando hace falta. libdeflate reserva 2 MiB por lectura, tope fijo suficiente para este corpus. Cada lector recorre todos los miembros |
| `conocido` | Mismas tareas sobre un destino preasignado fuera del intervalo. Todos reciben el tamaño exacto de salida más un byte para comprobar el fin incluso con destino lleno. El tamaño útil de la salida se comprueba contra `memoria` |
| `flujo64`, `flujo4` | Tramos de entrada y destino de hasta 65.536 o 4.096 bytes en las cuatro familias con flujo. El consumidor calcula FNV-1a de 32 bits, semilla 2166136261, xor de cada byte y multiplicación modular por 16777619. Se validan longitud y huella |
| `archivos` | Tramos de 65.536 en la interfaz de las bibliotecas, mismo directorio de trabajo y caché caliente, desde abrir hasta cerrar. Se sobrescribe la salida sin fsync de datos. GNU gzip incluye lanzar y esperar al proceso. Se escriben las opciones rápidas y se leen los archivos de variante dinámica y gzip de dos miembros |
| `mensajes` | Mismo modo de memoria completa sobre raw, con todas las opciones de escritura y una lectura común por motor |
| `ram` | Gzip, cortes de 65.536 y fuente residente de un solo MiB original, repetida 8 o 128 veces. La lectura repite el miembro comprimido y comprueba todos los miembros. El escritor genera un solo miembro. Los límites de Nexo suben a 512 MiB de entrada y salida, 65.536 bloques, 1024 miembros y 128 KiB por cabecera |

Los tamaños de tramo controlan la interfaz del trabajador. En C se limitan `avail_in` y `avail_out`, y en Nexo las vistas de `Feed` y `Finish`. En Go, el escritor recibe cortes de la entrada y el adaptador de salida parte las entregas antes de calcular FNV o escribir. Al descomprimir, `bufio.NewReaderSize` añade un búfer del tamaño de tramo. Se copia de la entrada residente al lector y se descuentan sus bytes pendientes del consumo. En Rust, `fill_buf` ofrece vistas acotadas de la entrada o del búfer de archivo. Se limita cada lectura del descompresor y se dividen las entregas del escritor. Los motores pueden usar sus propios búferes internos. En escritura de flujo de Go y Rust el adaptador puede consumir directamente la salida del códec, aunque el control y la prueba mantienen residente el mismo búfer de destino.

El coste del sumidero en `flujo64` y `flujo4` se mide también con los bytes de salida ya residentes. Se comparte un único control por motor, longitud máxima de tramo, huella de salida y ronda. El organizador valida su recuento y FNV. Se conserva el tiempo íntegro de la operación. Restar tiempos de procesos independientes ocultaría diferencias en caché y cortes. Las operaciones de memoria incremental también calculan FNV, quedan fuera de la clasificación de velocidad y solo se usan para estudiar el RSS.

Los archivos de Nexo requieren `fs.OpenRead`, `fs.WriteBytes` para vaciar la salida y `fs.AppendBytes` para cada entrega. Un prefijo parcial necesita una lista de su longitud exacta. Estos costes se reflejan en los tiempos de archivo y se cuentan en `aperturas`, `copias` y `bytes_copiados`. Véanse [Nexo#60](https://github.com/Hackerprod/Nexo/issues/60) y [Nexo#65](https://github.com/Hackerprod/Nexo/issues/65). Se intercambian bytes de prueba mediante archivos por [Nexo#66](https://github.com/Hackerprod/Nexo/issues/66).

### Memoria

[launch.c](launch.c) espera a un hijo mediante `wait4`. El intérprete de Python queda fuera del proceso cuyo máximo se mide. En esta máquina, el control vacío del lanzador dio 384 KiB. Para cada muestra se ejecuta además el mismo trabajador con los mismos búferes de aplicación cargados y tocados, antes de crear el estado del códec. En el caso de GNU gzip el control abre los archivos y ejecuta el lanzador vacío. Se informa por separado del máximo absoluto y del control. Su diferencia depende de la granularidad del sistema, la política de asignación y el recolector de cada motor.

Como control adicional, al leer el raw almacenado externo de R, el RSS mediano del proceso de control subió exactamente 1.024 KiB en los cinco lectores al pasar al destino preasignado. El búfer útil adicional era de un MiB y el segundo modo dejaba además un byte de margen para el fin. La [tabla de controles](results/README.md#control-de-los-búferes-residentes) muestra los cinco pares.

Durante `ram` solo residen la fuente corta y los búferes de flujo en la aplicación. En la preparación se conservan las salidas grandes en disco únicamente para el control completo por tramos y después se eliminan. En [cases.json](results/cases.json), `input_sha` identifica la fuente residente antes de repetir. `used` cuenta todas las repeticiones y `output_sha` representa la salida completa. El campo `blocks` se deja vacío para estas tareas de memoria. En [cross.tsv](results/cross.tsv) la unidad de comparación es cada archivo comprimido diferente, incluido el miembro individual que se repite.

[components.py](components.py) compila una copia temporal del código con [la plantilla del perfil](profile.n.in) para acceder a las funciones internas. En esa copia se coteja la capacidad en bytes de las listas después de **cada** `Feed` y `Finish` sobre Z y R a ambos tamaños. Se registran también los tamaños en línea de los estados y sus tipos elementales, sin alterar la API pública ni el trabajador cronometrado. Las [doce comprobaciones](results/profile/capacity.tsv) incluyen el número de llamadas y los bytes de ambos sentidos.

En los seis pares de Nexo el RSS mediano al pasar de 8 a 128 MiB quedó igual o bajó. El tamaño de trabajo interno permaneció constante. Que un proceso con la entrada menor alcance un RSS más alto puede depender del número de operaciones por lote. Por ejemplo, al comprimir Z a nivel 1, Go repitió entre 30 y 38 operaciones por proceso a 8 MiB y solo tres a 128 MiB.

La única subida de mediana del banco fue la lectura de Z con zlib, de 804 a 836 KiB. De los siete pares de rondas solo dos subieron, cuatro quedaron iguales y uno bajó. [repeat_ram.py](repeat_ram.py) repitió ese par con los mismos archivos, procesos nuevos y orden barajado con `semilla + 1000 + ronda`. La [réplica](results/replica.tsv) dio 804 KiB en ambos tamaños. Se conservan las dos series. En esta prueba no se observa un crecimiento reproducible.

### Cálculos y lectura de tablas

- El tiempo de una ronda por llamada es `ns / calls`. Se calcula la mediana de las siete razones por separado de su dispersión, la mediana de las diferencias absolutas respecto de esa mediana. La tasa en MiB/s de cada ronda es `original * 10^9 * calls / (2^20 * ns)` en ambas direcciones.
- El cociente es `comprimido / original`. Para cero bytes se deja en blanco. Los TSV usan punto decimal y los resúmenes en español usan coma. El último campo de una fila sin valor aplicable lleva un guion para evitar tabulaciones finales. Se publican los tiempos de cada lote, incluidos los dos calentamientos, con la ronda, el orden y las comprobaciones de cada resultado.
- [medidas.tsv](results/medidas.tsv) incluye mediana, MAD, mínimos y máximos de RSS de las rondas medidas, control, tiempo y RSS del sumidero donde corresponda. La columna `mejora_ambas` enumera otras opciones con menos bytes **y** menor mediana de tiempo dentro de la misma tarea. El número de llamadas puede variar para alcanzar el tiempo mínimo.
- [mejores.tsv](results/mejores.tsv) usa la menor mediana de tiempo y, para escribir, el menor tamaño. Se agrupa por fase, operación, formato, caso y variante. Las lecturas de una misma fila reciben el mismo archivo. GNU gzip tiene referencia de proceso aparte. Las posiciones describen las medianas de esta ejecución, sin estimar significación estadística. La afinidad fija una CPU del huésped y puede haber actividad del anfitrión. Conviene revisar la MAD antes de interpretar pequeñas diferencias, en especial entre fases ejecutadas en momentos distintos.
- [cercanos.tsv](results/cercanos.tsv) contrasta cada estrategia de Nexo con la otra familia de tamaño más cercano, según la diferencia absoluta en bytes y después la mediana de tiempo. Una diferencia aún grande indica que no se obtuvo una salida realmente equivalente en tamaño.
- [crecimiento.tsv](results/crecimiento.tsv) compara 8 y 128 MiB con iguales tramos, por motor y entrada. Se registran los cambios de máximo absoluto y de control y la diferencia entre el mínimo a 128 MiB y el máximo a 8 MiB.
- El piloto y el perfil emplean el mismo número de rondas y mínimo de tiempo, con sus propios órdenes. El piloto alterna ambas versiones en cada ronda. El perfil usa `semilla + 900 + ronda`. Se guardan los [lotes del piloto](results/pilot.tsv), las [huellas de sus dos versiones](results/pilot.json), los [lotes del perfil](results/profile/components.tsv) y la [identidad del perfil](results/profile/profile.json).

## Cómo interpretar los resultados

En raw y memoria completa, L muestra el intercambio entre tamaño y tiempo a salidas próximas. Fast produjo 329.048 bytes a 37,2 MiB/s y zlib de nivel 1 con Z_FIXED produjo 351.452 a 143,6 MiB/s. En R, Go de nivel 9 quedó a dos bytes de Fast y fue más rápido, con un máximo residente mediano de 11.784 KiB frente a 3.608 KiB. Para R, Fast y Store produjeron exactamente los mismos bytes. La búsqueda de Fast no redujo el tamaño de ningún bloque.

En la lectura gzip dinámica de Z con tramos de 64 KiB, la mediana completa de Nexo fue 3,29 ms. El control FNV sobre la salida residente dio 1,88 ms. Cuando la decodificación es sencilla, validar cada byte puede representar una fracción importante del coste observado. Para estudiar ambos costes se publican también las tareas con destino preasignado y los tiempos aislados de las sumas.

En el archivo gzip de R, el trabajador Fast hizo 34 aperturas por operación y copió 65.714 bytes en 17 entregas parciales. El lector del gzip dinámico de R hizo 19 aperturas y copió los 1.048.576 bytes en 17 entregas parciales. Comparar los lectores de ese archivo con la variante de dos miembros exige atender a los bloques. En R se forzó la codificación dinámica de literales y los miembros generados por zlib usan almacenamiento.

## Optimización y límites de interpretación

El [piloto](results/piloto.tsv) compara el escritor y lector funcionales de `45c254a` con el código de `328d3cf`. Ambos ejecutan el mismo trabajador Nexo. Los manifiestos de entradas, salidas y bloques de las dos preparaciones coincidieron byte por byte en los 2.180 casos. Las huellas de las fuentes posteriores y del binario se cotejan con las de la serie principal. Se agruparon las dos tablas de 32.768 índices en una lista de dos mitades, se usaron vistas contiguas de igual longitud para copiar, se procesaron cuatro bytes por paso de CRC-32 y se especializó la lectura de códigos fijos respetando el último byte del flujo.

En el piloto, la mediana del mensaje de un byte con Fast pasó de 126,11 a 12,42 µs. Para R con destino preasignado, Store pasó de 2886,05 a 122,31 µs y la lectura del bloque almacenado externo de 1450,22 a 78,77 µs. En L, la compresión Fast pasó de 25,55 a 26,07 ms, con una MAD posterior de 0,94 ms. Este último caso tuvo una mediana ligeramente peor. El ensayo combina varios cambios y no permite imputar la diferencia completa a uno de ellos.

La [reproducción mínima de Nexo#68](https://github.com/Hackerprod/Nexo/issues/68) separa la penalización observada al usar un índice editable en un bucle de copia. Copiar el índice a una variable local cambió las comprobaciones emitidas en C. Se trata de una observación específica de esa revisión del compilador. Los demás costes se caracterizan sobre el código y el entorno medidos.

El [perfil aislado](results/perfil.tsv) mide la creación y liberación de cada estado, la copia contigua, ambas sumas, la lectura de todos los códigos fijos de R y la búsqueda LZ77 sobre Z, R, L, P y C. La búsqueda incluye el cálculo del coste y la producción de tokens. Se excluye del intervalo de búsqueda el llenado del bloque y el paso al siguiente. Para la lectura fija se verifica la cuenta y suma de todos los literales. Las sumas se cotejan con Python/zlib y las copias con la entrada íntegra.

Sobre R, la búsqueda y el cálculo de tokens aislados tomaron 34,09 ms de mediana, frente a 36,70 ms en la escritura Fast raw completa. En L se observaron 25,30 y 27,69 ms. Es el coste dominante del escritor para esas entradas. Crear y liberar Fast tomó 12,91 µs, frente a 1,26 µs de Store. La copia de un MiB tardó 36,51 µs, Adler-32 tomó 1,23 ms y CRC-32 1,28 ms.

La sonda de códigos fijos lee cada símbolo de R y además comprueba su rango, cuenta los literales y suma sus valores. Midió 20,98 ms. El lector completo de ese archivo midió 10,61 ms. La instrumentación y la compilación separada cambian el bucle. Estas cifras caracterizan cada carga y no se suman como componentes de un mismo intervalo.
