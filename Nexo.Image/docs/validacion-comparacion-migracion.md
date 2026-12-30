# Validación independiente del primer contraste de Nexo.Image

**Dictamen de D para el paso 1 — FAIL del informe en su redacción original.** Objeto de revisión [36e2007e90407934beeb3dcda1c7c270a56808c2](https://github.com/Hackerprod/Nexo.Libraries/tree/36e2007e90407934beeb3dcda1c7c270a56808c2/Nexo.Image), [comparación de C](comparacion-migracion.md). Este dictamen se limita al paso 1 de la [propuesta](propuesta-migracion.md) y al alcance precisado por [B](validacion-propuesta-migracion.md). La [propuesta de correcciones](propuesta-correcciones-migracion.md) y su [validación](validacion-propuesta-correcciones-migracion.md) fijan además las comprobaciones de publicación y de la expansión de gris.

La [ruta específica de Tg](#corrección-exigida-sobre-tg) sí cambia en el C emitido, aunque se conserva el cuerpo general de redimensionado. Corresponde a C corregir esa explicación. El material de comparación se conserva y no procede reiniciar la campaña.

Quedan abiertos los pasos 2 y 3. Incorporar Compression 0.2.0 exige su migración aprobada por D y un contraste separado con el mismo compilador. La protección de archivos, las alternativas de implementación y la verificación del producto final requieren su propio dictamen.

## Identidad y reproducción

| Objeto | Referencia |
|---|---|
| Fuentes idénticas de Image y sus formatos 0.3.0, Compression 0.1.0 y UI 0.1.0 | `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d` |
| SHA-256 del manifiesto de los 613 archivos | `76a27941d7d7233332a9aab8f740518f59ed400d77a58cac3681bc82aef4109c` |
| Compilador inicial L | `bc58b9b20bae1bdea09893579591d61b54f5f867` |
| SHA-256 del ejecutable inicial | `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910` |
| Compilador de destino R | `07ac8865adada732f82f264d90a5fce9d33709a0` |
| SHA-256 del ejecutable de destino | `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` |
| Instrumentos del banco | `59263b02ace5c9f675be210d8232ce7c62881845` |
| Publicación del calendario de C | `c981a27814374a4445a78b56dc9867bf4c3997f3` |
| Evidencias del paso 1 de C | `9380c23c3d83ac889c299735e386776d939ee4e5` |
| [Controles adicionales y réplica de D](https://github.com/Hackerprod/Nexo.Libraries/tree/652030165660f329a8e3a4615158f7fcfa27395f/Nexo.Image/migration) | `652030165660f329a8e3a4615158f7fcfa27395f` |

La [guía de reproducción](../migration/review/README.md) distingue la comprobación sin ejecutar de nuevo los hijos de la reconstrucción del producto y los registros. Los [informes de D](../migration/review/evidence/SHA256SUMS) separan la batería común de los oráculos complementarios. El [índice de la réplica](../migration/replica/compiler/SHA256SUMS) identifica los pilotos, el calendario, las medidas de cada proceso y el análisis de las diferencias.

Verifiqué los 13 archivos de evidencia de C, sus índices y las huellas descomprimidas contra los objetos de Git. Los instrumentos y el informe del corte examinado coinciden byte por byte con los que leí. Reconstruí por separado ambos árboles de 613 archivos, las herramientas, el estándar y el runtime. Contrasté `nexo version --json` con la revisión limpia y la huella del ejecutable. La versión 0.9.0 que anuncian ambos no basta para distinguirlos.

Los dos conjuntos de adaptadores de D coinciden exactamente con sus homólogos de C, incluidos los metadatos de construcción, el C generado, los ejecutables y los insumos. La parte común de la instrumentación es idéntica entre L y R. La huella del registro de D para L es `98a1e8c3f49f57af6c13f65ec320b288878142a3163e267cfd198819d0b9186f`. Para R es `e1dceefea6a0bea40c03a780c178f4068b10f2869a62721c38253f22fe542475`.

## Contratos, precisión y límites

Los 17 proyectos pasaron la comprobación de tipos, formato y documentación. Los 15 bloqueos coincidieron con el original tras dos generaciones en copia y se verificaron de nuevo. Una dependencia falsa de Compression 0.0.1 dio `NX-E1311` al encontrar 0.1.0. El cliente del núcleo aislado de formatos y UI produjo `[81, 9, 2, 83, 10, 4, 85]`.

Reconstruí las firmas públicas a partir de la documentación de cada lado. Las 200 del núcleo dan SHA-256 `f5e992624036376cb07afb9e3cb9a2071220a7ce59aec53ccad9e8b9066cd589`. Las 172 de formatos, repartidas en 140, 22 y 10, dan `48434295ab057d8dd363cdaccb5fcbda48ff3b88330a09884707330af7898413`. Ambos inventarios coinciden entre compiladores. Se conservaron los 23 rechazos de compilación del núcleo.

En las respuestas del comprobador contrasté cada entrada, el orden y la multiplicidad de sus llamadas. Se conservan las 198 funciones del núcleo y 144 de formatos. Las promesas `no_alloc` de 144 y 140 funciones respectivamente mantienen `never` con certeza `verified`. Entre las 259 funciones de los siete proyectos de formatos hay siete genéricos de cliente con certeza desconocida. Sus 52 especializaciones dan 45 `never` y siete `maybe`. El coste de una instancia concreta no demuestra el de cualquier tipo admisible.

Hay 33 cambios de coste en clientes y ninguno en los dos paquetes. En 23 desaparece `no_block` de los efectos inferidos. En diez sólo varían rutas de reserva. Conté 24 terminaciones en `SaveBytes` antes prolongadas hasta `Open`. En 17 interviene `WriteBytes`, en cuatro `AppendBytes`, en una `Path.WriteBytes` y en dos `Path.AppendBytes`. En E/S hay otro cambio en `Main` desde la carga hacia la escritura. Los 18 cambios de confianza se reparten entre diez clientes. Seis incorporan `RawFinish` y en dos cambia su parámetro de `view` a `edit`. Los restantes añaden `block` a cinco `RawWrite`, tres `RawFlush`, un `RawWriteBytes` y un `RawWriteError`.

### Precisión independiente

En [mi consumidor](../migration/review/contract.n.txt), ejecutado con ambos motores y compiladores, el final exclusivo máximo de una imagen de un byte es válido y al desplazarla otro byte se obtiene `SizeOverflow`. Probé expansión de gris con alfa en diez anchos, desde uno hasta 257, con tres filas y pasos impares. Faltar un solo byte de destino da `BufferTooShort` sin modificar el búfer. Con espacio suficiente, la [rutina](../rows.n) conserva cabecera, huecos y cola. Verifiqué su uso con las cuatro promesas de coste.

Para ampliar dos píxeles a cinco, el cuarto recibe una décima parte de la cobertura del primero. Comparé los 256 valores posibles de alfa con la predicción entera `(a+5)//10` y exigí gris cero si la cobertura redondeada es cero. Los alfa iniciales 4 y 5 dieron respectivamente `[0,0]` y `[255,1]`. Al reducir por área el rojo transparente junto a azul opaco, los dos espacios de color dieron `[0,0,255,128]`. El [cálculo independiente](../migration/review/contract.py) cotejó las 1.536 palabras F32 de RGB en órdenes HWC y CHW, incluidas escalas fraccionarias y negativas.

La salida de las 27.521 entradas de transformación y 36.024 prefijos comprende 3.787.256 canales. Los 6.107.972 bytes de `full.out` dieron SHA-256 `b32c1fba05e60b95815691a71f1abb5aa7edc96b2a2f1d3f03e92dd8222d172a` en L y R. No hubo discrepancias de un nivel respecto del modelo por etapas. Con 80 decimales de precisión y 425 puntos se repiten tres diferencias numéricas y un cruce de redondeo. Al multiplicar por tres la aproximación F64 de 1/6 se obtiene 0,5 en F64. El producto sin ese redondeo queda algo por debajo de 0,5. Mi impulso en el centro de `Convolve3` sobre `[255,3]` dio `[255,1]` en los cuatro entornos.

Probé además los destinos prestados de BMP con alfa y QOI a `MaxOwned = 0`. Con dos píxeles, un presupuesto de trabajo igual al doble de la longitud de archivo más cuatro admite la conversión. Al reducirlo una unidad se verifica el error completo, incluido `WorkLimit`, el formato, la posición 138 para BMP o 31 para QOI, el píxel −1, el campo y el detalle 0. El destino permanece intacto. La salida en propiedad se rechaza por `OwnedLimit`. Dos representaciones QOI distintas del primer píxel negro seguidas de una diferencia y una referencia de índice devolvieron el mismo ráster.

### Compatibilidad y casos de rechazo

La raíz pasó las 79 pruebas y 13 ejemplos de documentación. Los formatos pasaron 17 pruebas y nueve ejemplos. Los cuatro verificadores originales de almacenamiento, transformación, contratos de formatos y cruce rechazaron R por exigir la revisión antigua en [`contracts.py`](../tests/contracts.py). Conservé las terminaciones con estado 1 antes de ejecutar el [controlador de la comparación](../migration/suite.py). La comprobación ajustada exige el destino exacto y la nueva primitiva `file_finish` en cuatro proyectos del núcleo. La aceptación del código del producto y el rechazo del verificador histórico son resultados distintos.

La [prueba de versiones](../codecs/tests/cross.py) parte de la publicación de 0.2.0. Al cambiar sólo la versión rechazó los bloqueos desactualizados y, al regenerarlos, coincidieron con los actuales. Dos raíces distintas con `--map-path` dieron el mismo binario dentro de cada revisión. Las huellas comienzan por `6f9a15c32c3b` en L y `6395f0b4844f` en R. El cliente produjo `16909060 4 [11, 254, 253, 252, 4, 11] 1162 8 1 8` en ambas. Los ocho rechazos de compilación y las ocho alteraciones del inventario de formatos se detectaron. El control de 25 genéricos por cinco tipos mantuvo las 125 instancias previstas.

En almacenamiento registré 67.304 píxeles y 201.912 prefijos, 42.000 traslados, 4.282 geometrías, 14.641 rectángulos y 10.000 operaciones de secuencia. Pasaron las 48 rutas cortas con Nexo, Go y Rust y los 320 recortes. En transformación se mantuvieron los controles de coste y reserva, los 400 pares ordenados de causas, 80.617 ventanas y 15.050 vectores aritméticos. Estos últimos dieron SHA-256 `09545551e1143647a19f7e1fc8513e81f52d5c1456ab45e558d07026e0c7d83f`.

| Formato | Casos originales | Éxitos previstos | Prefijos | Cortes | Mutaciones con dos semillas |
|---|---:|---:|---:|---:|---:|
| BMP | 4.402 | 3.009 | 13.361 | 13.554 | 4.000 |
| QOI | 478 | 447 | 1.683 | 1.754 | 4.000 |

Los dos registros de corpus coinciden exactamente con la [referencia de formatos](../codecs/tests/corpus.json). El intérprete y el ejecutable conservaron los 1.492 perfiles de mínimos, las 990 trazas de repetición y los resultados de política.

### Interoperabilidad

Los [38 archivos y 30 sondas](../codecs/tests/external/interop.json) dieron el mismo registro en L y R. Nexo leyó los 14 archivos externos. Las 72 lecturas de archivos de Nexo por otros motores se desglosan así.

| Motor | Coincidencias con el ráster | Resultado restante |
|---|---:|---|
| Pillow 13.0.0 | 20 | Cuatro conversiones de 16 bits con redondeo hacia abajo |
| Rust | 24 | Ninguno |
| Go | 12 | Ocho formatos de 16 bits sin soporte |
| Referencia C de QOI | 4 | Ninguno |

Como comprobación de la diferencia de semántica QOI, la sonda `cache-run` produjo negro opaco en el tercer píxel con Nexo y la referencia C, mientras que Pillow y Rust devolvieron negro transparente. En los dos entornos la instalación de libvips no reconoció los formatos. Su diagnóstico se conserva aparte y no se cuenta como lectura satisfactoria.

### Compilación y sondas de lenguaje

Los 15 clientes se ejecutaron en intérprete y nativo. La lectura de un BMP de 3 × 2 devolvió los 24 bytes RGBA. La salida del cliente del banco de almacenamiento conservó `2 <ns> 1184 4205 4205 0 0` en ambas vías. Omití en esa comparación únicamente la duración tras comprobar que era positiva.

En [las sondas del lenguaje](../migration/probes.py) pasaron 800 disposiciones con variaciones de alineación y 54 combinaciones de lectura y escritura de campos binarios. Se conservaron efectos, centinelas y posición de error. El control `cuatro_bytes` terminó con estado 101 en el índice 267, longitud 267, línea 11 y columna 9. En R comprobé además cuatro apariciones de `nx_put4` en el código emitido. La visibilidad `pub(package)` permite el acceso entre hermanos en R y el compilador rechaza tanto el uso externo como la fuga de tipos. En `Box<P>` continúan los dos métodos sin reserva y los cinco `maybe`. El mínimo `Max(Min(a,b),b)` dio −9 y 19.

[#77](https://github.com/Hackerprod/Nexo/issues/77) se distingue con el programa oficial de tablas. L falla con `NX-E1318` en la línea 43, R lo admite. En el mínimo común la llamada a `f2_mitades()` pasa a lectura de `sk2`, con resultado `129.0` y búfer `[2, 2, 3]` en los cuatro entornos. Volví a calcular los 256 cocientes y la transferencia sRGB de la [sonda de bits](../migration/review/evidence.py). Cada palabra F64 coincidió con el cálculo que redondea tras cada operación. Si se retrasa el redondeo a F64 hasta el final de la función sRGB, 217 palabras cambian y la mayor separación es de siete pasos entre valores F64 consecutivos. El resultado se repite con 80 y 120 cifras decimales de trabajo. La desviación absoluta máxima es 2⁻⁵¹ y es común a los dos compiladores.

La limitación de [#83](https://github.com/Hackerprod/Nexo/issues/83) se reproduce en las dos revisiones fijadas. Su cierre posterior en la rama principal de Nexo queda fuera del experimento. En el genérico con cuatro promesas, `OrErr(Code.Bad(2))` da `NX-E0412`, `NX-E0415` y `NX-E0413`. El coste declarado es `maybe` aunque la instancia U8 figure como `never`. Tanto `match move` como `MapErr` con función literal conservan las promesas y distinguen los errores −19 y 2. La alternativa constante pierde la causa y su sustitución no queda justificada.

## Publicación, consola y archivos

En R, el [verificador original de E/S](../codecs/tests/io/run.py) terminó con estado 1. Esperaba la señal 13 en el ejecutable al escribir en una tubería sin lector. Obtuvo `Err(-9002)` y estado 1 en ese hijo. Conservé el rechazo antes de usar las expectativas revisadas del [controlador externo](../migration/transport.py).

- [#79](https://github.com/Hackerprod/Nexo/issues/79) y [#80](https://github.com/Hackerprod/Nexo/issues/80). La copia de `Binary` con `no_block` provoca `NX-E0413` en R. Con SIGPIPE predeterminada, las operaciones comprobadas en R dan `Err(-9002)` en consola y `Err(-9299)` en FIFO en los dos motores. El ejecutable de L termina por señal 13. Una llamada a `Print` por sí sola sigue expuesta a esa señal. Ignorándola, la salida comprobada sigue devolviendo error.
- [#81](https://github.com/Hackerprod/Nexo/issues/81). Con cuatro descriptores, el escritor aislado pasa de `Err(-9299)` a `Ok(())`. En la conversión con cinco descriptores, después de escribir 22, 6 y 8 bytes, L intenta duplicar el descriptor 4 y obtiene `EMFILE`. R cierra el escritor 4 y vuelve a abrir el temporal en el 3 para leer 36 y 0 bytes. Con destino libre da `Ok(36)`. Si el destino existe y las consultas funcionan, conserva el archivo y da `Failure.File(-9203)`. Al forzar EIO en el primer cierre se impide publicar en ambos lados. El segundo cierre de esa ruta en R ya es del lector.
- [#82](https://github.com/Hackerprod/Nexo/issues/82). Tras dos finales de archivo, las capacidades observadas en el intérprete de L cayeron a cero. En R se conservaron 8.192 en consola y 65.536 en archivo en las lecturas con crecimiento. El caso de reserva mínima mantuvo al menos 4.096 en ambas vías de R.

### Publicación con error de metadatos

Reproduje [#88](https://github.com/Hackerprod/Nexo/issues/88) con los 20 controles originales por revisión. En cada lado, [el diagnóstico](../migration/rename.py) terminó con estado 1 y ocho incumplimientos. En el mínimo y en el ejemplo, para los dos motores y las dos consultas internas de `Move`, un EIO permitió sustituir el destino que debía conservarse. Con consultas válidas, el mismo destino ocupado provocó el rechazo. Si el error se inyectó directamente en `rename` sobre destino libre, se recibió −9299. También se rechazó un error en la consulta de tamaño posterior al cierre y anterior a la relectura.

El filtro de `strace` limitado al destino del caso original recoge el EIO en la consulta, pero en esta instalación deja fuera la línea de `rename`. La sustitución se observa en la salida y en los bytes antes y después. En mi [control adicional](../migration/review/files.py) filtro conjuntamente por temporal y destino para capturar también la llamada. Uso rutas privadas y desechables, sin otros escritores. Un fallo inyectado no prueba la persistencia física de los datos.

### Temporal y creación exclusiva

Para [#90](https://github.com/Hackerprod/Nexo/issues/90) comprobé 64 aperturas, combinando `String` y `Path`, nombre libre u ocupado, anexado o truncamiento, cierre sin escritura o escritura de `NEW`, revisión y motor. En todos los casos observé `O_CREAT` sin `O_EXCL` y `Ok(())`. Si antes había `PRI`, el truncamiento deja vacío o `NEW`. El anexado deja `PRI` o `PRINEW`. La coincidencia del dispositivo y del inodo antes y después corrobora que se actuó sobre el mismo archivo. Ninguna modalidad reserva el nombre en exclusiva.

En [otras 64 conversiones](../migration/review/evidence/files.json.gz) de archivos de prueba, el BMP de 78 bytes con la fila superior primero produjo el QOI de 36 bytes con SHA-256 `2fb398aef0880588ce2a767824cbea91968df27af3aee68b5a2d2997dccc1a62`. Cotejé también los 18 canales RGB con Pillow. Las situaciones siguientes se repitieron en ambos motores de L y R.

| Situación | Resultado y archivos observados |
|---|---|
| Temporal `PRI` y consulta de existencia normal | `Failure.Temporary`. El temporal queda intacto. |
| EIO en esa consulta, temporal ocupado y destino libre | Se trunca el archivo ajeno. `Ok(36)` publica el mismo inodo bajo el nombre de destino. |
| Igual consulta fallida y BMP con las filas en orden contrario | `Failure.Order`. Se borra el temporal ajeno sin haberlo abierto para escribir. |
| Ambos nombres ocupados, EIO inicial | `Failure.File(-9203)`. Se pierde el temporal y se conserva el destino. |
| EIO en la consulta interna del origen o del destino al renombrar | Se registra `rename` y se sustituye el destino previo. Al fallar la consulta del origen no se llega a la del destino. |
| Truncamiento en el último byte de relleno | `Failure.Data` con `Truncated`, formato 1, byte 77, píxel −1, campo `Padding` y detalle 0. |
| Mismo truncamiento y `unlink` denegado | La limpieza sustituye la primera causa por `Failure.File(-9202)`. Quedan 28 bytes en el temporal. |

Los errores de metadatos, la falta de creación exclusiva y la pérdida de la causa original requieren tratamiento en la [corrección del ejemplo](propuesta-correcciones-migracion.md). Este contraste no certifica seguridad ante escrituras simultáneas ni ante cambios externos del directorio.

## Memoria y reservas

Con los límites de espacio virtual originales pasaron los 13 casos de almacenamiento y los siete de transformación por lado. Con 96 MiB la transferencia de 64 MiB conservó el respaldo y la copia de control terminó con estado 101. El rechazo lógico de 256 MiB se produjo bajo el tope de 48 MiB. Con 160 MiB cupieron dos rásteres de 64 MiB y se rechazó el intento de mantener un tercero. Con 20 MiB el anillo usó exactamente 14.343 valores F64 para cada una de las tres alturas.

| Pico residente de D según `wait4`, en KiB | L | R |
|---|---:|---:|
| Transferencia de 64 MiB | 66.048 | 66.176 |
| Copia de control con tope de 96 MiB | 66.304 | 66.176 |
| Dos rásteres en transformación, modo `copy` | 132.296 | 132.256 |
| Anillo de 2.048 × 64 | 1.484 | 1.416 |
| Anillo de 2.048 × 256 | 2.244 | 2.248 |
| Anillo de 2.048 × 1.024 | 5.320 | 5.280 |

### Memoria de los formatos

Los 46 procesos de cada lado respetaron los límites de 48 y 96 MiB según el modo. `Reader`, `Info` y `Spec` ocuparon 1.272, 1.088 y 800 bytes. En los cuatro tipos de píxel, `Decoder` y `Encoder` ocuparon 1.616 y 1.456 bytes. La mayor ruta conocida de la pila pasó de 56.448 a 53.648 bytes. El análisis de GCC deja fuera las llamadas que no puede resolver. Las denegaciones `AllocationFailed` y `Err(-9901)` respetaron su capa y se completaron los cuatro ciclos posteriores.

Recalculé las medianas de tres hijos por forma y formato con tres bloques de 65.536 bytes. A anchura 4.097 y alturas 512 y 8.192, la memoria anónima en la fase M se mantuvo en 348 KiB, salvo BMP de 8.192 filas en R con 352 KiB. La mediana de M−P fue cero en los cuatro pares. Se cumplió el margen de 256 KiB en ambas magnitudes sin intercambio. La fila extrema de 40.000.001 píxeles se procesó por fragmentos.

### Demandas al asignador

En [copias del código emitido](../migration/review/counts.py) sustituí las lecturas interiores de CPU por el contador del runtime. Se conservaron las sumas, capacidades y salidas en los lotes de longitud inicial. La cuenta por operación fue idéntica entre L y R. Para A0 y A5 divido además por 1.024 y para los demás A por dos, porque cada ciclo incluye varias operaciones.

| Reservas en el tramo de trabajo | Claves |
|---:|---|
| 0 | A0–A3, A5–A8, Tc, Ta, Ti, Tk, Tu, Tt, Tx, Fa–Fd, Fi–Fl |
| 1 | A4, Tr, Tg, Tb, Tp, Tz, Fe–Fh |
| 2 | Tq |
| 3 | Th |

Este recuento excluye la preparación, el primer uso y las comprobaciones posteriores. No informa del tamaño reservado. Los picos incluyen el proceso completo. Las fases de memoria anónima de la serie miden instantáneas separadas.

## Réplica pareada

La [reconstrucción independiente](../migration/review/replay.py) parte de las semillas y las longitudes iniciales de la propuesta. El orden de las 910 parejas da SHA-256 `1a71fa289fac0c6b307c52463b6392ba8f9844c334d6f73172e528cc59443523`. El archivo con los parámetros fijados por C da `003df461fb08791304f0b6ee6a6727fcda0e314e06ed903ccc962cc0bca30a70`. Un cambio de calibración hipotético de D no modifica una longitud publicada.

El [oráculo de D](../migration/review/oracle.py) reconstruyó la salida de cada cliente a la longitud inicial, n y 2n. Contrasté suma, capacidad, huecos, márgenes y los bytes de los respaldos. Incluí las etapas de composición de Th, las inversiones de Ti y los canales F32 de Tt. El registro de controles a las longitudes publicadas dio SHA-256 `6c35e480abc352273b48152bbe5d8daa15069183780a05ce16efb230670107fe` en ambos lados.

Los [70 pilotos de D](../migration/replica/compiler/pilot/) ocuparon 6,903 s de tiempo transcurrido. Sus filas descomprimidas dan SHA-256 `0064d24acf904723ea34d844d987525e919516b51293f58d1ae9bdf91bb810c7`. El plan calculado con ellos daría `24f7b55e09c1d1e58834622adb243bc96f8035deb38b6ff2f286e26538c38887`. Para la serie empleé las filas de [la calibración de C](../migration/replica/compiler/calendar.json), SHA-256 `9cbfa3545530ae4e19aaf7175954b41273b16a33737bfb1b563902d9e989c8fe`.

La CPU 0 se reservó al hijo y la 1 al supervisor en Linux x86-64 con AMD EPYC 9V74, GCC 14.2.0, glibc 2.41 y páginas de 4.096 bytes. La cuota del grupo era de cuatro CPU y su límite de memoria de 16 GiB. Los dos primeros pares de cada trabajo son calentamientos. En el primero el supervisor retiene el acuse de E al menos 20 ms. Cada escala conserva doce pares medidos por trabajo. La CPU exterior se mide de la salida de S a la entrada de F y la interior con el reloj propio del hijo. El tramo vacío se registra sin descontarlo de la CPU exterior. El primer uso se mide en otra fase.

En cada una de las dos mitades deben concordar por lo menos cinco de los seis signos en ambas escalas y ejecutores. Si la probabilidad independiente por par fuese del 90 %, la de superar los ocho grupos sería sólo del 37,88 % antes de los controles. Para doce diferencias ordenadas, el intervalo de la tercera a la décima tiene cobertura del 96,14 % para la mediana bajo independencia y continuidad. Con deriva o dependencia temporal lo trato como descripción de la muestra. La falta de señal admite efectos que este contraste no logre distinguir.

### Conservación y controles de la serie

Mis pilotos habrían cambiado n en 24 de los 35 trabajos. Usé los n fijados, sin recalibrarlos. La [serie de D](../migration/replica/compiler/series/) comprende 1.820 hijos, incluidos los 140 de calentamiento, en 428,163 s de tiempo transcurrido. Los pilotos y la serie terminaron sin intentos fallidos. El SHA-256 de los registros descomprimidos de D es `b7460f8aaaa8b0196b156e270853996d47fa6c5ece8bb4aa2be618f07a7f31db`. El de [la serie de C](../migration/results/compiler/series/) es `6b2ef29644cbe2f0974f529e9210f96f4e75e710173c5823158710011004b986`. Verifiqué que las construcciones y los controles son iguales y que los identificadores y las observaciones de los hijos son distintos.

De las 1.680 lecturas de CPU exterior posteriores al calentamiento de D, 269 quedaron por debajo del objetivo de 80 ms. Dos lotes a n bajaron de 20 ms, ambos de Fk en R, con 18,901 y 19,985 ms en las rondas 10 y 11. La menor mediana a n, incluidas las mitades, fue de 27,489 ms, en Fk para L en la segunda mitad. Ninguna activó la objeción por mediana inferior a 20 ms. Conservé las lecturas individuales.

En los 1.820 hijos se registraron 18.151 cambios de contexto voluntarios y 7.712 involuntarios. El grupo no contabilizó limitaciones de CPU ni eventos de presión de memoria. El contador de páginas de archivo reclamadas y vueltas a cargar aumentó en 160. Los indicadores PSI no estaban disponibles. Estas observaciones no descartan variación de frecuencia ni interferencias del anfitrión.

La [auditoría del instrumento](../migration/audit.py) y mi reconstrucción de las dos series coinciden con los informes de [D](../migration/replica/compiler/analysis.json.gz) y [C](../migration/results/compiler/analysis.json.gz). Contrasté también las tablas generadas con los registros y las pruebas de [controles inciertos](../migration/test_analysis.py). Sobre copias temporales ejecuté [19 comprobaciones negativas adicionales](../migration/review/mutations.py).

- La reutilización de pilotos o de la serie de C como D fue rechazada incluso con otro identificador.
- Probé un cambio de clave, una omisión, un duplicado, una permutación y alteraciones del reloj, el ejecutable, el acuse, el tiempo interior, el control de páginas, la capacidad, los centinelas a n y a 2n y el plazo. Las 13 alteraciones se detectaron tras recalcular las huellas y los índices. En el caso de A7 a 2n, donde el banco de almacenamiento sólo vuelca el contenido en la primera ronda a n, el cotejo entre los controles de C y D descubrió el cambio.
- El auditor rechazó borrar una alerta, cambiar un signo, alterar el denominador del cociente de medianas o sustituir el reloj de CPU exterior por el interior. Volví a comprobar la copia restaurada sin ejecutar los hijos.

<!-- TABLAS DESDE LAS MUESTRAS -->

### Coste de CPU observado por D

Las dos columnas de tiempo dan la mediana de CPU exterior por operación a n. Los cambios porcentuales son la mediana de los cocientes de cada pareja menos uno, en cada escala. Un valor positivo significa mayor coste a la derecha. La señal exige que los dos relojes superen los controles de las dos mitades y del conjunto, en ambas escalas. El guion largo indica que falta evidencia.

| Trabajo | n | Izquierda, ns/op | Derecha, ns/op | Cambio a n, % | Cambio a 2n, % | Señal |
|---|---:|---:|---:|---:|---:|---|
| A0 | 8192 | 9,97 | 10,89 | +2,45 | +1,72 | — |
| A1 | 144 | 237771,03 | 217971,68 | -12,76 | +12,64 | — |
| A2 | 1152 | 44009,58 | 41172,03 | -15,38 | -11,16 | — |
| A3 | 64 | 695759,66 | 772326,71 | -3,20 | -15,86 | — |
| A4 | 5 | 10423801,20 | 8913409,80 | -10,09 | +6,85 | — |
| A5 | 5120 | 22,00 | 19,28 | -5,73 | -13,44 | — |
| A6 | 70 | 1995788,85 | 531134,94 | -73,05 | -71,00 | — |
| A7 | 4224 | 7399,18 | 15793,88 | +110,23 | +108,43 | — |
| A8 | 136 | 283290,95 | 306167,90 | +0,65 | -12,82 | — |
| Tr | 16 | 5871540,34 | 5923293,81 | +4,62 | -4,62 | — |
| Tg | 512 | 189295,10 | 226373,81 | +12,16 | +14,32 | — |
| Tb | 12 | 7630608,29 | 7743292,83 | +2,49 | -1,18 | — |
| Tc | 384 | 102483,21 | 112054,31 | -6,91 | -4,87 | — |
| Ta | 24 | 2613531,33 | 3149487,46 | +21,10 | +27,65 | — |
| Tp | 16 | 4313551,25 | 4380196,53 | +1,40 | +13,32 | — |
| Ti | 24 | 5699540,00 | 4805719,50 | -14,88 | -19,33 | — |
| Tk | 8 | 29610730,19 | 32053520,88 | +0,31 | -3,27 | — |
| Tu | 6 | 14030107,00 | 14587778,25 | +2,27 | -6,12 | — |
| Tq | 6 | 17486425,25 | 15337995,08 | -11,57 | -0,86 | — |
| Tt | 96 | 1166560,88 | 1143239,11 | -3,90 | -4,80 | — |
| Th | 10 | 8607135,20 | 10791381,15 | +25,71 | +2,80 | — |
| Tx | 12 | 9459688,12 | 8598888,96 | -6,09 | +5,36 | — |
| Tz | 2 | 48077986,00 | 53118404,25 | +5,20 | -2,35 | — |
| Fa | 92 | 973466,70 | 1016101,26 | -1,93 | +11,09 | — |
| Fb | 84 | 1229719,16 | 1282735,30 | +19,02 | -1,87 | — |
| Fc | 160 | 696540,43 | 732344,73 | +6,60 | -0,82 | — |
| Fd | 56 | 1228838,90 | 1395996,79 | +4,49 | +7,80 | — |
| Fe | 8 | 10606361,75 | 10389981,06 | -2,31 | +14,93 | — |
| Ff | 8 | 11861512,44 | 13783668,62 | +12,84 | -3,66 | — |
| Fg | 12 | 8193722,04 | 10850206,38 | +21,30 | -4,71 | — |
| Fh | 8 | 13441535,31 | 16456831,88 | +20,43 | +10,30 | — |
| Fi | 5 | 15994826,60 | 15784435,90 | +2,72 | -9,85 | — |
| Fj | 5 | 12154731,20 | 15314805,20 | +10,31 | +23,55 | — |
| Fk | 90 | 315908,69 | 323320,60 | -8,12 | -2,52 | — |
| Fl | 4 | 27251376,00 | 31283955,00 | +12,56 | +0,12 | — |

### Memoria observada por D

Las dos primeras columnas numéricas dan las medianas del pico residente absoluto de cada hijo a n. Las otras cuatro son medianas de las diferencias entre los lados de cada pareja a n. Miden páginas anónimas en preparación, primer uso, control de deriva y lote. Todas las cifras están en KiB. La última columna indica qué magnitudes superan los controles y el margen combinado en ambas escalas y mitades. El pico incluye el arranque del proceso.

| Trabajo | Pico izquierdo | Pico derecho | P−B | W−P | S−E | F−S | Señal |
|---|---:|---:|---:|---:|---:|---:|---|
| A0 | 920 | 956 | 0 | 0 | 0 | 0 | — |
| A1 | 5016 | 4924 | 0 | 0 | 0 | 0 | — |
| A2 | 1176 | 1212 | 0 | 0 | 0 | 0 | — |
| A3 | 17176 | 17084 | 0 | 0 | 0 | 0 | — |
| A4 | 33344 | 33384 | 0 | 0 | 0 | 0 | — |
| A5 | 7064 | 6972 | 0 | 0 | 0 | 0 | — |
| A6 | 11032 | 10940 | 0 | 0 | 0 | 0 | — |
| A7 | 1176 | 1212 | 0 | 0 | 0 | 0 | — |
| A8 | 9046 | 9020 | 0 | 0 | 0 | 0 | — |
| Tr | 7240 | 7238 | 0 | 0 | 0 | 0 | — |
| Tg | 2098 | 2060 | 0 | 0 | 0 | 0 | — |
| Tb | 3976 | 3970 | 0 | 0 | 0 | 0 | — |
| Tc | 6940 | 6936 | 0 | 0 | 0 | 0 | — |
| Ta | 3282 | 3238 | 0 | 0 | 0 | 0 | — |
| Tp | 3468 | 3394 | 0 | 0 | 0 | 0 | — |
| Ti | 9140 | 9044 | 0 | 0 | 0 | 0 | — |
| Tk | 5660 | 5656 | 0 | 0 | 0 | 0 | — |
| Tu | 2972 | 2984 | 0 | 0 | 0 | 0 | — |
| Tq | 2960 | 2954 | 0 | 0 | 0 | 0 | — |
| Tt | 5532 | 5528 | 0 | 0 | 0 | 0 | — |
| Th | 4938 | 4932 | 0 | 0 | 0 | 0 | — |
| Tx | 1180 | 1176 | 0 | 0 | 0 | 0 | — |
| Tz | 1452 | 1432 | 0 | 0 | 0 | 0 | — |
| Fa | 5528 | 5544 | 0 | -8 | 0 | 0 | — |
| Fb | 5548 | 5536 | 0 | 0 | 0 | 0 | — |
| Fc | 2708 | 2712 | 0 | -8 | 0 | 0 | — |
| Fd | 7084 | 7080 | 0 | -8 | 0 | 0 | — |
| Fe | 7912 | 7908 | 0 | -8 | 0 | 0 | — |
| Ff | 7924 | 7886 | 0 | -8 | 0 | 0 | — |
| Fg | 7192 | 7128 | 0 | -8 | 0 | 0 | — |
| Fh | 7074 | 7064 | 0 | -8 | 0 | 0 | — |
| Fi | 1176 | 1192 | 0 | -8 | 0 | 0 | — |
| Fj | 1176 | 1176 | 0 | 0 | 0 | 0 | — |
| Fk | 3222 | 3220 | 0 | -8 | 0 | 0 | — |
| Fl | 4770 | 4776 | 0 | 0 | 0 | 0 | — |

### Grupos con incertidumbre

Cada trabajo aporta dos grupos por fila, uno por escala. Las causas pueden coincidir. Se cuenta un grupo cuando alguno de los lados o relojes activa el control. La base dominante afecta a la atribución del pico. La señal puede faltar también por insuficiente concordancia de signos.

| Tramo | Grupos | Con objeción de CPU | Causas de CPU | RAM sin control de páginas o con intercambio | Base dominante |
|---|---:|---:|---|---:|---:|
| Primera mitad | 70 | 69 | MAD (69), escala (2), orden (32) | 0 | 16 |
| Segunda mitad | 70 | 70 | MAD (70), orden (24), relojes (2) | 0 | 16 |
| Conjunto | 70 | 70 | MAD (70), orden (26), relojes (2) | 0 | 16 |

<!-- FIN DE LAS TABLAS -->

## Expansión de gris y señales que requieren atención

**Los controles de dispersión impiden atribuir al compilador un cambio de tiempo.** En las dos series, los 70 grupos conjuntos tienen al menos un lado con desviación absoluta mediana relativa superior al 5 %. En D se invierte el signo según el orden de ejecución en 26 de esos grupos y en C en 35, considerando ambos relojes. Los avisos conservan interés para seleccionar qué investigar.

### Contraste con la primera serie

El recuento de avisos incluye CPU exterior e interior, las dos mitades y el conjunto. Estos avisos se solapan. El control del 5 % se activa por la mediana de los cocientes de cada pareja o por la mediana de las diferencias respecto de la mediana inicial. El del doble usa el cociente de las dos medianas brutas.

| Ejecutor | CPU por encima del 5 % | CPU superior al doble | Signo adverso | Trabajos con el primer aviso |
|---|---:|---:|---:|---:|
| C | 168 | 10 | 81 | 32 |
| D | 159 | 10 | 64 | 28 |

Comparé por separado las ocho rutas siguientes. Las columnas de porcentaje muestran el cambio de la mediana de los cocientes pareados de CPU exterior respecto de uno. Las demás cuentan en cuántas de las doce parejas R consumió más CPU. En cada celda figuran primero n y después 2n.

| Trabajo | C, % | C, pares | D, % | D, pares |
|---|---:|---:|---:|---:|
| A2 | −21,81 / −5,02 | 0 / 4 | −15,38 / −11,16 | 4 / 2 |
| A6 | −70,78 / −70,04 | 0 / 0 | −73,05 / −71,00 | 0 / 0 |
| A7 | +99,01 / +131,39 | 12 / 12 | +110,23 / +108,43 | 12 / 12 |
| Tg | +34,45 / +22,25 | 11 / 9 | +12,16 / +14,32 | 11 / 8 |
| Ta | +20,36 / +22,16 | 11 / 11 | +21,10 / +27,65 | 11 / 9 |
| Fh | +15,55 / +9,11 | 9 / 9 | +20,43 / +10,30 | 8 / 10 |
| Fj | +25,24 / +16,71 | 11 / 10 | +10,31 / +23,55 | 9 / 10 |
| Fl | +7,67 / +7,60 | 9 / 9 | +12,56 / +0,12 | 8 / 6 |

Al exigir que la mediana del cociente pareado exterior supere 1,05 en las cuatro combinaciones de mitad y escala de cada ejecutor, coinciden A7, Tg y Fh. Ta, Fj y Fl superan ese umbral en las cuatro combinaciones de C. En D, Ta y Fj dan sólo +2,64 % y +3,11 % a n en la segunda mitad, y Fl da +0,12 % a 2n en esa mitad.

- En Tg, a 2n en la primera mitad de D, hay tres parejas en cada sentido y se invierte el signo entre órdenes. En los grupos de doce parejas a 2n de C y D la décima diferencia es positiva y la tercera negativa. Hay un cambio comprobable en el camino ejecutado que se describe en el apartado siguiente.
- En Ta y Fj, los intervalos descriptivos de ambas escalas eran positivos en C. En D incluyen cero a 2n en Ta y a n en Fj. En esos mismos grupos hay una mitad con cuatro signos adversos de seis. En Fj se observa además una inversión según el orden a n en la segunda mitad.
- En Fh el intervalo de D es positivo a 2n, pero a n contiene cero. La mitad inicial de 2n y la final de n invierten el signo entre órdenes. En Fl a 2n hay seis parejas por sentido. La mediana de diferencias es −43.501,0625 ns por operación en el reloj exterior y +224.260,5625 ns en el interior. Esa discrepancia impide aceptar las dos escalas.

En D, la mediana de diferencias de CPU exterior cambia de signo entre n y 2n en 17 de las 35 claves. Entre ellas figuran A1, A4, Ff y Fg. En Th, con +25,71 % a n, la segunda escala cae a +2,80 % y ambos intervalos incluyen cero. Fuera de A7 ninguna clave de D alcanza cinco signos adversos de seis en las cuatro combinaciones de mitad y escala de CPU exterior. A6 es la única con al menos cinco del signo favorable en todas. Revisé también los avisos aislados, incluidos los de signos en Tq que no llegan al umbral del 5 %. El desglose completo se obtiene de [las dos listas de investigación](../migration/review/README.md#revisar-sin-medir) con `--why`.

### Atribución de RAM

Las medianas del control de páginas en D fueron 16.650.240 bytes en A3, 6.017.024 en Tc y 3.149.824 en Ff en ambas escalas y lados. No hubo intercambio ni objeciones por páginas. La base alcanzó al menos la mitad del pico en 16 de los 70 grupos conjuntos, donde no cabe atribuir el pico al algoritmo. El margen combinado fue de 128 KiB en las dos series.

Las medianas de las diferencias de pico, incluidas las mitades, van de −128 a +22 KiB en C y de −130 a +98 KiB en D. La de −130 KiB en Fh a n en la segunda mitad de D es la única que rebasa el margen en valor absoluto. Menos de cinco de las seis diferencias superan el margen en esa dirección. La primera mitad da +4 KiB y el conjunto −60 KiB. Las medianas de los cambios de memoria anónima en D son cero salvo W−P, entre −8 y 0 KiB. Ninguna de las dos series activa la alarma de aumento de memoria fuera del margen ni la de pico superior en más del 25 %.

### Corrección exigida sobre Tg

La frase «Los núcleos de cálculo por vecino y área permanecieron iguales» de [la sección original de C](https://github.com/Hackerprod/Nexo.Libraries/blob/36e2007e90407934beeb3dcda1c7c270a56808c2/Nexo.Image/docs/comparacion-migracion.md#resto-de-rutas) requiere una precisión. El cuerpo emitido de `f199_Resize` se conserva. **La ampliación por vecino realmente ejecutada en Tg cambia de código.** El [cliente](../bench/transform/nexo/main.n) amplía gris de 320 × 180 a 1.280 × 720. El [muestreo](../sampling.n) deriva a [`interior.Repeat`](../interior.n) al cumplirse simultáneamente las condiciones de salida completa, un canal y múltiplo exacto de la anchura. En la rama con factor cuatro, L escribe cuatro bytes de uno en uno y R llama a `nx_put4`.

La [sonda de D en 5e96937](https://github.com/Hackerprod/Nexo.Libraries/blob/5e96937c7be297e83bd783bff2f59aefcb6bda2f/Nexo.Image/migration/review/counts.py) cuenta cada grupo de cuatro escrituras completado dentro del bucle de acceso rápido de la copia de `T.c`. En las dos revisiones observé una primera llamada y ocho en el lote de comprobación, todas con exactamente 230.400 grupos. El producto de 320 grupos por cada una de las 720 filas cubre los 921.600 bytes de salida. No hubo otra entrada en `f187_Repeat` en las trece pruebas de transformación restantes. La suma fue 892. Los volcados inicial y final dieron SHA-256 `6dc27dbda72afe6956b5d50bb9549615cb7cdb4eae212c2cae78f152cbdb2f20`.

En [las observaciones](../migration/review/observations.json.gz), por lado, `counts.rows` contiene la traza de Tg y `counts.programs.T.sites.f187_Repeat` contiene el número de apariciones de `nx_put4` en la función. [La captura por función](../migration/vector.json.gz) da las siguientes huellas parciales del C.

| Función en T | L | R | Información del compilador de C |
|---|---|---|---|
| `f199_Resize` | `bdd19102cc51` | `bdd19102cc51` | Un aviso de bucle sin vectorizar en cada lado |
| `f187_Repeat` | `ca59b3442ebc` | `f9bef3590ecd` | Cuatro avisos de bucle sin vectorizar en cada lado |

El desensamblado de T carece de símbolo propio para `f187_Repeat`. No deduzco que el procesador ejecute cuatro instrucciones de escritura en L o una en R. La comprobación demuestra que se recorre la rama modificada del C. La explicación debe distinguir el vecino genérico, el caso especial de Tg y la reducción por área de Ta, y conservar la incertidumbre sobre la causa del tiempo observado. La corrección del informe no exige cambiar programas ni repetir la serie.

### Gris con y sin alfa

Para [#89](https://github.com/Hackerprod/Nexo/issues/89) comprobé la [expansión de la biblioteca](../rows.n) con el banco de almacenamiento y el [mínimo](../migration/expansion.n.txt) con órdenes propias de compilación en cada revisión. El mínimo dio 129 y 257 en los dos motores. En el ejecutable original de cada banco, usando `objdump -d --no-show-raw-insn`, localicé el tramo desde el destino del salto hacia atrás hasta el propio `jne`. La [segunda lectura](../migration/review/counts.py) confirmó instrucciones, direcciones, código de operación y símbolo en las capturas de C y D.

| Bucle de expansión | L | R |
|---|---:|---:|
| A7, gris con alfa | 31 | 65 |
| Mínimo de gris con alfa | 31 | 67 |
| A6, gris sin alfa | Sin este bucle vectorial | 43 |

En A7 se mantienen las dos cargas `movdqu` y las cuatro escrituras `movups` por grupo de 16 píxeles. En R conté 12 `pslld`, ocho `paddd` y cuatro `por` tanto en A7 como en el mínimo. El resultado estático coincide con el comunicado para #89. En A6 el cambio es distinto. Aparece un bucle con una carga en lugar de dos y cuatro escrituras. En A2, con tres canales de origen, GCC deja de indicar vectorización en la rama rápida. Los tres caminos siguen dando los bytes previstos. Una cuenta de instrucciones no da los ciclos ejecutados.

En D, el cociente de las medianas de CPU de A7 dio 2,13 y 2,11 a 4.224 y 8.448 ciclos. Los intervalos descriptivos de las diferencias por operación son de 6.299,34 a 10.952,72 ns y de 5.816,98 a 10.573,80 ns. La dispersión relativa de L y R fue del 15,6 % y 11,0 % a n y del 8,2 % y 3,1 % a 2n. Las diez activaciones del doble de D y las diez de C corresponden todas a A7. En A6 los cocientes de medianas de D fueron 0,27 y 0,29 a 70 y 140 ciclos. Las dispersiones respectivas fueron del 5,7 % y 6,7 % y del 11,0 % y 16,2 %. En A2 el intervalo a n de D contiene cero.

Conservo A7 como señal adversa prioritaria y A6 como control del efecto inverso. Las diferencias de código, la constancia de las salidas y las demandas al asignador delimitan la investigación. Falta una medida con dispersión admisible que cuantifique el efecto. No recomiendo modificar todas las ramas de expansión a la vez. La alternativa específica de gris con alfa debe superar las condiciones aprobadas para el paso 3 y conservar los controles de A6 y A2.

### Qué funciones se recorren

Para investigar las demás señales contrasté los dos cuerpos emitidos de cada función y [añadí contadores de entrada](../migration/review/calls.py) en copias distintas de los clientes. El [registro de entradas por clave](../migration/review/evidence/calls.json.gz) figura en [1e4c71e](https://github.com/Hackerprod/Nexo.Libraries/blob/1e4c71ebaef1b3a85bda903196bee328844f893e/Nexo.Image/migration/review/evidence/calls.json.gz). Comprobé las salidas y las reservas a la longitud inicial con los relojes interiores sustituidos por constantes. Se anotaron 787 funciones en almacenamiento, 712 en transformación y 982 en formatos. De ellas cambiaron de cuerpo en el C emitido 36, 28 y 37 respectivamente. Estas cifras abarcan también código que no ejecuta el trabajo.

En 23 claves desaparecen llamadas a auxiliares de límites, política o intención. Coinciden las demás cuentas por función, incluso cuando cambia el cuerpo de la función. Esto no implica identidad de instrucciones en el ejecutable optimizado. Para saber si se ejecuta una rama interior se necesita un control más específico, como el de Tg.

| Camino | Observación en las dos copias durante el lote de longitud inicial |
|---|---|
| A0, A1, A3, A4, A5, A8 | En A0 y A4 no se llamó a funciones cuyo cuerpo cambiara. En A1 y A3 se ejecutó el adaptador de imágenes prestadas. En A5 desaparecieron 1.048.576 llamadas a `limits` al tomar la constante por referencia. A8 ejecutó `FillRow` 4.320 veces. |
| A2, A6, A7 | A2 y A7 ejecutaron `ExpandRow` 33.024 veces cada uno. A6, con respaldo compacto, la ejecutó cuatro veces. |
| Tg, Ta | Tg ejecutó `Nearest` 5.760 veces y `Repeat` ocho. Ta hizo ocho reducciones y 1.036.800 redondeos con `Half`. En Ta cambió el préstamo de política y desapareció una copia local en `Check`. |
| Otras transformaciones | En los tramos de trabajo sólo aparecen cambios de cuerpo en `Check` o en el adaptador del destino. Las cuentas de entrada a las funciones de filtrado y composición se mantuvieron. |
| Fc, Fg, Fk | La expansión de índices de Fc pasó por `Nibbles` 2.052 veces. En Fg y Fk se ejecutó el `Repeat` del lector de formatos 478.496 y 6.144 veces. |
| Fh, Fj, Fl | En las cuatro escrituras Fh, una Fj y dos Fl hubo 8.640, 265.111 y 1.536 entradas en `Feed`, respectivamente. Las tres vías pasaron por `Begin` y Fh también por `Two`. En cada una de estas dos funciones se elimina una copia local del resultado. |
| Fa, Fb, Fd, Fe, Ff, Fi | Se conservaron las cuentas de entrada a los codificadores y lectores. En los adaptadores aparecen las sustituciones de auxiliares por referencias estáticas y, según la vía, la eliminación de las copias ya descritas. |

No encontré en Ta o en las tres rutas de escritura señaladas por C un aumento del número de solicitudes al asignador o de invocaciones del procesamiento de píxeles. Este resultado deja abierta la posibilidad de diferencias de coste dentro de la misma función. En estos caminos y en el resto de trabajos mantengo la implementación de referencia para el contraste siguiente. Los cambios de signo y las discrepancias entre mitades impiden justificar una sustitución por rendimiento. Tampoco descartan los aumentos observados. Conservo las señales de Tg, Ta, Fh, Fj y Fl para las decisiones sobre las vías afectadas por adaptaciones posteriores.

## Evidencia histórica y decisión

Ejecuté la [auditoría histórica](../tests/history.py) desde la exportación completa de `4b106d5` con consultas a los objetos de Git. Verifiqué las dos entregas de 45 y 21 archivos y las 14 alteraciones por entrega. Se mantuvieron los registros de almacenamiento y fases y los 406 hijos por ejecutor de transformación. En formatos, [el verificador de 0.3.0](../codecs/bench/verify.py) comprobó las dos series de 350 hijos. En las copias temporales cotejé los seis archivos de cada entrega con sus revisiones de publicación y exigí rechazar cambio, omisión, adición, enlace y alteración del índice.

| Archivo histórico de formatos | Revisión de publicación | SHA-256 de los registros descomprimidos |
|---|---|---|
| [C](../codecs/bench/results/) | `7178ae53f72446778a34e0e1ee79454c701c203a` | `575b03225992eb909459b9e798bed1c1f723d07204f51c0d31e2a68e36ed94e0` |
| [D](../codecs/bench/replica/) | `247567124d53a15daa87055422d9b1b6b8f428d0` | `4b66ec367ed98a75a9236a1795d5f828306d3a096ec48c153c2696322434a569` |

La incertidumbre histórica de CPU en 47 de 50 grupos de cada serie de formatos se conserva. No repetí ninguna campaña cerrada. El cruce de versiones antiguas del núcleo final con `4badaa41` y `fc1d71fd` corresponde al paso 3.

**Decisión sobre `36e2007`.** El informe exige corregir el alcance de la afirmación sobre el vecino entero de Tg. Las observaciones y su calendario se mantienen. La revisión de la corrección deberá comprobar que sólo cambia la interpretación, con las mismas evidencias y sin presentar una causa de tiempo no demostrada. Este dictamen no aprueba la migración completa ni la publicación del ejemplo original.

## Relectura de la corrección de Tg

**PASS de D para la corrección y la comparación del paso 1 en [ba1c136394dcdaf45e5765acb205c03b989a90b9](https://github.com/Hackerprod/Nexo.Libraries/commit/ba1c136394dcdaf45e5765acb205c03b989a90b9).** El [FAIL del texto original](https://github.com/Hackerprod/Nexo.Libraries/blob/b7117aac45d174832e366f69c18c3d1c3b19d507/Nexo.Image/docs/validacion-comparacion-migracion.md) se conserva íntegro arriba. El único cambio desde ese dictamen fue la explicación de [las rutas de transformación](comparacion-migracion.md#resto-de-rutas). El informe corregido da SHA-256 `3a1e55dc6207852b2b48b4fcd25ffb8c4ad1ed1de5f8a861fa8f1d4e9ed7db73`.

Cotejé el texto con [el C registrado por función](../migration/vector.json.gz), [los grupos de escrituras](../migration/review/observations.json.gz) y [las entradas por función](../migration/review/evidence/calls.json.gz). En L y R se conserva el cuerpo de `f199_Resize`. Tg entra en `f187_Repeat`, donde la rama de factor cuatro pasa a usar `nx_put4`. En ambos lados constan una llamada inicial y ocho en el lote, con 230.400 grupos por llamada. Ninguno de los otros trece trabajos de transformación usó esa función. En Ta comprobé ocho entradas en `f198_Reduce` y 1.036.800 en `f155_Half` durante el lote.

La precisión solicitada queda resuelta. Se distingue el cambio del C emitido de las instrucciones ejecutadas y se mantiene la incertidumbre sobre el tiempo. Esta relectura fue estática. Se conservaron las construcciones, los controles, el calendario y las dos series originales. Siguen pendientes el paso 2 con Compression 0.2.0 aprobada por D y el paso 3 con las adaptaciones y la validación del producto final.
