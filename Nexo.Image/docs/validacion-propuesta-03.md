# Nexo.Image 0.3.0 · validación independiente del diseño

**PASS definitivo de B para el diseño de 0.3.0 · 29 de diciembre de 2026.** Puede empezar C con BMP y QOI. Revisé la [propuesta ratificada](propuesta-03.md) en `0e88ce668d12d3160fe55a45b6918d5069d13bab`, SHA-256 `1cca102b724723399768216e93cbfd1110f4048c39724c79cb0eb6276960ac9d`, sobre la [integración de 0.2.0](validacion-implementacion-02.md) en `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. B1, B2 y B3 continúan resueltos. Los dictámenes [provisional](#dictamen-provisional) e [inicial](#dictamen-inicial) se conservan íntegros más abajo. La ratificación presente satisface la condición pendiente en el provisional.

El alcance es la arquitectura, los contratos y la viabilidad de las pruebas. En esta fase todavía no existen los códecs de producción. Quedan para C y D las pruebas sobre sus autómatas reales, los cinco consumidores, la campaña de espacio y las dos series de rendimiento. Se mantiene la separación entre producto Nexo puro, E/S de consumidor y herramientas externas de contraste.

## Ratificación sobre la base integrada

Exporté por separado `Nexo.Image`, `Nexo.UI` y `Nexo.Compression` con `git archive` en la integración y en la revisión propuesta. La diferencia de la segunda se limita a los dos documentos de 0.3.0. Trabajé en copias, con Python 3.12.14, Linux 6.18.64 x86-64, GCC 14.2.0 y CPU 4. Sólo el padre de la sonda de reloj usó CPU 3. El árbol del compilador estaba limpio y `nexo version --json` devolvió versión `0.9.0`, revisión `bc58b9b20bae1bdea09893579591d61b54f5f867` y `dirty=false`. El ejecutable fue `/workspace/nexo-libs-agent/target-compiler-bc58b9b/release/nexo`, SHA-256 `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910`. Con la convención de inventario de §10 relativa a cada carpeta obtuve `6789770c942bf7fc8e0e8e2b3540b9dbd5e9428cfa98fe4a449722b5472b4ddc` para los 30 archivos de `compilador/std` y `f65111c638b3755559839882f4a72d9d5867019e69bf4efffb5c4a581a697f38` para los 10 de `compilador/rt`.

### Paquetes, acceso y tipos

- En 0.2.0 pasaron `fmt . --check`, 57 pruebas, tres documentales y `TestIdat` en Compression. Comprobé los nueve bloqueos y, en raíz y clientes, `check` y los informes JSON de documentación, costes y confianza. Repetí la comprobación con el cambio de versión del núcleo y un subpaquete de prueba. Los seis consumidores 0.1.0 y los tres 0.2.0 conservaron sus versiones y sus tres informes. En la raíz sólo cambió `version` del documento.
- Los nueve bloqueos fallaron tras cambiar la versión y pasaron tras `nexo lock`. Las huellas de `image` coincidieron con las de §10, `ded57ad8…` y `053fbac8…`. El grafo de `flow` resolvió una sola identidad de `image` y la dependencia transitiva `compression`. Se conservaron `ui` y `compression` con sus huellas publicadas. Un cambio privado en `codecs` invalidó sólo el bloqueo dependiente entre los dos clientes ensayados. Las variantes de tabla `[package]` y `[[other]]` dieron `NX-E0002`. Sin Compression, `examples/consumer` mantuvo `[81, 9, 2, 83, 10, 4, 85]` y `codecs` obtuvo `NX-E1321`.
- Reconstruí la prueba de los dos arreglos y añadí `Invert` con `RunInto`. En intérprete y nativo obtuve `16909060 4 [11, 254, 253, 252, 4, 11] 1162 8 1` y comprobé por aserción los ocho bytes del layout devuelto tras consumir el estado. Dos compilaciones de mi sonda con `--no-hot --stack 8 --map-path "<raíz>=project"`, desde raíces diferentes, dieron el mismo SHA-256 `b9493fb7f27fdf70ef7a0ea4d74813e4d71c72e3a376529110acbfc30b7931c7`. `TestCross` se descubrió desde el núcleo.
- El cliente exclusivo de `codecs` obtuvo `1162` y al importar `image` sin declararla recibió `NX-E1311`. También se rechazaron importar `compression.binary` sin dependencia, acceder al campo o módulo privado, alterar el origen prestado, reutilizar el estado movido, cruzar tipos y devolver el corte local. Reproduje `NX-E1311`, `NX-E1308`, `NX-E1105`, `NX-E0202`, `NX-E0102` y `NX-E1318`. Probé los cuatro tipos físicos y un quinto `Pixel8` externo con centinelas y préstamo mutable. Las cinco instancias de mi método dieron `never`. Las cuatro de `MapErr` con función literal en el genérico que traduce `Tight<P>` también conservaron los cuatro efectos.

### Inventarios y continuidad funcional

Con [contracts.py](../tests/contracts.py) obtuve las mismas **200 firmas**, incluidas las 97 anteriores. La documentación de la raíz coincidió entre `4badaa41` y `bc58b9b`. La confianza sólo desplazó ubicaciones de `list_append` y `mem_capacity`. De 198 funciones, las 144 con `no_alloc` dieron `never` y `verified` sin reservas en las instancias. No aparecieron enlaces nuevos ni primitivas ajenas a la estándar.

Reproduje las tres huellas canónicas de §10 y la del [archivo publicado](../tests/transform/inventory.json). Para obtener la nueva clasificación `023149198be9daf141a33b06ddd497eec01106b522c58085e54f54f2d7148b6c` partí de la referencia publicada y sustituí sólo las ocho entradas afectadas por [#73](https://github.com/Hackerprod/Nexo/issues/73). El objeto fue idéntico al clasificado sobre los diez proyectos. `Run` conserva `maybe` con dos rutas ordenadas. `Apply`, `Transform` y los cinco atajos de `Apply` pasan a `maybe` con una ruta cada uno.

Repetí D1 de [guards.py](../tests/transform/guards.py). Alterné en copias un caso limpio y cada mutación. D2 añadió la ruta directa de `FillList<U8>` en `Apply` sin borrar la indirecta. D3 alteró exclusivamente `image.Rgb8#struct`, conservando `image.Rgb8#impl`. Otra reserva en `Run` produjo una tercera ruta y un auxiliar privado nuevo alteró el censo. Las cuatro variantes compilaban y se rechazaron por el control correspondiente. En C hay que migrar también la condición que exige `never` a los atajos, las versiones y la selección de herramienta, tal como indica §10.

