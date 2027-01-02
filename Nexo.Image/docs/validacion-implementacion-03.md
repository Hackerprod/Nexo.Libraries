# Nexo.Image 0.3.0 · revisión independiente de BMP y QOI

**PASS de D para Nexo.Image 0.3.0 en `9b17bcf45d35339af9b16ecd5c631606958622db` · 30 de diciembre de 2026.** Verifiqué el producto, la documentación y los consumidores de BMP y QOI, el núcleo histórico y las dos series del banco con Nexo `bc58b9b`. No quedan discrepancias funcionales sin explicar.

Las dos series no permiten afirmar una diferencia reproducible de CPU. En las cuatro rutas QOI el pico RSS de Nexo supera al de la referencia C entre el 4,13 % y el 6,01 %. El [análisis conjunto](#resultados-de-d-y-consenso) conserva esos resultados y explica la decisión de aceptarlos. El [cierre](#cierre-de-la-entrega) precisa el alcance. Las menciones a verificaciones pendientes de los dictámenes anteriores describen el estado de cada corte.

## Primer dictamen funcional

**PASS funcional de D para BMP y QOI en `6ca0577618231c07b648bd493e2faefc09a40ce9` · 30 de diciembre de 2026.** La [propuesta](propuesta-03.md), aprobada en el [dictamen de B](validacion-propuesta-03.md), fija por separado la conformidad funcional y las mediciones. La decisión de cierre sigue pendiente de la entrega completa y de la réplica de §9.

## Qué revisé

- Extraje con `git archive` el producto `6ca0577618231c07b648bd493e2faefc09a40ce9`. Los cortes `b5f2cd176a9f6980587b3d8accff4867f1ead8eb` y `76f2c2e3020b3f50278aec6e33fc77cfd30ce30d` añadieron pruebas y registros sin cambiar una línea de producto. Verifiqué la propuesta con la huella de B, `1cca102b724723399768216e93cbfd1110f4048c39724c79cb0eb6276960ac9d`.
- Usé Nexo 0.9.0, revisión `bc58b9b20bae1bdea09893579591d61b54f5f867`, árbol limpio, `dirty=false` y ejecutable de SHA-256 `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910`. Los hijos nativos usaron `--no-hot --stack 8`. Los modelos, ajenos al código Nexo y a los generadores de C, usan Python 3.12.14, campos binarios con `struct`, razones con `Fraction` y enteros de precisión arbitraria.
- Mi consumidor declara exclusivamente `image` y `codecs` 0.3.0. El bloqueo contiene una sola identidad de `image` y llega a `compression` 0.1.0 a través de `codecs`. Las huellas respectivas son `053fbac89aab3f56641e707e94ff3002117da59d9236f799dfb7647aec7e4642`, `7a7efa794b893b8b4a26fb314e7aada5bb446d3feb4d093ca175f41f64897ab7` y `54c736cf21fbd4bf568565d8e184796f1d4e77a0884f30487e4d75ee76f3d4e9`.

## Lectura y escritura por fragmentos

Separé el modelo de archivo completo del conductor Nexo. El primero interpreta las operaciones en orden físico e invierte las filas al reconstruir el destino lógico. El segundo sólo conoce la interfaz pública. Al variar los cortes conserva los sufijos aún pendientes, altera los bytes consumidos y vuelve a usar el respaldo de salida. En éxitos compara el archivo o ráster byte por byte. Para cada error comprueba causa, formato, posición exclusiva de entrada, índice físico de píxel, campo y detalle.

| Grupo independiente | Casos | Resultado |
|---|---:|---|
| Lector con 105 archivos breves | 25.045 | 12.785 éxitos, 12.155 truncamientos y 105 rechazos por un segundo archivo en `Whole` |
| Escritor con 78 configuraciones | 4.206 | 2.220 éxitos, 1.908 truncamientos y 78 rechazos por entrada de más |
| Accesores, geometría y operaciones completas sobre esas semillas | 4.800 | 2.336 éxitos, 900 muestras no representables y 1.564 intenciones o tipos incompatibles |

Los dos primeros grupos incluyen todos los prefijos propios, cada bipartición con capacidades 1, 2, 3, 4, 5, 7, 13, 64 y 257 en rotación inversa al escribir, byte a byte y tramos 1, 3, 2, 17, 5 alternados con vacíos. Comprobé los contadores de cada llamada, `Row`, `ByteX`, un `RowEnd` por fila, la prioridad de ese evento al llenar el último byte y el consumo exacto en `First`. En estado activo probé destinos vacíos antes de continuar y, durante el drenaje final, un `Feed` indebido antes del siguiente `Finish`. Tras el cierre exigí `InvalidState` incluso con destino vacío. En los destinos completos usé prefijo de cinco bytes, paso con huecos y cola centinela. En cada error comprobable se conservaron el contenido, la capacidad y la longitud.

## Regresiones B1, B2 y B3

- **B1.** En 3.254 controles V5, incluidos los dos prefijos de 138 bytes de la propuesta, el perfil excluido se diagnosticó antes de aplicar la igualdad del tamaño. Desde 18 hasta 137 probé tanto EOF físico como presencia del byte con cuotas agotadas. En todos los cortes del archivo incrustado y el vinculado, con cuota amplia o de 138 bytes, el rechazo conservó el identificador sin signo. No se resolvió la ruta de la muestra vinculada.
- **B2.** En 22.687 controles cubrí las longitudes 1…373 y los cuatro tipos físicos. Los mínimos sólo coinciden en siete longitudes. Para 62 negros opacos el lector admite `fd` en 23 bytes y el escritor emite `6a fc` en 24. Para 2⁶² píxeles, en gris, comprobé mínimos 74.382.032.555.280.473 y 74.382.032.555.280.474 y máximos `None` sin crear los respaldos.
- **B3.** En la serie de 480 recorridos obtuve 372 truncamientos, 72 excesos de archivo y 36 de trabajo. En los otros 510 obtuve 204 fallos al codificar operaciones, 272 en el marcador y 34 archivos completos de 38 bytes. Otros 3.586 controles cubrieron la repetición al EOF, el cargo inmediato de la número 62 y las formas completas. Con el tope de 24 bytes el fallo del RUN de `a b b c` se localizó en el byte 16, píxel 2, también cuando ya se había aceptado parte de la cuarta muestra.

## Barridos y mutaciones

- En BMP ejercité CORE, INFO, 52, 56, V4 y V5 con ambos órdenes admitidos, paletas de varias longitudes, colores repetidos, huecos y bits sobrantes sucios. En RLE4 y RLE8 intercalé saltos, EOL, EOB y literales de 3, 4, 5, 6, 7, 8, 9, 254 y 255 índices. En 6.704 lecturas de la matriz ampliada, incluidas 500 configuraciones aleatorias de máscaras contiguas disjuntas, acertaron 6.475 salidas y 229 rechazos de representación.
- Para cada una de las 65.536 palabras de RGB555 y RGB565 calculé cada razón de canal antes de redondearla. Las cuatro rutas por perfil devolvieron las dos huellas de §8, `1f538bb325661be097b2540cb400b763b316e895ce695019dc1f0ce848950d51` y `eb917970f94794edac2c7560f3e35facee276a95975da5c344f9ca54f4de509e`. En los 9.216 ensayos de escritura, cada canal de cinco bits admitió 32 niveles exactos y erró como máximo cuatro al redondear. Para el verde de seis bits fueron 64 y dos.
- Las 384 comprobaciones agregadas de QOI cubren los 64 DIFF y 16.384 LUMA desde `ff ff 00 ff 10`, RUN de 1…62 en dos estados, las 64 posiciones iniciales de INDEX, su ocupación y colisiones al sumar 64 a R. El modelo decide los códigos de escritura por píxel con aritmética modular. Conserva la caché entre filas y vuelve a insertar también las muestras procedentes de INDEX.
- Generé por formato dos series de 2.000 archivos distintos, semillas 3031 y 3032, mediante inversión de un bit, entero de cabecera extremo, borrado, inserción, duplicación y truncamiento. Apliqué los topes de §8. Cada entrada pasó por `Verify`, `DecodeAs` y dos recorridos de flujo, uno entero y otro con partición independiente. En los 32.000 recorridos hubo cero diferencias con el oráculo.
- Por separado tomé los seis lotes binarios conservados por C. Usé sólo las entradas y la descripción de cada operación para recalcular la salida y el diagnóstico. Los 4.402 casos BMP, 478 QOI y 8.000 mutaciones reprodujeron los bytes esperados, las seis huellas de los lotes y las seis de veredictos del [registro de C](../codecs/tests/corpus.json). Esta comprobación no volvió a ejecutar la campaña de C.

## Fronteras, uso y errores

| Serie propia | Comprobaciones | Qué se contrastó |
|---|---:|---|
| Geometría | 5.680 | Ejes alrededor de 2¹⁵, 2³¹ y 2³², máximos I64, área, paso, tamaño final y orden entre desbordamientos y política |
| Configuración | 324 | Detección y prefijos, selección obligatoria, paletas vacías, cortas y largas, profundidad e incompatibilidad del tipo |
| Presupuestos | 47.840 | Cada tope en −1, cero y alrededor del coste, uno o dos recorridos, destino corto y geometría ajena |
| Estructuras dañadas y controles válidos | 17.077 | Contradicciones de cabecera, máscaras, paleta, escapes RLE, agotamiento del cuerpo, etiquetas, marcador y precisión de los canales |

Los 47.840 controles de política incluyeron 20.352 éxitos. Los demás se rechazaron por la causa esperada antes de escribir en las rutas completas. En las máscaras conservé las razones originales para decidir si el color era gris y si el alfa era opaco. Por ejemplo, en V5 con alfa `ffc00000` y palabra `ff800000`, 1022/1023 se lee como 255 al convertir a RGBA, pero la salida RGB se rechazó en el byte 142, píxel 0. En RLE8 el byte de alineación distinto de cero produjo `InvalidPadding`. En RLE4 lo exigí presente y acepté cualquier valor.

Repetí 51.288 registros de siete lotes con otro conductor que declara EOF en cuanto se consume el último byte disponible, incluso después de `NeedOutput` o `RowEnd`. La salida serializada de cada lote fue idéntica, incluidos los diagnósticos. En doce casos reducidos, el intérprete y el binario también coincidieron con el modelo.

## API, efectos y consumidores

En los informes de costes de `codecs` se registraron 144 funciones. Las 140 que declaran los cuatro efectos dieron `never` y `verified`. Las demás fueron `Owned`, `Decode`, `DecodeAs` y `Encode`. Las solicitudes observadas terminan en `TryReserve` y el llenado de la lista aparece como crecimiento posible por `Push`. No hay enlace nativo ni módulo propio de confianza. Las primitivas informadas corresponden a `std.prelude` y `std.math`. Verifiqué las huellas de los 30 archivos de la estándar y diez del runtime, idénticas a las de [B](validacion-propuesta-03.md).

Mi cliente añadió un quinto `Pixel8` de un canal. En los cinco tipos, el genérico con `Verify`, `Measure`, ambos destinos prestados, lector y escritor dio `never`. El genérico que devuelve una imagen propia dio `maybe` en las cinco instancias. Quince compilaciones negativas confirmaron los códigos `NX-E1308` para campos y módulo privados, `NX-E1311` para dependencias transitivas, `NX-E0202` al recuperar el lector movido incluso tras un error de apertura, `NX-E1105` al solapar origen y destino, `NX-E1318` al devolver una vista local y `NX-E0102` al cruzar tipos. Un cliente que sólo declaraba `codecs` utilizó los identificadores de formato sin depender directamente de `image`.

En un consumidor temporal con dependencia directa de `ui`, extraje una ficha RGBA de 3 × 2 de un atlas de paso 23 y origen 2. Comprobé en BMP BGRA y QOI el color oculto, cada canal recto en `ui.RgbaFromBytes`, la composición sobre blanco y negro, la orientación a la derecha y un nuevo guardado. Una paleta con dos entradas idénticas conservó sus clases al ampliar mediante `Nearest`. Las 96 palabras F32 de `ChannelsInto` en HWC y CHW coincidieron bit a bit con el cálculo de NumPy en F64 redondeado una sola vez a F32. Intérprete y nativo dieron el mismo resultado.

## Interoperabilidad

Comprobé 60 archivos escritos por el producto y 40 producidos por motores externos, estos últimos tanto en flujo de un byte como en memoria completa. Usé Pillow 13.0.0, Rust 1.99.1 con `image` 0.25.10 y `qoi` 0.4.1, Go 1.27.5 con `x/image` 0.49.0 y la referencia C de QOI con huella `7de6fca1a285b1c20d38f2723dec8b774eb9f144edb9710800a95feeea09375a`. El criterio es el formato definido en la propuesta.

- En BMP BGR24, BGRX32, V5 BGRA y tablas de 1, 4 y 8 bits, las 36 salidas coincidieron al leerlas con Pillow, Rust y Go. En los doce archivos de 16 bits Rust coincidió con el modelo y Go rechazó el perfil. En cada barrido exhaustivo Pillow difirió en 92.160 canales por su cuantización. El BMP RGBA de Pillow que usa `BI_RGB` se leyó como opaco, conforme a la regla de X.
- En QOI las doce salidas RGB y RGBA en los dos espacios coincidieron con los tres motores. Al leer el cuerpo `ff 11 33 55 00` con etiqueta de tres canales, C y Nexo conservaron el alfa, Pillow lo sustituyó por 255 y Rust rechazó el archivo. Para `c0 7f 35`, Rust y Pillow perdieron la opacidad final. Con el DIFF inicial `6a 7f 35` coincidieron los cuatro. Para `fe 19 00 00 01 00`, Nexo, C y Pillow devolvieron transparente el último píxel. Rust conservó el primer color, sin la reinserción de la entrada vacía en la posición cero.

## Memoria y propiedad

En intérprete y nativo, `Reader`, `Info`, `Spec` y `PlanInfo` midieron 1.272, 1.088, 800 y 88 bytes. Para los cuatro formatos físicos y un tipo externo de un canal, `Decoder<P>` midió 1.616 bytes y `Encoder<P>` 1.456. El sumidero de validación ocupa 4.096 bytes. La lectura o escritura por bloques utiliza memoria constante, pero las llamadas pueden mantener varias copias de esos valores en pila.

En hijos nativos nuevos, con `MALLOC_ARENA_MAX=1`, sin volcados y con plazo de 90 s, contrasté la compilación habitual y una copia instrumentada del C emitido. Registré el contador de asignaciones del runtime, los intentos de `nx_array_try`, la capacidad inmediatamente después de `TryReserve` y la de la lista entregada. Las marcas de pasos con datos y de cierre excluyen la E/S de mi conductor.

- Con 48 MiB de direcciones, el QOI de 4.096 × 4.096 y 270.623 bytes produjo `AllocationFailed` en 270.623 al intentar reservar 67.108.864 bytes en `Decode` y `DecodeAs<Rgba8>`. Al reducir la cuota se obtuvo `OwnedLimit` en 14. Al dañar el marcador, `InvalidMarker` en 270.623. En los dos últimos casos hubo cero intentos de reserva. Tanto `Verify` como el flujo aceptaron el archivo válido con `MaxOwned=0`.
- La entrada gris de 16.777.216 bytes se mantuvo viva. El BMP BGRA requirió exactamente 67.109.002 bytes. Se distinguieron `OwnedLimit` en cero y `AllocationFailed` al terminar la entrada activa. El flujo con cuota propia cero entregó el archivo entero. Con 96 MiB, el control de 100.687.872 elementos adicionales rechazó la reserva con `Err(-9901)` y conservó la lista.
- En el mismo hijo, después de cada control, verifiqué cuatro imágenes de 19 × 2. Las capacidades nativas fueron 38, 76, 114 y 152 para los rásteres, y 98, 212, 174 y 212 para los archivos QOI. Observé una solicitud y una reserva satisfecha por cada resultado propio, sin crecimiento posterior y sin reservas en `Into`.

Para los seis flujos usé tres bloques de 65.536 bytes, dos estados y un límite de 96 MiB. Produje el patrón BMP y el negro opaco QOI dentro del hijo. Verifiqué cada byte al recibirlo por el decodificador, además de orden, filas, posiciones, longitudes finales y capacidades. Cada forma pasó por un hijo instrumentado y tres hijos nativos. Otros dos hijos recorrieron sendos archivos de 4.097 × 8.192 que generé fuera del ejecutable, con cortes de 65.497 bytes después del primer bloque. La fila más ancha necesita por sí sola 120.000.003 bytes RGB o 160.000.004 RGBA, por encima del espacio de direcciones permitido.

| Flujo de D | Bytes de archivo | Anónimas P, M y F en KiB | Pico de RSS en KiB | Tiempo total en ms |
|---|---:|---|---:|---:|
| BMP 4.097 × 512 | 6.293.558 | 328, 340, 340 | 1.144 | 59,65 |
| BMP 4.097 × 8.192 | 100.696.118 | 328, 340, 340 | 1.144 | 780,73 |
| BMP 40.000.001 × 1 | 120.000.058 | 332, 344, 344 | 1.144 | 931,58 |
| QOI 4.097 × 512 | 33.857 | 328, 344, 344 | 1.144 | 35,31 |
| QOI 4.097 × 8.192 | 541.356 | 328, 344, 344 | 1.196 | 406,92 |
| QOI 40.000.001 × 1 | 645.185 | 328, 344, 344 | 1.144 | 590,74 |

Las cifras son medianas de los tres hijos nativos, salvo el mayor pico comunicado por `wait4`. P se toma tras tocar los bloques, M en la frontera de bloque posterior a la mitad de la entrada y F al validar ambos cierres. El reloj incluye arranque, generación, esperas y comprobación. Es un ensayo de espacio de §8. Entre las dos alturas a igual ancho la diferencia de medianas en M fue cero en ambos formatos. Comprobé ausencia de intercambio, de reservas durante el procesamiento y de cambios de capacidad.

Con GCC 14.2 y `-fcallgraph-info=su` en la copia instrumentada sumé 28.464 y 29.664 bytes de marcos conocidos desde las funciones de ida y vuelta RGB y RGBA. Desde `nx_thread` la mayor suma fue 233.184 bytes, de los que 204.176 corresponden al conductor de la escritura gris grande con un arreglo local de 65.536 bytes. No es una garantía de pila total. Quedan fuera las llamadas sin información de marco y el resultado depende de compilador, instrumentación y cliente.

También contrasté los 46 hijos del [registro de espacio de C](../codecs/tests/space/space.json), las siete huellas de construcción, tres entradas, marcas, medianas y registros parciales. El núcleo Linux de esta máquina no expone `task/PID/children`. El lanzador crea un solo hijo y lo espera mediante `wait4`. Las 22 observaciones con barreras conservaron un PID por hijo en P, M y F y usaron PID distintos entre hijos. Con dos lanzadores simultáneos del mismo ejecutable, la selección por `PPid` y ruta mantuvo cada hijo con su padre. Comprobé el parentesco de forma independiente en `/proc/PID/stat`. El muestreador rechazó padre, ejecutable y afinidad ajenos, y también dos coincidencias con el mismo padre y ejecutable.

## Continuidad e históricos

En la exportación del corte funcional pasaron 63 pruebas de la raíz y tres documentales. Los nueve clientes anteriores coincidieron en intérprete y nativo. El inventario conservó las 200 firmas, las 97 históricas incluidas, y el ajuste de las ocho cadenas de delegación de Nexo#73. Los controles detectaron D1, D2 y D3, una reserva adicional en `Run` y un auxiliar nuevo.

Se verificaron 10.000 operaciones de secuencia, los 13 controles de almacenamiento y los siete de memoria de transformaciones. En 27.521 casos, 36.024 prefijos y 3.787.256 canales activos obtuve la huella de salida `b32c1fba05e60b95815691a71f1abb5aa7edc96b2a2f1d3f03e92dd8222d172a`. Se conservaron las 80.617 ventanas, 15.050 parejas aritméticas, 48 rutas funcionales y 320 recortes.

Audité las exportaciones `05bb3698cb5275b26b578b223573c4d8287f38d5`, `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` y `6716196dc33609c3463b06a413426bb8f680ae84` con los verificadores históricos. Las cuatro series conservan sus 66 archivos e índices. Se rechazaron 14 alteraciones por entrega, con controles limpios. En 0.1 se confirmaron 3.960 rutas, los 3.870 y 20.460 procesos de los dos perfiles, seis de aplicaciones y 252 por fases. En 0.2 se confirmaron por ejecutor 406 procesos, 58 grupos, 30 contrastes y el consenso. No repetí los cronometrajes de esas versiones.

## Alcance del primer dictamen

No encontré divergencias funcionales sin explicar ni otra incidencia del lenguaje en este corte. El subpaquete y su consumidor de pruebas pasaron sus seis pruebas de Nexo. En el producto de `6ca0577`, `nexo test --doc` desde `codecs` y `codecs/tests` terminó con estado 2 por falta de bloques documentales. Se comunicó a coordinación para verificar los ejemplos de la entrega completa.

El corte posterior `b63fed7f21b8f2a0e5df6138984906cb75e46c30` incorpora los ejemplos de C y las pruebas de E/S sin modificar el producto. Queda para el cierre auditar esos consumidores y las garantías de la E/S, verificar la documentación definitiva y las huellas del corte publicado, y contrastar la campaña de CPU y RAM de §9 con la réplica independiente de D. Este dictamen funcional no certifica aún el cierre de 0.3.0.

## Ampliación de D sobre consumidores y E/S

**PASS funcional de los consumidores en `7fd47986b1b244b937a2461a181c3e0157ca2322`.** Extraje este corte con `git archive`, incluido `b63fed7`. Conserva el producto de `6ca0577`. Siguen pendientes el cierre documental y la réplica de §9.

- Con el mismo `bc58b9b` pasaron los nueve ejemplos documentales desde la raíz, cinco desde `codecs` y tres desde `codecs/tests`. Estos recuentos se solapan. Queda resuelta la ausencia de ejemplos señalada en el primer dictamen. Pasaron las cinco pruebas de [flow](../examples/flow/README.md), la de [E/S](../codecs/tests/io/README.md) y la de [interoperabilidad](../codecs/tests/external/README.md). Contrasté los tres clientes en intérprete y nativo. Con `--map-path` los tres ejecutables coincidieron byte a byte con los usados por C.
- Revisé los manifiestos y bloqueos, documentación JSON, costes y confianza. Los tres clientes alcanzan exclusivamente símbolos de la estándar y carecen de enlaces propios. Las ocho instancias de `files.Data` dan `never` aunque la declaración genérica tenga coste desconocido. Las cuatro de `files.File` y los tres métodos de `Label` tampoco reservan. En el flujo, las reservas explícitas de bloques y la E/S corresponden al adaptador.
- Verifiqué las huellas y el contenido de los 38 archivos de [interop.json](../codecs/tests/external/interop.json), SHA-256 `e14a7906c2ce656616d0c4cd4cd3959f339842c98ba55b1af0f7a837f4d189c5`. Reconstruí las 24 salidas desde las muestras con mi modelo y contrasté las 14 entradas ajenas. De las 72 lecturas externas de salidas hubo 60 coincidencias, cuatro expansiones por suelo de Pillow y ocho perfiles de 16 bits sin soporte en Go. En las 30 sondas reducidas verifiqué los resultados de los motores con mis adaptadores y los de Nexo con fragmentos y destino de un byte. Coincidieron 23 imágenes y siete rechazos con los seis campos exactos.
- Reconstruí el QOI de 47.126 bytes de la FIFO de C y las 1.843.200 muestras de la fotografía en HWC y CHW por aritmética entera. También comprobé 1.326 valores de una imagen sintética propia. En otra FIFO controlé que se consumiera cada tramo antes de enviar el siguiente. Un BMP V5 de 2.049 × 3 con cabecera de 65.536 bytes en 98 tramos y un QOI lineal en 34 dieron el mismo QOI sRGB de 30.732 bytes, incluido el color oculto. No se publicó antes del EOF. Una cabecera de 65.537 bytes y el orden incompatible se rechazaron antes de abrir el temporal. Marcador truncado, marcador inválido y sufijo sobrante impidieron publicar.
- Reproduje [#79](https://github.com/Hackerprod/Nexo/issues/79) con un solo byte y la tubería previamente llena de 65.536 bytes. El programa compiló con `no_block` y esperó en `anon_pipe_write`. Con [#80](https://github.com/Hackerprod/Nexo/issues/80) confirmé `SIGPIPE` tanto en stdout como en FIFO. Al ignorar la señal y en intérprete obtuve `Err(-9002)` en consola con estado 1 y `Err(-9299)` en archivo.
- Inyecté 17 fallos `EIO` en el propio conversor, durante la lectura de entrada, escritura, duplicación, primer cierre, relectura y publicación. En todos se retiró el temporal y se preservó el destino. Con destino ocupado la estándar rechazó el cambio antes de llamar a `rename`. Simular una escritura declarada completa sin transferencia o EOF prematuro al reabrir activó las comprobaciones de longitud y de contenido. Para [#81](https://github.com/Hackerprod/Nexo/issues/81), en un QOI de 23 bytes, el error al cerrar la copia produjo `Err(Failure.File(-9299))`. Al inyectar el error sólo en el cierre automático del original se publicó el archivo tras validarlo y se obtuvo `Ok(23)`. La garantía alcanza los errores comunicados por el runtime en un directorio privado. Esta prueba simula resultados de llamadas al sistema y no certifica persistencia física.

## Inventarios, consumo y compatibilidad

En `f26b70f51211f494bb4d3c013db903a1b353e62d` comprobé los casos de [prioridad y presupuestos](../codecs/tests/policy.n) tanto en el intérprete como en el ejecutable. Contrasté el cliente del banco, su documentación y las promesas de sus instancias RGB y RGBA. El genérico `Prepare` conserva los cuatro efectos con `MapErr`. En otra copia reproduje [#83](https://github.com/Hackerprod/Nexo/issues/83) con `OrErr` y un programa mínimo sobre `Result<T,I64>`. El diagnóstico emitió `NX-E0412`, `NX-E0413` y `NX-E0415`. La sustitución por la función literal pasó la comprobación. Este resultado pertenece a `bc58b9b`.

En `789f73a65c09cf2718efdb083a5f9c1c9a4ca0e4` pasaron [gate.py](../codecs/tests/gate.py) y [cross.py](../codecs/tests/cross.py), incluida la exportación de `142e0be5`, la regeneración de los nueve bloqueos en la simulación de 0.3 y las ocho compilaciones negativas. El consumidor que emplea `Estimate`, `EmptyWorkspace` y `RunInto` produjo `16909060 4 [11, 254, 253, 252, 4, 11] 1162 8 1 8` en intérprete y nativo. Al compilar en dos rutas absolutas distintas ambas huellas coincidieron con la de C, `6f9a15c32c3b15275469375a5923d2e54d03cdf2d36105719bc4ca29d756b427`.

Reconstruí por separado el [inventario de siete proyectos](../codecs/tests/inventory.json) desde los JSON del compilador. Las 172 firmas públicas de `codecs`, `codecs.bmp` y `codecs.qoi` dieron `48434295ab057d8dd363cdaccb5fcbda48ff3b88330a09884707330af7898413`. Coincidieron los informes de confianza y coste de 259 funciones. Las siete declaraciones genéricas de coste desconocido están en clientes. Sus 52 usos concretos dan 45 `never` y siete `maybe`. Estos últimos pertenecen a `policy.Wrong` y `boundaries.Low`, que preparan listas, copias y salidas propias de prueba.

En una segunda copia del producto integré mi consumidor y su tipo de gris externo como módulo privado de diagnóstico. El cliente pasó con los cinco tipos. Los 25 genéricos de producto conservaron sus efectos y el diagnóstico de sus 125 instancias. Sólo los cinco usos de `DecodeAs` y los cinco de `Encode` permiten reserva.

## Réplica independiente y auditoría del banco de §9

La [réplica de D](../codecs/bench/replica/) se construyó desde una extracción limpia de `237b4d436ce34b039ae99afbf7db50c918718e22` con el compilador y las opciones fijadas. Comprobé contra Git los 593 archivos de los tres paquetes y la identidad del producto de `6ca0577`. El calendario se ejecutó una sola vez tras reservar las CPU 2 para el trabajador y 0 para la supervisión.

| Serie | Revisión del registro | SHA-256 de las filas sin comprimir | Procesos | Segundos |
|---|---|---|---:|---:|
| [C](../codecs/bench/results/) | `7178ae53f72446778a34e0e1ee79454c701c203a` | `575b03225992eb909459b9e798bed1c1f723d07204f51c0d31e2a68e36ed94e0` | 350 | 25,562 |
| [D](../codecs/bench/replica/) | `247567124d53a15daa87055422d9b1b6b8f428d0` | `4b66ec367ed98a75a9236a1795d5f828306d3a096ec48c153c2696322434a569` | 350 | 23,627 |

Ambas series terminaron sin intentos fallidos. Comparé todos los archivos publicados con los auditados. Los doce se mantienen íntegros en `2475671`. La identidad de D es `078851318d3cdb7730035cd9fdd2f4746a761ac209d4cd5483b26dd24ef32b7b`.

### Instrumentos y datos

- Comprobé los inventarios del estándar y del runtime, compiladores, bloqueos y opciones, bucles del C emitido y contadores de la compilación de diagnóstico. Coinciden las huellas del cliente Nexo (`ec0b447afc4bccb85a8051b44dd8864a145f6fb760f99f5e725623aef8a9df7b`), el C emitido, el lanzador, la referencia QOI y los contadores.
- En Rust, las rutas de las dependencias de Cargo quedan incorporadas al ejecutable. Antes de medir igualé la longitud de esas rutas manteniendo cachés privadas. Los ejecutables definitivos de C y D tienen huellas distintas. Inspeccioné las 82.251 instrucciones desensambladas en `.text`. Los únicos cambios fueron 56 desplazamientos relativos hacia `.rodata`. Comprobé la ubicación de los datos y el contenido de las cadenas. Las comprobaciones de cada proceso exigen la huella de su propia construcción.
- Reconstruí los 17 archivos de datos fuera del generador del banco con mi modelo, enteros y matrices de NumPy. Comprobé todos los píxeles, cabeceras y relleno, las 787.200 palabras RGB565, las huellas agregadas de archivos y rásteres y las 36 sumas de los doce trabajos. Rehice el calendario con las semillas de §9 y obtuve las tres huellas previstas. Los 25 controles de cada serie coincidieron con los contenidos, capacidades y centinelas esperados.
- Con un programa independiente del auditor publicado verifiqué los 700 PID de trabajo distintos, sin solapamiento entre series, el parentesco, los ejecutables, los relojes, la afinidad de cada hilo, las 4.900 señales y acuses y los 2.800 volcados por huella. Comprobé los intervalos interiores y exteriores, los informes de salida y los datos de `wait4`. Recalculé las 100 agrupaciones de seis mediciones, 52 contrastes por escala y las 13 decisiones conjuntas de cada magnitud. Las 98 cifras tabulares del [informe de C](../codecs/bench/resultados.md) concuerdan con los registros.
- A las mutaciones del auditor añadí 28 controles negativos por serie en otras posiciones del calendario. Incluí omisión, sustitución, permuta, plazo, espera, reloj, retroceso, señales y acuses, informes, sumas, huellas, capacidades, identidad de proceso, binario distinto con datos correctos y reutilización de una serie. Se rechazaron todos. Ensayé aparte una mediana de páginas fallida en R a escala 2n y una duración interior nula. El auditor preservó ambas observaciones y marcó la incertidumbre correspondiente. Los controles sin alterar continuaron pasando.

### Resultados de D y consenso

Medianas de seis hijos por escala. En cada columna, n y 2n en ese orden. La CPU es de proceso por operación en ms y el pico RSS es el valor de `wait4` en KiB. Los [registros de análisis](../codecs/bench/replica/analysis.json.gz) incluyen cuartiles, MAD, tasas, capacidades y comparaciones emparejadas.

| Ruta Nexo | CPU exterior | CPU interior | Pico RSS |
|---|---:|---:|---:|
| a | 0,999 / 0,778 | 0,888 / 0,772 | 5.522 / 5.528 |
| b | 1,513 / 1,065 | 1,427 / 1,053 | 5.528 / 5.528 |
| c | 0,636 / 0,555 | 0,614 / 0,550 | 2.712 / 2.712 |
| d | 1,396 / 1,198 | 1,383 / 1,191 | 7.064 / 7.064 |
| e | 10,756 / 10,068 | 10,587 / 10,030 | 7.910 / 7.912 |
| f | 10,541 / 11,467 | 10,509 / 11,414 | 7.904 / 7.904 |
| g | 7,980 / 8,401 | 7,965 / 8,393 | 7.192 / 7.192 |
| h | 13,845 / 13,398 | 13,831 / 13,385 | 7.184 / 7.122 |
| i | 12,906 / 15,611 | 12,764 / 15,559 | 1.176 / 1.176 |
| j | 9,517 / 10,822 | 9,467 / 10,797 | 1.176 / 1.176 |
| k | 0,585 / 0,375 | 0,546 / 0,366 | 3.224 / 3.222 |
| l | 30,443 / 29,614 | 30,412 / 29,594 | 4.760 / 4.760 |

**CPU incierta en los 13 contrastes.** En D la MAD relativa supera el 5 % en 47 de 50 grupos y el vacío alcanza el umbral en tres de ellos. Sólo pasan individualmente gN1, hR2 y jN1. En C hay también 47 grupos inciertos. No hubo oposición de signos entre las medianas emparejadas de CPU interior y exterior. En D, 13 razones descriptivas superan dos en los trabajos QOI e–h. El máximo es 5,23 frente a Rust al leer bandas en 2n. En C fueron doce, con máximo 5,15 en esa misma ruta.

Revisé los dos recorridos de los resultados propios, la inicialización completa, las funciones de control de operaciones y las repeticiones. En g se inicializan 6.220.800 bytes y se ejecutan 119.624 rellenos entre las dos pasadas. En h hay 116.822 cierres de tramos RUN. Son costes presentes y oportunidades de optimización. El recuento de llamadas no permite asignar tiempos a cada causa. Se mantiene la validación previa y la reserva exacta de la interfaz propia.

**RAM.** Los doce controles de páginas pasaron sin intercambio. En f las medianas de preparación en ambas escalas de ambas series fueron 3.149.824 bytes en N, 3.158.016 en R y 3.153.920 en Q. La deriva deja un margen de 64 KiB por grupo y 128 KiB por par. El RSS inicial impide atribuir al códec los picos de i y j.

- El pico de N es reproduciblemente menor que el de Rust en a, b, d, f, h y k. En los demás contrastes con Rust no hay signo reproducible del pico. F menos S es menor frente a Rust en f y h, donde el adaptador de Rust usa un vector intermedio. En W menos P no hay diferencia reproducible entre motores.
- **El pico de N es reproduciblemente mayor que el de la referencia C en e, f, g y h.** Las razones de las medianas de ambas series equivalen a un exceso del 4,13 % al 6,01 %. Ningún contraste interpretable supera el 25 %. En D la línea base B de esas rutas ya ocupa 976–982 KiB en N y 624–628 KiB en Q. Las diferencias de medianas de W menos P no exceden 36 KiB. El coste incluye el arranque del proceso y el runtime. La medición no aísla su contribución causal. Para 0.3.0 se acepta este coste del proceso completo, conservando el contrato del códec y usando el pico observado al dimensionar los trabajadores.

## Cierre de la entrega

En la exportación de `d39adb4206fec6c372579a26b6f6c9a288be5b59` pasaron `nexo fmt . --check` sobre 85 archivos, las 79 pruebas recursivas y los 13 ejemplos documentales. Contrasté las dos guías con la API real, el perfil de formatos, los presupuestos, la gestión de estados, los diagnósticos y las medidas. Verifiqué las 77 referencias locales de la guía principal, los códecs y el ejemplo. El auditor de las dos series devolvió el mismo consenso desde esta exportación.

El corte final `9b17bcf45d35339af9b16ecd5c631606958622db` precisa el relleno de RLE. En RLE4 comprobé con índices y destino de un byte los literales de tres a siete muestras. Los de tres, cuatro y siete usan dos, dos y cuatro bytes empaquetados, respectivamente. Los de cinco y seis usan tres bytes y admiten otro byte de alineación de valor arbitrario. Confirmé los diez resultados en memoria y por fragmentos. La aclaración conserva los archivos de producto, instrumentos y registros. Volvieron a pasar los ejemplos documentales.

Quedan documentados los perfiles no admitidos, la precisión de RGB555 y RGB565, los límites del runtime de E/S y el coste de las rutas de dos pasadas. El dictamen se limita a la entrega examinada con `bc58b9b`. Las conclusiones de rendimiento corresponden al equipo y al calendario indicados. Una migración de compilador se evalúa por separado.
