# Reproducción y comprobaciones

La [propuesta](propuesta.md) fija entradas, resultados y criterios. La [validación independiente](validacion-propuesta.md) fija las huellas grandes. Los pilotos ejercitan el protocolo con 6.400 filas. El [informe de rendimiento](rendimiento.md) recoge los ensayos sintéticos de 640.000 y 6.400.000 filas. El archivo histórico `Nexo-Real-App-Benchmark.zip` sigue ausente.

## Preparar el entorno

Usa Linux con `pidfd_open`, `wait4`, pseudoterminal, al menos cuatro CPU disponibles y CPython 3.12.14. Para comparar con la máquina de validación usa 16 GiB de RAM y cuota de cuatro CPU. Fija el árbol local de Hackerprod/Nexo en `4badaa41d921902731fe644de9a8f8d27aefe680` y pon el binario de esa revisión en `PATH`. Se necesita un compilador de C para `nexo build`. Para las regresiones de E/S instala `strace` con soporte de `inject`. Las dependencias Python de los cuatro motores se instalan solo para el banco. Desde `Nexo.Data/`:

```sh
export NEXO_REF=/ruta/al/arbol/de/Nexo
git -C "$NEXO_REF" rev-parse HEAD
nexo --version
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r bench/requirements.txt
mkdir -p bench/.work
nexo check
nexo check --costs
nexo check --trust
nexo fmt . --check
nexo test
nexo test --doc
(cd examples/consumer && nexo lock --check)
(cd bench && nexo lock --check)
nexo check examples/consumer
nexo run examples/consumer
nexo build --no-hot examples/consumer -o bench/.work/consumer
bench/.work/consumer
nexo build --no-hot bench -o bench/.work/data-bench
```

Los datos y copias temporales van a `bench/.work/`. Puedes cambiarla con `NEXO_DATA_WORK` y separar las muestras de `bench/results/` con `NEXO_DATA_RESULTS`. Usa un directorio de trabajo privado por ejecución y mide un motor cada vez. Se comprueba el límite de 8 GiB y se reutilizan los archivos de salida. Los resultados incluyen las opciones, CPU, afinidad, cuotas de memoria y CPU, disco, huellas de código, datos y ejecutable del compilador.

## Contratos y oráculos

```sh
python3 bench/baseline.py
python3 tests/sources.py
python3 tests/parallel_errors.py
python3 tests/differential.py --seed 6400000
python3 tests/resources.py
python3 tests/reserve.py
```

