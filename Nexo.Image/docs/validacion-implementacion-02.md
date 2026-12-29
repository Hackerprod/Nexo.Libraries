# Nexo.Image 0.2.0 · validación independiente de D

**[PASS general de 0.2.0](#dictamen-general-de-020).** El dictamen final incluye la [réplica de 406 procesos](../bench/transform/replica/) y los resultados que se sostienen en las dos series. Las anotaciones de cada corte reflejan el estado de la revisión en ese momento.

**PASS funcional del primer corte de C, `04076a2f8702f7ecdd0e63fd2e3c9bab77e3662f`, 29 de diciembre de 2026.** La aprobación general queda pendiente del producto e instrumentos definitivos, la auditoría de publicación y la réplica de los 406 hijos del [§7](propuesta-02.md#7-banco-de-cpu-y-ram-de-020). Los resultados de este apartado corresponden exclusivamente al primer corte.

## Método y alcance del primer corte

Partí de dos exportaciones nuevas de Git, una del corte indicado y otra de `05bb3698cb5275b26b578b223573c4d8287f38d5`. En cada una extraje `Nexo.Image` y `Nexo.UI`. Fijé la [propuesta](propuesta-02.md) por su SHA-256 `0e760cd63ffe2c3a63186ae11a6b3d357248f542d07b740d5d30990d46549149` y apliqué el [cierre numérico de B](validacion-propuesta-02.md#b1-cerrado--pesos-racionales-y-cobertura-cero). El compilador principal fue Nexo 0.9.0 `4badaa41d921902731fe644de9a8f8d27aefe680` en Linux x86-64. Usé Python 3.12.14, NumPy 2.3.5 y mpmath 1.3.0 para calcular referencias. Los programas de prueba, vectores y manifiesto de recetas de D se prepararon fuera de las exportaciones.

El consumidor propio en Nexo lee los datos que genera D y ejecuta cada prefijo, incluida la receta vacía. Compara por fila las llamadas de un paso, `Run`, `RunInto` y `Transform`. Prueba también `ApplyLocal` cuando procede y exige `NeedsOutput` en los demás pasos válidos. La salida prestada lleva prefijo 5, salto de la fila activa más 13 y sufijo 7, con centinela 173. El consumidor contrasta todos sus márgenes, la capacidad y los respaldos originales de la fuente y las capas. El oráculo propio recibe los bytes del prefijo inmediatamente anterior y contrasta la salida nueva, sin sumar tolerancias. En cada prefijo vuelve a calcular dimensiones, máximos por paridad, valores F64, bytes auxiliares, bytes vivos y trabajo. Para comprobar el cobro de cada referencia entrega dos veces la misma capa.

| Grupo | Casos | Prefijos | Bytes activos comparados |
|---|---:|---:|---:|
| Regresiones de color, alfa, orientación y orden | 24 | 53 | 1.113 |
| Escalas de 1 a 16 por eje, formato y muestreador | 10.240 | 20.480 | 435.200 |
| Orientaciones, composiciones, recortes y dobles inversiones | 2.668 | 7.580 | 826.940 |
| Escalas 2D, seis patrones y cinco muestreadores | 1.320 | 2.640 | 10.547.400 |
| Giros con dos lienzos, dos interpolaciones y tres bordes | 4.560 | 9.120 | 175.920 |
| Composición, incluidos los 16 cruces de formato | 1.734 | 3.468 | 3.353.088 |
| Filtros, niveles y curva | 5.584 | 11.560 | 447.552 |
| 1.024 recetas, tres disposiciones por receta | 3.072 | 15.339 | 1.090.734 |
| Editor a escala completa | 1 | 6 | 4.870.400 |
| **Total** | **29.203** | **70.246** | **21.748.347** |

**Cero diferencias de bytes entre estas salidas y el oráculo de D.** La secuencia de `Random(20731)` contiene 4.089 pasos. Su codificación del §6 dio SHA-256 `f2256df73d90563ce05c7a1fb5aa23f4bd45832c2ba3215f73bbc2696fbebb42`. Para reproducir la huella de píxeles, recorrer las recetas de 0 a 1.023 y dentro de cada una las tres disposiciones en orden compacto, desplazado y subvista anidada. Concatenar los bytes activos por filas de los prefijos de 0 al número de pasos, sin encabezados. Obtuve `1d3a7f2221474339d58fea1aa0b49ee6d3e82562f5b599ea96f84d64025546e4`. El desplazado usa el relleno del trabajo c en fuente y capa. El anidado conserva un marco de dos píxeles, desplazamiento de padre 5, paso impar y último renglón sin relleno. Los 320 recortes anteriores con `Crop` recuperaron los 21.560 bytes y la huella `43e78a11d9c727e5d7caba0250deb032441dcc4aad22afb548bc8b7c95486a42`.

### Oráculos de geometría, color y cobertura

- Obtuve el centro como media de los extremos racionales de la celda y calculé las áreas por intersecciones con cada celda unidad. Para el giro trasladé los centros con fracciones de medio píxel y apliqué la matriz inversa discreta. El divisor de bilineal puede llegar a 2⁶². Usé enteros de precisión arbitraria y el criterio resto mayor o igual que su complemento.
- Para composición calculé la contribución de la fuente con la opacidad y la del fondo con la cobertura restante. Las 393.216 parejas y opacidades de la propuesta recuperaron las seis huellas del [dictamen de B](validacion-propuesta-02.md#vectores-independientes). Probé además posiciones negativas, intersecciones parciales, extremos de I64 y ambos espacios. La media del rojo oculto y el azul opaco fue `[0,0,255,128]`. Las medias de negro y blanco dieron 128 y 188. El rojo del trabajo b en (1,1) dio 25. Para YA de 2 a 5 columnas el píxel 3 dio `[255,1]` con alfa inicial 5 y `[0,0]` con 4, en ambos espacios.
- Para Catmull–Rom y Lanczos3 calculé los pesos de los índices antes de extenderlos. Para el gaussiano calculé todas las filas horizontales, luego las verticales, con sumas F64 en orden creciente. La referencia de convolución recorre la matriz y desplaza la muestra en sentido inverso. Un ejecutable Nexo sin dependencia de imagen proporcionó 1.860 valores escalares de `std.math` para el modelo F64. Los controles que mezclaron canales rectos, invirtieron la matriz, usaron bordes del padre, omitieron la última fila impar o redondearon entre pasadas modificaron respectivamente 2, 21, 32, 5 y 4 canales. En este último control hizo falta un impulso de 254 en el centro de 5 × 5 con radio 1 y sigma 1. Con impulso de 255 el error resultaba invisible.
- En 1.049 puntos adicionales a 80 decimales apareció un cruce intencionado de umbral. Para YA `[255,1]` de 1 × 1 con `Clamp` y `Convolve3` con coeficientes `[0.5,−2⁻⁵⁶,0,0,0,0,0,0,0]`, la cobertura en unidades de byte es `0.49999999999999998612221219218554324470460414886474609375`. La referencia de alta precisión da `[0,0]`. En F64 vale 0,5 y corresponde `[255,1]` por la rama vinculante del §6. Coincidieron el oráculo F64, el intérprete y el binario. En los otros 1.048 puntos coincidieron ambas precisiones.

### Ventanas y aritmética límite

Para las funciones privadas usé una copia aislada del paquete con puntos de entrada de prueba añadidos al final de la raíz. Repartí cada destino pequeño en anchos 1, 3 y resto, y alturas 2, 1 y grupos de hasta 4. En **234.891 ventanas de 41.016 pasos** comprobé que sólo cambiase el rectángulo solicitado y que sus píxeles coincidieran con la ejecución completa. El modelo por coordenadas verificó la contención de las lecturas de origen y la región de capa, incluidos los retornos de `Mirror`. Los dos órdenes de recorte y gaussiano difirieron como se esperaba.

| Grados en los 19 vectores de giro | C | S |
|---|---:|---:|
| 0, −0, ±5e−324 | 1073741824 | 0 |
| 90, 450, −197912092999590, 90.000000000001 | 0 | 1073741824 |
| 180 | −1073741824 | 0 |
| 270, −90 | 0 | −1073741824 |
| 45 | 759250125 | 759250125 |
| −30 | 929887697 | −536870912 |
| 17, 197912092999697 | 1026824413 | 313931728 |
| 89.999999 | 19 | 1073741824 |
| 90.000001 | −19 | 1073741824 |
| Mayor F64 finito | −661061475 | 846120104 |
| Menor F64 finito | −661061475 | −846120104 |

Tomé las cuatro esquinas de 3 × 2, 4 × 3, 1 × Q, Q × Q y (Q−3) × (Q−7), con Q = 2³⁰. Verifiqué los 380 mapas de giro, 126 mapas de escala y 3.096 consultas de vecindad con distancias de −64 a 64 y longitudes hasta I64.Max. Conservé el color oculto cuando la matriz Q30 corresponde a una permutación exacta del lienzo. Esto incluye los subnormales del cuadro y el cuarto de vuelta cuantizado en lienzo expandido.

El acumulador ancho coincidió con las fracciones independientes en **14.186 casos**, incluidos los 10.000 de `Random(20732)` con SHA-256 de salida `cefe36434905870468489b2e70958ad249f077e30233c384f5fb9410bf36085f`. Los otros 4.186 cubren acarreos, mitades y vecinos para divisores 1, 2, 3, 10, 16, 70.921.738.076.545 y sus dos vecinos, 2⁶²−1 y 2⁶². También confronté la ruta corta con la ancha en los 7.671 casos admisibles. Usé sólo cuatro muestras YA por caso. Para los tamaños extremos comprobé `Tight`, `Strided` y `Estimate`, incluidos el paso y final exclusivo máximos, área, trabajo, auxiliar y total vivo desbordados.

### Efectos, presupuestos y errores

- El editor con una sola capa RGBA de 32 × 32 sobre foto de 500 × 680 dio los máximos 1.360.000 y 1.228.800 bytes, 6.405 valores F64, 2.640.040 bytes auxiliares, 4.311.336 vivos y 2.343.200 contribuciones. El destino de paso 1.283 requirió 4.312.053 bytes vivos. Los cinco topes exactos admitieron la ejecución y al reducir por separado cada uno se rechazó sin tocar el destino.
- Comprobé 82 errores de paso, sus 6.724 pares ordenados y otras 256 parejas de fallos de admisión y destino. Incluí los nueve topes negativos, NaN, infinitos, bordes de parámetros, errores de último paso tras ediciones locales y la precedencia del respaldo corto. Comparé los datos y capacidades del dueño, del destino y de las tres listas de trabajo, incluidas las previamente usadas. Para la ruta directa el dueño con capacidad sobrante la conservó. En la receta mixta se aplicó el presupuesto completo. Cada una de las tres listas se probó insuficiente por separado.
- En `ChannelsInto`, `ChannelOrder.Hwc` y `ChannelOrder.Chw` dieron **60.928 valores F32 idénticos bit a bit** a vistas NumPy con paso, transposición, operación afín F64 y una sola conversión a F32. Probé escalas negativas, cero con signo, subnormales, extremos, medias no finitas y longitudes desplazadas en uno. La longitud incorrecta da `Image(LengthMismatch)` con índice −1 y `InvalidNormalization` da índice 0. Se mantuvieron los centinelas. Las conversiones de gris y gris con alfa coincidieron sobre el mismo corpus. Comprobé los campos `Policy.Space` y `Policy.Limits` desde otro paquete.
- Diez programas externos rechazaron alias y retención de capa con `NX-E1105`, mezcla de tipos con `NX-E0102` y acceso a campos o módulos privados con `NX-E1308`. Un quinto tipo conforme a `Pixel8`, con campos en orden alfa, azul, verde y rojo y empaquetado RGBA, pasó lectura, cambio de tamaño, composición entre formatos, inversión y exportación.
- El informe de costes del paquete contiene 192 funciones. Para los cinco tipos concretos el consumidor que llama a `AsLayer`, `Estimate`, `RunInto`, `ApplyLocal` y `ChannelsInto` dio `allocates=never`, `certainty=verified` y las cuatro promesas. Inspeccioné también el C emitido. El recorrido desde las doce instancias de `Estimate`, `RunInto` y `ApplyLocal` de los cuatro formatos alcanzó 146 funciones generadas sin llamadas de reserva o clonación de listas. En el producto, `--trust --json` sólo mostró las primitivas estándar de listas y capacidad, bits F64 y operaciones U64. La tabla de transferencia se construye en compilación. El paquete sólo usa Nexo, sin FFI, módulos de confianza propios ni dependencias de producción.

Usé `--no-hot --stack 8`, `MALLOC_ARENA_MAX=1` y procesos de tres segundos bajo `RLIMIT_AS`. Los máximos de RSS son lecturas absolutas de `wait4`. Estos controles comprueban almacenamiento y rechazo. La comparación de rendimiento corresponde a la campaña posterior.

| Prueba | Espacio de direcciones, MiB | RSS máximo, KiB | Estado |
|---|---:|---:|---:|
| Rechazar salida de 256 MiB por total vivo y trabajo | 48 | 920 | 0 |
| Anillo RGBA, ancho 512 y alto 64 | 48 | 1.172 | 0 |
| Mismo anillo, alto 256 | 48 | 1.940 | 0 |
| Mismo anillo, alto 1.024 | 24 | 5.016 | 0 |
| Control de páginas de dos listas de 64 MiB | 160 | 131.992 | 0 |
| Las dos listas con `RunInto`, identidad y receta vacía | 160 | 131.992 | 0 |
| Tercera copia deliberada | 160 | 131.988 | 101 esperado |

Las tres alturas dieron 14.343 valores F64 con radio 3. Ambos respaldos de copia conservaron longitud y capacidad 67.108.864. La suma final de cada uno fue 6.241.124.352.

### Integración y archivo en este corte

Comparé `nexo doc --json` por ruta cualificada y clase de declaración, ignorando comentarios y ubicación. Se conservaron los 97 elementos de la API anterior entre los 200 actuales, incluidas las restricciones, los modos, los préstamos y los efectos. Pasaron `check`, costes, confianza, formato, 44 pruebas y dos documentales. Los seis consumidores de 0.1.0 y el nuevo de transformaciones validaron su bloqueo. La huella de `image` del primer corte fue `6aa9e188c50394f19397f52523dac89b312afad45412e2943d8cff6fce2857bf`. La de `ui` no cambió.

Ejecuté los ejemplos de icono, atlas, servidor, editor y tensor en el intérprete y el programa compilado con `all`. Los dos compiladores adicionales `fc1d71fd9028b034fa278e92670b1e399c59214f` y `8da86c12cf7981355d0cc8b48929fd4d05c3fa04` también pasaron los ejemplos y los 24 mínimos en ambas vías. En optimizado ambos reprodujeron las 5.584 pruebas de filtros y las 3.072 ejecuciones de recetas con los mismos bytes y costes del compilador principal, incluidas las lecturas de la tabla sRGB.

La exportación del primer corte aún incluía las condiciones de versión y confianza de 0.1.0 en el verificador antiguo. Por ello comprobé por separado el manifiesto, los costes y la confianza actuales y ejecuté los vectores funcionales previos con sus propias verificaciones. Pasaron los seis consumidores en intérprete y compilado, 4.282 geometrías, 14.641 rectángulos, 67.304 píxeles, 201.912 prefijos, 42.000 traslados, 320 recortes, 10.000 operaciones de secuencia y los controles de almacenamiento, incluida la duplicación que debe fallar. Queda por revisar la entrada de verificación integrada de C al cerrar la entrega.

En la exportación histórica ejecuté `python -B bench/audit.py` y `python -B bench/fases/verify.py`. Se verificaron 3.960 rutas funcionales, los perfiles archivados de 3.870 y 20.460 procesos, seis de aplicaciones y 252 por fases. Las huellas de ambos índices coinciden con el [§8](propuesta-02.md#8-integración-y-decisión-de-entrega). Comparé además todos los nombres y SHA-256 de los directorios originales con sus homólogos de este corte, 35 y 10 archivos respectivamente. No hubo altas, bajas ni cambios. La auditoría conservó los tiempos históricos.

## Revisión de los verificadores de C

Extraje por separado `8016a0f477af161a12b45119341669a56d0859b3` y `07fc29dce6be2a7a627bc1d7f1ecb74efdc283e1`. El producto y su huella se mantuvieron iguales al primer corte. Revisé la sensibilidad de [compare.py](../tests/transform/compare.py) y [contracts.py](../tests/contracts.py) alterando una sola condición cada vez en copias temporales.

### 8016a0f · FAIL de los verificadores

| Hallazgo | Reproducción mínima | Resultado indebido |
|---|---|---|
| D1. Tolerancia en copias y cobertura cero | Cambiar el primer canal de 15 a 16 en Y de 1 × 1 con `Resize(1,1,Lanczos3)` codificado. Repetir en YA `[15,0]` con giro lineal de 90° en Expand, bilineal y Clamp, y con `Sharpen(1,1,0,Mirror)` lineal. Para YA `[(255,0),(0,0)]` reducido por área lineal a 1 × 1, entregar `[1,0]` en lugar de `[0,0]`. | `compare` admitió los cuatro cambios. Sí rechazó un vecino distinto, un cambio de alfa y el cambio de color en área codificada. |
| D2. Reserva en un atajo | En `View.Apply` insertar `let _copy = core.FillList(U8(0), self.layout.ByteLen());` justo antes de delegar en `Run`. | `inspect_one` admitió el paquete aunque el informe registraba `grow_list` por `FillList<U8>` y `List<U8>.Reserve`. El mismo cambio en `Run` y un auxiliar nuevo sí fallaban. |
| D3. Pérdida de declaraciones | Quitar sólo `PartialEq` de `@derive(Format, PartialEq)` en `Rgb8`. | El cambio compilaba y el control de firmas lo admitió. Las cuatro implementaciones de `Pixel8` compartían clave con sus tipos y el diccionario conservaba sólo 93 entradas de las 97 anteriores. Cambiar la firma de `Width` sí fallaba. |

### 07fc29dc · correcciones comprobadas

Repetí los seis cambios anteriores. Se rechazaron los seis y los controles válidos siguieron pasando. El comparador usa las dimensiones de la entrada de cada paso para reconocer las permutaciones Q30. El inventario exige también los sitios vacíos en los atajos que delegan. Al separar ruta y clase de declaración en la clave, [api-01.json](../tests/transform/api-01.json) coincidió con las 97 entradas que recuperé de `nexo doc --json` en la base anterior. Pasaron además los [controles negativos incorporados por C](../tests/transform/guards.py).

En una ampliación de D1 probé Y de 1 × 1 con valor 15. El comparador aún admitía cambiarlo a 16 en `Levels(1,0)` en ambos espacios. En la disposición de conversiones lineales también admitía 16 en la luminancia de `ToGray8` y de `ToGrayAlpha8` sobre la misma entrada. Preparé ocho registros mínimos con los cuatro casos originales, las dos identidades de niveles y las conversiones lineales de Y y YA. Tanto el intérprete como el binario devolvieron todos los valores correctos, incluidos los grises de 15.

### Reproducción y contraste con D

El compilador principal ejecutó [la suite integrada](../tests/transform/run.py) en `07fc29dc` con un directorio nuevo. Pasaron 56 pruebas y dos documentales, los ocho bloqueos, los informes de costes y confianza y las ocho comparaciones entre intérprete y compilado. Para los motores previos recuperé de la caché los siete paquetes de Cargo y verifiqué sus SHA-256 contra `Cargo.lock`. Compilé Nexo, Rust y Go desde `8016a0f`, tras completar en ese corte las pruebas de píxeles, memoria y aritmética. En `07fc29dc` usé `--legacy-bin` con la comprobación de fuentes y ejecutables de [build.py](../bench/build.py). Ambas pasadas dieron 48 rutas y 320 recortes correctos.

Descodifiqué los registros binarios de C con un lector propio. Verifiqué cada SHA-256 de entrada y reconstruí costes y salidas con los modelos del primer corte de D. Las 1.024 recetas coincidieron con mi manifiesto previo en los 4.089 pasos, el espacio y los píxeles de ambos respaldos. En los **27.397 casos** coincidieron exactamente los ocho campos de los **35.900 prefijos**, **3.459.810 bytes activos** y los **15.180 bytes** de grises y conversiones HWC y CHW. Las salidas completas de los dos cortes fueron idénticas, SHA-256 `6eb94ab8d88c24efe4c4b025e000352bb6ed83185dbb637cc2caddf7737d6200` en el formato binario de C.

Comparé los [resultados publicados](../tests/transform/results) con las dos regeneraciones. Coincidieron byte a byte `corpus.json`, `precision.json`, `probes.json` y `recipes.jsonl`. Se reprodujeron 15.050 pruebas aritméticas, 80.236 ventanas y los 425 puntos de precisión, incluidas tres diferencias y una decisión de cobertura. Las siete filas de `memory.json` coincidieron en modo, altura, límite, salida y estado. Contrasté por separado el consumo observado de cada hijo. Sólo falló la tercera copia deliberada, con estado 101.

Con el compilador de compatibilidad `fc1d71fd` ejecuté `--compat` en otro directorio. Pasaron de nuevo los contratos, los dos consumidores nuevos, las 56 pruebas y las dos documentales. Las 15.050 salidas aritméticas del binario y la selección de 15 del intérprete coincidieron con las del compilador principal.

### Conservación del archivo

Ejecuté [archive.py](../bench/transform/archive.py) tanto con el objeto Git como con `--export` de los 331 archivos de la base. Ambos informes coincidieron, incluidas las dos huellas de índices, los 35 y 10 archivos y las auditorías originales. Se rechazaron **14 alteraciones**. En la exportación histórica y en cada árbol de resultados probé modificación, baja, alta y enlace simbólico. Además alteré por separado el índice de cada árbol. Los perfiles de rendimiento de 0.1.0 se auditaron sin cronometrarlos de nuevo.

### 7c47a0d7 · PASS funcional y de verificadores

Repetí las mutaciones de D1, D2 y D3 en la exportación `7c47a0d7ddda2b03916120cb66076fda4e65db0e`. Se rechazaron todas, incluidas las identidades de niveles y ambas conversiones de grises. También pasaron los 24 controles numéricos de C y sus dos mutaciones de código.

Añadí 952 comprobaciones independientes del comparador con los cuatro formatos y los dos espacios. Cubrí niveles con sesgo +0 y −0, monocromo, convolución identidad, escalado al mismo tamaño, giros cuantizados, enfoque de cantidad cero, gris, gris con alfa y bits F32. Probé alfa 0, 7 y 255 y filas con un píxel neutro y otro rojo. Se rechazaron las 794 alteraciones indebidas y se aceptaron los 158 controles válidos, diez de ellos con una diferencia de un nivel permitida en la luminancia lineal del rojo.

Tras verificar que las fuentes del producto y los consumidores eran idénticas a las de `07fc29dc`, reutilicé su binario del compilador principal y regeneré el corpus. Coincidieron las entradas, las salidas, las recetas y los datos de precisión. El lector y los modelos de D volvieron a comprobar los 35.900 prefijos y las conversiones sin diferencias.

**D1, D2 y D3 cerrados.** El dictamen general queda pendiente de revisar la entrega final, auditar los bucles y resultados del banco, reproducir los 406 procesos de 0.2.0 y comprobar la documentación y el archivo en la revisión definitiva.

## Dictamen general de 0.2.0

**PASS de D en `7b090405e1044881b8febc879979f9fc846d7ebb`.** El producto cumple las condiciones funcionales y de integración. En las dos series se reproducen cuatro diferencias de memoria anónima durante el lote y siete de pico RSS. La dispersión y los controles de CPU impiden clasificar los motores por velocidad. Los apartados anteriores conservan las decisiones provisionales y las correcciones de cada corte.

### Qué se ejecutó de nuevo

Extraje por separado el producto optimizado de `865e62df`, los instrumentos de `6716196dc33609c3463b06a413426bb8f680ae84`, los datos de C de `c545ae0c` y los documentos finales. Verifiqué que el cierre conservaba las fuentes y los datos de la campaña. La huella actual de `image` es `ded57ad86d985d28c0ca89400474d5b16570d73dedb0fc344572166dedc6edfb`. Los nueve consumidores de `image` coinciden en versión, ruta resuelta y huella. La de `ui` permanece intacta. Las 97 declaraciones anteriores se conservan entre las 200 actuales.

- Con `4badaa41` pasaron formato, comprobación, documentación, inventarios de costes y confianza, 57 pruebas y los nueve consumidores. Las pruebas documentales pasaron de dos en `6716196d` a tres en `7b090405` y todas pasaron en cada revisión. El paquete tiene 198 funciones en el informe de costes y sólo código Nexo sin FFI ni dependencias de producción. Probé también en intérprete y ejecutable la [miniatura de la guía](transformaciones.md#una-miniatura-en-un-destino-reutilizable), con dos resultados de 252 sobre el mismo destino.
- Volví a ejecutar mis 29.203 casos, 70.246 prefijos y 21.748.347 bytes activos, las 234.891 ventanas, las 14.186 pruebas de aritmética, los 60.928 F32 y las pruebas de rechazo descritas en el primer corte. Coincidieron los bytes, costes y márgenes. Pasaron de nuevo los 82 errores simples, 6.724 pares, 256 combinaciones globales y diez rechazos de compilación externos. Los límites de 160 MiB admitieron dos listas de 64 MiB y rechazaron la tercera. El anillo conservó sus 14.343 valores al cuadruplicar dos veces la altura.
- Regeneré la [suite de C](../tests/transform/README.md) y contrasté los resultados del paquete con mi lector y oráculos. Coincidieron los 27.521 casos, los 36.024 prefijos, los 3.787.256 bytes activos y los 15.180 de conversión. El archivo binario completo de salida dio SHA-256 `b32c1fba05e60b95815691a71f1abb5aa7edc96b2a2f1d3f03e92dd8222d172a`. Se reprodujeron las 80.617 ventanas y los 15.050 vectores aritméticos. En el banco anterior pasaron las 48 rutas cortas y los 320 recortes.
- Con `fc1d71fd` pasaron los contratos, ejemplos, pruebas y la selección de compatibilidad. Comprobé además en ese compilador y en `8da86c12` los ejemplos de transformación y mis 24 mínimos, 5.584 casos de filtros, 3.072 ejecuciones de cadenas y los 1.300 casos siguientes. Ambos reprodujeron los mismos bytes y estimaciones que el compilador principal.

### Rutas optimizadas y tablas

Para aislar [interior.n](../interior.n) comparé el consumidor de D compilado contra el primer producto y el producto optimizado. Usé `numpy.random.default_rng(20733)`, respaldos desplazados y subvistas anidadas, con anchos junto a 2r y a los cortes de 128 y 256. Probé 140 réplicas de índices (`g`), 20 ampliaciones bilineales dobles (`b`), 240 convoluciones de gris y RGB (`k`) y 450 casos por filtro de gris (`u`, `q`). Incluí alturas de una fila, los tres bordes, factores horizontales 1, 2, 3, 4, 5, 7 y 11 y radios 1, 2, 3, 31, 63 y 64. Los dos binarios y el oráculo de D coincidieron en los 2.600 prefijos y 1.676.805 bytes activos.

En el C emitido por los tres compiladores comprobé las dos tablas de 256 entradas contra la transferencia sRGB y `F64(i)/255`. Los núcleos leen datos estáticos. Para reproducir [Nexo#77](https://github.com/Hackerprod/Nexo/issues/77) cambié sólo la división del color original en `interior.Gray` por `valueOf[I64(input[source + x + c])]` en una copia. Los tres emisores produjeron dentro del bucle la llamada a un constructor de 256 asignaciones. El producto entregado evita esa llamada. Esta prueba identifica el código generado, sin asignarle una fracción de los tiempos de la campaña.

Contrasté también los 60 registros de [diagnóstico de C](../bench/transform/results/diagnosis.json) con el primer producto, el adaptador común y los controles de salida. Recalculé las medianas del intervalo interno y del pico del hijo y los seis signos de cada trabajo. El intervalo fue menor en los seis pares de `g`, `k`, `u` y `q` y en cinco de `b`. Este diagnóstico queda separado de las comparaciones de CPU entre motores.

### Réplica y controles de equivalencia

Construí los tres motores y el lanzador desde `6716196d` con el [protocolo de reproducción](../bench/transform/README.md#producir-una-réplica-independiente). Usé directorios propios de Cargo, compilación y temporales. La campaña D se ejecutó una sola vez en Linux x86-64, AMD EPYC 9V74, motor en CPU 2 y coordinador en CPU 0. Con el compilador principal, GCC y g++ 14.2.0, Rust 1.99.1 y OpenCV 4.10.0, coincidieron los manifiestos de fuentes y las huellas del lanzador y los binarios de Nexo y OpenCV. Los binarios de Rust incluyen distintas rutas de la caché local y sus huellas difieren. Al comparar las 74.050 instrucciones de ambos con `objdump`, las únicas diferencias de operandos fueron 63 desplazamientos relativos a RIP en instrucciones `lea`.

Antes de medir reconstruí las 29 rutas con mis modelos, incluidas las cuatro etapas intermedias de `h`, los huecos y márgenes de `c`, los bits por plano de `t` y la recuperación del dueño en `i`. Comprobé los volcados de calentamiento y lote, las sumas de ambas escalas, longitudes y capacidades. Coincidieron todas las salidas con la referencia común salvo las composiciones de Rust, cuya diferencia máxima fue uno. Reproduje en código escalar la aritmética de `Blend` de image 0.25.10 con redondeo F32 tras cada operación y truncamiento a U8. En 49.216 combinaciones distintas de píxeles de fondo y capa del patrón, esa referencia explicó todos los bytes de Rust. Coincidieron los recuentos por canal de [C](../bench/transform/resultados.md#qué-se-comparó) y [D](../bench/transform/replica/check.json).

En el código emitido comprobé los cuatro bucles genéricos por formato y el bucle de inversión, sus saltos de vuelta y la lectura de salida dentro del intervalo. En Rust revisé el consumo mediante `black_box`, la destrucción de las salidas previas y el orden de liberación de los pasos de `h`. En OpenCV revisé el giro de la matriz de convolución, el borde, las profundidades del filtro, la conversión a planos y los controles del puntero de salida. Los volcados posteriores a F y la CPU de arranque forman parte del coste de proceso.

### Auditoría de las dos series

Regeneré el calendario con las semillas del §7. Cada ejecutor produjo 406 hijos distintos, 196 N, 126 O y 84 R. Hubo 58 descartes de calendario y 348 mediciones, con 2.772 operaciones medidas de las 3.234 de lote. En D el tiempo total de la serie fue 45,83 s, el hijo más largo duró 0,602 s o menos y no hubo reintentos. Ningún PID se repitió entre ambas series.

A partir de los registros originales comprobé por separado señales, acuses, PID, afinidad, reloj, consumo, volcados, márgenes y las estimaciones de los 14 trabajos. Recalculé en cada serie las 2.030 filas de métricas de los 58 grupos y las 120 filas de los 30 contrastes con sus seis observaciones, cuartiles inclusivos, mediana y MAD. Verifiqué también las 174 cifras de la tabla de C. Coincidieron los signos y decisiones en ambas escalas. Trece modificaciones deliberadas fueron rechazadas, entre ellas omisión, duplicación, cambio de orden, exceso del plazo, reloj de otro PID, pausa insuficiente, acuse adelantado, suma o huella falsa, reutilización de lecturas de C, afinidad incompleta, ausencia de señal y retroceso de CPU.

**CPU incierta en los 58 grupos de D y en 57 de C.** En D, la MAD relativa estuvo entre 4,49 % y 35,45 % y superó el 5 % en 57 grupos. En 13 grupos el vacío alcanzó el 5 % del lote, con máximo del 26,51 %. Las razones brutas 2n/n fueron de 0,933 a 2,837. Quedaron bajo 1,25 `gN` (1,155) y `rO` (0,933). Los motivos se solapan. La espera de 20 ms de la ronda 0 consumió como máximo el 9,18 % de su intervalo exterior. La resolución fue de 1 ns. Revisé las rutas con medianas descriptivas superiores al doble de la externa en alguna escala, que se recogen en el [análisis de C](../bench/transform/resultados.md#rutas-que-superaron-el-doble-de-la-mediana-externa). No se puede atribuir una ventaja de CPU a ningún motor.

**Memoria.** En ambas series y escalas el control de páginas dio 6.017.024 bytes en N y O, frente a 6.011.638 previstos, y 8.298.496 bytes en R, frente a 8.294.400 previstos. No se observó intercambio. El margen fue 64 KiB por ruta y 128 KiB por pareja. Para aceptar un signo exigí al menos cinco de los seis pares fuera del margen en cada escala de cada serie y apliqué el control de predominio de la base a los picos. Ningún pico mediano de N superó en 25 % al externo.

| Diferencia de Nexo menos el otro motor | Resultado reproducido en C y D |
|---|---|
| Memoria anónima W−P, calentamiento | Ningún contraste con signo aceptado en las dos escalas |
| Memoria anónima F−S, lote | Vecino frente a Rust −3.600 KiB, bilineal frente a Rust −6.144 KiB, enfoque frente a OpenCV −7.100 KiB y cadena frente a Rust +576 KiB |
| Pico RSS absoluto del hijo | Menor en Nexo para `rO`, `bR`, `cO`, `iR`, `qO`, `tO` y `hR` |

En la cadena frente a Rust coincidieron un pico menor y un crecimiento F−S mayor en Nexo. Un temporal ya liberado en F puede haber contribuido al pico. El giro frente a Rust (`rR`) quedó fuera del consenso de pico. A n en D las seis diferencias fueron −132, −244, −300, −112, −112 y −196 KiB. Sólo cuatro superaron el margen en valor absoluto.

### Evidencia y verificación

La [réplica de D](../bench/transform/replica/) incluye los [406 registros](../bench/transform/replica/records.jsonl.gz), las [observaciones y estadísticas por grupo](../bench/transform/replica/groups.csv), las [diferencias por bloque](../bench/transform/replica/contrasts.csv) y el [resumen de decisiones](../bench/transform/replica/summary.json.gz). El SHA-256 de `SHA256SUMS` es `b555531d31971cbcde3456efb49da93d553d75e70e9706e7b9a6ceec6ad7eb2d` para D y `d10670a406665f1f3cb3274731a9b71e6cf2f0f551f4ea397a05f454989d4508` para C. Desde la raíz de Nexo.Image, con Python 3.12.14, las órdenes siguientes comprueban los dos juegos, generan el consenso y auditan la publicación anterior.

```sh
(cd bench/transform/replica && sha256sum -c SHA256SUMS)
(cd bench/transform/results && sha256sum -c SHA256SUMS)
python -B bench/transform/verify.py bench/transform/results --replica bench/transform/replica
python -B bench/transform/archive.py
```

Verifiqué estas órdenes en la ubicación definitiva. La auditoría histórica con Git y con una exportación limpia de `05bb3698` dio el mismo resultado. Quedaron intactos los dos árboles anteriores y sus índices. No se volvieron a medir los perfiles de 0.1.0.

## Nota de compatibilidad posterior con bc58b9b

En una comprobación separada, el revisor de compatibilidad `compat_d` obtuvo **PASS de producto** para las fuentes de `7b090405` con Nexo [`bc58b9b20bae1bdea09893579591d61b54f5f867`](https://github.com/Hackerprod/Nexo/tree/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador). Se conservaron la API, los nueve bloqueos y las promesas de ausencia de reservas. La mejora del diagnóstico de [Nexo#73](https://github.com/Hackerprod/Nexo/issues/73) hace visibles reservas transitivas en ocho rutas del paquete. Siete métodos que delegan pasan de `never` a `maybe`. En `Run`, que ya indicaba `maybe`, se añade la vía de `NewWorkspace`.

El [verificador de costes de 0.2.0](../tests/contracts.py) conserva el inventario de las revisiones fijadas, con `4badaa41` como principal y `fc1d71fd` para `--compat`. Si está definido `NEXO_REF`, la comprobación de versión de `--compat` exige `fc1d71fd`. Al revisar por separado los costes con `bc58b9b`, el inventario rechaza la raíz por el cambio de diagnóstico. Se prevé adaptar el inventario en 0.3 para distinguir las reservas transitivas de las directas. Esta comprobación queda fuera de la campaña y del dictamen sobre las revisiones fijadas.
