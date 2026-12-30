# Nexo.Compression 0.2.0 · construcción recuperable

**C · PASS de construcción para continuar con las pruebas de archivos · 30 de diciembre de 2026.** Ninguna de las 90 comparaciones de K superó 1,10 en las dos series. Quedan diez alertas aisladas y una incertidumbre amplia. Se mantiene el clásico. Los controles de presión y los mapas de proceso no muestran crecimiento del estado del códec. En el recuperable del compilador nuevo se mapea una página más de solo lectura frente al compilador anterior, dentro del tamaño del clásico y por debajo del ejecutable recuperable original del mismo compilador.

Esta decisión se limita a K. Siguen pendientes las pruebas de archivos, la confirmación del producto final y la validación independiente de D. Para repetir la auditoría hay que usar también la [comprobación complementaria](../bench/correction-audit/README.md). Se conserva el error del ensayo de alteraciones que se describe al final.

Producto K `5409fb7797b78ed788fa7381a33e2c0b0f1bd89f`, [banco de construcción](../bench/correction/README.md) `0ee345a954abadf176f7283597e27c10b4776e1f`, [inventario C](../bench/correction/prepared-c.json) `7353d52e1c29257c2f20a5c79a1e14d0b91315a4c0d701b0be29d31e086d4225`, resultados en `4af735098bca0db39669ff558ea7cc8e780eb672`, [manifiesto de evidencia](../bench/correction/results-c/SHA256SUMS) `ed8bb344d5e3b1200787144ffc14cd00d3af41201c6cc80ff9495423c949f2f6`. El [primer corte](comparacion-migracion.md) permanece en **FAIL**. El [apéndice](propuesta-correccion-constructores.md) y el [PASS de B](validacion-propuesta-correccion-constructores.md) fijan una corrección del mecanismo de construcción y su criterio de cierre.

## Identidades y alcance comprobado

La versión del paquete sigue en 0.2.0. El producto O procede de 21d076782fa7366942353c1609618c8b67202fbd. Se usaron los mismos 175 archivos de partida en ambas revisiones con dos juegos de ejecutables y dos cachés. A indica bc58b9b y B indica 07ac8865. Las identidades completas quedan en [A](../bench/correction/results-c/preparation/K/report/A/compiler.json) y [B](../bench/correction/results-c/preparation/K/report/B/compiler.json). Los cuatro controles de identidad aceptaron la herramienta correcta y rechazaron los dos intercambios antes de compilar. En K las diferencias respecto a O se limitan a la raíz, siete módulos internos y tres bloqueos. Cada carga parte de la plantilla original y solo cambia los dos nombres de constructor entre L (clásico) y R (recuperable). En las tablas las letras aparecen en orden familia, producto, compilador.

La validación de argumentos sigue antes de la primera adquisición. Las listas se inicializan con `engine.TryFill`, con una petición por lista vacía y comprobación de cada resultado. Se reúnen en locales propietarios hasta obtenerlas todas. Los inicializadores comunes se invocan entonces con los dueños movidos, se forma el estado final y se devuelve un único éxito del constructor. Ante el primer rechazo se libera el prefijo en orden inverso. Los clientes no ven el módulo privado engine. Las comprobaciones distinguen la capacidad del número de elementos inicializados.

| Ruta | Peticiones en orden | Bytes útiles | Bytes en línea | Rechazos forzables |
|---|---|---:|---:|---:|
| Decoder | 32.768 U8, 1084 I64, 128 I64, 166 I64, 318 U8 | 44.110 | 504 | 5 |
| Store | 32.768 U8, 32.774 U8 | 65.542 | 248 | 2 |
| Fast | 65.536 U8, 32.768 U32, 65.536 I64, 32.774 U8 | 753.670 | 248 | 4 |

Los tres archivos de bloqueo de O dejaron de ser válidos al cambiar las fuentes alcanzables sin cambiar la versión. Tras ejecutar `nexo lock` los tres clientes en ambos compiladores produjeron archivos idénticos de SHA-256 `72262c84d41cceea10985054bf0b07fae83142f2c513f5da52561932c99955f7`. La nueva huella del paquete es `c5f3dfef741442d63ea8ea2dc5a01502106fced0d0bb348190a4a698ddabdee4`. La [proyección](../bench/correction/results-c/preparation/K/report/A/sources.json) de los 175 archivos suma `8eb52b61c1d555eee76c83930d01c2885183c5796aecb73181f946504b4aa355` con las líneas SHA-256 ordenadas por ruta relativa precedida de `./`. La transición desde 0.1.0 siguió dando NX-E1311 hasta actualizar el bloqueo. Cambiar solo el cliente o la documentación mantuvo la comprobación válida.

El [inventario por nombre](../bench/correction/results-c/preparation/K/report/B/contracts.json) conserva los 29 elementos públicos, 24 casos de Kind y dos de InitError. De 119 funciones se pasa a 112 al retirar siete envolturas sin llamadas restantes. Resultan 90 funciones sin reserva verificada, 18 con posible reserva estimada, tres con reserva cierta y una genérica con incertidumbre. Los cuatro avances y siete inicializadores continúan con máximo cero y las cuatro promesas. Los cuatro constructores mantienen estimación de posible reserva sin máximo, sin E/S, bloqueo ni suspensión. Las cinco llamadas de lectura y cuatro de escritura alcanzan TryReserve a través de TryFill, con las especializaciones U8, U32 e I64 y la posibilidad de crecimiento en Push. Los únicos símbolos de runtime de la biblioteca siguen siendo list_room, mem_capacity, list_append y mem_try_room. Las comprobaciones de confianza de los tres clientes se conservan por separado. Los ocho intentos de importar engine.Min y los inicializadores fallan con NX-E1308 por cada compilador. La promesa de recuperación abarca la denegación síncrona de reservas del estado. Quedan fuera el arranque, la pila, el cliente, las copias posteriores y la disponibilidad futura de respaldo físico.

## Trabajo observado antes del reloj