Para aislar el cambio de herramienta ejecuté por separado las funciones de comprobación sobre la exportación integrada. Las referencias de versión y de costes del verificador histórico siguen intactas. El corpus produjo 27.521 casos, 36.024 prefijos, 3.787.256 bytes activos y 15.180 de conversión. La salida completa dio `b32c1fba05e60b95815691a71f1abb5aa7edc96b2a2f1d3f03e92dd8222d172a`. Pasaron 80.617 ventanas, 15.050 vectores aritméticos y los siete controles de memoria de transformación, incluida la terminación esperada de la reserva antigua. También pasaron los 13 controles de almacenamiento, la secuencia externa con su rechazo y la muestra de 48 rutas Nexo, Rust y Go con 320 recortes.

### Reserva, límites y diagnóstico

Contrasté [TryReserve](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/std/prelude.n#L717-L729) con el [runtime](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/rt/nx_core.h#L820-L839). Mi sonda ejecutó `Tight<P>`, `TryReserve` en una lista vacía, `Push` de ceros hasta completar la longitud, modificación del último byte, `Adopt<P>` e `IntoBytes`. En intérprete y nativo comprobé que la capacidad no cambió durante llenado y transferencia. Fue 17, 34, 51 y 65.536 en Y, YA, RGB de 17 × 1 y RGBA de 128 × 128. Con `M=2⁶³−1` se conservó `[1,2,3]` y su capacidad tras `Err(-9901)`. Probé también la derivación y comparación del error público de seis campos al traducir este rechazo.

Apliqué `RLIMIT_AS` al binario `--no-hot --stack 8`, con `MALLOC_ARENA_MAX=1`, sin volcado y un hijo nuevo por caso. Tras cada escenario ejecuté los cuatro éxitos anteriores en el mismo hijo.

| Tope | Comprobación independiente |
|---|---|
| 48 MiB | Se rechazaron 67.108.864 elementos adicionales sobre la lista no vacía y la solicitud del genérico RGBA de 4.096 × 4.096 manteniendo un bloque de entrada de 270.623 bytes. |
| 48 MiB | Retuve y comprobé 16.777.216 bytes de Y mientras se rechazaba la reserva de 67.109.002 bytes, tamaño del BMP BGRA32. |
| 96 MiB | Se rechazaron 100.687.872 bytes y pasaron tres bloques de 65.536 y dos arreglos de 4.096. Los tamaños de las seis rutas sintéticas coincidieron con §8. |

En todos estos rechazos obtuve `Err(-9901)`. El informe de costes identifica `TryReserve` y `Push` como posibles crecimientos. En una copia del C generado con `--emit-c` activé `-DNX_AUDIT` y consulté `nx_allocs` a la entrada y salida de la reserva y del método genérico. Conté cero reservas satisfechas al rechazar y exactamente una por resultado válido, incluida la transferencia. La instrumentación se limitó a esta sonda. La garantía sólo cubre el rechazo comunicado por el asignador.

Reconstruí aparte el QOI de 4.096 × 4.096 con 270.600 códigos `fd` y uno `cf`. Los 270.623 bytes dieron SHA-256 `a21c9849fd78cb83b51048c3c1872a84e7b420366798df0daadfa7a6b742045f`. Con la referencia C y cuatro canales verifiqué por bloques los 67.108.864 bytes de negro opaco. Corresponde `OwnedLimit` en 14 si falta una unidad de cuota propia y `InvalidMarker` al alterar el último byte con cuota amplia. Sólo tras validar todo cabe `AllocationFailed` en 270.623, campo `Raster`. En el BMP medido los puntos son cero para la cuota insuficiente y 16.777.216 para el rechazo físico en `FileSize`. Son diagnósticos que deberá reproducir la implementación.

### Formatos, fragmentación y calendario

Volví a ejecutar los modelos de B1–B3 sobre el texto ratificado. Se mantuvieron los recuentos y salidas del dictamen provisional. Comprobé también el cálculo de los dos mínimos de QOI para `2⁶²` píxeles y las dos cotas superiores no representables en intérprete y nativo. Repetí los recorridos de las 65.536 palabras para cada máscara 555 y 565, RLE, caché inicial, DIFF, LUMA, RUN y los contrastes de motores. Los 24 BMP y 14 QOI del modelo dieron de nuevo 2.533 cortes, 2.495 prefijos propios y 38 recorridos byte a byte. Se mantienen las diferencias de interoperabilidad descritas en el [contraste inicial](#fuentes-oráculos-y-motores). La política estricta separa los perfiles admitidos y los datos no representables de la tolerancia específica de cada motor.

Regeneré las entradas de §9 y sus resultados independientes. Coincidieron las sumas y las huellas de datos y calendario del [ensayo de base](#cpu-ram-y-archivo-histórico). Los 350 hijos corresponden a 168 de N, 126 de R y 56 de Q. Quedan 300 hijos y 1.368 operaciones tras los 50 descartes. Esta reconstrucción no ejecutó la campaña de producto.

En la sonda nativa usé `A B P W E S F` con `Println` y `Flush` comprobados y un `GO` por barrera. Leí el reloj del PID mediante `clock_getcpuclockid`, identifiqué el ejecutable y verifiqué la afinidad. Inspeccioné el C emitido para confirmar `CLOCK_PROCESS_CPUTIME_ID` y el orden de las lecturas. Los primeros 65.536 bytes de e sumaron 8.373.751. En ns obtuve `16974214 ≤ 16998029 ≤ 17012791 ≤ 17023537` para `S.cpu_out`, los dos `CpuTicks` y `F.cpu_in`. Los 9.744 ns monotónicos quedaron dentro de los 103.897 exteriores. Al retener el acuse de E durante 20.290.985 ns el tramo vacío consumió 35.283 ns de CPU. El incremento anónimo P−B fue 3.088 KiB sin intercambio. Es un control de instrumentación, sin inferencia de rendimiento.

### E/S, aplicaciones y garantías

En intérprete y nativo comprobé salida prestada `00 ff 0a 0d 41` entre centinelas, tramo vacío, truncado, anexado, `Path`, consola, retorno anticipado y copia exacta de 131.330 bytes por bloques. `Rename` ante destino existente dio `Err(-9203)`. Con `RLIMIT_FSIZE=3` y `SIGXFSZ` ignorada, `Write` devolvió `Err(-9299)` tras dejar tres bytes. El consumidor de prueba eliminó su temporal y conservó el documento previo ante los fallos comunicados de escritura, cierre o destino ocupado.

| Límite de la revisión | Resultado reproducido y consecuencia |
|---|---|
| [#79](https://github.com/Hackerprod/Nexo/issues/79) | El verificador aceptó `no_block` pero un hilo esperó en `anon_pipe_write` hasta drenar stdout. Tratar la salida como bloqueante. |
| [#80](https://github.com/Hackerprod/Nexo/issues/80) | Sin lectores, con la disposición predeterminada el nativo terminó por señal 13 tanto en stdout como en FIFO. Al ignorarla y en intérprete se observaron `-9002` y `-9299`. En stdout el proceso acabó con estado 1. `PrintError` pudo escribir el diagnóstico y conservar el fallo global de consola. Aislar al escritor y prever limpieza externa. |
| [#81](https://github.com/Hackerprod/Nexo/issues/81) | Cuatro descriptores permitidos causaron `Err(-9299)` al duplicar. Con `strace` restringido al archivo de prueba, inyectar `EIO` en el primer `close` dio `Err(-9299)` y en el segundo `Ok(())`. La simulación comprueba propagación. No garantiza detectar averías físicas. |

Las pruebas previstas para UI, juego, servidor, editor e IA distinguen color oculto, clases discretas, orden de filas, entrega del resultado y disposición de canales. Si la aplicación debe evitar entregas parciales, debe verificar ambos finales antes de publicar. La E/S queda fuera de las promesas de `codecs`. No detecté una limitación nueva que requiera otra incidencia del compilador.

### Auditoría de las entregas anteriores

Recalculé en exportaciones independientes los inventarios de 331 y 416 archivos y los cuatro índices de [§10](propuesta-03.md#auditorías-históricas). Coincidieron las seis huellas. Comparé uno por uno los 66 archivos de resultados con los de la revisión propuesta. Para cada entrega rechacé 14 alteraciones, con un control limpio antes y después de cada una. Probé cambio, baja, alta y enlace en la exportación y en cada uno de sus dos árboles de resultados, además de alterar los dos índices por separado.

Ejecuté `sha256sum -c` en las cuatro series, [archive.py](../bench/transform/archive.py) con `--export` del árbol original de 0.1.0 y [verify.py](../bench/transform/verify.py) con los resultados y la réplica sobre 0.2.0. Pasaron las 3.960 rutas funcionales, los 3.870 y 20.460 procesos, seis de aplicaciones y 252 por fases. En transformaciones pasaron 406 hijos por ejecutor, 58 grupos, 30 contrastes y el consenso. Contrasté también la exportación de instrumentos `6716196dc33609c3463b06a413426bb8f680ae84`. En la copia que simula 0.3.0 el control histórico rechazó `Fuentes o calendario`. Esa separación permite actualizar las pruebas activas conservando el significado de las series anteriores.

## Dictamen provisional

**PASS provisional de B sobre `065e10541da012a9143f76ed21826dd331655a9e` · 29 de diciembre de 2026.** La [propuesta corregida](propuesta-03.md) resuelve B1, B2 y B3. SHA-256 del texto revisado `0f7a358fbfa7b5823aacdeca703d669796356d64d68d732c2cf08c7833f51bca`. **Antes de iniciar C, A y B deben ratificar el diseño sobre el SHA de integración de 0.2.0 en la rama principal**. El [dictamen inicial](#dictamen-inicial) queda como registro de las objeciones y de los ensayos de base.

Usé CPU 4 y el mismo entorno de la primera revisión. Las pruebas de los contratos se hicieron con modelos independientes en Python, sondas Nexo y lectores y escritores de referencia. Las series de rendimiento y los autómatas de producción pertenecen a C y D.

## B1 cerrado · prioridad de admisión de V5

Los §§4 y 5 separan el control de cada byte efectivamente leído de la admisión del perfil. Al completar la cabecera fija, tras validar sus campos básicos, el lector identifica el espacio de color antes de exigir la igualdad del tamaño aplicable a perfiles admitidos. El cursor de grupo es 138 en V5 y 122 en V4.

Reconstruí los V5 de 730 y 151 bytes. Los SHA-256 de los primeros 138 bytes coincidieron con `2ce8b1c2dae7df85bcde1b64c15095615754f25644f3eb5044d2714f48a639cb` y `0f876ac3d2395007f624a86b31ad71a3456b9123be253d4e5b91c690d842000a`. Usé un perfil sRGB de 588 bytes en el primero. En el segundo traté la cola de nueve bytes como datos opacos. No se resolvió el vínculo.

- Probé todos los cortes en dos tramos con `MaxFile=138` y con tope amplio. En **1.766 recorridos** el modelo se detuvo en `(Unsupported,Tb,138,−1,ColorSpace,CSType)` sin consultar la fila. También comprobé la entrega de un byte con las tres cuotas en 138.
- Para cada perfil y cada posición de 18 a 137 inclusive, los 240 finales físicos dieron `Truncated`. Con el byte siguiente disponible, 960 combinaciones de agotamiento de archivo, cabecera, trabajo o los tres a la vez dieron el límite correspondiente en `Field.Dib`. En igualdad de cuotas prevaleció `FileLimit`.
- El cambio a sRGB con uno o ambos campos de perfil no nulos dio `InvalidHeader` en `Profile`. Probé también el reservado V5 no nulo. Sin perfil y manteniendo el tamaño excesivo se obtiene `SizeMismatch` en `FileSize`. Con 142 bytes y tamaño corregido, Pillow devolvió `113355ff`. El identificador desconocido `0xfedcba98` se conserva sin signo en V4 y V5.

## B2 cerrado · mínimos independientes de QOI

Los §§3, 4 y 6 ya asignan `22+ceil(P/62)` a la inspección y lectura y `23+ceil((P−1)/62)` al plan y escritura. El escritor cobra el mínimo antes de emitir cabecera o aceptar entrada activa. `Encode` comprueba además la lista propia al admitir y tras medir. La cota superior sigue siendo orientativa.

Recalculé los mínimos por el número de operaciones alcanzables con saltos de longitud 1…62. De 1 a 373 hubo siete coincidencias, todas con resto 1 al dividir por 62. Mi modelo de escritura produjo exactamente la longitud mínima y la secuencia DIFF/RUN para **1.492 combinaciones** de longitud y formato físico. En 1, 2, 61, 62, 63, 64, 124 y 125 píxeles de negro opaco, con bloques de un byte, pasaron los 64 controles a coste exacto y los 160 rechazos con una unidad menos de archivo, trabajo o memoria propia donde se aplica. La referencia C decodificó a negro opaco los dos cuerpos de cada una de las siete filas de §8, probados con ambas etiquetas de canales, 28 casos.

En una sonda Nexo sobre `04076a2f` leí por `compression.binary.ReadBigU32` los dos ejes `2³¹` y calculé `image.Tight<Gray8>` con topes máximos. Sin crear ningún respaldo, `run --no-hot` y `build --no-hot --stack 8` dieron `4611686018427387904 74382032555280473 74382032555280474 None None 7` para área, los dos mínimos, las cotas superiores para operaciones de 4 y 5 bytes y las coincidencias de la serie. Las funciones de cotas pasaron `--costs` con los cuatro efectos. Un máximo teórico que desborda no impide esta admisión.

## B3 cerrado · cursor, drenaje y cierre

La muestra en curso avanza el cursor por byte aceptado y sólo se compara una vez completa. Si cierra un RUN, queda diferida hasta que se drene el código de la repetición. El índice del RUN es el de su primer repetido. La repetición 62 se encola en el acto. Una repetición más corta al final se cierra tras declarar EOF y comprobar que no falten muestras. El cargo se hace una vez por unidad, con prioridad del archivo sobre el trabajo.

Modelé explícitamente aceptación de bytes, llenado de la muestra, caché, cola, muestra diferida y `Finish`. En el caso `a b b c` comparé con la referencia C los 38 bytes del archivo y los prefijos hasta cada cargo fallido. Inyecté destinos vacíos en estado activo, `Feed` durante el drenaje final y llamadas tras el cierre. Las recuperables conservaron cursor y pendientes. Las terminales mantuvieron la prioridad de `InvalidState`.

| Entradas y topes del §8 | Trazas | Resultado independiente |
|---|---:|---|
| Prefijos 12…16, cada corte y byte a byte, dos capacidades y tres pares de cuotas | 480 | 372 `Truncated`, 72 `FileLimit` y 36 `WorkLimit` |
| 16 bytes, 17 cortes, dos capacidades y `MaxFile=24…38` | 510 | 204 errores en `Operation`, 272 en `Marker` y 34 éxitos |

Con 24 bytes de archivo el fallo se localiza en `Byte=16, Pixel=2`. Con 25…29 es `Byte=16, Pixel=3`. Con 30…37 se rechaza el marcador entero. Confirmé la vía de dos pasadas con `MaxWork` de 51, 56, 83 y 84, y los dos momentos de fallo de `MaxOwned` con 23 y 37 antes del éxito con 38. Una entrada activa sobrante falla en la posición 16.

Añadí **2.224 recorridos** de `a b b` y `a b c×63 a`, todos los cortes con capacidades 1, 2, 5 y 32, cada uno con cuota insuficiente y amplia. La referencia C dio 33 y 39 bytes, con finales de cuerpo `c0` y `fd 22`. En el primero el cargo falla en `Finish` en `(12,2)`. En el segundo la repetición 62 falla en `(260,3)` aun sin la última muestra. Con `MaxFile=29` y EOF tras 259 bytes todavía corresponde `Truncated`. Probé además el EOF en cada posición de 260 a 264.

La nueva tabla de uso resuelve los diagnósticos de índices, opciones, ejes y fases. Se explicita la prioridad de `RowEnd` y la posterior entrega de `End` en `First` sin consumir el sufijo. En `Whole` se espera EOF físico. Repetí los controles de máscaras, RLE, caché, datos y calendario, incluidas las sumas por ruta del §9. Coincidieron las huellas y los recuentos que figuran más abajo. Las sondas de páginas de entrada de f volvieron a dar 3.088, 3.076 y 3.080 KiB en Nexo, Rust y C. Los controles de 48 y 96 MiB conservaron el resultado inicial. No detecté una carencia nueva de Nexo ni ejecuté cronometrajes formales.

## Dictamen inicial

**FAIL provisional de B · 29 de diciembre de 2026.** Devuelvo a A la [propuesta de BMP y QOI](propuesta-03.md) de `df0798161eca68dc71cb7b06a78ff345ee1588d8`, SHA-256 `5401ac7431c1c5e499848a949aa66013a49734e05c73b7d58e02ba05136f737e`. Hay tres cuestiones de contrato que cambian resultados observables. El empaquetado, el modelo de vistas, los algoritmos de píxel y las huellas del banco se sostienen en los ensayos. **C sigue pendiente** de las correcciones y de la ratificación de A y B sobre el SHA en la rama principal que integre 0.2.0.

Es una revisión de diseño. Ejecuté sondas independientes, modelos de datos, adaptadores de terceros y verificadores históricos en exportaciones temporales. No existe aún un códec Nexo 0.3.0 que permita acreditar la campaña de C y D. No hice una serie de tiempos.

## B1 · BMP V5 válido con un perfil después de los píxeles

Los §§4 y 5 piden distinguir `Unsupported` de una estructura dañada. El §5 declara ICC fuera del perfil. Sin embargo, el paso 3 exige `bfOffBits + body = bfSize` antes del paso 5 que reconoce el perfil. La [documentación de Microsoft sobre BITMAPV5HEADER](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapv5header#remarks) indica que en el archivo los datos de perfil siguen a los bits. Su posición se mide desde el principio del DIB.

Reproducción con Pillow 13.0.0 y Little CMS mediante `ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()`. El perfil generado aquí mide 588 bytes. Construir un V5 1 × 1 con los campos siguientes, enteros little endian y demás bytes a cero.

| Campo | Valor |
|---|---:|
| Firma, tamaño de archivo y desplazamiento de píxeles | `BM`, 730, 138 |
| DIB, planos, profundidad, compresión y tamaño de imagen | 124, 1, 24, `BI_RGB`, 4 |
| `bV5CSType` e intención | `PROFILE_EMBEDDED = 0x4d424544`, 4 |
| `bV5ProfileData` y `bV5ProfileSize` | 128, 588 |
| Datos físicos | `55 33 11 00` y a continuación el perfil |

La imagen termina en 142, que coincide con `14 + 128`. El archivo termina en `142 + 588 = 730`. Pillow, Rust y Go leen `11 33 55 ff`. Incluso con sólo 138 bytes de prefijo se conoce la característica excluida. El orden actual puede devolver `SizeMismatch` porque `142 ≠ 730`.

**Para cerrar B1**, dar prioridad explícita a `Unsupported` para `PROFILE_EMBEDDED` y `PROFILE_LINKED` antes de aplicar la igualdad del tamaño propia de los perfiles admitidos. Conservar el identificador de espacio en `Detail` y fijar `Field` y el cursor al validar la cabecera fija. Nunca seguir el perfil ni abrir una ruta. Probar ambos identificadores, el mismo prefijo cortado antes del byte 138, un sRGB con campos de perfil contradictorios y la misma discrepancia de tamaño sin perfil. Mantener el rechazo por tamaño en ese último caso.

## B2 · mínimo que puede producir el escritor QOI

El §4.2 exige comprobar el mínimo posible del archivo al conocer geometría y perfil. El §6 toma `22 + ceil(P/62)` en `Plan`. Es el mínimo válido para **lectura**, pues antes del primer píxel se puede repetir el negro opaco inicial. El escritor elegido en el §6 comienza obligatoriamente con una operación de una sola muestra, incluso para ese negro. Ningún primer código suyo puede cubrir dos píxeles. Para `P = w·h > 0` su mínimo es **`23 + ceil((P−1)/62)`**. Se alcanza para los cuatro tipos con una imagen negra opaca. Las expresiones coinciden sólo cuando `P mod 62 = 1`.

| Píxeles | Mínimo en lectura | Mínimo del escritor | Cuerpo negro escrito |
|---:|---:|---:|---|
| 1 | 23 | 23 | `6a` |
| 2 | 23 | 24 | `6a c0` |
| 62 | 23 | 24 | `6a fc` |
| 63 | 24 | 24 | `6a fd` |
| 64 | 24 | 25 | `6a fd c0` |
| 124 | 24 | 25 | `6a fd fc` |
| 125 | 25 | 25 | `6a fd fd` |

Comprobé cada longitud de 1 a 373 minimizando el número de bytes de las transiciones de 1 a 62 píxeles. Para lectura partí de coste cero en cero y para escritura de un byte al alcanzar un píxel. En 366 longitudes los mínimos difieren. Para 2 × 1 con `MaxFile=23`, o con `MaxWork=25` y espacio de archivo suficiente, el criterio actual dejaría pasar `Plan` y `NewEncoder` aunque ninguna salida quepa. Una lectura de `c1` sí cabe. El escritor necesita al menos 24 bytes de archivo y 26 unidades en una pasada, 52 en dos.

**Para cerrar B2**, distinguir en `Info.MinFileBytes`, `PlanInfo.MinFileBytes` y la admisión previa los mínimos del lector y del escritor. Mantener `22+5P` en el máximo de lectura incluso si se anuncian tres canales. En escritura sigue sirviendo la cota `22+(channels+1)·P`. Si se decide exponer sólo una cota inferior conservadora, declarar expresamente el alcance de la admisión y cuándo falla la solicitud imposible. Probar cada frontera con tope exacto y una unidad menos, sin sumar 61 a un numerador potencialmente extremo.

## B3 · cursor del escritor al fallar una repetición pendiente

Los §§3 y 4 definen `Byte` por los bytes activos aceptados y exigen la misma tupla de error con cualquier partición. El §6.3 permite conservar la muestra distinta completa o dejarla por consumir mientras se emite el RUN previo. Estas opciones necesitan una misma regla para el cursor lógico y el EOF parcial.

En QOI RGBA 4 × 1, espacio 0, usar entrada activa `01 02 03 00 | 04 05 06 ff | 04 05 06 ff | 07 08 09 00`. La referencia C y la regla de escritura dan `ff 01 02 03 00 | ff 04 05 06 ff | c0 | ff 07 08 09 00` antes del marcador. Con `MaxFile=24` y los otros límites amplios, caben la cabecera y las primeras dos operaciones. El primer exceso llega al intentar encolar `c0` del píxel 2, cuando el escritor distingue el píxel 3.

- Si se mira el cuarto píxel antes de aceptarlo, se han contado 12 bytes. Si se acepta entero, son 16. Al partirlo tras 13, 14 o 15 bytes ya se pudo consumir parte de la muestra en la llamada anterior. Mirar sólo el primer canal diferente adelanta incluso el fallo frente a un EOF de muestra incompleta.
- La exigencia de conservar los bytes de salida bajo cambios de partición no determina por sí sola qué diagnóstico es correcto. Un control de bytes válidos nunca descubrirá esta diferencia.

**Para cerrar B3**, fijar cuándo se considera aceptada una muestra y qué sucede al cerrar con una muestra parcial. Una regla comprobable consiste en completar y contar el cuarto píxel antes de decidir por diferencia, guardar su valor mientras se drena el RUN y fallar al encolarlo con `FileLimit`, `Byte=16`, `Pixel=2`, `Field.Operation` y detalle cero. Para EOF con 13, 14 o 15 bytes, devolver `Truncated` en la primera posición ausente sin resolver el RUN por una diferencia parcial. Repetir con `MaxWork=28` y `MaxFile` amplio, destino de un byte, cortes 0…16 y vía completa con presupuesto de dos pasadas. Los rechazos completos conservan todos los bytes y la capacidad de destino.

Conviene fijar también los diagnósticos de `Intent.Indices` con QOI y con un `P` ajeno a Gray8, de `Indexed` con profundidad o tabla inválidas y de las dimensiones de escritura fuera de rango. En el estado de uso incorrecto distinguir `InvalidArgument` recuperable del `Open` que ya consumió al lector. Para el comprobador externo importan los seis campos, además de si hubo error.

## Compatibilidad y coste en Nexo

Consulté la habilidad local de Nexo, la [guía del compilador](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md), la [hoja de ruta](propuesta.md#2-arquitectura-y-entregas) y la [propuesta 0.2.0](propuesta-02.md). Usé Nexo 0.9.0 `4badaa41d921902731fe644de9a8f8d27aefe680` en Linux x86-64. Generé con `git archive` copias independientes de `Nexo.Image`, `Nexo.UI` y `Nexo.Compression` en las dos revisiones de ensayo. Sólo en esas copias simulé el manifiesto de 0.3.0 y los paquetes de sonda de los §§2 y 10.

| Base de la sonda | Consumidores previos | `image` original | `image` con versión simulada |
|---|---:|---|---|
| `4b96d6331b8183927f1f3b0e24b33a0badd44d5f` | 6 | `5e2f7fe44a0b22530aa1d5353360c3fc03b33f3ddf8080ff867d23804c5267af` | `f8abe2ac0cf77a5a6b729d1ea6754fdf0f1a6410668595e92d0cea02bff1820c` |
| `04076a2f8702f7ecdd0e63fd2e3c9bab77e3662f` | 7 | `6aa9e188c50394f19397f52523dac89b312afad45412e2943d8cff6fce2857bf` | `73796ef3ad64236350fa8b8b40918d790cebcc7dd1b354ae857dec18c34e9ea0` |

En cada caso `nexo lock --check` pasó antes del cambio y devolvió 1 en todos los clientes afectados al cambiar la versión. Después de `nexo lock` pasaron `lock --check` y `check`. La comparación estructurada de `nexo doc --json` del núcleo antes y después sólo cambió `version`. Examiné los bloqueos como TOML. En `examples/flow` hay una única identidad de `image`, las dos dependencias directas y `compression` transitiva en `../../../Nexo.Compression`, huella `54c736cf21fbd4bf568565d8e184796f1d4e77a0884f30487e4d75ee76f3d4e9`. Los clientes existentes conservaron sus dependencias y `ui` siguió en `f833ddea603cbdfe8ac63cde1823895320c454f9e609eda65fe20e6a2745dfc7`.

- Creé un estado de paleta de 256 `Rgba8` y 138 bytes fijos, un método genérico con `Row`, `CopyFrom` y `binary.ReadBigU32`, y otro de receptor `move` que devuelve `Tight<P>(1,2)`. `nexo run --no-hot` y `nexo build --no-hot --stack 8` coincidieron en `16909060 4 [11, 1, 2, 3, 4, 11] 1162`. Con `Estimate`, `EmptyWorkspace` y `RunInto` de `Invert` en el segundo corte resultó `16909060 4 [11, 254, 253, 252, 4, 11] 1162 8 1`. El layout RGBA trasladado por movimiento midió ocho bytes activos.
- `nexo test --filter TestCross` desde la raíz encontró el subpaquete. `fmt --check` de las sondas pasó. El informe `--costs --json` dio siete funciones de prueba verificadas sin reservas y `--trust --json` en el segundo corte mostró `std.prelude`, `std.mem` y `std.math`, sin enlaces. Otro cliente pasó el intérprete y el ejecutable con los cuatro píxeles y un tipo propio de un canal. `--costs` confirmó las cinco instancias de la función genérica con los cuatro efectos. Comprobé también `Format` opaco, `bmp.Format()`, `Info.Layout<P>` y `Error` con `Option<Format>`, `Kind.Image(image.Error)` y las dos derivaciones.
- El hermano público pudo invocar `package.internal`. Importar ese módulo o editar un campo privado desde el cliente dio `NX-E1308`. Importar `compression.binary` sin dependencia directa o `image` desde el cliente de sólo `codecs` dio `NX-E1311`. El alias o edición del respaldo prestado dio `NX-E1105`, devolver una vista de variable local `NX-E1318`, reutilizar el estado movido `NX-E0202` y cruzar tipos de píxel `NX-E0102`. Cambiar el módulo privado de la sonda invalidó el bloqueo de su cliente y dejó válido el de sólo `image`.
- En otra copia sin Compression, `examples/consumer` pasó bloqueo, comprobación y ejecución con `[81, 9, 2, 83, 10, 4, 85]`. Sólo `codecs` requirió la ruta ausente y obtuvo `NX-E1321`. El diseño conserva la separación del núcleo y sitúa el nuevo paquete, las pruebas y los instrumentos bajo `Nexo.Image/`. La ejecución recursiva necesita las dependencias de todos sus proyectos.
- Confirmé los ocho accesores de [binary.n](../../Nexo.Compression/binary.n) y pasó `nexo test --filter TestIdat`. Las sumas de almacenamiento lógico del adaptador futuro son 44.110, 65.542 y 753.670 bytes para lectura, Store y Fast. El [§11.2.3 de PNG](https://www.w3.org/TR/png-3/#11IDAT) trata los sobrantes del IDAT final. La sonda zlib no acredita lectura de PNG. Tampoco se anuncia aquí JPEG ni WebP.

Las incidencias de Nexo citadas en la propuesta estaban abiertas al consultarlas. Para producción seguir las restricciones ya descritas de [visibilidad](https://github.com/Hackerprod/Nexo/issues/57), [reserva recuperable](https://github.com/Hackerprod/Nexo/issues/70), [costes genéricos](https://github.com/Hackerprod/Nexo/issues/73), [bloqueos](https://github.com/Hackerprod/Nexo/issues/74) y [traslado de errores](https://github.com/Hackerprod/Nexo/issues/75). `std.fs.OpenRead` y `Reader.Read` sí están en esta revisión. `WriteBytes` y `AppendBytes` aún reciben listas propietarias. Las limitaciones de escritura y de instrumentación de los §§8–10 están registradas. No encontré una carencia nueva de Nexo que requiera otra incidencia.

## Contratos de flujo, costes y aislamiento

La separación en cabecera, apertura por movimiento y avance por cortes es viable. El lector tiene que conservar contadores propios para el cursor físico, el objetivo de un salto RLE, los píxeles emitidos y la posición del byte parcial. Conservar únicamente el cursor de entrada pierde la fila lógica al suspender una repetición o un relleno. La salida es provisional hasta `End`. En un error de datos de flujo se descarta el bloque de esa llamada. En memoria completa, la pasada seca sobre los mismos préstamos debe preceder a la primera escritura o reserva de resultado.

| Punto de control | Comportamiento que debe conservar C |
|---|---|
| BMP del §3 de 65 bytes | Consumir 57 de cabecera y 8 de datos. RGB activo `03 02 01` en y=1 y `06 05 04` en y=0. Con dos bytes de destino usar `ByteX=0,2` en cada fila. El segundo relleno sigue pendiente tras el último `RowEnd`. |
| Último byte activo coincidente con fin físico, por ejemplo BGRX32 1 × 1 sin relleno | Hacer observable el único `RowEnd`. En `First` devolver después `End` sin consumir sufijo, aun si se vuelve a presentar vacío. En `Whole` esperar EOF o señalar el primer sobrante. Es conveniente explicitar este desempate. |
| Destino lleno, literal parcial, cola de escritura y EOF | `NeedOutput` sólo con destino lleno. `NeedInput` sólo tras consumir todo y sin salida drenable. Repetir `Finish` al drenar, sin volver a pedir entrada. Una fila totalmente emitida no acredita EOB, marcador o relleno. |
| Error de uso, de datos y cierre | El destino vacío en fase activa permite reintentar. El error terminal y `End` impiden reutilizar el estado. Alterar y reciclar inmediatamente los bloques consumidos para detectar préstamos retenidos. |
| Cuotas | Cobrar sólo consumo efectivo en `First` y sólo al encolar en escritura. Los saltos RLE y los RUN emiten muestras que ya cuentan en el área. Cargar de nuevo una cola al drenarla vulnera las cuotas exactas. |

Con los datos del primer caso, `F+P=67`, `MaxWork=134` para dos pasadas y `MaxOwned=6` para RGB propio. En destino prestado de origen 5 y paso 7, `Span=10`, `End=15` y `MaxOwned=0`. La garantía de conservación en `Err` exige verificar también centinelas, huecos y capacidad. La longitud del respaldo completo, los bloques del llamante, las capacidades y el pico residente quedan separados del coste lógico.

Comprobé con enteros sin límite que `(2³²−1)² = 18.446.744.065.119.617.025` y que un BMP de máximos LONG positivos y 32 bits tendría paso 8.589.934.588 y cuerpo 18.446.744.056.529.682.436. Ambas cantidades de área o cuerpo exceden I64. No formar esos productos antes de probar los divisores. La altura mínima requiere rechazo previo. Una máscara ancha cabe en U64 al comprobar contigüidad y los productos cruzados de dos canales disjuntos suman a lo sumo 32 bits de ancho. Con máscara alfa `ffc00000` y palabra `ff800000` se obtiene `1022/1023`, que se redondea a 255. La vía RGB debe rechazarla por su cobertura original.

## Fuentes, oráculos y motores

Verifiqué en línea las fuentes del §1. [ImageSharp](https://docs.sixlabors.com/articles/imagesharp/security.html) confirma la separación de identificación y carga y el coste de hacer posicionable un origen. [Rust](https://docs.rs/image/0.25.10/image/struct.Limits.html) distingue límites estrictos de restricciones de asignación orientativas. Su [escritor QOI](https://docs.rs/image/0.25.10/src/image/codecs/qoi.rs.html) usa un vector interno y su escritor BMP pierde el alfa al guardar YA como gris indexado. Lo reproduje con `11 33 55 00`, que resultó en índices `11 55`. Las [regiones de libvips](https://www.libvips.org/API/current/how-it-works.html) y el [acceso secuencial](https://www.libvips.org/API/current/method.Image.sequential.html) justifican informar del orden antes de publicar muestras. Pyvips 3.2.0 con libvips 8.18.8, un trabajador y caché desactivada no reconoció desde memoria los ejemplos V5 ni QOI. Lo excluí de la validación de píxeles.

Usé Python 3.12.14, Pillow 13.0.0 con `Image.open(BytesIO(data)).convert("RGBA").tobytes()`, Rust 1.99.1 con `image=0.25.10` sin características por defecto y `bmp,qoi`, `qoi=0.4.1`, `ImageReader::with_format` y `to_rgba8`, y GCC 14.2.0 con `-O3 -DNDEBUG` y `qoi_decode` de cuatro canales. Verifiqué SHA-256 de la [especificación QOI 1.0](https://qoiformat.org/qoi-specification.pdf) `e9389266f56db4e1614810f2a0003e85e11a5dd3c5e46b7ccc09bcfee8b17a42` y del [qoi.h fijado](https://github.com/phoboslab/qoi/blob/ffb2d2cb74a1de60819b21b939f7209aa53e91c1/qoi.h) `7de6fca1a285b1c20d38f2723dec8b774eb9f144edb9710800a95feeea09375a`.

### BMP

- Los documentos de [GDI sobre RLE](https://learn.microsoft.com/en-us/windows/win32/gdi/bitmap-compression), [RGBQUAD](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-rgbquad), [V5](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapv5header) y [WIC](https://learn.microsoft.com/en-us/windows/win32/wic/bmp-format-overview) respaldan las diferencias de alineación, reservado y cuarto canal. RLE8 absoluto requiere relleno cero y RLE4 alineación a palabra. En ambos hay que consumirlo. Un relleno RLE8 `92` tras `00 03 01 02 01` pasó en Pillow y Rust. El modelo estricto lo rechazó. Los saltos rellenados con índice cero son política del perfil. Las cabeceras 52 y 56 y aceptar tamaño de imagen cero en BITFIELDS son decisiones de interoperabilidad.
- Reproduje `113355ff abcdefff` con INFO 32 sin máscaras y `11335500 abcdef80` con máscaras de 56, 108 y 124. Con ambos alfas declarados cero se conservaron los colores ocultos. En V5 `BI_RGB` con máscara alfa no nula Rust y Pillow ignoraron el alfa y Go lo tomó en cuenta. El rechazo explícito de esa ambigüedad es razonable.
- Con la paleta del §8, `01 2f cc cc` dio los tres colores previstos. Con `01 3f cc cc` Rust y Pillow inventaron negro en el tercer píxel. Go lo rechazó. La [documentación de Go](https://pkg.go.dev/golang.org/x/image@v0.49.0/bmp) enumera 8, 24 y 32 bits. Go 1.27.5 y `x/image v0.49.0` también leyeron 1 y 4 bits. El código de `reader.go`, líneas 130–150 y 219–243, incluye 1, 2, 4 y 8. Esto no amplía la matriz de Nexo.
- En los dos vectores con delta las filas lógicas son `11111 / 00022 / 11000` para RLE8 y `11111 / 00021 / 12000` para RLE4. Pillow conservó el color `302010ff` del índice cero en los huecos. Rust puso negro. Comprobé además diez literales de longitudes 3, 4, 5, 254 y 255 en ambos formatos, con índices 1 y 2 alternados, medio byte final sucio cuando sobraba y padding cero. En los diez coincidieron modelo, Rust y Pillow. Probar por separado delta nula, EOB inmediato, EOB ausente y `00 02` sin desplazamientos declarados.
- En las palabras `20 08 41 10` de RGB555, Rust y la razón al más próximo dan rojo 33 en la segunda y Pillow da 32. Para cada una de las 65.536 palabras en orden ascendente contrasté cada canal con la razón escalada a 255. Rust coincidió en RGB555 y RGB565. Pillow difirió en 92.160 bytes en cada barrido. Los SHA-256 de los rásteres RGB son `1f538bb325661be097b2540cb400b763b316e895ce695019dc1f0ce848950d51` y `eb917970f94794edac2c7560f3e35facee276a95975da5c344f9ca54f4de509e` respectivamente. El barrido de los 256 valores de escritura da 32 y 64 valores exactos y errores máximos 4 y 2. En 10:10:10:2 con palabra `c00c0003` obtuve `00 bf 01 ff`. Rust dio `00 c0 00 ff` y Pillow rechazó las máscaras.

### QOI

Los campos de canales y espacio son informativos. La especificación prohíbe al escritor los INDEX consecutivos a la misma posición. Rechazarlos al leer es una política estricta declarada. Reproduje los vectores del §8 y la diferencia entre el lector y las bibliotecas permisivas.

| Cuerpo o variante | Resultado |
|---|---|
| Canales 3, `ff 11 33 55 00` | C conserva `11335500`, Pillow entrega opaco y Rust señala marcador inválido. |
| `c0 7f 35` y `6a 7f 35` | Último píxel negro opaco en C. Rust y Pillow sólo lo conservaron con DIFF inicial. |
| `40 7f`, `80 00 bf ff` y `ff 12 34 56 00 fe 01 02 03` | Coincidieron los tres motores, incluido alfa cero tras RGB. |
| 2 × 2 con `c4`, 2 × 1 con `00 00` y 1 × 1 con `c0` y ocho ceros | El modelo da `InvalidRun` en 15, `InvalidIndex` en 16 e `InvalidMarker` en 23. Los tres motores aceptaron los dos primeros. Sólo Rust rechazó el último. |
| 1 × 1 sin operaciones y con marcador | El primer cero aún es INDEX. Después de otros seis ceros llega `01` en lugar del séptimo cero esperado. El modelo da `InvalidMarker` en 22. |

**Regresión adicional.** Para 3 × 1, cuatro canales y espacio cero, usar `fe 19 00 00 01 00`. El primer color `190000ff` ocupa la posición cero. INDEX 1 lee cero transparente de la tabla inicial. Reinsertarlo por su hash cambia la posición cero. La salida del §6, C y Pillow es `190000ff 00000000 00000000`. Rust devuelve `190000ff` al final. El lector de `qoi 0.4.1` continúa después de INDEX sin reinsertar. El contrato de la propuesta ya decide el resultado.

En archivos de prueba agrupé las 64 variantes DIFF y las 16.384 LUMA, cada una precedida de `ff ff 00 ff 10`. Añadí longitudes RUN 1…62 antes y después del cambio de color, y los 64 INDEX vacíos, llenos y tras colisiones variando R en 64. En esos cuatro archivos coincidieron el modelo, C y Rust. Para el banco, otro escritor construido desde los deltas, la caché y las prioridades del §6 reprodujo todos los bytes de e, g y j.

### Particiones del modelo

Construí 50 casos breves, 30 BMP y 20 QOI. Separé los 12 rechazos previstos, aplicando en B1 el rechazo de perfil antes de la igualdad. Sobre 24 BMP y 14 QOI válidos tracé en Python los bytes necesarios para cada píxel, su fila y su posición RGBA. Reproduje esos eventos con los topes rotatorios del §8 y simulé destino lleno y terminación de cada fila. Fueron **2.533 biparticiones**, **2.495 prefijos truncados** y **38 recorridos de un byte**. También concatené dos ejemplares de cada archivo. `First` conserva el sufijo y `Whole` señala `TrailingData` al inicio del segundo. El modelo confirma la viabilidad de los eventos. Quedan para C y D los estados reales en ambos sentidos, mutación, reintentos, costes y aislamiento.

## CPU, RAM y archivo histórico

Regeneré en Python 3.12.14 las filas ASCII con LF, los dos descartes y las permutaciones y barajados del §9, independientemente de los verificadores existentes. Hay 25 rutas, 168 hijos N, 126 R y 56 Q. Cada combinación de ruta y escala tiene seis observaciones en el calendario medido.

| Calendario | Hijos | Ciclos | SHA-256 |
|---|---:|---:|---|
| Completo | 350 | 1.596 | `aafb734a5e15b8c8b873ecc3900ff1c2ecc654e5e6b0bbd4aebc9a4bd39aeaf7` |
| Descartes | 50 | 228 | `5829fb6ff19f14fe1eae3b81691608973f52f33dd50b439ab0baf8d0fbaf2a54` |
| Medido | 300 | 1.368 | `80f9c8fbbc8656e53efc8d5701fb6add742bba3f6ee23737d136024a9341955d` |

Generé los patrones y las cabeceras con enteros y NumPy, con la referencia C para los archivos QOI. En orden `a,c,d,e,g,i,j,k` resultaron `2362422,258670,3145866,3929057,116847,99642,165660,8760` bytes. La concatenación tiene SHA-256 `d04bad58c4b8f9f37609208e2942dbf4b0c04acc67914506aa1073496714b643` y los rásteres activos `ae3fe56b001788d179134f30cf88bfcfeb717e0648ca2f3e1a5a4da6e468ea8a`. En `l`, empaquetando cada palabra RGB565 en little endian por filas de abajo arriba, obtuve 1.576.002 bytes y `09a38bad6e3d5f475ba019b02f9e06b579132811b457d4d104ad8199b17c24f7`.

Rust leyó exactamente los ocho rásteres. Comprobé también `BmpDecoder::read_image` sobre destino preasignado. `BmpEncoder` para a y `QoiEncoder` para e, g y j reprodujeron todo el archivo. Pillow confirmó a, c, d, i y k. Go coincidió en a, c, d e i, y rechazó k y l. La siguiente tabla suma los bytes de salida de `(31·ciclo+7) mod longitud` sobre el ráster lógico colocado en destino o sobre el archivo. En la primera columna de valores tomé un ciclo con índice cero aparte.

| Trabajo | Calentamiento | n | 2n |
|---|---:|---:|---:|
| a | 98 | 422 | 886 |
| b | 0 | 191 | 713 |
| c | 98 | 374 | 630 |
| d | 187 | 478 | 1.016 |
| e | 89 | 278 | 606 |
| f | 0 | 225 | 642 |
| g | 64 | 256 | 582 |
| h | 128 | 694 | 1.459 |
| i | 98 | 98 | 163 |
| j | 1 | 1 | 226 |
| k | 47 | 147 | 444 |
| l | 0 | 0 | 479 |

En l el cero de n es legítimo. Exigir además la salida íntegra después de F y comprobar que los bucles aparecen en el código emitido. En los destinos preasignados la comparación evalúa la interfaz incremental, y en e–h la de salida propia, que incluye validaciones y temporales distintos entre motores. Mantener los controles internos i, j y l separados.

**Sondas de memoria, sin cronometraje.** Con un proceso por motor y barreras A, B y P, la lectura de `Anonymous(P)−Anonymous(B)` al cargar el ráster de f dio 3.088 KiB en Nexo, 3.076 en Rust y 3.080 en C, sin intercambio. La suma de los 3.145.728 bytes fue 401.173.833 en los tres. Es una comprobación de viabilidad del control de páginas. La clasificación futura requiere las seis muestras de cada escala, reloj del PID real, vacío y espera de control, deriva S−E, pico absoluto, salidas aún vivas al muestrear y las dos series independientes. No restar picos ni llamar pico a una instantánea.

En un ejecutable Nexo `--no-hot --stack 8` con `MALLOC_ARENA_MAX=1` y `RLIMIT_AS` de 48 y 96 MiB mantuve vivas tres listas de 65.536 bytes y dos arreglos de 4.096. Se verificó además `SizeOverflow` en `Tight<Rgba8>` para los dos máximos U32 y política máxima. Ambos hijos acabaron con código cero. Bajo 96 MiB añadir intencionadamente la lista RGB de 4.097 × 8.192 dio 101, `no queda memoria`. Sólo el ráster requeriría 100.687.872 bytes frente a 100.663.296 permitidos. Las tres longitudes BMP del §8 son 6.293.558, 100.696.118 y 120.000.058. Las QOI son 33.857, 541.356 y 645.185. El caso de una fila impide retenerla completa. Quedan por medir estados, pila, reservas reales, deriva a altura multiplicada por 16 y las seis rutas en los códecs implementados.

En una exportación limpia de `05bb3698cb5275b26b578b223573c4d8287f38d5` pasaron [audit.py](../bench/audit.py) y [fases/verify.py](../bench/fases/verify.py). Coincidieron las dos huellas de los índices del §10 y los directorios de resultados frente al corte de 0.2.0, sin archivos extra. Se verificaron 3.960 rutas, los registros de 3.870 y 20.460 procesos, seis de aplicaciones y 252 por fases. Ambos verificadores rechazaron la simulación de 0.3.0 sobre la primera base por fuentes cambiadas.

**Siguiente revisión.** Repetir B1–B3 contra el texto corregido. Al integrar 0.2.0, registrar el SHA real, comprobar los manifiestos y clientes que existan entonces, las firmas, las restricciones de acceso, las huellas y la auditoría nueva. El corte funcional `04076a2f` sigue siendo evidencia de viabilidad. La ratificación sobre el árbol integrado permanece pendiente.