- El primer script comprueba las tres filas iniciales, entradas y respuestas de los dos pilotos contra [baseline.json](../bench/baseline.json), fijado antes del lector. La generación y los oráculos son procesos independientes. Se releen las entradas con CSV estricto y JSON de Python. SQLite ordena los pares de C3 en disco. El oráculo de M calcula búsquedas, detalles y totales de las consultas a partir de las filas originales.
- La prueba de fuentes ejecuta el consumidor externo en memoria, por archivo y por tubería. Comprueba un registro multilínea, una última lectura menor de 65.536 bytes, EOF sin LF, archivo ausente, error después del prefijo y un error de sintaxis sin informe publicado. `TestFileError` simula un fallo posterior a una lectura positiva. La salida del ámbito suelta el lector de archivo.
- El [oráculo del dialecto](../tests/differential.py) guarda el valor tipado, grafía, decisión de citar, nulidad, terminadores y posiciones en bytes en `dialect/cases.jsonl`. Genera 1.000 ejemplos y 1.000 mutaciones. La mitad cambia un terminador de manera válida y la otra mitad sustituye un campo por una infracción clasificada antes de ejecutar Data. Comprueba las cifras significativas de I64 antes de convertir y cada suma intermedia. El control con Python CSV usa `strict=True`, `newline=""` y un límite ampliado. La referencia tipada distingue el nulo de la misma grafía citada y la línea vacía de la ausencia de registro.
- El [programa de contraste](../tests/dialect.n) compara por cada entrada corta la lectura completa, cada corte en dos, un byte por llamada, fragmentos vacíos y cortes pseudoaleatorios. Contrasta bytes de escritura y relectura, selección temprana y tardía, grupos, orden de cuatro claves y los primeros dos. Los errores incluyen código, coordenadas, nombre y límite. El intérprete se compara con la misma referencia en los 2.069 casos cortos. El binario cubre los 2.073, incluidos cuatro largos. En caso de fallo se conserva el caso individual con semilla e índice en `dialect/failure.json` y la entrada aislada en `dialect/failure.tsv`.
- [Las pruebas de contrato](../tests/csv.n) cubren además los límites de configuración, expansión de comillas, desbordamiento sin compensación, estados fallidos, todas las medidas nulas, propiedad del bloque y prefijos de 0, 1, 30, 100 y más filas que las disponibles. El orden completo de enteros usa la ordenación estable de Nexo sobre posiciones decoradas. El caso general mezcla únicamente posiciones. El montículo compara antes de copiar y reemplaza el almacenamiento completo del candidato.
- [reserve.py](../tests/reserve.py) compara dos copias con y sin una reserva inicial limitada a 256 posiciones del mapa entero. Sobre 8.192 filas valida cada clave y recuento. Usa una CPU, dos pasadas en orden inverso, una vuelta de calentamiento y cinco muestras por pasada. En [esta sonda](../bench/results/reserve.json), para 256 claves las medianas fueron 100.256 y 97.977,5 ns con y sin reserva. La diferencia es pequeña frente a la dispersión. Se conserva la reserva para acotar las ampliaciones iniciales de la tabla, sin atribuirle una ventaja de tiempo. La reserva nunca supera los máximos lógicos de grupos o bytes y solo se solicita al insertar el primer grupo entero.

### Rutas de lectura y ordenación

El lector recorre los campos sin citar que terminan dentro del fragmento. Limita el tramo completo a los bytes disponibles tanto para un registro como para un solo campo. Acepta el siguiente separador solo si cabe otra columna del esquema. Una comilla, un CR, un número dudoso o una frontera de cuota devuelven el control al autómata desde el primer campo sin confirmar. El autómata salta también tramos ordinarios dentro de comillas. Con fragmentos unitarios procesa cada byte una sola vez. En los fragmentos mayores puede volver a examinar un prefijo sin confirmar dentro de la misma llamada. El autómata conserva su posición al recibir el siguiente fragmento.

Hasta 18 cifras ASCII, el acumulador entero llega como máximo a 999.999.999.999.999.999 antes de aplicar el signo. El valor es provisional hasta validar estructura, UTF-8, cabecera o ancho y token nulo. Para números con más cifras, entrecomillados o cortados se conservan `text.NumberAt` y `parse.I64`. La prueba `TestIntegerRuns` corta una entrada en cada posición con un token de nulo numérico, comillas, extremos y signos. `TestIntegerRunErrors` comprueba la precedencia y las coordenadas.

En la ordenación completa se anexan los vectores de un bloque entero cuando el mapa de validez empieza en un byte nuevo, todas las columnas son I64 y ambas cuotas admiten el bloque completo. En cualquier otro caso se incorporan filas de una en una para decidir el primer error. `TestIntegerSortBlocks` combina ambas rutas con nulos. La ordenación de claves I64 obligatorias usa un par de dos enteros por fila y decide el sentido una sola vez por pasada. El descenso intercambia los operandos y conserva la estabilidad de `Sort`.

### Diagnósticos paralelos de C2