En cada revisión y familia coinciden 24 cuerpos del C emitido entre O y K tras identificar las funciones, los tipos de resultado, los destructores y las líneas de procedencia. El [análisis](../bench/correction/emission.py) conserva los cuerpos completos. Las envolturas recuperables interiores desaparecen. En cada constructor queda una sola entrega de éxito público tras la última adquisición. La secuencia de invocaciones y el primer ajuste de pila se comprueban también en el ejecutable optimizado. En el [mínimo](../bench/diagnostico/README.md#mínimo-independiente) de [Nexo #87](https://github.com/Hackerprod/Nexo/issues/87) era posible devolver directamente el mismo resultado. Aquí se compone el éxito público al final. Los constructores internos retirados entregaban un resultado con otro tipo de éxito. Los controles de capacidad del intérprete y el nativo admiten valores distintos. La optimización del compilador y la diferencia de capacidad son observaciones separadas.

Estos son los recuentos dentro de la construcción por **tres operaciones completas**. Las columnas de bytes reflejan operandos explícitos, excluidos los rellenos `rep stos` y las llamadas a `memset`. Incluyen accesos indirectos. Los recuentos coinciden entre revisiones para cada tarea, familia y producto. La referencia clásica conserva en K los valores de O.

| Operación | Copia repetida O.R → K.R, B | Lecturas O.R → K.R, B | Escrituras O.R → K.R, B | Escrituras vectoriales O.R → K.R | Escrituras clásicas, B |
|---|---:|---:|---:|---:|---:|
| Crear Decoder | 22.968 → 13.752 | 24.768 → 14.796 | 31.059 → 17.367 | 378 → 129 | 22.515 |
| Decoder vacío | 33.624 → 24.408 | 36.324 → 26.424 | 42.894 → 29.205 | 411 → 162 | 34.275 |
| Crear Store | 0 → 0 | 3303 → 1836 | 5175 → 2658 | 264 → 123 | 2631 |
| Store vacío | 0 → 0 | 5691 → 4251 | 11.640 → 9174 | 609 → 468 | 8424 |
| Crear Fast | 0 → 0 | 3375 → 2004 | 5175 → 2730 | 264 → 123 | 2679 |
| Fast vacío | 0 → 0 | 5754 → 4410 | 11.640 → 9246 | 609 → 468 | 8472 |

En las dos tareas de Decoder se evitan 3072 B de `rep movs` por operación. En O, `TryNewTables` añadía en los tres ciclos de creación 1341 instrucciones, 240 B de lectura y 711 B de escritura fuera de `Work`. Se incluye una sola vez al sumar los eventos propios. Desaparece en K. En Store y Fast el mecanismo de copia es distinto. Las escrituras directas de pila pasan de 417 a 225 y 234 respectivamente al crear, una reducción por operación de 64 y 61. Los accesos indirectos también quedan registrados. En creación, el trabajo de la construcción pasa de 5386 a 3736 instrucciones para Decoder, de 892 a 628 en Store y de 970 a 736 en Fast. El clásico ejecuta 4306, 520 y 601 instrucciones respectivamente.

Las llamadas desde el ejecutable a `memset@plt` permiten identificar la dirección de la implementación resuelta por glibc. Por tres operaciones se observan 124.320 escrituras en esa rutina para Decoder, 196.626 para Store y 2.261.010 para Fast. Decoder rellena también tablas menores en el código del trabajador. Los movimientos de pila y los bytes de operandos son indicadores de trabajo. No equivalen por sí solos a una medición de copias semánticas.

En los clásicos la columna `text` de GNU `size` ocupa 140.719 B en A y 140.137 en B, con ambos productos. En la familia recuperable pasa de 143.687 a 138.987 B en A, y de 143.557 a 139.633 B en B. Se conservan datos de 1672 B en A y 1696 en B, y BSS de 65.712 B. El primer ajuste de pila de `Work` se mantiene en 4024 B en los clásicos y pasa de 4024 a 4008 B en el recuperable.

Véanse [Work](../bench/correction/results-c/preparation/mechanism/work.tsv), [funciones](../bench/correction/results-c/preparation/mechanism/functions.tsv), [grupos](../bench/correction/results-c/preparation/mechanism/groups.tsv), [construcción](../bench/correction/results-c/preparation/mechanism/construction.tsv). Los recuentos son de tres ciclos completos, con códigos optimizados e instrumentación ajena al reloj de las series.

## Recuperación y corrección

Se recalibró por binario el límite de espacio de direcciones en pasos de 4 KiB. Ambos compiladores dieron 49.124 KiB para las rutas clásicas de 0.1.0 y 0.2.0, 49.204 KiB para la recuperable y, en la extensión, 49.216 KiB en A y 49.220 KiB en B. Son mínimos observados en esta máquina y este modo de ejecución.

Por revisión pasaron las 44 posiciones de la tabla ordinaria, 22 salidas clásicas 101, 88 denegaciones recuperables, 136 liberaciones del códec, 88 del cliente y 22 reconstrucciones, además de 15 límites negativos sin reserva. Las trazas mostraron devolución en orden inverso del prefijo adquirido tras la primera petición rechazada, con los intentos internos del asignador diferenciados. La extensión conserva 384 combinaciones válidas y 372 inválidas por familia, la lista viva de 65.537 bytes con patrón comprobado, 48 posiciones con 144 rechazos, 243 liberaciones de la biblioteca y 48 reconstrucciones. El [lector de trazas](../bench/correction/maps.py) comprueba cada dirección.

En O y K, por revisión, las sondas de capacidad y de dirección pasaron en optimizado y con ASan y UBSan. Cubren 24 estados, 88 reservas y 1.206.162 avances largos, más 12 estados, 44 reservas, 76 avances y 30 errores dirigidos. Se comprobaron los contenidos iniciales y la estabilidad de dirección, longitud, capacidad, anchura y contador de reservas durante la vida de cada estado. Se conservan los topes lógicos de 64 KiB en lectura y 1 MiB en escritura, los límites públicos de 64 y 256 MiB y los límites de 512 MiB por sentido de `Work`, salvo el sumidero. Se cotejaron las 425 salidas de cada combinación de producto y compilador y los 72 controles sin códec.

El [auxiliar C](../bench/correction/results-c/preparation/O/report/generator.json) que prepara el corpus incluye la ruta absoluta en su diagnóstico de fallo. Frente al primer corte solo cambian esa cadena y los veinte bytes del identificador ELF. La sección de código y todos los intervalos restantes coinciden. También coinciden las entradas, los archivos estáticos de zlib y libdeflate y los ejecutables Nexo originales.

Por compilador, K pasó en intérprete y nativo las mismas comprobaciones de aritmética y de estados. Se cubrieron 16.384 accesos, 56 rechazos, 300 sumas y 48 cotas. Los 76 casos dirigidos conservaron bytes, cursores, diagnósticos y el valor opcional de diccionario, incluido `Some(0)` frente a `None`. En los cruces se comprobaron 36.532 operaciones de lectura, 4026 de escritura, 250 coincidencias externas, los cuatro rechazos de Go por longitud de nombre, 15 PNG y dos daños independientes.

Cada revisión de K reprodujo los 726 lotes directos y los 726 con ambas familias. El [validador](../bench/correction/review.py) contrasta también los registros completos con los de O en cada compilador, salvo la huella del ejecutable, que se guarda por separado. Coinciden entradas, resultados, códigos, cursores y datos de diagnóstico. Los 2880 casos de tres tramos de IDAT dieron 1080 éxitos, 720 errores de Adler, 720 límites de entrada y 360 casos de datos sobrantes. Pasaron también 90 cortes de dos tramos.

| Semilla | Cruces | Mutaciones | Aceptadas | Rust, distancia | Go, cabecera | libdeflate, símbolo reservado | libdeflate, rama ausente |
|---|---:|---:|---:|---:|---:|---:|---:|
| `0x19501952` | 1024 | 10.000 | 1821 | 62 | 1 | 1 | 0 |
| `0xd1950202` | 1024 | 10.000 | 1715 | 75 | 1 | 4 | 1 |

Las [145 discrepancias](../bench/correction/results-c/preparation/K/report/divergences.json) se corresponden una a una con las [originales](../bench/migration/results-c/divergences.json) por semilla, motor, SHA-256 de entrada y error completo. En las 137 `Kind.InvalidDistance` la referencia supera el historial disponible. Las dos `Kind.InvalidHeader` tienen banderas reservadas en gzip. Entre las seis `Kind.InvalidCode` hay cinco símbolos 286 o 287 y una rama ausente de un árbol de un solo símbolo. Se contrastaron también la reparación mínima y la salida de esas seis pruebas. Nexo coincide con ambas zlib.

Mapas, trazas y archivos de control quedan en [A](../bench/correction/results-c/preparation/K/report/A) y [B](../bench/correction/results-c/preparation/K/report/B). Los 33 controles de archivo por compilador conservan el comportamiento original. Sigue habiendo un temporal vacío si se informa de EIO en el primer cierre del ejemplo de 07ac8865. Las limitaciones de [publicación con destino ocupado](https://github.com/Hackerprod/Nexo/issues/88) y [creación del temporal](https://github.com/Hackerprod/Nexo/issues/90) siguen abiertas para la evaluación de archivos. K mantiene el ejemplo y los demás clientes de O salvo los archivos de bloqueo.

## Latencia y decisión

Se usó la CPU lógica 0 de un AMD EPYC 9V74 en Linux 6.18.64, con páginas de 4096 B, glibc 2.41, GCC 14.2.0 y Python 3.12.14. La [configuración](../bench/correction/results-c/system.json) registra una cuota global de cuatro CPU y 16 GiB. Hubo una reserva exclusiva para las dos series. Los [eventos](../bench/correction/results-c/events.jsonl) sitúan la [primera serie](../bench/correction/results-c/main.jsonl) de 08:28:24.647 a 08:34:13.938 UTC, 349,291 s. La [réplica](../bench/correction/results-c/repeat.jsonl) empezó a las 08:34:15.047 y acabó a las 08:40:02.420 UTC, 347,373 s. No hubo interrupciones. El tiempo acumulado de operación fue de 325,704 y 325,808 s respectivamente.

La [selección](../bench/correction/results-c/selection.json) conserva las tres operaciones de cada ruta. Al crear y liberar no se procesa entrada. En zlib vacío se leen 8 B en Decoder y se producen 11 B en Store y 8 B en Fast. La P de construcción tiene 1.049.600 B sin comprimir. Decoder parte de 7039 B en `Mode.First`. Store produce 1.049.771 B y Fast 11.903 B. Los avances de 4096 B suman 258, 514 y 258 pasos respectivamente. Se cotejan resultados, bytes, pasos y acumuladores fuera del intervalo. El [trabajador](../bench/init/worker.n.in) lee la entrada y prepara el destino antes de medir. `time.Ticks` abarca la llamada a `Work`, incluida la liberación del estado. La captura de bytes en archivo se reserva para la comprobación previa.

En cada tarea se miden ocho variantes contiguas por ronda. Cada una abre un proceso nuevo y acumula operaciones completas hasta al menos 250 ms, incluidos dos calentamientos por serie. Se conservan las dos series completas sin recortar atípicos. Con ocho rondas útiles por sentido de cada comparación, la réplica invierte el orden de partida. Las tablas publican [orden](../bench/correction/results-c/positions.tsv), [latencias y tasas](../bench/correction/results-c/summary.tsv), [cocientes exactos](../bench/correction/results-c/ratios.tsv) y [dictamen](../bench/correction/results-c/decision.json). El primer dato de cada cociente es la variante y el segundo su referencia. Se dividen las latencias ns/operaciones de la misma ronda. Se compara la mediana de las 16 fracciones con 11/10 antes de redondear. Cada serie tiene 90 condiciones de K y 36 controles de O. Las diez condiciones por tarea cubren la comparación con los dos clásicos y con el recuperable original en cada compilador, los clásicos de K frente a O y el cambio de compilador en las dos familias de K.

### Casos que motivaron la corrección

Cada celda muestra serie inicial y réplica. En «Histórico» se reproducen los dos cocientes recuperable/clásico de la [comparación fallida](comparacion-migracion.md#resultado-de-tiempo). En las demás columnas cada par de muestras procede de la nueva campaña, con ambas referencias contemporáneas.

| Tarea | Compilador | Histórico | R de O / L de O | R de K / L de K | R de K / L de O | R de K / R de O | L de K / L de O |
|---|---|---:|---:|---:|---:|---:|---:|
| D-create | A | 1,1167 / 1,1728 | 1,1575 / 1,2092 | 1,0752 / 0,9418 | 0,9161 / 0,9289 | 0,8210 / 0,8187 | 0,9669 / 0,9912 |
| D-create | B | 1,0945 / 1,1290 | 1,1950 / 1,2629 | 0,9316 / 0,9381 | 1,0445 / 0,9683 | 0,8149 / 0,7771 | 1,0275 / 1,0060 |
| D-empty | A | 1,0901 / 1,1266 | 1,0839 / 1,0225 | 0,9203 / 0,9318 | 0,8963 / 0,9370 | 0,8370 / 0,9192 | 1,0005 / 0,9105 |
| D-empty | B | 1,1967 / 1,1608 | 1,1558 / 1,0802 | 0,9444 / 0,9840 | 1,0069 / 0,9340 | 0,8304 / 0,9015 | 0,9722 / 0,9299 |
| S-create | A | 1,1056 / 1,1581 | 1,0524 / 1,0520 | 1,1369 / 1,0292 | 1,0494 / 0,9756 | 0,9923 / 0,9871 | 0,9460 / 0,9689 |
| S-create | B | 1,1639 / 1,1497 | 1,1220 / 1,0286 | 0,9869 / 1,0744 | 0,9388 / 0,9474 | 0,8805 / 0,9262 | 1,0019 / 0,8885 |

### Alertas de ambas series

La [serie inicial](../bench/correction/results-c/alerts.json) dio cinco alertas de K y seis de O. La [réplica](../bench/correction/results-c/again.json) dio otras cinco de K y seis de O. **Ningún par de K superó 1,10 en ambas series de una tarea.** En O volvieron a superarlo los dos pares de creación de Decoder y Store vacío en A. En la creación de Decoder el extremo inferior del intervalo de O supera 1 en ambos compiladores y series. Son controles de O de esta campaña que dejan en vigor el fallo histórico.

En cada celda, la primera línea corresponde a la serie inicial y la segunda a su réplica. En «Orden» se muestran la mediana al ejecutar primero la variante y la obtenida al ejecutar primero su referencia. En «Mitades» se separan las primeras ocho rondas útiles de las últimas ocho. En negrita figuran las medianas estrictamente superiores a 1,10.

| Tarea | Par | Mediana | Intervalo | Orden | Mitades |
|---|---|---:|---:|---:|---:|
| D-create | ROA/LOA | **1,1575**<br>**1,2092** | 1,0233 / 1,3577<br>1,0085 / 1,3849 | 1,1017 / 1,2256<br>1,2566 / 1,1337 | 1,1365 / 1,1597<br>1,0408 / 1,3429 |
| D-create | ROB/LOB | **1,1950**<br>**1,2629** | 1,0104 / 1,5138<br>1,1213 / 1,4155 | 1,2814 / 1,1866<br>1,2629 / 1,2005 | 1,1866 / 1,4022<br>1,2873 / 1,2579 |
| D-empty | LKB/LKA | 0,9331<br>**1,1006** | 0,7600 / 1,0853<br>0,8450 / 1,1576 | 0,8785 / 1,0165<br>1,0999 / 1,1079 | 0,9741 / 0,8785<br>0,9353 / 1,1412 |
| D-empty | ROB/LOB | **1,1558**<br>1,0802 | 0,9775 / 1,5188<br>0,9038 / 1,6292 | 1,1196 / 1,4254<br>0,9843 / 1,3614 | 1,2845 / 1,0697<br>1,1217 / 1,0425 |
| D-empty | ROB/ROA | 0,9683<br>**1,1210** | 0,8901 / 1,1817<br>0,8241 / 1,4046 | 0,9223 / 1,0327<br>1,0823 / 1,1385 | 1,0514 / 0,9192<br>0,9447 / 1,1454 |
| F-P | RKA/ROA | **1,1298**<br>0,9769 | 0,9929 / 1,3798<br>0,8109 / 1,2335 | 1,3315 / 1,0950<br>1,0579 / 0,9561 | 1,0728 / 1,2011<br>0,8902 / 1,1063 |
| F-create | RKB/LOB | 1,0043<br>**1,1333** | 0,7163 / 1,1651<br>0,8506 / 1,4444 | 1,0242 / 0,8279<br>1,1032 / 1,1349 | 1,0191 / 0,8351<br>0,9687 / 1,1349 |
| F-create | ROA/LOA | 0,9960<br>**1,1052** | 0,7333 / 1,2353<br>0,9591 / 1,5611 | 0,9652 / 1,0718<br>0,9776 / 1,2609 | 1,0584 / 0,9413<br>1,2646 / 0,9951 |
| F-empty | RKA/LOA | 1,0308<br>**1,1318** | 0,8717 / 1,2680<br>0,7953 / 1,3338 | 1,1301 / 0,9560<br>1,1288 / 1,1405 | 1,1693 / 0,9484<br>1,0778 / 1,1405 |
| F-empty | RKB/LKB | **1,1154**<br>0,8937 | 0,8848 / 1,3703<br>0,7712 / 1,1472 | 1,0917 / 1,1890<br>0,9046 / 0,8937 | 1,1846 / 1,0774<br>0,8587 / 0,9396 |
| F-empty | LKB/LOB | 0,9879<br>**1,1582** | 0,8706 / 1,2671<br>0,8720 / 1,3078 | 1,0295 / 0,9851<br>1,2370 / 1,0506 | 0,9508 / 1,0297<br>1,1949 / 1,0746 |
| F-empty | ROA/LOA | 1,0650<br>**1,1067** | 0,8880 / 1,1966<br>0,8622 / 1,2522 | 1,0650 / 1,0232<br>1,1228 / 1,0565 | 1,0748 / 0,9635<br>1,0265 / 1,1067 |
| S-create | RKA/LKA | **1,1369**<br>1,0292 | 0,9194 / 1,1756<br>0,8348 / 1,2731 | 1,1621 / 0,9747<br>1,0714 / 0,9939 | 1,0725 / 1,1445<br>0,9493 / 1,2206 |
| S-create | ROB/LOB | **1,1220**<br>1,0286 | 0,9572 / 1,2463<br>0,9491 / 1,3086 | 1,1573 / 1,0318<br>1,0173 / 1,0950 | 1,1058 / 1,1220<br>1,1048 / 0,9784 |
| S-empty | RKA/LKA | 1,0722<br>**1,2069** | 0,8256 / 1,2723<br>0,9322 / 1,3015 | 1,0749 / 1,0100<br>1,1605 / 1,2069 | 1,0100 / 1,0749<br>1,1048 / 1,2069 |
| S-empty | RKA/LOA | **1,1272**<br>1,0644 | 0,8675 / 1,2734<br>0,8427 / 1,4603 | 1,1772 / 0,9764<br>0,9977 / 1,3039 | 0,9764 / 1,1772<br>1,2829 / 0,9977 |
| S-empty | RKB/LKB | **1,1496**<br>0,9459 | 0,9185 / 1,5318<br>0,7647 / 1,0787 | 1,1973 / 1,0871<br>0,9036 / 1,0115 | 1,0914 / 1,1998<br>0,9459 / 0,9386 |
| S-empty | ROA/LOA | **1,1677**<br>**1,2009** | 1,0262 / 1,2778<br>0,9576 / 1,8630 | 1,1969 / 1,1595<br>1,1376 / 1,2380 | 1,2013 / 1,1340<br>1,6370 / 1,0343 |
| S-empty | ROB/LOB | **1,1301**<br>1,0386 | 0,9506 / 1,2080<br>0,9055 / 1,3297 | 1,1418 / 1,0577<br>0,9568 / 1,2100 | 1,0694 / 1,1301<br>1,1177 / 0,9458 |

La dispersión por orden y mitad fue apreciable. Por ejemplo, en Store vacío el cociente RKA/LOA cambia de 1,1772 a 0,9764 al invertir el orden en la primera serie y de 0,9977 a 1,3039 en la réplica. En esa misma tarea la alerta frente al clásico de O da paso a otra frente al clásico de K. Son dos contrastes diferentes y se conservan ambos. En la réplica, S-create RKA/LKA pasa de 0,9493 a 1,2206 entre mitades. La alerta de F-P RKA/ROA aparece en la primera serie con una diferencia de 0,2365 al cambiar el orden. Entre todas las condiciones de K, la mayor distancia de medianas por sentido fue de 0,3401 en F-P RKB/LOB y de 0,4081 en S-create RKB/ROB, respectivamente. El cociente de la última mitad frente a la primera oscila entre 0,7689 y 1,3707 en la primera serie y entre 0,7078 y 1,3656 en la segunda. Las cifras revelan sensibilidad al orden y a la deriva. No se ajustan las latencias por esos efectos ni se combinan series.

### Control de la ruta clásica y perfiles

En el clásico de K se observan dos alertas aisladas, ambas en la réplica. Decoder vacío LKB/LKA arroja 1,1006 tras 0,9331. Las dos mitades de la réplica dieron 0,9353 y 1,1412. Fast vacío LKB/LOB pasa de 0,9879 a 1,1582, con 1,2370 y 1,0506 según el orden en la segunda. Al crear Fast con el clásico de K frente a O las medianas quedan por encima de uno en los dos compiladores, 1,0467 y 1,0530 en A y 1,0736 y 1,0520 en B. Todos esos intervalos incluyen uno, con un límite inferior próximo de 0,9994 en B. Ningún clásico de K tiene el extremo inferior por encima de uno en ambas series. Los datos no demuestran una pérdida de tiempo reproducible.

La [comparación de la sección `.text`](../bench/correction-audit/README.md#contraste-de-los-binarios-clásicos) cubre los dos ejecutables clásicos de cada compilador. Entre O y K difieren 458 de 112.292 B en A y 457 de 111.301 B en B. Las únicas diferencias son los operandos inmediatos de 309 y 308 instrucciones `movabs`, respectivamente. En los [recuentos](../bench/correction-audit/results-c/classic.txt) se reconocen las posiciones de fallo y de llamada del C emitido, con el mismo archivo, la misma columna y la misma línea efectiva desplazada. Una vez apartados esos operandos en dos copias en memoria coincide toda la sección. Esta comprobación se suma al cotejo de los cuerpos y las instrucciones ejecutadas. La referencia clásica se ha conservado.

Los [perfiles separados](../bench/correction/results-c/profiles/index.json) usan gprof sobre copias instrumentadas. Se cubrieron los ocho ejecutables en siete tareas, con 56 informes de al menos 500 ms. En creación de Decoder aparecen muestras de `TryNewTables` en ROA y ROB, respectivamente un 30 % y un 20 % de las atribuidas al ejecutable, y desaparecen en la construcción corregida. En F-P destaca `Writer_Seal`. En los casos cortos de Fast hay informes sin muestras atribuibles pese a registrar las llamadas a `Work`. La resolución y la instrumentación impiden usar esos porcentajes como tiempos o descomponer con ellos una pérdida de unos pocos puntos. Se comprueba el número exacto de llamadas al trabajador.

El intervalo del cuarto al decimotercer cociente ordenado tiene cobertura puntual de 97,873 % bajo independencia, continuidad y mediana común. Para que su extremo inferior supere el umbral hacen falta al menos 13 de 16 cocientes por encima, con potencia aproximada de 59,81 % si la probabilidad individual es 0,8 y 93,16 % si es 0,9. El criterio de decisión usa la mediana. Correlación, empates y comparaciones múltiples limitan la interpretación. Un intervalo que contiene uno deja abierta la igualdad. Uno que alcanza 1,10 deja abierta una pérdida del 10 %. En K, 84 de 90 intervalos incluyen 1 en la primera serie y 87 en la segunda. Alcanzan 1,10 respectivamente 59 y 63. Cambia el sentido de la comparación, o empata, al invertir el orden en 40 y 41. Para las 36 referencias de O los recuentos respectivos son 32 y 34, 26 y 26, 11 y 14. El PASS de latencia significa que se cumple el criterio convenido. La equivalencia y una ventaja global de K quedan sin demostrar.

## Memoria

### Mediciones de la campaña

De los 126 pares, en 23 aumentó la mediana inicial del máximo residente y en 25 la de la réplica. Coinciden once aumentos en ambas series, nueve de K y dos de O. Se conserva cada incremento. La tabla incluye todos los pares con una subida en al menos una de las dos series. En negrita se señalan los que suben en ambas.

Cada celda muestra dos cifras en KiB. La primera resta la mediana del denominador a la mediana del numerador. La segunda calcula cada diferencia en su ronda y da la mediana de esas 16 diferencias. El control sin códec prepara la entrada y el destino. En el proceso vacío las dos diferencias fueron cero en todas las comparaciones.

| Tarea | Par | Máximo inicial | Máximo de réplica | Sin códec inicial | Sin códec en réplica |
|---|---|---:|---:|---:|---:|
| D-create | RKB/LKB | -100, -50 | +8, +4 | -54, -58 | -6, -22 |
| D-create | RKB/RKA | +8, +4 | -100, +4 | +20, +8 | +18, +8 |
| D-empty | RKB/RKA | -108, -56 | +8, -4 | +24, +24 | +24, +10 |
| F-P | **RKB/LKB** | +22, +8 | +16, +16 | +24, +16 | +10, +6 |
| F-P | **RKB/LOB** | +22, +8 | +16, +8 | +24, +20 | +10, +8 |
| F-P | **RKB/ROB** | +22, +14 | +16, +4 | +24, +24 | +10, +8 |
| F-P | **RKB/RKA** | +22, +14 | +16, +12 | +24, +20 | +10, +8 |
| F-create | LKA/LOA | +50, 0 | 0, 0 | +108, +108 | 0, 0 |
| F-create | LKB/LOB | +46, 0 | -4, -2 | 0, 0 | 0, 0 |
| F-create | RKB/RKA | -50, -44 | +8, +10 | +20, +16 | +20, +20 |
| F-create | ROA/LOA | +46, -2 | 0, +2 | +10, +16 | 0, 0 |
| F-create | ROB/LOB | +50, +4 | -4, -4 | 0, +2 | 0, 0 |
| F-create | ROB/ROA | +4, +2 | -4, -4 | +98, +4 | 0, 0 |
| F-empty | RKB/LKB | -88, +8 | +4, +6 | -100, -96 | -68, -58 |
| F-empty | ROA/LOA | -2, 0 | +2, 0 | 0, 0 | +116, +28 |
| F-empty | ROB/LOB | 0, 0 | +2, +2 | 0, 0 | 0, 0 |
| F-empty | LOB/LOA | 0, +4 | +2, 0 | 0, 0 | +116, +10 |
| F-empty | **ROB/ROA** | +2, +4 | +2, 0 | 0, 0 | 0, 0 |
| S-P | **RKB/LKB** | +28, +10 | +12, +4 | +28, +16 | +18, +18 |
| S-P | **RKB/LOB** | +28, +20 | +12, +12 | +28, +12 | +18, +8 |
| S-P | **RKB/ROB** | +28, +14 | +12, +4 | +28, +20 | +18, +6 |
| S-P | **RKB/RKA** | +28, +6 | +12, +4 | +28, +28 | +18, +18 |
| S-create | RKA/LOA | 0, 0 | +54, 0 | -128, -108 | -128, -128 |
| S-create | LKA/LOA | 0, 0 | +108, +10 | 0, 0 | 0, 0 |
| S-create | RKA/ROA | +104, 0 | -54, 0 | -24, -24 | -128, -128 |
| S-create | ROA/LOA | -104, 0 | +108, 0 | -104, 0 | 0, 0 |
| S-create | LOB/LOA | 0, 0 | +108, +54 | -108, 0 | 0, 0 |
| S-create | ROB/ROA | +104, 0 | 0, 0 | +104, +2 | 0, 0 |
| S-empty | RKA/LOA | +100, 0 | -8, 0 | -128, -118 | -128, -118 |
| S-empty | **LKA/LOA** | +100, 0 | +54, 0 | 0, 0 | 0, 0 |
| S-empty | RKB/LOB | +58, +4 | -100, -100 | -108, -100 | -108, -100 |
| S-empty | LKB/LOB | +108, 0 | 0, 0 | -108, 0 | -108, 0 |
| S-empty | LKB/LKA | 0, 0 | +46, 0 | -108, 0 | -108, 0 |
| S-empty | RKB/RKA | -50, +2 | +8, +2 | +20, +6 | +20, +8 |
| S-empty | **ROA/LOA** | +100, +8 | +100, +8 | 0, 0 | 0, 0 |
| S-empty | ROB/LOB | +108, +16 | 0, 0 | -50, 0 | 0, 0 |
| S-empty | LOB/LOA | -8, 0 | +100, +10 | 0, 0 | 0, 0 |

En F-P y S-P aparecen ocho incrementos persistentes, todos de RKB frente a cuatro referencias. El máximo de F-P sube 22 y 16 KiB. El control sin códec sube 24 y 10 KiB. En S-P los incrementos respectivos son 28 y 12 KiB en la prueba y 28 y 18 KiB en el control. La diferencia preexiste en el trabajador con la entrada de 1.049.600 B sin procesar, incluso al omitir la creación del códec.

En S-empty LKA/LOA la diferencia de medianas es 100 y 54 KiB, con cero como mediana pareada en ambas. En la primera serie LOA dio 768, 788, 796, 804 y 896 KiB, con 6 de 16 observaciones en 896. LKA dio 768, 788 y 896 KiB, con 9 de 16 en 896. En la réplica las frecuencias de 896 fueron 7 y 8 respectivamente. El desplazamiento de la mediana depende de dónde cae el corte entre dos grupos. También se repiten en O 2 KiB en F-empty ROB/ROA y 100 KiB en S-empty ROA/LOA, esta última con 8 como mediana de las diferencias de cada serie. Las demás subidas solo aparecen en una serie, con variaciones de signo incluso en los controles.

### Mapas y contadores del hijo

[Máximos y controles](../bench/correction/results-c/memory.tsv) y [mapas por etapa](../bench/correction/results-c/preparation/mechanism/rss.tsv). En 72 capturas sin códec, la pila del hilo de Nexo ocupaba 12 KiB residentes. En las 72 capturas con tres operaciones completas ocupaba 16 KiB, con ambas familias, productos y compiladores. La lectura se hizo al llegar a `madvise`, justo antes de devolver las páginas al sistema. El máximo del hijo incluye también otras fases del proceso. En las capturas de tres operaciones, la suma del montículo y de las demás zonas anónimas, descontada la pila del trabajador, coincide entre las ocho variantes en cada tarea. Para F-P son 824 KiB, para S-P 152 KiB y para S-empty 144 KiB. Las respectivas entradas de los dos primeros casos ya se han liberado.

### Observaciones en el mismo hijo

La [sonda complementaria](../bench/correction-audit/README.md#máximo-residente-del-mismo-hijo) usa los mismos ocho binarios y su lanzador, sin cronometrar. Para cada hijo relaciona el máximo entregado al padre por `wait4`, el máximo visible en `VmHWM` en una fase concreta, el residente `VmRSS` en esa fase y la suma de los mapas `smaps`. Todas las cantidades se expresan en KiB. El control sin códec devuelve tiempo y recuento cero. El otro ejecuta tres operaciones completas y devuelve tiempo cero.

La [tabla de fases](../bench/correction-audit/results-c/memory/status.tsv) reúne 1152 hijos completos. Se conservan los [pilotos](../bench/correction-audit/results-c/pilots.json), nueve intentos posteriores incompletos y su motivo. Un registro de `madvise` apareció partido por otra llamada en la traza. La [guía](../bench/correction-audit/README.md#ensayos-preliminares-y-alcance) documenta la corrección del lector sobre los mismos archivos y conserva el código original. En las 1352 observaciones válidas el residente actual coincide con los mapas, tanto en suma como en la separación de páginas anónimas y de archivo. En cada una de las 18 combinaciones de tarea y modo, los 64 hijos observados al entregar la pila tienen el mismo tamaño de pila de trabajo y la misma suma del montículo y demás zonas anónimas. La pila inicial varía entre 8 y 16 KiB y las páginas residentes del ejecutable entre 128 y 160 KiB. Las demás regiones ocupan 612 KiB en 1151 casos y 608 KiB en el restante.

| Fase | Hijos | `wait4` menor que `VmHWM` previo | Mínimo y máximo de `wait4` menos `VmHWM`, KiB |
|---|---:|---:|---:|
| Devolver el índice de Fast | 24 | 20 | −76 a +52 |
| Devolver la entrada P | 32 | 32 | −168 a −36 |
| Devolver la pila del hilo | 1152 | 799 | −184 a +44 |
| Escribir el resultado | 144 | 100 | −192 a +32 |

En F-P RKB, ronda 0, el proceso 303720 tenía 2628 KiB en las tres lecturas al entregar el índice y al entregar la entrada. En el momento de devolver la pila tenía 1616 KiB residentes y `VmHWM` marcaba 2588 KiB. Al escribir la respuesta, el residente era 1628 KiB y `VmHWM` conservaba 2588. El padre 303719 recibió 2588 KiB de máximo. En ese hijo, el máximo expuesto más tarde es 40 KiB inferior a la lectura anterior, incluso antes de compararlo con `wait4`.

El [segundo control](../bench/correction-audit/results-c/identity/identity.tsv), con 32 hijos distintos y las mismas tres operaciones de tiempo cero, comprueba además el PID devuelto por `wait4`, el campo `ru_maxrss`, la relación de padre, hijo e hilo, las huellas de los archivos abiertos como ejecutables, los argumentos de los dos programas y las dos escrituras del resultado. En los 32 coincidieron `ru_maxrss` y la cifra del lanzador. También coincidieron `VmHWM`, `VmRSS` y la suma de mapas en la fase observada. En 31 el valor de `wait4` quedó por debajo de la observación anterior. En F-empty ROA quedó 48 KiB por encima.

La tabla compara los once casos de aumento persistente. Las dos primeras columnas numéricas son las diferencias de medianas de los lotes ordinarios. Las cuatro siguientes son diferencias entre dos hijos del control de identidad, uno por variante y tarea. «Mapas» es la suma residente al devolver la entrada P, el índice de Fast vacío o la pila en Store vacío. «Pila inicial» es la del hilo principal. «Programa» incluye los mapas del ejecutable. La última columna usa la misma fase de la ronda detallada de la primera sonda. Se conservan las dos lecturas para mostrar la variabilidad de esas diferencias. Los controles se [recalculan por par](../bench/correction-audit/README.md#recálculo-de-los-contrastes-de-memoria).

| Tarea | Par | Inicial | Réplica | `wait4` | Mapas | Pila inicial | Programa | Mapas, primera sonda |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F-P | RKB/LKB | +22 | +16 | -12 | +4 | +4 | 0 | -8 |
| F-P | RKB/LOB | +22 | +16 | +8 | 0 | 0 | 0 | -8 |
| F-P | RKB/RKA | +22 | +16 | +16 | +12 | +8 | +4 | -4 |
| F-P | RKB/ROB | +22 | +16 | -16 | -4 | 0 | -4 | -4 |
| F-empty | ROB/ROA | +2 | +2 | -116 | -4 | -4 | 0 | -8 |
| S-P | RKB/LKB | +28 | +12 | +28 | 0 | 0 | 0 | +12 |
| S-P | RKB/LOB | +28 | +12 | +8 | 0 | 0 | 0 | -4 |
| S-P | RKB/RKA | +28 | +12 | +28 | +8 | 0 | +8 | +4 |
| S-P | RKB/ROB | +28 | +12 | +20 | -4 | 0 | -4 | -4 |
| S-empty | LKA/LOA | +100 | +54 | +116 | -8 | -8 | 0 | +8 |
| S-empty | ROA/LOA | +100 | +100 | +116 | -4 | -8 | +4 | +12 |

Las diferencias de mapas de esos 32 hijos se explican íntegramente por la pila inicial y las páginas del programa. En S-empty LKA el hijo 321208 dio 896 KiB por `wait4` y 936 en mapas. En LOA el hijo 321224 dio 780 y 944. La diferencia de +116 por espera pasa a −8 KiB en mapas por la pila inicial de 8 frente a 16 KiB. Ambos ejecutables tenían 156 KiB residentes y la pila del trabajador ocupaba 16 KiB en los dos hijos. Ambos mostraban 144 KiB de montículo y demás zonas anónimas. El par de O de S-empty también presenta una diferencia de +116 KiB por espera. Sus mapas difieren en −4 KiB por las dos contribuciones indicadas.

En F-P y S-P, al devolver P, los ocho hijos de cada tarea tienen 16 KiB de pila de trabajo, y respectivamente 1852 y 1180 KiB de montículo y demás zonas anónimas. Con la misma entrada en reposo se observaron 12 y 1112 KiB en ambas tareas. La suma de regiones propias sigue siendo constante por tarea, aun cuando las medianas de los máximos de RKB aumentan frente a los cuatro controles.

### Una página de solo lectura

Los [segmentos de ELF](../bench/correction-audit/results-c/elf) permiten distinguir contenido mapeado de contenido residente. En K recuperable el segmento de solo lectura que empieza en `0x1e000` pasa de `0x5fac` B en [A](../bench/correction-audit/results-c/elf/RKA.txt.gz) a `0x60e4` B en [B](../bench/correction-audit/results-c/elf/RKB.txt.gz). Los 312 B adicionales corresponden a 160 de `.rodata`, 32 de `.eh_frame_hdr` y 120 de `.eh_frame`. Son seis páginas de 4096 B en A y siete en B. Ambos segmentos con permiso de ejecución ocupan 28 páginas. El total de mapas del ejecutable respaldados por archivo es de 152 KiB en RKA y 156 en RKB, frente a 156 en los cuatro clásicos y 160 en los dos recuperables de O. En F-P y S-P, al entregar la pila del trabajador tras tres ciclos, la mediana de páginas de programa residentes de RKB supera a la de RKA en 4 KiB. Las páginas efectivamente presentes de solo lectura varían entre ejecuciones. En S-P, por ejemplo, el contraste de identidad dio 8 KiB de diferencia de programa, de los que 4 corresponden a páginas de RKA que estaban mapeadas sin estar residentes.

**Alcance de la explicación.** Hay una diferencia en el tamaño mapeable de los binarios entre revisiones y oscilaciones de la residencia de archivos y de la pila inicial. Hay además una discrepancia comprobada entre el máximo informado y el residente que el mismo proceso mostró antes. Las capturas por etapa no miden el pico continuo ni identifican el mecanismo interno del sistema operativo. Se conserva cada máximo de la campaña, sin restar páginas ni sustituirlo por una captura. Los controles explican por qué las diferencias de los máximos, incluidas las de una sola serie, no permiten inferir un crecimiento del estado. La evidencia directa sobre listas, reservas, pila y montículo se mantiene estable. Este diagnóstico no se extrapola a las diez alertas de Fast del banco general, que requieren su propia comprobación.

## Auditoría

Antes de medir se recuperaron los [resultados de 0.1.0 y 0.2.0](../bench/correction/results-c/preparation/history/log.json) en extracciones de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` y del producto O. Se verificaron 2180 casos y 19.620 muestras, los siete controles negativos y las campañas cerradas de construcción con 243 + 135 y 243 + 162 lotes. La [revisión de la primera comparación](../bench/correction/results-c/preparation/history/migration.json) comprobó los dos manifiestos de `eac86ce638547c506bbd1c55633185b41cb501ab`, los 27 controles negativos, la restauración y los diagnósticos. El verificador histórico devolvió el estado 1 requerido con los cuatro excesos originales y el mismo dictamen.

El [verificador del corte](../bench/verify_correction.py) pasó tanto al escribir las tablas como al reconstruirlas. Una lectura de los grupos crudos confirmó de forma independiente cada mediana exacta, cada alerta, el sentido por orden y las diferencias de máximo residente. El [ensayo de alteraciones original](../bench/test_verify_correction.py) rechazó una lista vacía con `IndexError` al consultar el último valor antes de comprobar su longitud. Esa excepción interrumpió el ensayo original. Se conserva el fallo para reproducirlo.

La [revalidación complementaria](../bench/correction-audit/README.md) reproduce la excepción en el código congelado. Anteponiendo la comprobación de tipos y longitudes se rechazaron las 47 alteraciones originales y siete adicionales. La copia restaurada pasó de nuevo la auditoría completa. El [resultado](../bench/correction-audit/results-c/negatives.json) conserva el nombre de cada prueba, el error original y la huella de la evidencia. La [auditoría de los mapas y la identidad](../bench/correction-audit/README.md#alteraciones-de-las-trazas-adicionales) rechazó otras 18 alteraciones tras rehacer sus manifiestos. Se aceptaron las copias restauradas. Permanecen intactos el banco, las series y los 56 perfiles.

El [banco](../bench/correction/README.md) y la [guía adicional](../bench/correction-audit/README.md) contienen las órdenes de reproducción. La huella SHA-256 del [manifiesto complementario](../bench/correction-audit/results-c/SHA256SUMS) es `3198e7b2d2b4c6948f643f24a251e6f686a7e105609a568cc86e9657f9932eb9`. El control de archivos de K sigue empleando el código y los límites originales. Se mantiene el bloqueo de la adopción definitiva hasta evaluar por separado las vistas, el escritor y la protección del temporal y obtener el PASS de D sobre el producto final.
