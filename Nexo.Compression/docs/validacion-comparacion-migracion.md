# Nexo.Compression 0.2.0 · revisión independiente de la comparación inicial

## Dictamen

**D · FAIL en `eac86ce638547c506bbd1c55633185b41cb501ab` · 30 de diciembre de 2026.** El corte examinado es la [comparación original de C](comparacion-migracion.md). Ambos compiladores usaron las mismas fuentes de O, `21d076782fa7366942353c1609618c8b67202fbd`. C obtuvo cuatro excesos repetidos y D uno. En D, leer un zlib vacío con construcción recuperable frente a clásica en bc58b9b dio medianas pareadas de 1,14138169 y 1,28692122. En 07ac8865 confirmé además un temporal vacío tras el primer fallo de cierre. Este dictamen se limita a O. La corrección de constructores y la salida de archivos requieren cortes propios.

| Fase | Resultado | Evidencia |
|---|---|---|
| Historia de 0.1.0 y 0.2.0 | PASS | [Relectura de los tres manifiestos y del control de alteraciones](../bench/migration/results-d/A/history/log.json) |
| Integridad de las muestras de C | PASS | [27 alteraciones rechazadas sobre una copia](../bench/independent/original/negatives-c.txt) |
| Umbral de C con el banco `a82de5757f9f34ff0c2bda4d2373d3a22c5645d4` | FAIL | [Cuatro excesos repetidos](../bench/independent/original/verdict-c.json) |
| Fuentes, contratos, reservas y exactitud de D | PASS | [Registro independiente](../bench/independent/original/controls.json) |
| Umbral de D con el banco `dc67178913aa3ad962fd4f3988de6bd37b0e4f96` | FAIL | [Dictamen recalculado](../bench/migration/results-d/decision.json) |
| Capacidad y escalado de D | PASS | [Sin crecimiento repetido de 8 a 128 MiB](../bench/migration/results-d/growth.tsv) |
| Explicación completa de la memoria de D | FAIL | [18 subidas persistentes y sus controles](../bench/independent/original/contrast/rss.tsv) |
| Publicación del ejemplo en 07ac8865 con fallo del primer cierre | FAIL | [Cierres de B](../bench/migration/results-d/B/files.json) |

## Procedencia

Seguí la [propuesta](propuesta-migracion.md) y las [condiciones de B](validacion-propuesta-migracion.md). Verifiqué los compiladores con la revisión del repositorio, el ejecutable resuelto, su SHA-256 y la salida JSON de `nexo version`. A corresponde a [bc58b9b20bae1bdea09893579591d61b54f5f867](../bench/migration/results-d/A/compiler.json) y B a [07ac8865adada732f82f264d90a5fce9d33709a0](../bench/migration/results-d/B/compiler.json). Ambos informan 0.9.0 y `dirty=false`. Los SHA-256 de los compiladores fueron `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910` en A y `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` en B. [Dos identificaciones negativas](../bench/migration/results-d/identity-controls.json) comprueban el rechazo del compilador contrario.

Extraje por separado los 175 archivos del árbol `ccfea930d10c9d0f1ac21b13c909d3853d2548ec` para cada compilador. La huella del listado ordenado fue `3e3e971bb7c27ee05eb9381637c73978a4c2357316e93bbcc04f744848dfb390`. El banco verificó los archivos generados desde [A](../bench/migration/results-d/A/binaries.json) y [B](../bench/migration/results-d/B/binaries.json), incluidos los de los [constructores en A](../bench/migration/results-d/A/init-build.json) y [B](../bench/migration/results-d/B/init-build.json). Los trabajadores, su C emitido, los nombres de función y las plantillas expandidas coincidieron por SHA con los del mismo compilador en C. Los instrumentos de medida se fijaron en `7c71b8e28c911671fb9f053af4d4670085027334` y el verificador en `a82de5757f9f34ff0c2bda4d2373d3a22c5645d4`. El árbol de trabajo ya tenía bloqueos de otra corrección. Cotejé los 23 instrumentos con los objetos de Git de ambos cortes. La [adaptación de lectura](../bench/independent/original.py) toma los bloqueos de la extracción O comprobada y conserva las consultas Git en el repositorio. Volví a leer el resultado con el verificador del propio corte de C en otro directorio.

Hay diferencias de identidad ELF en herramientas auxiliares. No usé binarios de C para la campaña de D.

- Los [92 archivos de generación](../bench/migration/results-d/assets.json) y los datos generados coinciden con los de C. Para `c-worker` contrasté mi [medición ELF](../bench/independent/original/contrast/generator.json) con el apartado `previous` del [registro de O](../bench/correction/results-c/preparation/O/report/generator.json). En los dos ELF de 247.808 bytes coincidieron las tres regiones externas a la ruta con su relleno y al identificador de compilación, además de `.text` con SHA-256 `371b54ed1485d767f67bd1a7b50fbba3c317797780c6fd3d9d6500a4ffddbf21`.
- En [el control de E/S](../bench/independent/original/io-control.json) reproduje el SHA-256 de C cambiando solo la etiqueta de ruta de `assert` al compilar una copia en D. Fuera de los 20 bytes del identificador ELF solo cambió la letra del árbol en el desplazamiento 8246. La sección `.text` dio `d4424d33240274c3e0278f313cf77a440a9b724970354c2dd3cdfebdf73e9dc4`.
- Para las cuatro [sondas de Save](../bench/migration/emitted.py) repetí en privado la compilación de `save.c` de la función `save` añadiendo `-fmacro-prefix-map` desde el directorio absoluto del paquete en el árbol `-d` hasta la misma etiqueta terminada en `-c`. Sin ejecutar esas copias, sus huellas reprodujeron los cuatro campos `save.sha` de C. Al comparar cada copia con el auditor original de D, fuera del identificador ELF solo difirió una letra de ruta. Los auditores ejecutados originalmente registraron 0, 5, 5, 5 y 4 reservas para entregas de 0, 1, 1024, 65.535 y 65.536 bytes.

