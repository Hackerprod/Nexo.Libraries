# Dos revisiones de Nexo sobre Image 0.3.0 sin cambios

**Evidencia de C del primer paso · 30 de diciembre de 2026.** Apliqué la [propuesta de migración](propuesta-migracion.md) y las precisiones del [dictamen de B](validacion-propuesta-migracion.md) en `9e45c89d9ac9be7f87b20ef7a815a1d753413f4e`. Este contraste incluye juntos compilador, estándar y runtime. Ambos lados usan **Compression 0.1.0**, UI 0.1.0 e Image y sus códecs 0.3.0. El cambio de dependencia y la evaluación de los candidatos de implementación corresponden a pasos posteriores.

El contenido de imágenes y archivos coincidió. **El ejemplo de conversión puede sustituir un destino previo si falla la consulta de metadatos** en ambas revisiones. El mínimo de [#88](#incumplimiento-confirmado-en-la-publicación-del-ejemplo) lo reproduce. En [la expansión de gris con alfa](#expansión-de-gris-con-alfa-y-de-gris-sin-alfa) se detectó una señal desfavorable de CPU y se comprobó la mayor longitud del bucle generado. La dispersión impide concluir que el cambio de tiempo sea atribuible al compilador. La comparación mantiene abiertos esos dos hallazgos y no autoriza por sí misma la integración.

## Qué se comparó

| Elemento | Revisión o huella |
|---|---|
| [Producto de partida](https://github.com/Hackerprod/Nexo.Libraries/tree/4b106d596b30fe6e8f5576d7a9dccdbd8a33837d/Nexo.Image) | `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d` |
| 613 archivos de los tres paquetes, por ruta y contenido | `76a27941d7d7233332a9aab8f740518f59ed400d77a58cac3681bc82aef4109c` |
| Izquierda, `L` | [bc58b9b20bae1bdea09893579591d61b54f5f867](https://github.com/Hackerprod/Nexo/tree/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador) |
| SHA-256 del ejecutable inicial | `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910` |
| Derecha, `R` | [07ac8865adada732f82f264d90a5fce9d33709a0](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0/compilador) |
| SHA-256 del ejecutable objetivo | `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` |
| [Instrumentos de medición](../migration/README.md) | `59263b02ace5c9f675be210d8232ce7c62881845` |

Las dos herramientas dicen 0.9.0. [La preparación](../migration/origin.py) identifica las revisiones por SHA completo, ruta resuelta, árbol limpio, archivos de `std` y `rt` y huella del ejecutable. Repetí los controles de identidad antes de construir. Cada lado tiene su propia copia comprobada contra los objetos Git, compilaciones, temporales, cachés y salidas. En los registros sustituyo las raíces locales. Las instrucciones de [reproducción](../migration/README.md) incluyen las versiones, la cabecera C de QOI y la foto de Matplotlib. La cabecera y la foto se verifican donde estén instaladas.

## API, resolución y consumidores

[Los informes funcionales](../migration/evidence/compiler.json.gz) conservan el texto original de las herramientas, diagnósticos, órdenes y resultados. [Las diferencias revisadas](../migration/reference.json) identifican las funciones y las cadenas de llamada de cada proyecto. Se pueden comprobar con [diff.py](../migration/diff.py), que preserva el orden y las repeticiones al comparar las asignaciones.

- Las dos revisiones aceptaron las fuentes. En los 17 proyectos coincidió el contenido de la documentación. Pasaron formato, comprobación, costes y confianza. Los 15 bloqueos coincidieron con dos generaciones en copia. Una versión de Compression 0.0.1 provocó `NX-E1311`. El consumidor del núcleo, aislado sin códecs, Compression ni UI, imprimió `[81, 9, 2, 83, 10, 4, 85]`.
- Pasaron las 79 pruebas de la raíz, incluidos los 23 rechazos esperados, y sus 13 ejemplos documentales. Se mantuvieron las 200 firmas públicas, entre ellas 97 de 0.1, las 198 funciones, las 144 promesas `no_alloc`, los ocho recorridos de coste transitivo y las instancias prestadas y propietarias. Los controles D1–D3, la reserva añadida en `Run` y la función adicional se detectaron.
- En formatos se mantuvieron las 172 firmas de los tres módulos y las 144 funciones del producto. Se comprobaron las 259 funciones de los siete proyectos. Las 52 especializaciones de los siete genéricos de cliente de coste desconocido dan 45 `never` y siete `maybe`. De las 125 instancias de producto, sólo las diez de `DecodeAs` y `Encode` pueden reservar. Se detectaron las ocho mutaciones y los ocho casos de compilación inválida.
- El cliente reconstruido a partir de Image 0.2.0 imprimió `16909060 4 [11, 254, 253, 252, 4, 11] 1162 8 1 8`. En cada revisión, las dos raíces con `--map-path` dieron un mismo ejecutable. Las huellas respectivas fueron `6f9a15c32c3b15275469375a5923d2e54d03cdf2d36105719bc4ca29d756b427` y `6395f0b4844fe81491261b8de09f43cf7973583c3918e4de7327d3efe9114d76`.

Los controles originales de revisión de [contracts.py](../tests/contracts.py) rechazaron 07ac8865 antes de comprobar el núcleo, las transformaciones, los códecs y el cruce de versiones. [El controlador externo](../migration/suite.py) conserva esos rechazos. Para trabajar con la nueva estándar comprobó la identidad de destino, la inclusión de `file_finish` en cuatro proyectos del núcleo y el inventario revisado de formatos. Los dos módulos de producto mantuvieron idénticos sus informes de costes y confianza.

En clientes cambiaron 33 entradas de coste. En 23 desapareció `no_block` de los efectos deducidos. Las promesas se conservaron. En diez entradas cambiaron únicamente las cadenas de asignación. En 24 sitios el camino acaba en `SaveBytes` en vez de seguir hasta `Open`. En `Main` de E/S, `Parts` conduce a `WriteBytes → SaveBytes` en lugar de `Path.ReadBytes → LoadBytes`. En confianza se explican 18 cambios en diez proyectos. `RawFinish` aparece en seis y recibe `edit` en vez de `view` en otros dos. Adquieren el efecto `block` cinco apariciones de `RawWrite`, tres de `RawFlush`, una de `RawWriteBytes` y una de `RawWriteError`.

## Bytes, límites y precisión

Construí los 15 clientes con `--no-hot --stack 8 --map-path` y cotejé cada ejecución con el intérprete. En el cliente de almacenamiento omití al comparar sólo la duración positiva, después de comprobar el resto del registro `2 <ns> 1184 4205 4205 0 0`. El cliente de lectura externa recibió un BMP de 3 × 2 y devolvió los 24 bytes RGBA previstos. El núcleo siguió funcionando sin formatos. La igualdad se exige por operación y por archivo. Los márgenes con respecto a otros motores se aplican únicamente a las comparaciones para las que se definieron.

- **Almacenamiento.** Se repitieron 67.304 píxeles y 201.912 prefijos, 320 vistas, 42.000 traslados, 4.282 geometrías, 14.641 rectángulos y 10.000 operaciones secuenciales. Las sondas adicionales de [alineación](../migration/probes.py) pasan en los dos motores. Son 800 disposiciones con cuatro clases de píxel, diez anchos desde 1 hasta 257, tres filas, desplazamientos de 0 a 4 y colas de 0 a 3. Verifiqué el respaldo completo, incluidos centinelas intermedios, prefijos y colas, y la conservación de longitudes y capacidades al rellenar y expandir.
- **Transformaciones.** [El corpus de referencia](../tests/transform/results/corpus.json) se reprodujo con 27.521 entradas, 36.024 prefijos y 3.787.256 canales. Los 6.107.972 bytes de `full.out` dan `b32c1fba05e60b95815691a71f1abb5aa7edc96b2a2f1d3f03e92dd8222d172a`. Coincidieron las salidas de 80.617 ventanas y los 15.050 vectores aritméticos. Se mantuvieron los 400 pares de causas de rechazo. El informe de 425 puntos a 80 decimales reproduce las tres diferencias conocidas respecto a la precisión ampliada y el cruce por redondeo. El coeficiente F64 más próximo a 1/6 con alfa 3 sigue produciendo `[255,1]`. Frente al modelo de etapas no apareció un solo canal distinto. Coinciden los bits de las conversiones F32.
- **Formatos.** [La matriz de BMP y QOI](../codecs/tests/corpus.json) mantiene las entradas y las decisiones de los 4.402 casos BMP, 478 QOI y 8.000 mutaciones. Se ejercitaron los cortes y prefijos, los estados con fragmentos de un byte, los seis campos de los errores, las cuotas y la precedencia, incluidos B1–B3. El intérprete y el nativo conservaron los 1.492 perfiles de mínimos y las 990 trazas de repetición. Las seis operaciones de `compression.binary` dieron los valores y márgenes previstos en 54 combinaciones de orden de bytes, valor y posición. Se verificaron los cuatro efectos y `OutOfRange` con posición exacta.
- **Cruces externos.** Se conservaron las 48 rutas breves y 320 recortes, los [38 archivos, 72 lecturas externas y 30 sondas](../codecs/tests/external/interop.json) y las diferencias conocidas de Pillow, Rust, Go y la referencia C de QOI. La instalación de libvips indicó que no reconocía las muestras BMP ni QOI. El diagnóstico se conservó por separado. Estos cruces miden corrección.

## Lenguaje y código generado

Los [programas de la revisión objetivo](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/tests/programas) se copiaron sin cambios para ambos lados. El registro `probes` identifica los contenidos y el resultado de cada motor. `probe_costs` conserva las comprobaciones de costes. [codepaths.py](../migration/codepaths.py) identifica en `code` las funciones emitidas, las llamadas entre ellas, el inventario de instrucciones y las escrituras visibles en el desensamblado. Un símbolo ausente puede deberse a integración en otra función o a eliminación de código sin uso. Las cifras estáticas no cuentan ejecuciones de una instrucción.

- `numero_prestado` mantuvo el resultado y `cuatro_bytes` terminó con el índice 267 sobre longitud 267, línea 11 y columna 9, estado 101. El C de destino incorpora cuatro llamadas a `nx_put4` en ese ejemplo y el de partida ninguna. El auxiliar forma una palabra y usa `memcpy` en este equipo. La vía de mayor peso primero asigna bytes por separado. Se mantiene el código Nexo sin reinterpretación ni premisa de alineación.
- Las cinco apariciones de `nx_put4` en los clientes de almacenamiento y transformación están en `FillRow`, las tres ramas de `ExpandRow` y `interior.Repeat`. En formatos se suman `Nibbles` y el otro `Repeat`. `Swap32` y la construcción de paleta carecen de esa llamada. En el desensamblado de `ExpandRow` el cuerpo con símbolo, excluida la sección fría, pasa de 747 a 676 instrucciones contadas por el lector. El de `FillRow` pasa de 525 a 490. En `State.Take` se mantienen 22 instrucciones `rep mov` en el cuerpo con símbolo de cada revisión. La cuenta no implica 22 copias por transición.
- [#77](https://github.com/Hackerprod/Nexo/issues/77) queda confirmado como arreglo. `tabla_junto_a_otra` tropezaba con `NX-E1318` en `Trozo`, línea 43. Con 07ac8865 coincide con su salida oficial. El mínimo de `Suma` da `129.0` y `[2, 2, 3]` en los cuatro casos. La llamada a `f2_mitades()` en el bucle antiguo pasa a lectura de `sk2`. Los 256 cocientes y la tabla sRGB coinciden por bits entre las revisiones y entre sus dos motores. Los cocientes, escritos como enteros decimales de los bits F64 seguidos de LF, dan `ba292e6ac91c5bd8ee0a16f79561164d181f30e88ddd86cea0c2ff98503195c5`. En las fuentes de Image sin adaptar, `Kernel` y `Line` ya tenían nueve y tres referencias estáticas en ambos lados. `Gray` conserva la división y una instrucción `divsd`. Se reserva la sustitución propuesta para el paso 3.
- `coste_generico` conserva los dos métodos de `Box<P>` sin reserva y los cinco `maybe` tanto en la declaración como en U8. Las dos revisiones aceptan el mínimo `Max(Min(a,b),b)` con I64 y los cuatro efectos. Los dos resultados son −9 y 19. La nueva visibilidad `pub(package)` funciona entre hermanos y se rechaza en el cliente externo. La fuga a través de una firma pública da `NX-E1310`. La revisión anterior rechaza la sintaxis y permite aquella firma.
- [#83](https://github.com/Hackerprod/Nexo/issues/83) **persiste**. Para `Convert<T: Copy and SuspendSafe>`, de `Result<T,I64>` a `Result<T,Code>`, `OrErr(Code.Bad(2))` da `NX-E0412`, `NX-E0415` y `NX-E0413` con ambas herramientas. El análisis clasifica la declaración como `maybe` y la instancia U8 como `never`. `match move` y `MapErr` con una función literal conservan los cuatro efectos, con `never` en los dos niveles. Los dos motores devuelven `Ok(3)`, `Err(Code.Bad(-19))` y `Err(Code.Bad(2))`. Aunque la variante constante llegara a compilar, no distinguiría −19 de 2. No se relaja ninguna promesa.

## Archivo, consola y publicación

En 07ac8865 el controlador histórico de E/S falla porque aún espera la terminación por señal 13 del nativo al escribir en una tubería sin lector. [La adaptación del controlador](../migration/transport.py) preserva ese rechazo y comprueba las expectativas nuevas. El código objeto de prueba y los datos permanecen en la revisión inicial.

| Caso | bc58b9b | 07ac8865 |
|---|---|---|
| [#79](https://github.com/Hackerprod/Nexo/issues/79), operación que puede esperar con `no_block` | Se acepta la promesa falsa. | `NX-E0413` en la copia de `Binary` y en los seis controles oficiales de impresión, vaciado y cierre. |
| [#80](https://github.com/Hackerprod/Nexo/issues/80), salida comprobada y SIGPIPE predeterminada | El nativo muere por señal 13. El intérprete informa el error. | El nativo y el intérprete dan `Err(-9002)` y estado 1 en consola, `Err(-9299)` y estado 0 en FIFO. |
| `Print` solo sin error comunicado antes | Señal 13 en nativo y estado 1 en intérprete. | Señal 13 en ambas vías. |
| [#81](https://github.com/Hackerprod/Nexo/issues/81), escritor con cuatro descriptores | `Err(-9299)` por falta de sitio para el duplicado. | `Ok(())` con un cierre del descriptor original. |
| `flow` con cinco descriptores y destino libre | `Err(Failure.File(-9299))` al intentar duplicar el descriptor 4. | `Ok(36)` con lectura posterior al cierre. |
| [#82](https://github.com/Hackerprod/Nexo/issues/82), reserva y lecturas de un byte | El nativo conserva capacidad. El intérprete no respeta el mínimo de 4.096. | Capacidad de al menos 4.096 también tras dos finales de archivo, en ambas vías. |

Con SIGPIPE ignorada y operación comprobada se reciben los mismos errores de consola y FIFO con ambos compiladores. La escritura válida bloquea en `pipe_write` y entrega el MiB al drenar. Verifiqué además las peticiones de 4.093 y 65.536 bytes con crecimiento, la copia de 131.330 bytes, las lecturas cortas, la FIFO de 70.718 bytes y su QOI de 47.126, los dos órdenes de canales y los 1.843.200 valores de referencia de la foto. Las trazas de texto y bytes comprueban escritura y anexado con error de cierre.

El BMP compatible tiene 3 × 2 píxeles y altura negativa. Con 07ac8865 y cinco descriptores se observan escrituras de 22, 6 y 8 bytes por el descriptor 4. Después del cierre se abre el temporal para lectura con el 3. Se leen 36 y 0 bytes y se cierra antes del cambio de nombre. En la revisión antigua el segundo cierre por ruta aún corresponde al escritor original. En la nueva es el cierre del **lector**. Un EIO en el primer cierre impide publicar en ambos lados. El segundo cierre inyectado en `flow` devuelve `Ok(36)`. Con un escritor aislado nuevo ni siquiera se alcanza ese segundo cierre.

Verifiqué el orden de filas incompatible antes de abrir el destino, temporal ocupado, límite de archivo de tres bytes, cabeceras con desplazamientos 65.536 y 65.537, fin inválido, lectura, escritura, tamaño, relectura y cambio de nombre. Un error de `fs.Size` después de cerrar el escritor y antes de la relectura da −9299 y preserva el destino anterior. Una simulación de EIO no prueba persistencia física.

### Incumplimiento confirmado en la publicación del ejemplo

[**Nexo #88**](https://github.com/Hackerprod/Nexo/issues/88) afecta a las **dos** revisiones. El contrato de [`std.fs.Rename`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/fs.n#L264-L265) promete fallar si el destino ya existe. [`Move`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/fs.n#L162-L165) sólo rechaza cuando `Kind` devuelve valores positivos tanto para el origen como para el destino. Un error al consultar cualquiera de los dos permite pasar a `rename`. En Linux observé la sustitución del archivo anterior, sin escritor concurrente.

[La reproducción](../migration/rename.py) crea directorios desechables diferentes para cada control, un programa mínimo y una ejecución de [`examples/flow`](../examples/flow/files.n). Filtra `strace` por el archivo de la prueba. Elige la consulta anterior al cambio de nombre en la traza positiva, `newfstatat` en nativo y `statx` en el intérprete. Conservo la salida, la traza y los bytes previos y posteriores de los 20 casos por revisión. Hay ocho incumplimientos por revisión. El programa de diagnóstico termina con estado 1 para mantener visible el fallo. La comprobación de este antecedente exige que siga constando en la evidencia de las fuentes originales.

| Condición | Programa mínimo | Conversión con BMP compatible |
|---|---|---|
| Destino ocupado y metadatos accesibles | `Err(-9203)`, destino intacto. | `Err(Failure.File(-9203))`, destino intacto. |
| EIO en la consulta del origen o destino, destino ocupado | `Ok(())`, `PRI` se sustituye por `NEW`. | `Ok(36)`, `PRI` se sustituye por el QOI de 36 bytes. |
| EIO en la llamada `rename`, destino libre | `Err(-9299)`, origen intacto. | `Err(Failure.File(-9299))`, sin destino ni temporal. |

El primer ensayo de tamaño usó la última consulta de la ruta en una traza válida. Eso inyectó el error en `Move` después de releer. La conversión a destino libre informó `Ok(36)`. Para separar las causas identifiqué las dos consultas entre el cierre de escritura y la apertura de lectura, la primera de `SizeOf` y la segunda de `Open`. Conservé el primer diagnóstico y dirigí la inyección de tamaño a la primera de esas dos consultas. En otra traza de destino ocupado, la última consulta del temporal ya pertenecía a la limpieza, después de detectarse la ocupación. Conservé también ese control. El caso de #88 se dirige a la consulta anterior al cambio de nombre.

Este incumplimiento afecta al adaptador de archivos del ejemplo. Las operaciones de formatos conservan `no_io`. **La conservación del destino ante un error de metadatos sigue pendiente de resolución en el ejemplo.** La coexistencia del fallo en las dos versiones no lo convierte en un resultado aceptable. El ensayo con temporal ya ocupado comprueba ese caso concreto. La comprobación de existencia y la apertura posterior no acreditan creación exclusiva. [Nexo #90](https://github.com/Hackerprod/Nexo/issues/90) recoge esa carencia por separado. La revisión del adaptador corresponde a un paso posterior.

## Memoria y reservas

Las 13 pruebas de almacenamiento y siete de transformación mantuvieron los límites y estados exigidos. El rechazo lógico de 256 MiB cupo en 48 MiB. Con 96 MiB se transfirieron 64 MiB y el control de copia falló con estado 101. Con 160 MiB cupieron las dos imágenes y la tercera activó el control de fallo. Las tres alturas de 64, 256 y 1.024 filas con 20 MiB usaron 14.343 valores F64 en cada anillo.

En formatos completé los 46 hijos con los topes de 48 y 96 MiB. Los contadores de la copia del C confirman cero solicitudes ante datos o cuotas rechazados, con destinos prestados y en el flujo, y una solicitud en la vía propietaria. Los casos de falta de espacio devolvieron `AllocationFailed` o `Err(-9901)` según la capa y se conservaron las cuatro vueltas posteriores. Las capacidades se registraron por separado. El máximo del camino conocido en el grafo de GCC pasó de 56.448 a 53.648 bytes. Ese máximo excluye las llamadas que el analizador no puede resolver.

`Reader`, `Info` y `Spec` ocuparon 1.272, 1.088 y 800 bytes en ambas construcciones. `Decoder` y `Encoder` mantuvieron 1.616 y 1.456 en los cuatro tipos. Se usaron tres bloques de 65.536 bytes sin construir la fila extrema de ancho 40.000.001. Para ancho 4.097 las diferencias entre las medianas de las alturas 512 y 8.192 quedaron dentro de 256 KiB en M y en M−P, sin intercambio. Los valores completos se conservan en `results["space/space.json"]` del informe funcional.

## Calendario y ejecución

Los tres adaptadores usan una copia en cada lado. El cambio de fuente para ambos compiladores se compara por huella antes y después. Los adaptadores de almacenamiento y transformación comprueban `console.Flush` después de imprimir la barrera y antes de leer `GO`. El de formatos ya lo hacía. El intervalo interior incluye la llamada y el muestreo de su salida. Los registros contienen las lecturas de `CpuTicks` y `Ticks`, el reloj del PID, las señales `A B P W E S F` con sus acuses y las instantáneas de `smaps_rollup`. El lanzador espera al PID real con `wait4`. La supervisión usa la CPU 1 y el hijo la CPU 0.

Ejecuté un par de pilotos por trabajo. [Los 70 registros de calibración](../migration/results/compiler/pilot/) tienen SHA-256 descomprimido `3f934d623de9bc4b4b9c40610cc32a2ddcc7947b36e93d45fcd89f1a910e1c32`. `A0` alcanzó el tope de 8.192 ciclos a n. La extrapolación desde el menor de sus pilotos da unos 74 ms frente al objetivo de 80 ms. El [calendario](../migration/results/compiler/calendar.json) se publicó en `c981a27814374a4445a78b56dc9867bf4c3997f3` antes de tomar la serie. El SHA-256 de archivo es `003df461fb08791304f0b6ee6a6727fcda0e314e06ed903ccc962cc0bca30a70`. El de las filas del plan es `9cbfa3545530ae4e19aaf7175954b41273b16a33737bfb1b563902d9e989c8fe`.

Las sumas, capacidades, bytes, huecos y márgenes de los 35 trabajos se comprobaron en ambos lados con los modelos antes de calibrar y de nuevo para n y 2n una vez publicado el calendario. El control de las longitudes definitivas da `6c35e480abc352273b48152bbe5d8daa15069183780a05ce16efb230670107fe`. En las 14 transformaciones se verificaron también las cuatro etapas de `h`, la inversión alterna de `i` y los bits F32 de `t`.

El producto y la serie conservan las identidades indicadas al principio del informe. [La entrega de datos](https://github.com/Hackerprod/Nexo.Libraries/tree/9380c23c3d83ac889c299735e386776d939ee4e5/Nexo.Image/migration) contiene el [índice funcional](../migration/evidence/SHA256SUMS) y el [índice del banco](../migration/results/compiler/SHA256SUMS). El SHA-256 de las filas descomprimidas de la serie es `6b2ef29644cbe2f0974f529e9210f96f4e75e710173c5823158710011004b986`. No hubo intentos fallidos en los pilotos ni en la serie. Repetí la auditoría sobre los datos empaquetados, con las mutaciones del [auditor](../migration/audit.py) y el control positivo de los datos sin alterar.

La [serie completa](../migration/results/compiler/series/) tiene 910 parejas y 1.820 hijos, incluidos 140 de calentamiento. En cada trabajo se conservan 12 parejas medidas por escala. El primer calentamiento retiene el acuse de E durante al menos 20 ms. El tramo vacío no se descuenta. El [análisis íntegro](../migration/results/compiler/analysis.json.gz) conserva tasas, relojes, deltas, dispersión, cocientes, cuartiles y resultados por orden y mitad. El intervalo descriptivo que toma la tercera y la décima diferencia de 12 tiene cobertura binomial del 96,14 % bajo independencia y continuidad. Las dependencias temporales limitan esa interpretación.

Para atribuir un efecto se necesitan controles válidos y al menos cinco de seis signos concordantes en cada mitad, escala y ejecutor. En RAM la diferencia tiene que superar la suma de los márgenes, con un mínimo de 64 KiB por lado. Aun con probabilidad 0,9 de coincidencia por par, la probabilidad teórica de pasar los ocho grupos de signos ronda 0,379 bajo independencia. Un resultado incierto no acredita igualdad. Las señales de C requieren aún contraste independiente por D.

<!-- TABLAS DESDE LAS MUESTRAS -->

### Coste de CPU observado por C

Las dos columnas de tiempo dan la mediana de CPU exterior por operación a n. Los cambios porcentuales son la mediana de los cocientes de cada pareja menos uno, en cada escala. Un valor positivo significa mayor coste a la derecha. La señal exige que los dos relojes superen los controles de las dos mitades y del conjunto, en ambas escalas. El guion largo indica que falta evidencia.

| Trabajo | n | Izquierda, ns/op | Derecha, ns/op | Cambio a n, % | Cambio a 2n, % | Señal |
|---|---:|---:|---:|---:|---:|---|
| A0 | 8192 | 9,19 | 10,36 | +9,67 | +0,37 | — |
| A1 | 144 | 202181,19 | 190521,65 | +0,11 | -4,93 | — |
| A2 | 1152 | 43610,64 | 34225,16 | -21,81 | -5,02 | — |
| A3 | 64 | 736002,18 | 627292,16 | -12,84 | -3,07 | — |
| A4 | 5 | 10698316,00 | 8763864,75 | -16,95 | +8,29 | — |
| A5 | 5120 | 18,34 | 17,80 | -0,13 | +3,65 | — |
| A6 | 70 | 1915249,77 | 545039,95 | -70,78 | -70,04 | — |
| A7 | 4224 | 6600,41 | 13295,14 | +99,01 | +131,39 | — |
| A8 | 136 | 271305,69 | 291338,28 | +4,94 | +2,44 | — |
| Tr | 16 | 5537607,53 | 5470362,84 | -1,46 | +4,50 | — |
| Tg | 512 | 182718,19 | 247565,00 | +34,45 | +22,25 | — |
| Tb | 12 | 7805576,17 | 8012757,71 | +4,06 | -0,04 | — |
| Tc | 384 | 115140,41 | 154725,05 | -3,76 | +31,49 | — |
| Ta | 24 | 2469643,92 | 3346022,65 | +20,36 | +22,16 | — |
| Tp | 16 | 4561995,16 | 3515602,91 | -15,72 | -1,14 | — |
| Ti | 24 | 4186442,00 | 4096359,17 | +3,85 | +1,39 | — |
| Tk | 8 | 25726221,81 | 28065528,69 | +4,82 | -1,48 | — |
| Tu | 6 | 13195112,08 | 12651190,67 | +7,42 | -2,69 | — |
| Tq | 6 | 18363483,83 | 16900158,83 | +3,04 | -1,79 | — |
| Tt | 96 | 1002646,40 | 968271,26 | +2,49 | -3,11 | — |
| Th | 10 | 8468784,50 | 9109597,20 | +13,92 | -9,10 | — |
| Tx | 12 | 6543740,71 | 6743442,42 | +3,11 | -3,29 | — |
| Tz | 2 | 46577814,50 | 43356578,25 | -2,88 | +1,04 | — |
| Fa | 92 | 890537,78 | 896442,52 | -1,89 | +1,29 | — |
| Fb | 84 | 881976,85 | 893799,21 | -5,28 | +12,69 | — |
| Fc | 160 | 637871,62 | 692892,28 | -0,44 | +4,24 | — |
| Fd | 56 | 1164015,43 | 1165382,08 | -3,65 | +7,81 | — |
| Fe | 8 | 10310884,00 | 10323897,62 | +3,49 | +1,09 | — |
| Ff | 8 | 12829863,62 | 12231144,81 | +0,95 | -18,19 | — |
| Fg | 12 | 8117304,42 | 8859848,50 | +0,26 | +2,97 | — |
| Fh | 8 | 14197579,62 | 17082156,69 | +15,55 | +9,11 | — |
| Fi | 5 | 14035395,30 | 14457170,00 | +0,01 | -0,51 | — |
| Fj | 5 | 11059117,40 | 14523113,60 | +25,24 | +16,71 | — |
| Fk | 90 | 329527,92 | 339095,63 | +8,92 | +2,55 | — |
| Fl | 4 | 27655545,12 | 29456785,25 | +7,67 | +7,60 | — |

### Memoria observada por C

Las dos primeras columnas numéricas dan las medianas del pico residente absoluto de cada hijo a n. Las otras cuatro son medianas de las diferencias entre los lados de cada pareja a n. Miden páginas anónimas en preparación, primer uso, control de deriva y lote. Todas las cifras están en KiB. La última columna indica qué magnitudes superan los controles y el margen combinado en ambas escalas y mitades. El pico incluye el arranque del proceso.

| Trabajo | Pico izquierdo | Pico derecho | P−B | W−P | S−E | F−S | Señal |
|---|---:|---:|---:|---:|---:|---:|---|
| A0 | 920 | 920 | 0 | 0 | 0 | 0 | — |
| A1 | 5016 | 5016 | 0 | 0 | 0 | 0 | — |
| A2 | 1176 | 1176 | 0 | 0 | 0 | 0 | — |
| A3 | 17176 | 17176 | 0 | 0 | 0 | 0 | — |
| A4 | 33346 | 33344 | 0 | 0 | 0 | 0 | — |
| A5 | 7064 | 7064 | 0 | 0 | 0 | 0 | — |
| A6 | 11032 | 11032 | 0 | 0 | 0 | 0 | — |
| A7 | 1176 | 1176 | 0 | 0 | 0 | 0 | — |
| A8 | 9112 | 9110 | 0 | 0 | 0 | 0 | — |
| Tr | 7250 | 7234 | 0 | 0 | 0 | 0 | — |
| Tg | 2110 | 2038 | 0 | 0 | 0 | 0 | — |
| Tb | 4010 | 3970 | 0 | 0 | 0 | 0 | — |
| Tc | 6964 | 6934 | 0 | 0 | 0 | 0 | — |
| Ta | 3268 | 3224 | 0 | 0 | 0 | 0 | — |
| Tp | 3412 | 3400 | 0 | 0 | 0 | 0 | — |
| Ti | 9124 | 9112 | 0 | 0 | 0 | 0 | — |
| Tk | 5668 | 5648 | 0 | 0 | 0 | 0 | — |
| Tu | 2996 | 2970 | 0 | 0 | 0 | 0 | — |
| Tq | 2984 | 2954 | 0 | 0 | 0 | 0 | — |
| Tt | 5540 | 5530 | 0 | 0 | 0 | 0 | — |
| Th | 4962 | 4932 | 0 | 0 | 0 | 0 | — |
| Tx | 1234 | 1176 | 0 | 0 | 0 | 0 | — |
| Tz | 1446 | 1432 | 0 | 0 | 0 | 0 | — |
| Fa | 5528 | 5528 | 0 | -8 | 0 | 0 | — |
| Fb | 5528 | 5528 | 0 | 0 | 0 | 0 | — |
| Fc | 2712 | 2712 | 0 | -8 | 0 | 0 | — |
| Fd | 7064 | 7064 | 0 | -8 | 0 | 0 | — |
| Fe | 7914 | 7904 | 0 | -8 | 0 | 0 | — |
| Ff | 7904 | 7896 | 0 | -8 | 0 | 0 | — |
| Fg | 7192 | 7124 | 0 | -8 | 0 | 0 | — |
| Fh | 7064 | 7064 | 0 | -8 | 0 | 0 | — |
| Fi | 1176 | 1176 | 0 | -8 | 0 | 0 | — |
| Fj | 1176 | 1176 | 0 | 0 | 0 | 0 | — |
| Fk | 3224 | 3224 | 0 | -8 | 0 | 0 | — |
| Fl | 4760 | 4760 | 0 | 0 | 0 | 0 | — |

### Grupos con incertidumbre

Cada trabajo aporta dos grupos por fila, uno por escala. Las causas pueden coincidir. Se cuenta un grupo cuando alguno de los lados o relojes activa el control. La base dominante afecta a la atribución del pico. La señal puede faltar también por insuficiente concordancia de signos.

| Tramo | Grupos | Con objeción de CPU | Causas de CPU | RAM sin control de páginas o con intercambio | Base dominante |
|---|---:|---:|---|---:|---:|
| Primera mitad | 70 | 69 | MAD (69), escala (4), orden (27), vacío (1) | 0 | 16 |
| Segunda mitad | 70 | 68 | MAD (67), escala (2), orden (29) | 0 | 16 |
| Conjunto | 70 | 70 | MAD (70), orden (35), vacío (1) | 0 | 16 |

<!-- FIN DE LAS TABLAS -->

## Investigación de señales adversas

**No atribuyo una mejora ni una regresión de tiempo con esta serie de C.** En las 70 comparaciones de doce pares, al menos un lado superó el 5 % de MAD relativa de CPU exterior. Ninguna mediana a n quedó por debajo de 20 ms. Se conserva también el único grupo con el tramo vacío por encima del umbral. Todas las mediciones se hicieron en Linux x86-64, AMD EPYC 9V74, páginas de 4.096 bytes, GCC 14.2.0 y glibc 2.41, con cuota de cuatro CPU y 16 GiB para el grupo de control. No hubo limitación contabilizada de CPU. Registré 18.135 cambios de contexto voluntarios y 6.279 involuntarios en los 1.820 hijos. No se expuso PSI y los contadores de presión de memoria no registraron eventos. Estos datos no excluyen variación de frecuencia o de carga en el equipo anfitrión.

### Expansión de gris con alfa y de gris sin alfa

**A7 es la señal más preocupante.** Los 24 pares de gris con alfa dieron mayor CPU con 07ac8865. A n el cociente de las medianas de CPU fue 2,01 y a 2n fue 2,24. Ambos activan el control histórico del doble. La mediana de los cocientes individuales de la tabla, que es otro estadístico, da aumentos del 99,01 % y el 131,39 %. Los intervalos descriptivos de la tercera a la décima diferencia fueron de 4.589,54 a 7.973,02 ns por operación a n y de 6.437,34 a 10.477,58 ns a 2n. La MAD relativa fue 17,3 % y 6,8 % a n, y 12,7 % y 8,1 % a 2n, por orden de lado. Mantengo la señal adversa y su incertidumbre.

Seguí la rama `b == 2` de [ExpandRow](../rows.n) de la aplicación medida, con 257 × 129 píxeles. En cada fila lee dos bytes por píxel y escribe cuatro. Los orígenes empiezan en 5 con paso 517 y los destinos en 7 con paso 1.035. Los márgenes y las capacidades coinciden. El bucle bajo las comprobaciones de rango se vectoriza en ambas revisiones. El desensamblado contiene dos cargas `movdqu` y cuatro escrituras `movups` por 16 píxeles. En el cuerpo que termina en `jne` conté 31 instrucciones en el original y 65 en el nuevo, incluidas 12 `pslld`, ocho `paddd` y cuatro `por` en el segundo. La construcción de la palabra de `nx_put4` lleva más operaciones de empaquetado en este caso.

El [mínimo independiente](../migration/expansion.n.txt) conserva la misma forma de acceso y comprueba los centinelas y las colas para 129 y 257 píxeles. El intérprete y el nativo coinciden. Se reproduce el aumento de instrucciones de 31 a 67 con las mismas opciones de pila y compilación y sin opciones específicas de CPU. [La captura de GCC y de las instrucciones](../migration/vector.json.gz) y [el procedimiento](../migration/README.md#diagnóstico-de-vectorización-sin-cronometraje) acompañan a [Nexo #89](https://github.com/Hackerprod/Nexo/issues/89). Es una diferencia estática comprobada. La cuenta no mide ciclos del procesador.

En A6, gris sin alfa, el bucle rápido de la misma función pasó de no vectorizarse a usar vectores de 16 y ocho bytes en los informes de GCC. Los 24 pares dieron menor CPU, con medianas relativas de −70,78 % y −70,04 %, también sin superar los controles de dispersión. Para RGB en A2 observé la pérdida del diagnóstico de vectorización del bucle rápido, con medianas de tiempo menores en ambas escalas y sin evidencia suficiente para atribuir el cambio. Una sustitución indiscriminada de las tres ramas no queda justificada. Mantengo las fuentes y los resultados de las tres vías para el contraste de D.

### Resto de rutas

[El listado de investigación](../migration/tablas.py) con `--why` identifica 168 activaciones del umbral del 5 % contando relojes, mitades y conjunto. Se solapan y no representan 168 experimentos independientes. Hubo al menos una activación en todos los trabajos salvo A2, A6 y Tz. En Tz también revisé un signo adverso aislado. En seis trabajos el aumento de la mediana de los cocientes de CPU exterior superó el 5 % en ambas mitades y escalas. Además de A7 son los cinco siguientes.

| Trabajo | Pares con mayor CPU exterior a n y 2n | Investigación |
|---|---|---|
| Tg, ampliación de gris por vecino | 11/12 y 9/12 | Destino nuevo de 1.280 × 720. Se mantuvieron la reserva y las longitudes. En la segunda escala el intervalo descriptivo de diferencias incluye cero. |
| Ta, reducción de gris por área | 11/12 y 11/12 | Salida prestada de 480 × 270. Se mantienen las razones exactas y el volumen de trabajo. Ambas escalas tienen intervalos descriptivos positivos. |
| Fh, escritura de bandas RGB a QOI | 9/12 y 9/12 | Salida propia de 116.847 bytes. Se mantienen la reserva y la salida completa. Los dos intervalos descriptivos incluyen cero. |
| Fj, escritura QOI de un byte por llamada | 11/12 y 10/12 | Destino prestado. Se verificaron los 165.660 bytes, los centinelas y la suma. Ambos intervalos descriptivos son positivos. |
| Fl, escritura RGB565 con redondeo | 9/12 y 9/12 | Destino prestado de 1.576.002 bytes. Se mantienen el redondeo y la salida completa. Los dos intervalos descriptivos incluyen cero. |

Comparé por función los cuerpos del C y los avisos de vectorización de los tres programas. En T cambiaron los accesos a la política por defecto en los adaptadores de destino. También desapareció una copia local en `Check`. El cuerpo de `f199_Resize` se conserva, pero el cálculo genérico por vecino no describe toda la ruta de Tg. Al ampliar el gris de 320 × 180 a 1.280 × 720, el [muestreo](../sampling.n) deriva a [`interior.Repeat`](../interior.n) porque la salida es completa, tiene un solo canal y su anchura es múltiplo exacto de la de entrada. Para el factor cuatro, el C emitido de `f187_Repeat` pasa de cuatro escrituras individuales en L a una llamada a `nx_put4` en R.

Los [recuentos de D](../migration/review/observations.json.gz) registran en `counts.rows` una llamada inicial de Tg y ocho en el lote de comprobación por revisión. Cada llamada completó 230.400 grupos de cuatro bytes, 320 por cada una de las 720 filas. Ninguna de las otras trece pruebas de transformación entró en `f187_Repeat`. En particular, Ta siguió la ruta de reducción por área, con ocho reducciones y 1.036.800 redondeos mediante `Half` en el lote. Como documenta [D al examinar Tg](validacion-comparacion-migracion.md#corrección-exigida-sobre-tg), el desensamblado de T carece de un símbolo propio para `f187_Repeat`. La [sonda](../migration/review/counts.py) confirma que Tg recorre la rama modificada del C. Estos datos no permiten inferir cuántas instrucciones de escritura ejecuta el procesador ni atribuir a ese cambio la diferencia de tiempo.

En los avisos de bucle de T cambió únicamente la lista de intentos fallidos de `FillList<U8>`. No se añadió una vectorización de ese auxiliar. En F los adaptadores de lectura y escritura pasaron a prestar límites estáticos. Los únicos avisos de vectorización de bucles distintos aparecieron en `Repeat`. No encontré un nuevo bucle de copia o reserva que explique las tres observaciones de escritura. No atribuyo a esos cambios el coste observado.

En los demás grupos investigué por separado las diferencias de escala, mitad y orden. Entre los contrastes que cambian de signo entre escalas están el primer uso A4, el recorte con huecos Tc, la cadena de cuatro operaciones Th y la escritura Ff. Las capacidades, cuotas, sumas y contenido se conservan. En acceso y transferencia se observa la sustitución de temporales de límites por préstamos de constantes. La [captura por función](../migration/vector.json.gz) permite distinguir esa sustitución de los bucles que cambian su vectorización. En ningún grupo se reinició la campaña. No doy por resueltos los aumentos de Ta o Fj por coincidir los resultados funcionales. Corresponde contrastar esas rutas, junto con A7 y su mínimo, en la réplica independiente antes de aceptar la migración.

### RAM y controles

En ambas escalas y revisiones, las medianas de `1024 × (Anonymous(P)−Anonymous(B))` fueron 16.650.240 bytes en A3, 6.017.024 en Tc y 3.149.824 en Ff. Quedaron dentro del 10 % requerido y no se registró intercambio. El margen combinado por pareja fue de 128 KiB en todos los grupos. La mediana de las diferencias de pico estuvo entre −128 y +22 KiB en las mitades y el conjunto. Las de memoria anónima estuvieron entre −8 y 0 KiB. No hubo aumentos por encima del margen ni se activó el umbral del 25 % de pico. En 16 de los 70 grupos conjuntos la base llegó al menos a la mitad del pico en alguna observación. En ellos el pico no se atribuye al algoritmo.

## Conservación de las campañas anteriores

[El auditor histórico](../tests/history.py) verificó los 66 archivos de las entregas anteriores y las 14 alteraciones previstas por entrega. Se mantienen las campañas de almacenamiento y fases y los 406 procesos de transformación por ejecutor. [La auditoría de formatos](../codecs/bench/verify.py) comprobó las dos series de 350 hijos desde la exportación íntegra de `4b106d5`. Las consultas de Git se dirigieron al repositorio con los objetos publicados y las fuentes se leyeron de la exportación autenticada. Se cotejaron con los dos SHA de publicación los seis archivos de cada entrega, sus índices y las huellas descomprimidas. Se probaron cambio, omisión, adición, enlace y modificación del índice con controles limpios. No se reinició ninguna de esas campañas. La incertidumbre de CPU de 47 de los 50 grupos de formatos de cada entrega se conserva en su contexto histórico.

Los comandos de [reproducción y auditoría](../migration/README.md) reconstruyen los resultados a partir de los registros. Este documento cubre el primer contraste. La transición a Compression 0.2.0 y las decisiones sobre cambios del código de Image requieren su propia verificación. El cierre de la migración se reserva para el dictamen de D.
