# Nexo.Image · validación independiente de la propuesta

**Dictamen B del 29 de diciembre de 2026 — FAIL para 0.1.0.** La hoja de ruta conserva los cinco objetivos en orden. Encontré dos bloqueos en la primera entrega y detallo cómo cerrarlos. La revisión cubre el diseño y la viabilidad de sus pruebas. Todavía no existe código del paquete para certificar.

| Identificación | Valor |
|---|---|
| Revisión examinada | `55fa7ce7a57b19234e856051a13d4c4f782e2bdf` |
| SHA-256 de [propuesta.md](propuesta.md) | `5730a0c0f0c5729a12212c074f3107c36f08a8e5aa17334f3aa5b7ca2c8d1ab0` |
| Nexo, guía, biblioteca y runtime | 0.9.0 en [4badaa41d921902731fe644de9a8f8d27aefe680](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680/compilador) |
| Entorno | Linux 6.18.64 x86-64, AMD EPYC 9V74, GCC 14.2.0, Go 1.27.5, Rust 1.99.1, image 0.25.10 sin características por defecto, Python 3.12.14 |

Trabajé desde una extracción limpia de los archivos del SHA indicado. Escribí las sondas en paquetes temporales aparte, con las dependencias locales, un directorio propio de compilación y los comparadores separados. Regeneré los datos, los ejecutables y las mediciones. Los resultados siguientes corresponden exclusivamente a estas pruebas.

## Bloqueos antes de C

### B1. El contrato de `Pixel8` permite perder canales

En el §3 se exige `Unpack(Pack(p)) == p`. Probé un tipo externo `Mark(On: Bool)` de formato `Gray8` cuyo `Unpack` devuelve `On = raw[0] > 0` y cuyo `Pack` devuelve 0 o 255 seguido de tres ceros. El tipo pasa esa igualdad para sus dos valores, ignora los bytes sobrantes y cumple los cuatro contratos de coste. Tanto el intérprete como el ejecutable dieron `[255,0,0,0]` al evaluar `Pack(Unpack([9,71,2,63]))`. Una fila cruda puede contener el gris 9. Leer y volver a escribir ese píxel cambiaría el byte a 255.

**Corrección verificable.** Exigir también que, para todo arreglo de cuatro bytes y `b` canales del formato, `Pack(Unpack(raw))` conserve exactamente los primeros `b` bytes y complete con ceros. Incluir color oculto con alfa cero. Las implementaciones externas deben ser totales y deterministas sobre ese dominio. La biblioteca calcula sus índices a partir de la geometría validada y la ley algebraica queda a cargo del implementador. Especificar `with no_alloc, no_io, no_block, no_suspend` en las tres firmas del trait. Al omitirlo obtuve `NX-E0412`, `NX-E0413`, `NX-E0414` y `NX-E0415` en los genéricos que invocan `Kind`, `Pack` o `Unpack`. Con los contratos explícitos compiló el consumidor. Añadir a aceptación la vuelta desde bytes en los cuatro formatos y una implementación externa fiel. El ejemplo `Mark` debe fallar la ley en una prueba de propiedades, aunque compile.

### B2. El método del banco deja indeterminados el trabajo y la comparación

El §6 mezcla un mínimo de 200 ms **en el motor más rápido**, idéntico recuento para todos y operaciones desde un acceso puntual hasta escribir 31,64 MiB de RGBA8 en 4K. Faltan el valor de N en los tamaños lineales, el cruce efectivo de escenarios, las rutas comparables, el alcance de los controles y de la repetición por ruido. En el §7 una medición ausente bloquea la entrega. Así C y D podrían obtener matrices distintas siguiendo el texto.

**Piloto de viabilidad.** Fijé CPU 3, un hilo, semilla 53, una ronda descartada y cinco medidas intercaladas con proceso nuevo por motor. En una imagen RGBA de 64 × 64 generada con la fórmula del §5, sin forzar el alfa, recorrí `x = i mod 32`, `y = floor(i / 32) mod 32`. Leí y sumé los cuatro canales rectos. Para la segunda operación creé además una subimagen de 32 × 32 en esa posición y leí su esquina. Cada ciclo de 1.024 operaciones dio 522.752 en ambos motores. Go usó `NRGBAAt` y `SubImage` en coordenadas del padre. Python usó una vista NumPy, cuatro conversiones a `int` y coordenadas locales. Son diagnósticos del coste de llamar a cada interfaz.