| Sonda de Save | Byte de ruta desde cero | SHA-256 de `.text` |
|---|---:|---|
| Ejemplo A | 81.030 | `ffa790877cdb7abc67de2c717ad77f966f4feb8652ef6d3a2cb6da1773bb551e` |
| Trabajador A | 126.110 | `543d4719e8b37d4cf95c76bdc9cf66a83e16cbeb41534882a74dd1d4ec8a4a95` |
| Ejemplo B | 81.030 | `8acdf49a6b63e6df360b7f8b678f0cf2e718f5c429f33dfb069fcef08c50f646` |
| Trabajador B | 126.110 | `320f7fb15d9da6e2f0603ebf56e0dd7ebfbeb3fe0d2d12a85c4caea8beff7351` |

Los verificadores históricos confirmaron 2180 configuraciones, 19.620 muestras, 2664 controles y 341 flujos de 0.1.0. Para 0.2.0 conservaron los 243 + 135 lotes de C y 243 + 162 de D y rechazaron las siete alteraciones. La revisión mantuvo las alertas anteriores sin cronometrar de nuevo las campañas históricas.

Al auditar [la rutina de C en B](../bench/migration/results-c/B/routine/log.json) hallé dos pasadas de los ocho comandos del paquete raíz. Mi primera comprobación de formato esperaba una sola. Verifiqué las cuarenta entradas y ambas pasadas. Solo variaban la duración impresa de las pruebas y su huella. Los resultados y las 24 comprobaciones de clientes eran coherentes. El [lector](../bench/independent/readback_api.py) acepta esa duplicación comprobada exclusivamente en dicho registro. En D exige 32 entradas por lado. Esa repetición de comprobaciones funcionales queda fuera de los lotes comparados.

## API y consumidores

En [A](../bench/migration/results-d/A/routine/log.json) y [B](../bench/migration/results-d/B/routine/log.json) pasaron las 20 pruebas de la biblioteca y siete de documentación. `stream`, `consumer` y `bench/nexo` pasaron cada uno una prueba de código y otra documental, así como comprobación, formato, costes, confianza, bloqueo y construcción nativa. El adaptador de [compatibilidad en B](../bench/migration/results-d/B/compat/adapter.json) cambió únicamente la revisión que espera el comprobador original. Alterar `engine.n` invalidó los tres bloqueos. Cambiar documentación o código de un cliente no invalidó el bloqueo del paquete. El ejemplo rechazó 0.1.0 con NX-E1311 y aceptó 0.2.0 exacta. El cliente clásico compiló con ambos compiladores.

En la [interfaz](../bench/migration/results-d/B/routine/package/doc.json) hay 29 elementos, ocho en `compression.binary`. Los 24 casos de `Kind` y los dos de `InitError` mantienen su orden. De las [119 funciones analizadas](../bench/migration/results-d/B/routine/package/costs.json), 90 nunca reservan con garantía verificada, 25 quizá reserven según estimación y tres siempre reservan con garantía verificada. La última, `engine.TryFill`, conserva incertidumbre en la definición genérica y reserva posible en sus tres usos. Los constructores mantienen `no_io`, `no_block` y `no_suspend`. Los cuatro avances, siete inicializadores, enteros, sumas, cotas y límites conservan además `no_alloc` y un máximo de cero reservas. La [confianza del paquete](../bench/migration/results-d/B/routine/package/trust.json) se limita al preámbulo y a cuatro operaciones de listas o memoria, sin enlaces externos. En los clientes, `file_finish` se añadió al conjunto de símbolos de ejecución en B. El [ejemplo](../bench/migration/results-d/B/routine/consumer/trust.json) pasó de 22 a 23, el [trabajador](../bench/migration/results-d/B/routine/nexo/trust.json) de 21 a 22 y el [cliente de flujo](../bench/migration/results-d/B/routine/stream/trust.json) de 14 a 15. En este último `Run` perdió la inferencia de `no_block` por la impresión. Las promesas expresas siguen satisfechas.

