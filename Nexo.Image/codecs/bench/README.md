# CPU y memoria de BMP y QOI

Los [criterios de §9](../../docs/propuesta-03.md#9-medir-cpu-y-ram-sin-un-producto-cartesiano) se fijaron antes de las mediciones. [design.py](design.py) define las 12 entradas de la tabla, 25 caminos y 350 procesos del calendario. Cada letra identifica el mismo trabajo y las mismas cantidades en ambas series. Los números que se muestran en una máquina concreta dependen de su procesador, memoria, sistema operativo, compiladores y carga.

## Qué se compara

| id | Motores | n | Trabajo por ciclo | Destino |
|---|---|---:|---|---|
| a | NR | 4 | BGR24 inferior primero de 1.025 × 768 a RGB | Prestado |
| b | NR | 4 | RGB de a a BGR24 | Prestado |
| c | NR | 4 | Índices BMP de 4 bits superior primero de 1.001 × 513 a RGB | Prestado |
| d | NR | 4 | BGRA V5 superior primero de 1.024 × 768 a RGBA | Prestado |
| e | NRQ | 2 | QOI RGBA de ruido de 1.024 × 768 a RGBA | Propio |
| f | NRQ | 2 | RGBA de e a QOI | Propio |
| g | NRQ | 4 | QOI RGB de bandas de 1.920 × 1.080 a RGB | Propio |
| h | NRQ | 4 | RGB de g a QOI | Propio |
| i | N | 1 | BGR24 inferior primero de 257 × 129 a RGB, fragmentos de un byte | Prestado |
| j | N | 1 | RGBA de ruido de 257 × 129 a QOI, fragmentos de un byte | Prestado |
| k | NR | 2 | RLE8 inferior primero de 1.020 × 768 a RGB | Prestado |
| l | N | 2 | RGB de a a RGB565 inferior primero, redondeo | Prestado |

- [N](nexo/main.n) usa el flujo en los destinos prestados. Cada ciclo vuelve a crear el estado y procesa la cabecera y todas las filas. En lectura usa `Whole`, coloca directamente en el orden lógico y valida el fin. En escritura toma las filas prestadas en orden del plan. Los destinos propios pasan por `DecodeAs` o `Encode` con verificación o medida previa, una reserva exacta e inicialización. El coste observado incluye esas dos pasadas.
- [R](rust/src/main.rs) usa Rust `image` con `BmpDecoder::read_image` y `BmpEncoder::encode` sobre destinos exactos. Para QOI requiere que `ImageReader::with_format(...).decode()` ya tenga la disposición solicitada, extrae el vector por propiedad y escribe con `QoiEncoder.write_image` a un vector nuevo. En la escritura QOI de esta versión, el codificador crea otro vector con `qoi::encode_to_vec` y después lo entrega al destino. La temporización incluye ese temporal.
- [Q](reference.c) llama directamente a `qoi_decode` o `qoi_encode` de la referencia C. La capacidad indicada es la petición de esa versión. En escritura pide `w·h·(canales+1)+22`, aunque la parte usada sea mucho menor. Ninguna capacidad deduce la ocupación física del asignador.

Las comparaciones miden esos trabajos completos con entradas válidas. Los perfiles de aceptación, las garantías de fin y los costes internos difieren. Los [ensayos de interoperabilidad](../tests/external/README.md) muestran ejemplos. Los casos i, j y l sólo son controles internos.

## Construcción y controles

La guía y la construcción histórica del banco identifican Compression 0.1.0. Reprodúcelas solo en una exportación intacta de Image `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d` con Compression `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. En la pareja vigente, la dependencia de `codecs` es Compression 0.2.0. `python3 -B ../pair_verify.py --profile pair` desde `codecs/bench` comprueba los seis TOML/bloqueos y ejecuta físicamente `nexo lock --check` en cada raíz sin modificar locks ni compilar el banco. Para la historia, usa `python3 -B ../pair_verify.py --profile historical --root <exportación-4b106d5>/Nexo.Image` desde `codecs/bench` sobre los árboles intactos `4b106d5` y `142e0be`. El alcance aprobado es BMP/QOI. Consulta [el cierre de pareja](../../docs/propuesta-pareja-03.md) y [el dictamen B](../../docs/validacion-propuesta-pareja-03.md).

Ejecutar las órdenes desde `Nexo.Image/codecs/bench` con un directorio externo de trabajo. Se necesitan Linux x86-64, Python 3.12.14, el árbol limpio de Nexo 0.9.0 `bc58b9b20bae1bdea09893579591d61b54f5f867` en `NEXO_REF`, su ejecutable en `PATH`, GCC 14.2.0, Rust 1.99.1 y Cargo. Se usan las versiones de [Cargo.lock](rust/Cargo.lock), con `image 0.25.10` sólo para BMP y QOI y `qoi 0.4.1`. Aportar la [cabecera C externa](https://github.com/phoboslab/qoi/blob/ffb2d2cb74a1de60819b21b939f7209aa53e91c1/qoi.h) en una carpeta de herramientas. Se exige su SHA-256 `7de6fca1a285b1c20d38f2723dec8b774eb9f144edb9710800a95feeea09375a`.

En estas órdenes, `REV` contiene los 40 dígitos de la revisión que incluye producto e instrumentos. Las carpetas de construcción, serie y publicación se crean en la ejecución y deben estar ausentes al empezar. Se usa la ISA base, sin banderas nativas de CPU ni aceleradores. El padre y el hijo necesitan CPU lógicas distintas disponibles en el conjunto de afinidad. En el ejemplo se usan 0 y 2.

```sh
python -B build.py "$TRABAJO/bin" --header "$HERRAMIENTAS/qoi.h" --revision "$REV"
python -B run.py "$TRABAJO/bin" "$TRABAJO/serie" --owner C --cpu 2 --coordinator 0
python -B verify.py "$TRABAJO/serie" --publish "$TRABAJO/publicable"
python -B verify.py "$TRABAJO/publicable"
```

El segundo ejecutor usa su propia construcción y carpeta con `--owner D`. Omitir `--revision` en la construcción sólo sirve para diagnóstico. La opción `--smoke` del conductor ejecuta una ronda de prueba, que el auditor rechaza como serie publicable. El plazo por hijo es de 20 segundos. Durante la medición deben quedar libres las CPU seleccionadas y el resto de bancos deben estar parados. Si se produce un error, inspeccionar el intento de `status.json`. `--resume` en la misma orden de medida permite completar únicamente los identificadores pendientes con identidad idéntica. Un resultado ruidoso no autoriza repetirlo.

[build.py](build.py) verifica las fuentes ejecutadas contra los objetos Git de la revisión y registra las herramientas, el estándar y el runtime. N se compila con `--no-hot --stack 8 --map-path "<raíz>=project"`, R con `cargo build --release --locked` y Q con `-O3 -DNDEBUG`. El generador [inputs.py](inputs.py) usa enteros de Python y la referencia C para las entradas QOI. Se comprueban [huellas por archivo](oracle.json), agregados, metadatos, cantidades y muestreo de cada ciclo. El bucle de trabajo debe existir en el C emitido entre las lecturas de CPU. El [diagnóstico](diagnosis.py) cuenta entradas a funciones en otra compilación. Sólo se conservan los contadores de un ciclo y se comprueban sus volcados. No aporta tiempos a la serie.

Antes de medir, los 25 caminos se contrastan contra el modelo completo. En los destinos prestados se protegen 16 bytes antes y después del corte exacto. En las salidas propias se comprueban longitud y capacidad. Los hijos escriben la entrada original y la salida completa fuera del intervalo caliente. El padre valida sus SHA-256 después del calentamiento y del lote. Se usa un solo trabajador por motor. En N el proceso contiene también el hilo de arranque del runtime.

## Señales y magnitudes

Se lanzan 14 rondas en bloques emparejados. Se descartan las dos primeras y quedan 300 mediciones, seis por camino y escala (`n` y `2n`). Cada proceso frío recibe los acuses `GO` por una tubería separada de los archivos. El lanzador de [0.2](../../bench/transform/build.py) se reproduce en una copia temporal del lanzador Linux, con canal privado para el PID real del trabajador y `wait4`.

| Señal | Estado que se observa antes de enviar GO |
|---|---|
| A | Ejecutable, PID y padre, afinidad de los hilos y reloj del proceso |
| B | Línea base con la comunicación ya inicializada |
| P | Entrada final y destinos prestados preparados y tocados |
| W | Resultado de calentamiento vivo |
| E | Volcados comprobables, resultado propio liberado o destino restaurado |
| S | Inmediatamente después del tramo vacío |
| F | Lote terminado con la última salida viva |

En ronda cero se retiene el acuse de E al menos 20 ms. Cada ciclo suma el byte de posición `(31·i+7) mod longitud`. Se libera toda salida propia anterior antes de crear la siguiente. En l la suma de n es cero y se verifica igualmente todo el archivo.

El reloj del PID incluye todos los hilos. La CPU exterior mide desde la última lectura en S hasta la primera de F. La interior procede de `std.time.CpuTicks` o de `CLOCK_PROCESS_CPUTIME_ID`. El tiempo transcurrido interior se toma entre esas dos llamadas con el reloj monotónico. El exterior se cuenta desde el acuse de S hasta la recepción de F. Se guardan las lecturas brutas. Se separan inicio, preparación, primer uso, vacío, lote y salida. El vacío no se descuenta. Se conservan CPU de usuario y sistema de todo el hijo y máximo RSS absoluto en KiB. Las diferencias de páginas anónimas son instantáneas, no variaciones del pico.

## Auditoría sin red

Con la revisión de instrumentos disponible en el clon Git, se requieren sólo el árbol del proyecto y Python. Desde este directorio, tras publicarse ambos conjuntos de resultados, usar

```sh
(cd results && sha256sum -c SHA256SUMS)
(cd replica && sha256sum -c SHA256SUMS)
python -B verify.py results --replica replica
```

También se puede auditar cada carpeta por separado. El registro bruto está en `rows.jsonl.gz`. Cada línea contiene una ejecución con las siete señales, lecturas, acuses, informe del trabajador y huellas de los cuatro volcados. La identidad de serie se calcula sobre `environment.json`, que incluye el manifiesto de construcción, equipo, herramientas, versiones, fuentes, opciones, datos, ejecutables, calendario y huella de `controls.json`. El estado final incluye todos los intentos fallidos identificados. El auditor [verify.py](verify.py) reproduce la secuencia, valida cada registro con [record.py](record.py), regenera el análisis y contrasta mutaciones de datos, tiempos, identidad, orden y clasificación. También prueba una observación de CPU nula y un control de páginas fallido.

[analysis.py](analysis.py) produce `analysis.json.gz` con seis observaciones por ruta y escala, mediana, cuartiles inclusivos, MAD, tasas de píxeles y MiB de archivo y de ráster, capacidades, descartes y diferencias emparejadas N menos cada referencia. Los nombres de grupo concatenan la letra, el motor y la escala. El sufijo `_ns_op` significa nanosegundos por operación. Las razones de tamaño son bytes de ráster divididos por bytes de archivo.

- Se marca CPU incierta si se detectan duración nula, resolución o vacío de al menos el 5 % del lote, espera con CPU de al menos el 25 % de su tiempo exterior, MAD relativa superior al 5 % o razón de medianas brutas 2n/n fuera de 1,25 a 3. Medianas de diferencias con signos contrarios entre CPU exterior e interior invalidan la atribución en ambas escalas.
- En f, la mediana de P menos B debe quedar a ±10 % de 3.145.728 bytes. Todo control de páginas fallido o intercambio afecta la interpretación de RAM. El margen por grupo es el mayor entre 64 KiB y la deriva absoluta máxima S menos E. En los pares se suman ambos márgenes. Una base RSS de B que alcance la mitad del pico impide atribuir al códec la diferencia de picos.
- Cada comparación exige cinco de seis diferencias del mismo signo fuera del margen aplicable en cada escala, controles válidos y confirmación de C y D. En el consenso, 1 indica mayor coste de N, −1 menor y 0 evidencia insuficiente. Un único ejecutor sólo describe su serie. Se investigan también razones de CPU superiores a 2 y picos interpretables más de un 25 % mayores.