| Trabajo | Iteraciones Go / Python | Mediana Go ns/op | Mediana Python ns/op | Cociente | Duración Python estimada al igualar N con 200 ms en Go |
|---|---:|---:|---:|---:|---:|
| Lectura | 67.108.864 / 524.288 | 3,984 | 634,958 | 159,4 | 31,88 s |
| Subvista y lectura | 8.388.608 / 524.288 | 61,416 | 947,282 | 15,4 | 3,08 s |

El primer caso obligaría a unos 50,2 millones de lecturas por muestra. Si se repitiese esa relación en los 96 escenarios de cuatro formatos, seis tamaños, dos fondos y dos disposiciones, solo las lecturas de Python costarían **11,05 h** con 13 rondas. Es una extrapolación y el coste depende del formato. Incluso a 200 ms en todos los motores, 96 escenarios por 12 operaciones por tres motores por 13 rondas dan 44.928 ejecuciones y 2 h 30 min de intervalo interno. Faltarían pilotos, arranques, controles y posibles repeticiones. La medición de Python incluye su intérprete y la conversión de escalares. Usarla para clasificar la velocidad del núcleo de memoria introduciría un sesgo.

**Correcciones verificables del protocolo.** Fijar antes de implementar los siguientes puntos o un diseño equivalente que pueda auditarse.

1. Separar la cobertura de corrección del muestreo de rendimiento. Conservar las 96 combinaciones aplicables para comprobar bytes, todos los casos del §7, rechazos, centinelas, el corpus completo, las 42.000 copias y las 10.000 operaciones aleatorias. Especificar N, prefijo, pasos, dimensiones activas, recorte, zonas de solapamiento, semillas, definición de uniforme y alfa variable, y las operaciones que solo admiten dueño compacto. Un manifiesto determinista debe enumerar celdas, comparadores, controles y exclusiones justificadas, con su recuento antes de medir.
2. Para rendimiento basta un conjunto representativo previamente fijado. Por ejemplo, indexar formatos y tamaños desde cero en el orden del §6 con `N = 4096`. En cada uno de los 24 pares `(f,t)`, usar disposición `(f+t) mod 2` y fondo `(floor(f/2)+floor(t/2)) mod 2`. Cero indica compacto o uniforme. Uno indica desplazado con paso impar o no uniforme. Así cada tamaño tiene las cuatro combinaciones de fondo y disposición, cada formato las recorre todas y se conservan los seis tamaños. Para desplazadas sirve offset 5 y añadir 3 bytes a una fila par o 2 a una impar. En copia entre pasos, usar un destino con offset y paso distintos. No extraer conclusiones aisladas sobre el efecto de un factor que cambió junto a otro.
3. Un ejemplo de recuento es medir en los 24 pares `Sub` y lectura, `Row` y lectura, `Get`, `Set`, ambos rellenos, `CopyFrom`, `CopyWithin`, `EditRows`, `ToBuffer`, `ExpandInto` y `ToRgba8`. En los 12 compactos añadir `New` con su inicialización obligatoria y la transferencia `Adopt → IntoBytes` como una vuelta observable. Si se quieren los dos costes por separado, describir cómo se aísla cada uno sin introducir una copia o una reserva en el intervalo. Este ejemplo da 312 celdas de trabajo, hasta 12.168 procesos para tres rutas por celda y 13 rondas antes de controles, pilotos y repeticiones. A 50 ms por muestra se acumulan unos 10 minutos de reloj interno, a 200 ms unos 41 minutos. Ambos cálculos excluyen arranque y validación. Publicar también un subconjunto breve de regresión con identificadores de esas mismas celdas.
4. Calibrar lotes **por motor y celda** con un objetivo de duración, límite de iteraciones y tope de tiempo. Repetir ciclos completos de idéntica secuencia observable, registrar vueltas, bytes activos y tiempo bruto y normalizar por operación. Para operaciones grandes puede bastar una vuelta. Fijar el lote durante las rondas medidas. Declarar cómo se consume el resultado con una dependencia que impida eliminar operaciones, comprobar la suma de cada ciclo y comparar todos los bytes finales fuera del reloj. Conservar dos rondas descartadas, once intercaladas y una repetición completa del grupo de rutas emparejadas si alguna MAD relativa supera el 5 %. Guardar ambas series. Publicar el número exacto de muestras y el tratamiento de errores y plazos.
5. Medir CPU y RSS de proceso por separado del intervalo interno. Si se usan lotes distintos, la CPU bruta de procesos con distinto trabajo no sirve para el umbral de 2×. Para ese umbral fijar una pasada de proceso de **igual trabajo** en las rutas realmente equiparables, con preparación, calentamiento, lote y comprobación iguales. Acotar el lote con el motor más lento de la familia. Registrar la CPU total y el RSS máximo de hijos nuevos con un lanzador mínimo. Especificar el control vacío por ejecutable y el control de páginas tocadas por conjunto de respaldos y capacidades equivalentes. Compartirlos solo entre celdas con idéntica preparación. Contarlos en el manifiesto. Publicar picos absolutos y marcar las razones dominadas por arranque o memoria base. No restar máximos de procesos distintos.
6. Distinguir carga de servidor y latencia interactiva del bucle de caudal. Fijar caso, simultaneidad, número de solicitudes posteriores al calentamiento, inicio y fin de la latencia y cálculo de p95. Si son ensayos separados, contarlos una vez por escenario de aplicación. Identificar en qué entrega se ejecutan.