Los negativos rechazaron reservas impropias, el acceso a campos y módulos privados y el uso no admitido de `OrErr`. Con éxito genérico y sustitución mediante [I64](../bench/migration/results-d/B/probes/OrErr-I64.json) o [InitError](../bench/migration/results-d/B/probes/OrErr-compression.InitError.json) se reprodujeron NX-E0412, NX-E0415 y NX-E0413 de [#83](https://github.com/Hackerprod/Nexo/issues/83). Los casos concretos y `MapErr` pasaron en nativo e intérprete. `TryFill` traduce con éxito concreto `()`. Estos ensayos caracterizan lo que acepta el compilador y las promesas estáticas. La recuperabilidad se comprueba además sobre rechazos reales.

## Reservas, fallos y recuperación

En los [controles de A](../bench/migration/results-d/A/compat/pressure.tsv) y [B](../bench/migration/results-d/B/compat/pressure.tsv) los constructores clásicos terminaron con 101 en los 22 rechazos de memoria por revisión. El camino recuperable soportó 88 denegaciones. Separé 44 con listas del cliente y 44 sin ellas y comprobé con las direcciones y tamaños de cada traza que se devolvían las reservas vivas. Hubo 136 devoluciones del códec, 88 del cliente y 22 reconstrucciones. La [extensión](../bench/migration/results-d/B/extra.json) mantuvo 65.537 bytes del cliente con patrón `i % 251` y produjo 144 rechazos, 243 liberaciones y 48 reconstrucciones. En las doce rutas por familia pasaron 384 combinaciones de límites inclusivos y se rechazaron 372 negativas antes de reservar. Comprobé la liberación en orden inverso del prefijo ya adquirido. Los controles de presión no prometen respaldo físico para cada página ni se usan como mediciones ordinarias de RSS.

La [comprobación de capacidad](../bench/migration/results-d/B/capacity.tsv) cubrió por compilador y configuración de GCC 24 estados, 88 reservas y 1.206.162 avances. La [sonda de direcciones](../bench/migration/results-d/B/addresses.tsv) añadió doce estados, 44 reservas, 76 avances y 30 errores previstos. Se mantuvieron dirección, longitud, capacidad, ancho y número de reservas en las llamadas correctas, en los reintentos tras un destino vacío y en los errores. Los bytes útiles fueron 44.110 para el lector, 65.542 para Store y 753.670 para Fast. En línea se usaron respectivamente 504, 248 y 248 bytes.

La [sonda adicional de D](../bench/independent/states.c) usa sus propios cortes. Por eso se comparan las decisiones, destinos y huellas entre los ejecutables de este corte con las mismas entradas. Se preservan los recuentos históricos como mínimos. Cada ejecución mantuvo también el contenido inicial, los bordes del destino, las listas vivas sin solapamientos y el reintento después de errores de argumento. El controlador se detiene si aparece un diagnóstico de ASan o UBSan, si se excede el plazo o si diverge una sola tabla o la huella de los registros completos.

| Por combinación de compilador, familia y modalidad de GCC | Flujos | Éxitos | Llamadas | Reservas |
|---|---:|---:|---:|---:|
| Entrada corta, zlib 1.4 | 900 | 258 | 574.541 | 5.748 |
| Entrada corta, zlib de Python 1.3.2 | 900 | 258 | 574.542 | 5.748 |
| Bloques de 4 MiB + 101 bytes | 132 | 60 | 842.023 | 564 |
| Máximos reales, solo `NX_PLAIN` | 6 | 4 | 245.745 | 30 |

Los dos conjuntos de entradas cortas se generaron con métodos distintos. Cambió el contenido comprimido en 84 lecturas de nivel cero de los vectores de 98.321 y 65.537 bytes. En el primer vector se añadieron cinco bytes de entrada. Solo el caso 511 necesitó un paso más. Ambos lectores señalaron `OutputLimit` en el bit cero al agotar el presupuesto, en el byte 98.332 con zlib C y 98.337 con la representación de Python. El [lector de registros](../bench/independent/readback_api.py) comprueba los dos cursores y la igualdad del resultado global, incluidos el tamaño y el CRC de cada salida correcta.

En [A](../bench/independent/original/A/states/ceilings.tsv.gz) y [B](../bench/independent/original/B/states/ceilings.tsv.gz) probé el límite inferior inmediato, la igualdad y el exceso de un byte por dirección bajo 96 MiB de espacio virtual y con destinos de 4097 bytes. El flujo raw consumió exactamente 67.108.864 y entregó 67.103.744. Con un cero adicional señaló `InputLimit` en el byte 67.108.864, bit cero. El gzip de 1.171.389 bytes entregó 268.435.456 ceros, contrastados por tramos. Un cero más antes del cierre produjo `OutputLimit` en el byte 1.171.380, bit seis del primer miembro. El [segundo juego del banco](../bench/migration/results-d/B/limits.json) usa otras particiones y un máximo de 128 MiB de espacio virtual. Conservé ambos juegos.

## Aritmética, cortes y oráculos

La [comprobación de D](../bench/independent/arithmetic.c) usa 10.000 iteraciones sobre el C emitido de `stream` y verifica las ocho operaciones de enteros, 80.000 accesos correctos y otros tantos rechazados. Incluí desplazamientos desalineados, el extremo corto de un byte, I64 mínimo y máximo y destinos con centinelas. Contrasté CRC-32 y Adler-32 por cortes, el vector `123456789`, las colas alrededor de 4096 bytes y 10.000 sumas de ISIZE módulo 2³². La búsqueda con enteros de 128 bits sitúa el último tamaño admitido por `EncodedBound` en 9.221.683.496.175.544.441 para raw, en 9.221.683.496.175.544.435 para zlib y en 9.221.683.496.175.544.423 para gzip. El sucesor de cada uno da `SizeOverflow`. Un tamaño negativo da `InvalidArgument`.

Las sondas del banco compararon entre nativo e intérprete 8342 resultados aritméticos y 76 casos dirigidos de pasos y errores, incluida la distinción entre identificador ausente y `Some(0)`. Los [2880 casos de IDAT](../bench/migration/results-d/B/probes/idat.json) dieron 1080 éxitos, 720 rechazos de Adler, 720 de entrada y 360 por datos sobrantes. En [A](../bench/migration/results-d/A/cross/log.json) y [B](../bench/migration/results-d/B/cross/log.json) coincidieron 726 lotes directos con sus equivalentes emparejados al cotejar entrada, respuesta y salida. Se conservaron las 36.532 lecturas y límites, 4026 escrituras, 250 coincidencias externas, cuatro rechazos de Go y 15 particiones PNG.

Usé [Python y zlib 1.3.2, GNU gzip 1.13, Go 1.27.5 y Rust 1.99.1](../bench/migration/results-d/A/cross/versions.json) y los archivos verificados de zlib 1.4 y libdeflate 1.27. Las dos zlib cuentan como una sola familia. Los oráculos mantuvieron 4 MiB de entrada y de salida descomprimida. Las mutaciones Nexo conservaron 64 KiB por sentido, 4096 bloques, 32 miembros y 16 KiB por cabecera. Por semilla se cruzaron 1024 entradas en ambas direcciones y se comprobaron 10.000 mutaciones distintas.

| Semilla | Aceptaciones | Distancia sin historia en Rust | Banderas reservadas en Go | 286/287 en libdeflate | Rama unitaria en libdeflate |
|---|---:|---:|---:|---:|---:|
| `0x19501952` | 1821 | 62 | 1 | 1 | 0 |
| `0xd1950202` | 1715 | 75 | 1 | 4 | 1 |
| `0xd1951207`, nueva de D | 1778 | 78 | 7 | 3 | 0 |

El [lector de bits de D](../bench/independent/decisions.py) reconstruyó las 145 divergencias anteriores y las 88 nuevas desde las entradas y salidas conservadas, verificando tanto el cursor de la decisión como la salida del otro motor. En [A](../bench/independent/original/A/proof.json) y [B](../bench/independent/original/B/proof.json) se indica para cada caso la causa, la posición, el miembro, el motor y las huellas. A igualdad de entrada coincidieron Nexo y las dos zlib. Comparé también las secuencias completas de los clientes directo y emparejado.

## E/S y cierres

Los [33 casos de A](../bench/migration/results-d/A/files.json) y [33 de B](../bench/migration/results-d/B/files.json) incluyeron FIFO, límites del búfer, miembros sucesivos, centinelas y errores de operación. En un directorio privado provoqué un aviso de EIO tras el cierre real con el auxiliar de prueba, tanto en el ejecutable nativo como en el intérprete. Repetí el control en nativo con `strace`, que suprime la llamada inyectada. Estos ensayos comprueban la reacción del programa a los errores anunciados.

| Ordinal de cierre | A | B |
|---|---|---|
| 1, creación | Publica el byte A y sale con 0 | Sale con 1 y −9299. No publica. Deja un `.part` de cero bytes |
| 2, entrega | Publica el byte A y sale con 0 | Sale con 1 y −9299. No publica. Elimina el temporal |
| 3, fuera del recorrido | Publica el byte A y sale con 0 | Publica el byte A y sale con 0 |

Los tres controles del primer cierre de B conservaron el residuo con la huella de un archivo vacío. El error se devuelve antes de que actúe la limpieza del ejemplo. El doble fallo de renombrar y eliminar dejó en ambas revisiones un temporal con contenido y mantuvo el código primario −9299. En el caso de escritura parcial se notificó el error y se eliminó el temporal.

La [consola y lectura de A](../bench/migration/results-d/A/stdio.json) dieron ocho indicadores falsos de conservación de reserva en la sonda adicional y doce en la oficial, todos del intérprete. En [B](../bench/migration/results-d/B/stdio.json) coincidieron los dos motores. La tubería abierta preservó los 256 bytes. Al cerrarla, el ejecutable nativo de A terminó por SIGPIPE y los otros tres procesos detectaron −9002 al vaciar. En `/dev/full` se obtuvo −9207 en los cuatro.

Las incidencias [#88](https://github.com/Hackerprod/Nexo/issues/88) y [#90](https://github.com/Hackerprod/Nexo/issues/90) afectan a la comprobación de existencia durante el renombrado y a la creación del temporal. Son riesgos distintos del error de cierre. La prueba completa de esos dos puntos se reserva al ensayo de archivos. GitHub sitúa la corrección de ambos en [2ea19c5](https://github.com/Hackerprod/Nexo/commit/2ea19c52ff00a880e3b920b76f105ff5e56354b7), posterior a 07ac8865.

## Muestras y umbrales

La preparación verificó 425 claves con el mismo SHA-256 de [A](../bench/migration/results-d/A/cases.json) y [B](../bench/migration/results-d/B/cases.json), `6577b7e84b0b814c9849d566ccba11557a3cc2b2faf72297b00935151747d273`. Fast raw produjo 6708 bytes en Z (0,64 %), 11.897 en P (1,13 %) y 329.048 en L (30,43 %), con 4064, 4123 y 122.349 referencias LZ77. En R generó 32 bloques almacenados. Store utilizó únicamente almacenados. En la [lectura dinámica zlib de P](../bench/migration/results-d/B/io.json) el trabajador hizo 19 aperturas y copió 1024 bytes para adaptar una entrega al archivo.

`Own` en memoria completa y mensajes, los constructores y el ejemplo usan los límites predeterminados. `Work` en destino preasignado, flujos, archivos y RAM permite 512 MiB por sentido. El sumidero termina antes de construir. Las trazas de la ruta [clásica](../bench/migration/results-d/B/traces/classic.json.gz) y de la [recuperable](../bench/migration/results-d/B/traces/checked.json.gz) comprobaron tres ciclos completos por configuración antes del reloj. En [P de constructores](../bench/migration/results-d/B/init.json) hubo 258, 514 y 258 pasos para el lector, Store y Fast con segmentos de 4096 bytes. El zlib de 7039 bytes difiere del de igual longitud en el banco general.

La máquina registró un AMD EPYC 9V74, cuota de cuatro CPU, 16 GiB, Linux 6.18.64 x86-64, glibc 2.41 y páginas de 4096 bytes. Se usaron Python 3.12.14, GCC 14.2.0 y binarios optimizados con `--no-hot`. El reloj se ejecutó sin instrumentación ni ajustes del asignador de las pruebas de presión. El entorno de cada hijo quedó limitado a `PATH=/usr/bin:/bin`, `LC_ALL=C` y `TZ=UTC`.

Las [dos series de D](../bench/migration/results-d/events.jsonl) se ejecutaron sin interrupciones en la CPU lógica 0. La principal duró de 12:02:31,077 a 12:25:51,759 UTC y la réplica de 12:25:54,760 a 12:37:09,232 UTC. Cada lote, incluidos los dos calentamientos por configuración, acumuló al menos 250 ms. Cada par aportó 16 cocientes válidos con ocho observaciones por orden. Se midieron operaciones completas mediante `time.Ticks`. Para el ejemplo se acumularon tiempos monotónicos externos de procesos nuevos. La comprobación de archivos y su retirada quedaron fuera. Los datos de memoria estuvieron residentes. Para archivos se usó la caché del sistema sin sincronización explícita con disco. En flujo se midió también la huella y se publicó el sumidero aparte.

Barajé en cada ronda las 106 claves iniciales, 115 configuraciones por compilador. Las semillas de [C](../bench/migration/results-c/system.json) y [D](../bench/migration/results-d/system.json) fueron `0x1951c307` y `0x1951d307` más la ronda. En cada réplica se sumó 1000 y se invirtió el orden inicial. Las claves se repitieron completas por cualquier exceso temporal o aumento de la mediana de RSS, acoplando 8 y 128 MiB. La RAM queda fuera del criterio de velocidad.

| Serie | Lotes | Claves | Pares de tiempo | Mediana superior a 1,10 | Intervalo incluye 1 | Llega a 1,10 | Órdenes discordantes | Subidas de RSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C, inicial | 4140 | 106 | 121 | 7 | 119 | 88 | 51 | 18 |
| C, réplica | 936 | 21 | 34 | 7 | 31 | 31 | 15 | 14 |
| D, inicial | 4140 | 106 | 121 | 10 | 113 | 93 | 60 | 36 |
| D, réplica | 1656 | 38 | 56 | 3 | 53 | 41 | 24 | 27 |

Los [tiempos, MiB/s, tamaños y MAD](../bench/migration/results-d/summary.tsv) y los [cocientes por ronda, órdenes, mitades y deriva](../bench/migration/results-d/ratios.tsv) se recalcularon a partir de los lotes [iniciales](../bench/migration/results-d/main.jsonl) y [repetidos](../bench/migration/results-d/repeat.jsonl). En D la deriva entre mitades superó el 10 % en valor absoluto respecto a 1 en 54 de los 121 pares iniciales y 22 de los 56 repetidos. De los 103 pares iniciales entre compiladores, 98 intervalos incluyen 1 y 77 alcanzan 1,10. Conservé todos los valores extremos. El contraste exacto usa la mediana de los 16 cocientes de nanosegundos por operación, con umbral estrictamente superior a 11/10. La prueba de frontera distingue 11/10 de 11/10 + 10⁻²⁰ aunque su representación a ocho decimales coincida.

La tabla reúne todos los pares con alguna alerta temporal en las cuatro series. `rec` es recuperable, `cl` es clásico y B/A sin calificativo compara los trabajadores ordinarios. Un guion indica que el grupo no entró en la réplica. Las cifras en negrita identifican excesos repetidos por el mismo revisor. Las huellas de los sumideros se abrevian aquí y figuran completas en el [contraste por par](../bench/independent/original/contrast/pairs.tsv).

| Clave | Prueba / referencia | C | C réplica | D | D réplica |
|---|---|---:|---:|---:|---:|
| `archivos.c.gzip.L.-.nexo.1` | B/A | 1,00296584 | — | 1,11912211 | 1,08556004 |
| `archivos.d.gzip.R.dynamic.nexo.-` | B/A | 0,98335370 | — | 1,14926248 | 1,03729115 |
| `archivos.d.gzip.Z.dynamic.nexo.-` | B/A | 1,10756684 | 0,89442480 | 1,02911925 | — |
| `flujo64.d.raw.R.stored.nexo.-` | B/A | 0,99204009 | — | 1,15236862 | 1,03476666 |
| `inicio.D-create` | rec A / cl A | **1,11667295** | **1,17276583** | 1,13430755 | 1,09894906 |
| `inicio.D-create` | rec B / cl B | 1,09446042 | 1,12900012 | 1,24757438 | 1,05283841 |
| `inicio.D-empty` | rec A / cl A | 1,09007978 | 1,12664766 | **1,14138169** | **1,28692122** |
| `inicio.D-empty` | rec B / rec A | 1,13821931 | 1,08428678 | 1,07846736 | 0,93851243 |
| `inicio.D-empty` | rec B / cl B | **1,19672662** | **1,16080632** | 1,19099380 | 1,08998791 |
| `inicio.D-empty` | cl B / cl A | 1,06863574 | 1,10313583 | 0,90805200 | 1,07681412 |
| `inicio.F-create` | rec B / rec A | 1,03655771 | — | 0,96283202 | 1,20729198 |
| `inicio.F-create` | rec B / cl B | 1,07981457 | — | 1,13823536 | 1,03638162 |
| `inicio.S-create` | rec A / cl A | **1,10562112** | **1,15809485** | 1,06151911 | 0,92629516 |
| `inicio.S-create` | rec B / cl B | **1,16385216** | **1,14968880** | 1,07181457 | 1,08372677 |
| `memoria.c.raw.P.-.nexo.1` | B/A | 1,00121400 | 1,00912373 | 1,07302037 | 1,19791990 |
| `mensajes.c.raw.m32769.-.nexo.1` | B/A | 0,96751956 | 0,93810377 | 1,15481177 | 0,95673093 |
| `sumidero.4096.8ffdf7e6` | B/A | 1,11957726 | 0,99123667 | 0,93723056 | — |
| `sumidero.65536.b3014630` | B/A | 1,01646324 | — | 1,14884344 | 0,92282015 |

En las primeras series de C y D coincidieron los excesos de creación de lector en A y de lector vacío en B, siempre recuperable frente a clásico. En C además persistieron ambos de creación de Store. En D persistió únicamente el **lector vacío recuperable frente al clásico en A**. Cambiar el compilador entre A y B por sí solo no produjo un bloqueo repetido de tiempo. En la réplica de D aparecieron alertas nuevas de creación Fast recuperable B/A y de Fast raw P en memoria completa. Se conservan. El cociente entre las medianas pareadas de D y C en los 121 contrastes iniciales recorrió de 0,83712897 a 1,19357976. La variabilidad y el cambio de claves afectadas impiden atribuir un tamaño estable de efecto a cada operación.

| Lector vacío en A | Clásico, ns y MAD | Recuperable, ns y MAD | Mediana de cocientes | Cuarto a decimotercero | Órdenes AB y BA | Primera y segunda mitad |
|---|---|---|---:|---|---|---|
| D, inicial | 1443,87 ± 152,01 | 1580,18 ± 142,52 | 1,14138169 | 0,86363326 a 1,25765181 | 1,02641888 y 1,17426269 | 1,01698139 y 1,20055795 |
| D, réplica | 1386,63 ± 113,31 | 1609,01 ± 118,53 | 1,28692122 | 1,03184452 a 1,42719509 | 1,34868428 y 1,16458976 | 1,27071734 y 1,30608622 |

Las dos columnas de latencia dan mediana y desviación absoluta mediana en nanosegundos. Dividir esas medianas perdería el emparejamiento. El intervalo de orden 4 a 13 tiene [cobertura por par](../bench/independent/original/contrast/readback.json) de 97,873 % bajo independencia y continuidad. Para superar un umbral con su extremo inferior hacen falta al menos 13 de 16 observaciones superiores. La potencia binomial es 59,81 % y 93,16 % para probabilidades individuales de 0,8 y 0,9. Hay dependencia temporal, empates posibles y multiplicidad. Cuando el intervalo incluye 1 no se puede afirmar una ventaja. Cuando alcanza 1,10 no se descarta una pérdida del 10 %. El bloqueo se rige por las dos medianas, incluso con esa incertidumbre.

## Perfiles y constructores

Después de las dos series se recopilaron [22 perfiles](../bench/migration/results-d/profiles/index.json) para las ocho claves con alerta inicial, en ambas ramas y familias cuando correspondía. La [tabla por símbolo](../bench/independent/original/contrast/profiles.tsv) identifica la procedencia y el primer puesto en cada listado. Para el lector vacío en A, `Work` recibió el 88,24 % de las muestras clásicas y el 50 % de las recuperables, con el 20 % adicional de estas últimas en `TryNewTables`. Destacaron `Writer_Seal` en gzip de L y el mensaje de 32.769 bytes, `Tree_Read` en la lectura de R en archivo y `Decoder_Advance` en el flujo almacenado. El sumidero quedó en `Work`, que incluye FNV. Con resolución de 10 ms aparecen perfiles breves con cero muestras o porcentajes redondeados de 100,01 %. Este muestreo instrumentado no permite cuantificar por sí solo el sobrecoste de la serie ordinaria.

Los [24 controles con Callgrind y cuatro ejecuciones del mínimo](../bench/independent/original/diagnosis/counts/counts.tsv) reprodujeron la tabla de C byte a byte con binarios de D. Los recuentos propios de `Work` para el lector vacío coincidieron en A y B. Corresponden a tres ciclos. Los accesos directos de pila son los que tienen desplazamiento negativo explícito desde `rbp`.

| Familia | Instrucciones | Lecturas | Escrituras | Lecturas y escrituras directas en pila | Sitios y bytes de `rep movs` |
|---|---:|---:|---:|---|---|
| Clásica | 6088 | 3845 | 5216 | 126 y 498 | 20 y 28.896 |
| Recuperable | 5833 | 4484 | 5012 | 198 y 738 | 24 y 33.624 |

Hay 4728 bytes adicionales transferidos en esos tres ciclos, también al crear el lector sin utilizarlo. El recuento de una función depende de qué auxiliares integre GCC. El [mínimo independiente de #87](../bench/diagnostico/pass.n.in) permite observar otra transferencia de valores sin utilizar el códec. Extraer el éxito con `?` y devolver `Ok(move state)` elevó los bytes transferidos por `rep movs` de 2360 a 3584 en A y de 1976 a 3200 en B. Son tres copias de 408 bytes del valor en línea. No se duplicó el almacenamiento de la lista. Las dos variantes del mínimo mostraron `4 2` en el intérprete y `2 2` en nativo, ambos con capacidad suficiente para dos elementos. La transferencia adicional es verificable. Su contribución exacta al tiempo sigue sin aislar.

Según GitHub, [#87](https://github.com/Hackerprod/Nexo/issues/87) se cerró con [e7a1ce8](https://github.com/Hackerprod/Nexo/commit/e7a1ce845e7b8fa4631602ec0acd871c06bf1571). Tanto ese cambio como el de #88 y #90 son posteriores al compilador B. En este corte no ejecuté ni medí esas revisiones posteriores.

## Memoria

El [protocolo original](precision-memoria-archivos.md) usa los aumentos de mediana de `rss` para seleccionar la réplica de O. `idle` y `empty` se publican por separado. La prueba posterior de producto amplía ese criterio. Aquí se conserva el criterio de O. Cada máximo proviene de `wait4` sobre un hijo. El control sin códec toca los datos y destinos pertinentes y el control vacío lanza un proceso aparte.

De las 36 alertas de D, 18 persistieron. De las diez persistentes de C, tres también persistieron en D. Son flujo gzip L a 4096, Fast raw Z en memoria y Fast gzip Z a 8 MiB. La [tabla de máximos](../bench/independent/original/contrast/rss.tsv) incluye los 61 contrastes de la unión de subidas de las dos series de D, los diez casos de C y las doce comparaciones por escala. Para cada contraste se guardan las medianas de cada lado y sus diferencias en los tres campos por separado. Las siguientes son las 18 diferencias persistentes en KiB, prueba menos referencia, en procesos distintos.

| Clave | Prueba / referencia | RSS inicial | RSS réplica | Sin códec inicial | Sin códec réplica |
|---|---|---:|---:|---:|---:|
| `conocido.d.raw.R.stored.nexo.-` | B/A | +12 | +8 | +6 | −6 |
| `flujo4.c.gzip.L.-.nexo.1` | B/A | +10 | +6 | −6 | −10 |
| `flujo4.c.zlib.P.-.nexo.1` | B/A | +12 | +4 | −16 | +8 |
| `flujo64.c.raw.R.-.nexo.0` | B/A | +8 | +2 | +14 | −2 |
| `flujo64.d.raw.R.stored.nexo.-` | B/A | +8 | +6 | +18 | −4 |
| `inicio.D-empty` | rec B / cl B | +4 | +4 | +12 | +6 |
| `inicio.F-P` | rec A / cl A | +24 | +28 | +22 | +14 |
| `inicio.F-P` | cl B / cl A | +20 | +20 | +14 | +10 |
| `inicio.S-P` | rec A / cl A | +20 | +20 | +32 | +18 |
| `inicio.S-P` | cl B / cl A | +12 | +20 | +10 | +28 |
| `inicio.S-create` | rec B / cl B | +2 | +4 | +6 | 0 |
| `inicio.S-empty` | rec B / cl B | +4 | +4 | +6 | +6 |
| `memoria.c.raw.Z.-.nexo.1` | B/A | +10 | +16 | +4 | −4 |
| `ram.c.gzip.R128.-.nexo.1` | B/A | +2 | +8 | −2 | −12 |
| `ram.c.gzip.Z128.-.nexo.1` | B/A | +4 | +2 | −10 | +8 |
| `ram.c.gzip.Z8.-.nexo.1` | B/A | +8 | +8 | 0 | +6 |
| `sumidero.4096.299f4172` | B/A | +2 | +8 | −2 | 0 |
| `sumidero.4096.5ffbf290` | B/A | +4 | +4 | −8 | +6 |

El control vacío dio medianas de 384 KiB en esos pares. Las nueve subidas nuevas de réplica fueron ocho contrastes de constructores (+4 a +12 KiB) y una de escalado de Fast. En las [comparaciones de 8 a 128 MiB](../bench/migration/results-d/growth.tsv) no persistió ninguna subida. En gzip R con B, Store pasó de +6 KiB en la principal a −2 KiB en la réplica y Fast de −22 a +14 KiB. Con Z, Fast en B dio −60 y −64 KiB. Se reutilizaron fuente y destino, con límites independientes del volumen transferido.

### Qué explican las capturas

Repetí fuera de reloj las [66 capturas funcionales](../bench/independent/original/diagnosis/pages/pages.tsv) y las [diez de flujo sin archivo de comprobación](../bench/independent/original/diagnosis/flow/pages.tsv) de las claves de Fast de C y el control de 128 MiB. Con el índice aún vivo se observaron 12 KiB de pila del trabajador en A y 16 en B en memoria completa, mensajes y flujo sin archivo. La captura con archivo en flujo dio 16 en ambos. La pila inicial osciló entre 8 y 16 KiB.

La [disposición observada](../bench/independent/original/diagnosis/layout.json) coincidió con la de C. En los [prólogos](../bench/independent/original/diagnosis/pages/index.json) aparecen 1624 bytes en `Main` de A frente a 312 en `Main` y 3144 en `Run` de B. En los doce cuerpos de C de ese diagnóstico no cambió la lógica. En el otro conjunto de [cuerpos de A](../bench/migration/results-d/A/emitted.json) y [B](../bench/migration/results-d/B/emitted.json) sí cambiaron `Copia` y `Raw_Copy`. La integración diferente por GCC es compatible con la página adicional de pila.

Para auditar **todas** las alertas de D recogí además [464 observaciones completas](../bench/independent/original/memory/pages.tsv) en hijos nuevos, sobre [48 claves](../bench/independent/original/memory/setup.json). Hay dos rondas de operación y control, más ocho procesos vacíos. Las 1092 capturas se distribuyen en 456 de liberación de pila, 320 de salida, 156 de desasignación grande, 72 del índice, 72 del destino y 16 de la entrada. En [el registro 96](../bench/independent/original/memory/0096.json.gz) se conserva además un primer intento parcial, PID 616172. En el control clásico de Store P en A faltó la fase del destino. El PID 616184 aportó juntas las tres fases exigidas, con la misma respuesta y 1792 KiB en ambos hijos. Las dos capturas parciales se comprobaron aparte.

Para cada PID se conserva el máximo al esperar, el máximo y el residente de `status` en cada fase y los mapas de `smaps`. Los [603 contrastes entre fases homólogas](../bench/independent/original/contrast/maps.tsv) desglosan la pila del hilo, la inicial, el resto de memoria anónima y montón, la imagen del programa y el resto de mapeos. Se verifica por hijo y fase la igualdad

`wait4 = suma de mapas + (wait4 − VmHWM) + (VmHWM − VmRSS) + (VmRSS − suma de mapas)`.

- Coincidieron `VmRSS` y la suma de mapas en las 1092 capturas, también por componente anónimo y de archivo. El montón y las demás regiones anónimas fuera de la pila del hilo dieron diferencias nulas en los 603 contrastes. La diferencia de esa pila fue 0 o +4 KiB, siempre 0 al comparar escalas.
- En las 36 comparaciones de operación al liberar pila de las 18 alertas persistentes, la pila inicial difirió entre −8 y +8 KiB, la imagen entre −24 y +8 KiB y los demás mapeos dieron cero. La diferencia de `wait4` varió de −24 a +36 KiB. También hubo diferencias de −28 a +32 KiB en los controles sin códec.
- En Fast raw Z, al liberar la pila se vieron +4 KiB del hilo en ambas rondas, con las demás regiones iguales. El contraste en `VmHWM − VmRSS` dio +32 y −24 KiB. Los máximos de esos hijos difirieron en +36 y −20 KiB, respectivamente. Una diferencia de pila constante no determina la diferencia de máximos.
- En `inicio.F-P` recuperable frente a clásico de A, la subida ordinaria fue +24 y +28 KiB. En la primera captura de liberación la imagen aportó +4 KiB y la diferencia de `VmHWM − VmRSS` otros +28. En la segunda hubo +8 de imagen, +4 de pila inicial y +16 del mismo término. El máximo difirió en +32 y +28. Los controles sin códec difirieron en +32 y +8. No se descontaron los controles de los máximos.
- Los ocho vacíos instrumentados devolvieron 384 KiB al esperar y 548 o 552 KiB en `VmHWM` al capturar la salida. La disparidad observable incluso en vacío impide identificar ambos contadores. Los términos de la igualdad sirven para localizar diferencias y no permiten asignar una causa física a cada unidad de RSS.

**Capacidad y escalado pasan. La memoria ordinaria queda sin aprobar.** Las capturas muestran una página adicional de pila en rutas concretas y variaciones de imagen y contabilidad. No hay indicios de aumento del estado interno en las fases observadas. Los máximos ordinarios y las capturas se obtuvieron en hijos distintos. La distribución exacta de sus diferencias sigue sin demostrarse para todas las subidas repetidas. Se aplica la condición de bloqueo del apartado 6 de la propuesta original.

## Incidencias y reproducción

Durante la preparación modifiqué el guion privado `first.sh` mientras seguía abierta la rama `extra` de ambos compiladores. Separé una etapa posterior de verificación y añadí 16 bytes. El intérprete de órdenes leyó esos bytes al final y devolvió 2 por un error de sintaxis en ambos procesos. Conservé el [registro de la incidencia](../bench/independent/original/incidents/first-shell.json), la reconstrucción de la versión anterior, la versión final y sus diferencias. Las dos versiones completas pasaron `bash -n`. El fragmento final aislado reprodujo el error.

La rama afectada ejecutaba `exercise.py` y `arithmetic.py`. El cuerpo de esa rama quedó idéntico. Los cuatro subprocesos terminaron con 0, con archivos de entrada anteriores al inicio de su ejecución. Se comprobaron sus salidas y la finalización, las observaciones, las pruebas negativas del planificador, los controles de D y el plan sin cronometrar. Todos pasaron antes del reloj. Verifiqué antes y después de las series los 13 archivos de instrucciones y los 219 de preparación congelados. El [lector de la incidencia](../bench/independent/explain_o.py) comprueba los estados de salida, el orden y las huellas asociadas.

En la primera preparación del inventario complementario, tras completar los diagnósticos, mi sellador rechazó `memory/SHA256SUMS` por carecer de extensión. Guardé el intento y ajusté la regla para admitir únicamente ese nombre entre los archivos sin extensión. El inventario definitivo incluye el manifiesto anidado. Este ajuste dejó intactas las muestras y las capturas.

La revisión `b4e78f933f98b96994eeb4c6169fa9a99761d2fe` conserva las pruebas de D. Repetí la lectura completa en `15d5fbda443519792127038f7f8a7601e80dde35` tras cotejar los 872 archivos del corte de evidencia. Los perfiles de gprof conservan incluso los espacios finales de sus encabezados. Desde la raíz de Nexo.Compression, con historial completo y Python 3.12 sin optimización, se comprueba con los [comandos e instrucciones](../bench/independent/README.md).

| Manifiesto | Archivos, sin contar el propio manifiesto | SHA-256 externo |
|---|---:|---|
| [Banco D](../bench/migration/results-d/SHA256SUMS) | 228 | `c854ba048b404a8f2837e6f547b60618c49c25a3737a8130df71fd88ad21ba61` |
| [Controles propios](../bench/independent/original/SHA256SUMS) | 626 | `3312aa654389a2afcb1ca6bb647536d4d9ebab2b46241a045b1b3774c3b97920` |
| [Banco C](../bench/migration/results-c/SHA256SUMS) | 222 | `6f3e678270fe6860e8dd876ffb66276d010e9a13d4080e79be966db820f3ae5c` |

Los [27 negativos de D](../bench/independent/original/negatives-d.txt) y los 27 de C rechazaron todas las alteraciones y aceptaron la copia restaurada. El planificador de D terminó tras registrar el bloqueo. El verificador del banco devolvió 1 con `FAIL por exceso de tiempo repetido` en C, así como al [escribir](../bench/independent/original/verdict-write.json) y al [volver a leer](../bench/independent/original/verdict-read.json) D. El [programa de relectura](../bench/independent/archive_o.py) terminó con 0 al reconstruir ambos fallos, comprobar que las decisiones y los registros coincidían y validar la evidencia adicional. El dictamen de O sigue siendo **FAIL**.