[El consumidor del banco](../bench/main.n) devuelve en cada tarea una causa propia con la ruta, el `data.Error` completo o el código de E/S. La ventana de cuatro tareas recoge primero la de menor índice. Solo después de salir de `task.Run`, `Main` forma un diagnóstico de proceso. Así conserva la identidad del error aunque otros trabajos terminen antes o escriban otro detalle de E/S. Este manejo cubre la limitación [Hackerprod/Nexo#63](https://github.com/Hackerprod/Nexo/issues/63) con el compilador fijado.

[parallel_errors.py](../tests/parallel_errors.py) comprueba literalmente estado, stderr con ruta, coordenadas o código de E/S, stdout vacío y ausencia de archivo de salida. Con uno y cuatro trabajadores repite 100 veces un error de conversión en el primer archivo afectado frente a una cabecera incorrecta posterior y 20 veces la ausencia del primero. También verifica dos archivos ausentes y errores de valor y de cierre tras un bloque de 8.192 filas en las posiciones 7 y 62. La [evidencia](../bench/results/parallel-errors.json) reúne 128 ejecuciones por configuración.

Para el control de lectura anticipada usa `strace -f -yy -e trace=openat,read,close -e inject=read:error=EIO:when=2 -P archivo`. Un prefijo con error detiene la lectura tras 65.536 bytes y cierra el descriptor. Con el primer fragmento válido se observa el segundo `read` fallido, el código -9299 y el cierre del descriptor. La inyección se ejecuta fuera de todas las mediciones.

## Capacidad y coste de las copias

[resources.py](../tests/resources.py) crea dos copias temporales con una prueba interna. La segunda añade contadores a los sitios identificados por `nexo check --costs`. Se mide el tiempo en la primera. Ambas comprueban valores y el mismo diagnóstico. El [registro de la sonda](../bench/results/resources.json) identifica la salida de costes por SHA-256. El listado completo queda en `resources/costs.txt`.

En el caso ASCII de una columna sin cabecera se suministran vistas unitarias preparadas antes del cronómetro. `examined` cuenta bytes del autómata, `residue` los anexados al registro partido, `validation` el intervalo convertido por `ToText` y `retained` los transferidos a la columna con `AppendText`. Las listas `growth` contabilizan incrementos de capacidad por separado y en este orden.

| Índices | Búferes |
|---|---|
| 0, 1 | Residuo y rangos de campos |
| 2, 3, 4 | Texto, validez y desplazamientos de la columna |
| 5, 6, 7 | Columnas, copia de campos y desplazamientos del bloque siguiente |

La entrada no empieza por BOM. No se activa la copia de un prefijo truncado. El lector recibe una vista y devuelve `None` en el paso intermedio. `EndField` añade un rango al consumir LF. El único `Decode` valida el residuo completo. Al ser texto ASCII sin escapes, sin token y sin filtros se omiten las conversiones numéricas, el desescape y las subcadenas. La emisión crea el siguiente bloque con una lista de columnas, seis vectores por columna y una copia del esquema. Se contabilizan incluso las listas inicialmente vacías. Se registra una creación de texto por `ToText` y ocho listas o copias, con un máximo permitido de 64 temporales. Las cotas se aplican al binario, pues el intérprete puede elegir otras capacidades.

| N en KiB | Examinados | Residuo | Validación | Retenidos | Ampliaciones |
|---:|---:|---:|---:|---:|---:|
| 64 | 65.537 | 65.536 | 65.536 | 65.536 | 23 |
| 128 | 131.073 | 131.072 | 131.072 | 131.072 | 24 |
| 256 | 262.145 | 262.144 | 262.144 | 262.144 | 25 |
| 512 | 524.289 | 524.288 | 524.288 | 524.288 | 26 |
| 1.024 descartados tras `x,` | 1.048.579 | 1.048.578 | 1.048.578 | 1 | 28 |

El orden de 4.096 pares retuvo 66.560 bytes antes de sellar y 99.328 después, frente a la cota final de 545.280. Coincidieron el bloque denso, los 4.096 bloques unitarios con capacidad de entrada para 8.192 enteros por columna, los lectores de una fila y las selecciones dispersas. Se comprueba la cota en cada incorporación. En el montículo de cuatro puestos se reemplazó 1 MiB de texto por cuatro bytes y se verificó la misma salida al invertir el flujo. Los RSS de estas sondas coinciden con el control vacío de 9.088 KiB y pueden estar dominados por el lanzamiento. No se deduce la capacidad del RSS.

## Pilotos y medidas completas

```sh
python3 bench/run.py --profile csv --rows 6400
python3 bench/run.py --profile mixed --rows 6400 --nexo-ref "$NEXO_REF"
python3 bench/verify_results.py --pilot
python3 tests/verification.py
```

Los [pilotos C](../bench/results/csv-6400.json) y [M](../bench/results/mixed-6400.json) incluyen una vuelta de calentamiento y una de comprobación por combinación. En C se seleccionaron 793 filas y 777 grupos, con los primeros identificadores 3725, 3500, 4638 y 1374. Coincidieron todos los bytes de los cinco motores en C1 a C4, incluidos los 51.200 bytes de C3. En M, tanto el control como la integración produjeron los mismos 414.815 bytes, con 40 búsquedas ausentes, a uno y cuatro trabajadores. Se verificó en ambos casos la señal de disponibilidad antes de abrir la FIFO. Estos pilotos validan el procedimiento. La evaluación de escala usa las órdenes siguientes.

```sh
python3 bench/run.py --profile csv --rows 640000
python3 bench/run.py --profile csv --rows 6400000
python3 bench/run.py --profile mixed --nexo-ref "$NEXO_REF"
python3 bench/verify_results.py --write
```

El verificador sin `--pilot` exige las tres series grandes completas, huellas independientes, muestras válidas, topes de memoria y crecimiento entre escalas. `--write` guarda estadísticas y cocientes en `summary.json`. Con una carpeta de muestras alternativa, pasa `--folder` y conserva también los registros `dialect.json`, `resources.json`, `parallel-errors.json` y `reserve.json` de la ejecución verificada. Los scripts de pruebas guardan cada `summary.json` en los subdirectorios `dialect`, `resources`, `errors` y `reserve` de la carpeta de trabajo, respectivamente.

El verificador comprueba la lista completa de fuentes y sus huellas contra los archivos locales, las dos muestras de control por serie, los máximos de RSS y los cinco tamaños de la sonda de campos. Recalcula la cantidad y las huellas de las respuestas esperadas del dialecto a partir de celdas tipadas, sin ejecutar Data. [verification.py](../tests/verification.py) altera un único dato por copia de los pilotos y exige el rechazo de 48 controles negativos. Incluye listas vacías, huellas de código ausentes, controles de lanzamiento incoherentes y conteos de casos o memoria imposibles.

### Qué se mide

Cada operación C vuelve a abrir los archivos. Un reloj monótono mide desde la configuración concluida hasta cerrar la salida. En C3, los enteros se escriben en orden de bytes de menor a mayor peso por fragmentos de 65.536 bytes. Data usa una apertura con `WriteBytes` y después `AppendBytes`. En 6.400.000 filas son 781 bloques completos y un resto de 16.384, con 782 aperturas y cierres incluidos. Los oráculos comprueban los bytes fuera del intervalo. El C2 paralelo de Data mantiene hasta cuatro archivos pendientes y combina subtotales con `Map` en orden de archivo. En estos datos toda suma parcial cabe en I64. Las comprobaciones adicionales incluyen primeros 30 productos, bloques de 2.048 filas y C2 de un solo archivo.

Los [comparadores](../bench/reference.py) reciben tipos explícitos. Polars usa el plan de streaming y se registran sus planes físicos. En el piloto de C2 proyecta tres columnas y aplica el filtro en el escaneo. DuckDB registra memoria de búfer, espacio temporal y bytes volcados. Arrow abre CSV multilínea de un hilo. pandas usa lotes de 50.000 con motor C. Esos motores pueden evitar la conversión de campos sin proyectar. Data valida todo el registro. La equivalencia de resultados se exige para los archivos válidos generados. Los datos defectuosos se comprueban con el oráculo del dialecto.

En M, [adapt.py](../bench/adapt.py) verifica la revisión y las huellas de `otra.n` y `medir.py`. Conserva la [fuente original de Hackerprod/Nexo](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones) bajo Apache-2.0 y genera una copia local con la licencia y `mixed-build/adapter.diff`. La única bifurcación nueva se sitúa antes de abrir cada CSV en `ReadPart`. El [adaptador](../bench/adapter.n.in) invoca `Keep`, valida desplazamientos U32 y longitudes U16, contrasta las filas procesadas con el número de hechos del archivo y retorna antes de llegar al lector histórico. El contador `ccount` original suma esas longitudes y se verifica en `ready`. El control conserva la carga JSONL, los índices y las consultas. El piloto ensaya ausencias, intervalos vacíos, extremos, duplicados y notas demasiado largas.

En Linux [launch.py](../bench/launch.py) se inicia con `python3 -I -S`, usa `pidfd_open` para esperar al hijo y recoge su RSS con una sola llamada a `wait4`. No importa motores ni retiene las tablas. Los controles vacíos abren y cierran cada serie. Se conserva cada intento inválido por contaminación del lanzamiento. Todo máximo dentro de 2 MiB del mayor control se marca y se excluye de cocientes de memoria. Las operaciones M bajo `medir.py` usan su tiempo total, CPU y GiB originales. La segunda serie conecta solo stdout a un pseudoterminal crudo y mide hasta el primer y último LF, hasta EOF y hasta la salida del hijo. Requiere la prueba de FIFO previa con plazo de 10 s. El plazo de las ejecuciones grandes es 300 s.

### Comparación antes y después

El [contraste de versiones](../tests/profile_csv.py) requiere el historial local que contenga las revisiones `8def01c` y `1dab808`, además de GNU gprofng de binutils (2.44 en esta ejecución). Se ejecuta después del CSV de 6.400.000 filas y sin retirar sus entradas ni los resultados del oráculo de la carpeta de trabajo. El segundo comando comprueba las revisiones, huellas, orden de muestras, controles y resúmenes ya publicados sin medir de nuevo.

```sh
python3 tests/profile_csv.py
python3 tests/profile_csv.py --check
```

El script extrae únicamente las fuentes necesarias de ambas revisiones con `git show`. Comprueba que la versión optimizada coincida con las fuentes del paquete y compila dos copias temporales con `nexo build --no-hot`. Usa los mismos archivos, el lanzador ligero y la CPU de un trabajador. Para C1 a C4 alterna el orden de las dos versiones, descarta la vuelta de calentamiento de las estadísticas y conserva cinco muestras por versión. Cada salida se compara en fragmentos de hasta 65.536 bytes. Los cocientes son mediana posterior dividida por mediana anterior.

Después ejecuta una vez más cada caso y versión bajo `gp-collect-app -p 1` y conserva los símbolos con muestras exclusivas positivas de `gp-display-text -functions`. Estos perfiles sirven para localizar trabajo dentro del ejecutable. El compilador de C puede integrar unas funciones en otras. La resolución efectiva de muestreo depende del sistema. Las duraciones del perfilador quedan fuera de las series de tiempo y memoria.

Por último el script recompila una tercera copia con comprobaciones en el clasificador. En C4 verifica el espacio antes de cada inserción y el tamaño tras cada fila. Al sellar exige 6.400.000 filas examinadas y 100 posiciones ocupadas. Los identificadores se contrastan con los del oráculo. Esta ejecución tampoco se usa para medir velocidad.

### Perfiles de la aplicación mixta

Para [perfilar M](../tests/profile_mixed.py) instala también gprofng y conserva las entradas y el oráculo del perfil mixto en la carpeta de trabajo. Se vuelven a comprobar las huellas, se generan los dos ejecutables a partir de la referencia fijada y se perfila cada combinación de aplicación y número de trabajadores una vez. La salida estándar va a un archivo. Se separa la línea de diagnóstico de gprofng y se contrasta cada byte del lote con el oráculo. El perfil abarca el proceso entero. Las fases y los cocientes de rendimiento provienen exclusivamente de las series por tubería y terminal.

```sh
python3 tests/profile_mixed.py
python3 tests/profile_mixed.py --check
```