### Comparabilidad exigible para cerrar B2

| Trabajo | Rutas y condiciones |
|---|---|
| Propiedad y puesta a cero | `ImageBuffer::from_raw` y `into_raw` para vectores de longitud exacta. Go puede envolver `Pix` por referencia, sin verificar propiedad exclusiva. Identificarlo como control. Para `New`, comprobar ceros y distinguir reserva lógica de primer acceso físico a todas las páginas. Medir también el primer uso completo en igualdad de condiciones. |
| Subvista, fila y píxel | Rust `view` o `FlatSamples`, Go `Gray` y `NRGBA`. Leer los mismos canales en la misma posición. Un rango de bytes es un control de acceso directo. Las conversiones de `Color.RGBA()` pierden color oculto. Excluirlas. Para LA y RGB, un bucle Go manual debe identificarse como tal. |
| Relleno y copia | Separar destino preasignado y salida que reserva, misma cantidad de bytes escritos y verificación del respaldo entero. Rust `copy_from` y Go `draw.Src` con NRGBA conservan los bytes. `copy_from_slice` y `copy` son controles compactos. Para solapamiento son pertinentes `copy_within` y `draw.Src` sobre el mismo NRGBA. Un método que necesita una instantánea completa debe declarar ese coste. |
| Materialización y expansión | Forzar salida compacta y comprobarla, incluido RGB oculto. Distinguir conversión sobre destino existente de conversión que crea un búfer. En libvips desactivar caché de operaciones, fijar concurrencia y exigir `write_to_memory`. En Pillow contar `tobytes` cuando se pide salida de bytes. Identificar copias adicionales que requiera cada adaptador. |
| Interfaz Python | Mantener NumPy, Pillow y pyvips como oráculos. Para tasas de memoria usar llamadas sobre áreas completas y medir el coste fijo de invocación y consumo sin recorrer la imagen. Si domina el enlace, publicar la ruta de extremo a extremo en grupo aparte. Evitar una llamada interpretada por píxel frente a un bucle nativo para el umbral de CPU. Etiquetar los casos sin equivalente y abstenerse de formar cocientes con ellos. |

Las dos rutas de una misma familia, como los dos métodos de Rust, no constituyen dos referencias independientes. La comparación de una vista debe producir una vista real con lectura observable. Una copia requiere salida materializada. El caudal cuenta bytes activos de destino una sola vez, sin huecos. Para lecturas puntuales y vistas corresponde ns/operación.

## Evidencia independiente

### Fuentes, hoja de ruta y dependencias

Consulté los 22 enlaces de referencia del §1 y la documentación técnica de los hitos siguientes. Contrasté las firmas de Nexo en la revisión actual y las API de Go y Rust en sus fuentes instaladas. Las decisiones principales quedan respaldadas.

- [ImageSharp](https://docs.sixlabors.com/articles/imagesharp/processing.html) distingue mutación de clonación y conserva el orden de las operaciones. [Los préstamos por filas](https://docs.sixlabors.com/articles/imagesharp/pixelbuffers.html) encajan con el acceso acotado y con almacenamiento futuro segmentado. [image-rs](https://docs.rs/image/0.25.10/image/flat/struct.FlatSamples.html) valida respaldo y canales. Su `from_raw` admite longitud sobrante. La condición exacta de `Adopt` está justificada.
- [Go](https://go.dev/src/image/image.go) conserva coordenadas y paso del padre, además de intersectar el recorte. Los oráculos ajustan el origen. [OpenCV](https://docs.opencv.org/4.13.0/d3/d63/classcv_1_1Mat.html) considera continua una sola fila y excluye el solapamiento parcial de `copyTo`. [SkPixmap](https://api.skia.org/classSkPixmap.html) descuenta el sobrante de la última fila. [Pillow](https://pillow.readthedocs.io/en/stable/reference/Image.html) solo comparte ciertos modos con `frombuffer`. [ToTensor](https://docs.pytorch.org/vision/stable/generated/torchvision.transforms.ToTensor.html) advierte sobre el escalado de máscaras.
- [libvips](https://www.libvips.org/API/current/how-it-works.html) exige demanda efectiva en el destino. Sus [regiones](https://www.libvips.org/API/current/class.Region.html) tienen estado local al hilo. La planificación por regiones y las restricciones de propiedad admiten una revisión propia en etapa 4. Sigue pendiente demostrar la vectorización de cada bucle real.
- La ruta conserva transformación y composición en 2, BMP, QOI, PNG y JPEG antes de WebP en 3, ejecución por bloques, hilos y SIMD en 4, y EXIF, ICC, secuencias y límites acumulados en 5. Las referencias de [PNG](https://www.w3.org/TR/png-3/#11IDAT), QOI 1.0, los anexos B, C, F y G de T.81, RFC 9649, Exif 3.1 e ICC.1:2022 concuerdan con el alcance propuesto. PNG recomienda ignorar sobrantes al final del último IDAT. Deben seguir contándose y validándose los CRC. Comprobé en [Nexo.Compression](../../Nexo.Compression/compression.n) los símbolos indicados y el [vector de 15 divisiones](../../Nexo.Compression/docs/propuesta.md). La revisión de los respectivos perfiles y algoritmos corresponde a sus ciclos.

### Consumidor y préstamos

Declaré la superficie del §3 en un paquete temporal `image`, con cuerpos de prueba para una geometría fija y respuestas simuladas para operaciones ajenas a la sonda. Otro paquete llamó a las funciones y métodos públicos. Se verificaron genéricos sin campo ficticio, límites opcionales, el trait externo, los parámetros de propiedad, las cláusulas `from`, la captura editable y los contratos de coste. Pasaron `nexo check`, `check --costs`, `check --trust`, `test`, `fmt . --check` y `lock --check` en la versión final de las sondas. El comprobador acreditó ausencia de reservas en las funciones del consumidor dedicadas al préstamo, edición y transferencia. Los cuerpos simulados solo acreditan resolución de tipos.

- El ejemplo del §3 produjo `[81, 9, 2, 83, 10, 4, 85]` con `nexo run --no-hot` y el binario de `nexo build --no-hot`. En otra prueba una función devolvió una vista de los bytes del llamante tras destruir la variable local de geometría. Las filas devolvieron 2 y 4. El cierre acumuló 6 y modificó únicamente los dos elementos permitidos. Un respaldo corto produjo cero llamadas. Tras escribir el gris 33 se obtuvo `[81, 33, 2, 83, 10, 4, 85]` por ambas vías. Usé `Array`, `Bytes` y cortes. La lista conservó capacidad 8.199 tras entregarla y extraerla.
- En un tercer consumidor con dependencia local a [Nexo.UI](../../Nexo.UI/ui.n), `Rgba8(253,128,17,0)` pasado a `ui.RgbaFromBytes` dio `0.99215686 0.5019608 0.06666667 0.0` por ambas vías. Se comprobó la igualdad de cada canal con su división en `F32`. El paquete de la sonda no depende de UI.

| Prueba externa rechazada mediante `nexo check` | Diagnóstico obtenido |
|---|---|
| Devolver vista de lista local o de dueño local | `NX-E1318` en ambas |
| Mutar dueño prestado, editar el respaldo vinculado, pasarlo también como fuente o capturarlo en el cierre | `NX-E1105` |
| Escribir RGBA en gris o pasar una vista RGBA a la copia gris | `NX-E0102` |
| Construir desde fuera el dueño o la geometría con campo privado | `NX-E1308` |
| Volver a emplear la lista consumida por `Adopt` | `NX-E0202` |
| Retener la fila en una lista capturada por el cierre | `NX-E1320` |
| Entregar `List<U32>` como `Slice<U8>` | `NX-E0102` |

### Regiones, errores e invariantes

Regeneré el corpus en el orden de §5. Un cálculo escalar independiente produjo exclusivamente los canales de las coordenadas recortadas. Construí aparte respaldos con prefijo y paso, sin último relleno en NumPy y Rust, con relleno completo en Pillow y compactos en libvips. Comparé **todos los bytes por caso** antes de cotejar las huellas.

| Referencia | Casos | Resultado |
|---|---:|---|
| NumPy 2.3.5 | 320 | Todas las ventanas comparten memoria. Rechazó las 320 entradas un byte cortas. |
| Pillow 13.0.0 | 320 | `frombytes` con modo, paso y orientación explícitos, `crop` y `tobytes` exactos. |
| pyvips 3.2.0 con libvips 8.18.8 | 320 | Entrada compacta, caché deshabilitada, un hilo, `crop` y salida forzada exactos. |
| Rust image 0.25.10 | 320 | `FlatSamples`, `as_view`, `view` y `get_pixel` exactos. También rechazó las 320 entradas un byte cortas. |
| Go 1.27.5 | 160 | `GrayAt` y `NRGBAAt` exactos en los casos L y RGBA. |

La salida conjunta fue de 21.560 bytes, SHA-256 `43e78a11d9c727e5d7caba0250deb032441dcc4aad22afb548bc8b7c95486a42`. El subconjunto de Go dio 10.780 bytes, SHA-256 `9f6a3722d6c4d4d2993664bf02d398f679626bc81669a99506224b35e0d0d74c`. El ejemplo RGBA de 5 × 4 confirmó `End = 92`, origen de subvista 30, extensión 35, final 65 y los 24 bytes publicados.

El oráculo de geometría usó enteros de Python sin límite de precisión y la igualdad `span = active + (stride − row) × (height − 1)`. En 23 casos explícitos y 1.662 variaciones de los ocho campos de entrada y límites verificó el orden de errores de §4. Para el barrido usé cuatro tamaños de píxel, geometrías de 1 × 1, 5 × 4 y 8.192 × 8.192, topes de fábrica y todos a M. Varié cada campo individualmente entre el mínimo, −1, 0, 1, M−1, M y la frontera propia con sus vecinos representables. Hubo 645 descripciones válidas.

| Caso | Resultado del cálculo exacto |
|---|---|
| `Tight<Rgba8>(2^61,1)` | `SizeOverflow` en fila |
| `Tight<Gray8>(M,2)` | `SizeOverflow` en píxeles |
| `Tight<Rgba8>(2,2^60)` | `SizeOverflow` en bytes activos |
| `Strided<Gray8>(1,2,M,0)` | `SizeOverflow` en extensión |
| `Strided<Gray8>(1,1,M,M)` | `SizeOverflow` en final |
| `Strided<Gray8>(1,1,M,0)` | Un byte, continua |
| `Strided<Gray8>(1,1,M,M−1)` | Un byte, final M. Para respaldo de un byte corresponde `BufferTooShort`. |
| RGBA8 a 8.192 × 8.192 y paso 32.768 o 32.769 | El primero cabe exactamente. El segundo produce `ByteLimit`. |
| RGB8 y RGBA8 a 2 × 2 con tope 12 bytes | RGB cabe, RGBA da `ByteLimit`. |

Los productos fuera de rango y `M.TryAdd(1)` devolvieron `Err(30)` en Nexo y los productos de M por uno y cero devolvieron M y cero. Coincidieron el intérprete y el ejecutable con pila de 8 MiB bajo límite de espacio virtual de 48 MiB y plazo de dos segundos aplicado al binario.

En un padre de 5 × 4 comparé el criterio por sumas exactas con el de restas tras validar las coordenadas. Con cada campo en `{mínimo I64, −1, 0, 1, 2, 3, 4, 5, 6, M−1, M}` coincidieron los 14.641 casos, 150 válidos, 6.897 con dimensiones inválidas y 7.594 fuera de rango. Validar el padre garantiza que cada extremo activo de una hija válida cae antes o en el extremo del padre. `Sub` debe respetar incluso los límites elevados con los que se admitió el padre. Conviene añadirlo como regresión para evitar revalidar accidentalmente con los topes por defecto.

Enumeré en el modelo 42.000 traslados de §7 con prefijo de tres bytes, sufijo de cinco y pasos compacto y con tres bytes adicionales. Comparé el respaldo completo de la copia dirigida contra una instantánea. Coincidieron todos, incluidos 12.768 con intersección, de los que 5.600 eran identidad. Hubo casos en los ocho sentidos. Esta prueba valida la regla de recorrido. C y D deberán contrastarla con el paquete real.

### Copias, CPU y RAM

Repetí el protocolo de línea de base del §6 con programas propios. Cada hijo tocó dos superficies de 1.920 × 1.080 × 4 bytes antes de cuatro copias de calentamiento y 64 medidas, con cambio de origen y lectura de destino en el índice fijado. Compilé con `nexo build --no-hot`, `go build` y `cargo build --release --locked --offline`. Usé `black_box` en ambos lados de Rust, `GOMAXPROCS=1`, afinidad 3, seis rutas intercaladas con `random.Random(73)`, once rondas por serie y un único hijo medido en cada instante.

Los **132 procesos** dieron suma interna 4.704 y suma ponderada 4.385.845.053.633.856. El reloj interno mide las 64 copias. La CPU es la mediana de la suma de usuario y sistema por hijo, con arranque, preparación, calentamiento y comprobación, recogida con `wait4`. El RSS es la mediana de los máximos por proceso en KiB. Los cuartiles son inclusivos. La MAD relativa es la desviación absoluta mediana dividida por la mediana del tiempo interno.

| Serie y ruta | Mediana ms | Q1–Q3 ms | MAD % | GiB/s | CPU ms | RSS KiB |
|---|---:|---:|---:|---:|---:|---:|
| 1 · Nexo filas | 43,67 | 36,72–45,25 | 12,33 | 11,32 | 68,63 | 16.768 |
| 1 · Nexo compacto | 49,93 | 44,20–57,89 | 13,67 | 9,90 | 78,15 | 16.768 |
| 1 · Go compacto | 40,34 | 34,20–44,04 | 15,23 | 12,25 | 75,82 | 18.496 |
| 1 · Rust compacto | 68,68 | 46,73–81,91 | 26,36 | 7,20 | 89,78 | 17.216 |
| 1 · Go draw | 39,02 | 32,93–48,64 | 15,94 | 12,67 | 71,77 | 18.624 |
| 1 · Rust copy_from | 144,25 | 93,19–165,18 | 18,43 | 3,43 | 166,75 | 17.216 |
| 2 · Nexo filas | 42,27 | 41,13–60,50 | 20,61 | 11,70 | 74,02 | 16.768 |
| 2 · Nexo compacto | 57,55 | 34,54–87,27 | 50,33 | 8,59 | 82,76 | 16.768 |
| 2 · Go compacto | 35,89 | 34,01–39,72 | 9,96 | 13,78 | 72,87 | 18.496 |
| 2 · Rust compacto | 59,09 | 46,36–65,70 | 18,82 | 8,37 | 82,53 | 17.216 |
| 2 · Go draw | 42,21 | 32,87–53,76 | 23,24 | 11,71 | 84,77 | 18.496 |
| 2 · Rust copy_from | 115,44 | 71,71–155,69 | 41,92 | 4,28 | 173,81 | 17.208 |

Las dos series superaron el 5 % de MAD en todas las rutas. Se reproducen la integridad de los datos y el orden de magnitud de la memoria, con dispersión suficiente para evitar clasificaciones de velocidad. Ambas superficies ocupan 16.200 KiB lógicos. Los ejecutables Nexo miden únicamente un bucle sobre segmentos de bytes.

### Controles adicionales y observaciones

- **Transferencia.** Hice 64 vueltas de entrega, vista, subvista, fila, cierre y extracción en una sonda con una lista de 64 MiB. Alteré una posición por vuelta y comprobé capacidad, longitud y dato. El comprobador verificó `no_alloc` en esa función y el C emitido transfiere el puntero y anula el campo anterior. Con pila de 8 MiB y `ulimit -v 98304` el binario terminó correctamente y registró 66.048 KiB. Al añadir una copia ordinaria, seguida de una modificación que distinguía original y copia, el comprobador señaló la reserva, el proceso limitado salió con 101 y sin el límite registró 131.584 KiB. El control distingue una duplicación de la superficie.
- **Lanzador.** Ejecución del mismo programa pequeño con `fork`, `exec` y `wait4`. Desde Python obtuve 5.340 KiB de pico atribuido al hijo y 70.892 KiB tras mantener vivos 64 MiB en el padre. Mediante un lanzador C mínimo que crea y espera a su propio hijo obtuve 640 KiB en ambos casos. Hay que controlar la memoria heredada antes del `exec`. El coste de reservar espacio virtual sin tocar las páginas tampoco representa RAM usada.
- **Reloj.** [`std.time.Ticks`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/time.n#L1-L6) usa [reloj monotónico en Linux](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_std.h#L650-L659). `time.ProcessTicks()` da `NX-E0101`. La ausencia de un reloj de CPU en esta interfaz se sigue en [Nexo#71](https://github.com/Hackerprod/Nexo/issues/71). La medición externa de CPU total sigue siendo viable.
- **Reserva.** Con `Bytes = [1,2,3]` y `Reserve(67108864)` obtuve longitud 3 y capacidad 67.108.867. El hijo compilado con `--stack 8` y `ulimit -v 49152` salió con 101 y «no queda memoria». `TryReserve` dio `NX-E1402`, siguiendo [Nexo#70](https://github.com/Hackerprod/Nexo/issues/70). Es correcta la distinción entre presupuesto lógico y falta física de memoria.
- **Expansión.** Con GCC, `--no-hot --cpu x86-64-v3`, 32.768 grises, 10.000 vueltas, dos rondas descartadas, once medidas y semilla 19, los 39 procesos dieron suma 13.746.072. En orden de §6, las medianas del intervalo fueron 317,78, 673,10 y 57,93 ms, con MAD relativas de 7,80 %, 6,55 % y 14,40 %. Recompilé el C de `--emit-c` con las opciones de la herramienta y `-fopt-info-vec-all`. En el bucle de expansión GCC descartó la primera variante por coste y usó vectores de 32 bytes en las otras dos. El tercer método escribe palabras y requiere otra representación. Esta sonda diagnóstica, vinculada a [Nexo#69](https://github.com/Hackerprod/Nexo/issues/69), no habilita sustituir el respaldo de bytes.

**Condición de nueva revisión.** Para pasar a C, A debe precisar la ley y los efectos de `Pixel8` y dejar un protocolo de banco finito, reproducible y equiparable con cobertura de corrección intacta. B verificará la nueva revisión exacta. Los controles anteriores respaldan la viabilidad del núcleo y no sustituyen las pruebas del producto en C y D.
