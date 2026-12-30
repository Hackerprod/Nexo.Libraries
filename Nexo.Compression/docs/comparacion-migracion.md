# Nexo.Compression 0.2.0 con dos compiladores

**C · FAIL · 30 de diciembre de 2026.** La [decisión](../bench/migration/results-c/decision.json) bloquea la migración por cuatro excesos repetidos de la mediana de tiempo de los constructores recuperables frente a los clásicos. Ninguno de los tres excesos iniciales entre compiladores se repitió. Este corte conserva todas las muestras y las fuentes originales. Quedan pendientes la revisión de la solución y la validación independiente. No se aplicó ninguna adaptación al producto o a sus clientes.

## Identidad

Esta prueba mantiene el producto, los tres clientes, los bloqueos y las entradas de `21d076782fa7366942353c1609618c8b67202fbd`. La biblioteca conserva sus contratos y sus bytes. El cambio de compilador hace visible un fallo al cerrar el primer archivo temporal del ejemplo. En 07ac8865 se comunica el fallo y queda un `.part` vacío. Se reproduce incluso cuando la llamada real de cierre ya ha terminado.

La [propuesta](propuesta-migracion.md) y el [dictamen de B](validacion-propuesta-migracion.md) fijaron la comparación antes de tocar el ejemplo. El [banco](../bench/migration/README.md) se congeló en `7c71b8e28c911671fb9f053af4d4670085027334` antes de tomar muestras. Los registros distinguen A y B como ramas de cada par. Las dos dicen Nexo 0.9.0 y declararon `dirty=false`.

| Rama | Árbol de Nexo | SHA-256 del ejecutable |
|---|---|---|
| [A](../bench/migration/results-c/A/compiler.json) | [bc58b9b20bae1bdea09893579591d61b54f5f867](https://github.com/Hackerprod/Nexo/tree/bc58b9b20bae1bdea09893579591d61b54f5f867) | `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910` |
| [B](../bench/migration/results-c/B/compiler.json) | [07ac8865adada732f82f264d90a5fce9d33709a0](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0) | `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` |

Comprobé la ruta activa, la revisión de cada árbol, el JSON y las huellas. [Intercambiar las identidades](../bench/migration/results-c/identity-controls.json) produjo rechazo antes de compilar. Coincidieron los 175 archivos de las [dos](../bench/migration/results-c/A/sources.json) [extracciones](../bench/migration/results-c/B/sources.json) del árbol `ccfea930d10c9d0f1ac21b13c909d3853d2548ec`. Los SHA de los [binarios de A](../bench/migration/results-c/A/binaries.json) y de [B](../bench/migration/results-c/B/binaries.json), del C emitido y de los clientes de [construcción A](../bench/migration/results-c/A/init-build.json) y [B](../bench/migration/results-c/B/init-build.json) se calcularon antes de medir.

## Contratos y consumidores

Desde cada extracción pasaron `check`, 20 pruebas, siete ejemplos de documentación y el formato de 19 archivos. En cada cliente pasaron comprobación del bloqueo, análisis, costes, confianza, una prueba, un ejemplo, formato y compilación nativa optimizada con `--no-hot`. Los registros de [A](../bench/migration/results-c/A/routine/log.json) y [B](../bench/migration/results-c/B/routine/log.json) conservan las órdenes y salidas. En B se repitieron los controles de la raíz al corregir la sonda que distinguía la función privada `binary.Check` de las ocho operaciones públicas. La privada no declara promesas y su máximo deducido de reservas es cero.

| Informe de la biblioteca | Resultado idéntico, SHA-256 |
|---|---|
| [API](../bench/migration/results-c/B/routine/package/doc.json) | `84b449e1f3ea4319e90d8511400a06a2a9f7ae0a74e9aaa2b6249dbef7ca493e` |
| [Todos los módulos](../bench/migration/results-c/B/routine/package/internal.json) | `97ff9b71d7b41b3362cb95119b5ef33adeb1bd6e02b19a5dc6384d47369a5820` |
| [Costes](../bench/migration/results-c/B/routine/package/costs.json) | `722002ddc6ff868442bf959e45c83c7402f32348dfe706118a1b9f0ddeda10b6` |
| [Confianza](../bench/migration/results-c/B/routine/package/trust.json) | `752d2505c9236f52edf2533d7b68dd038b11dc4a0d302dabab7e23e4405eb85c` |

Los 29 elementos públicos mantienen las 24 variantes de `Kind`, las dos de `InitError`, miembros, tipos, modos y promesas. La [comparación de versiones](../bench/migration/results-c/B/compat/log.json) conserva las 26 entradas antiguas. Pasaron el cliente clásico, el que agota `InitError` y el que pide exactamente 0.2.0. Pedir 0.1.0 o dejar su bloqueo dio NX-E1311. La regeneración en copias privadas reprodujo los tres bloqueos byte a byte. Cambiar una fuente alcanzable sin mover la versión invalidó los tres. Editar solo la documentación o el cliente mantuvo la huella `sha256:0dc4a296e84b227365c4dea5aba7d5ddede1b420a31f369e1c3c42752f959ca7`. Tanto el módulo privado como el campo cerrado del lector dieron NX-E1308.

Las 119 funciones mantienen 90 `never/verified`, 25 `maybe/estimated`, tres `always/verified` y una `maybe/unknown`. Los avances, inicializadores, enteros, sumas, cota y límites mantienen las cuatro promesas y máximo cero. Los constructores pueden reservar. Los controles falsos de `no_alloc` sobre ambos `TryNew` y `TryReserve` producen NX-E0412 con cadena de llamadas. Las tres especializaciones de `TryFill` permanecen en `maybe`. El códec solo confía en `std.prelude` con `list_room`, `mem_capacity`, `list_append` y `mem_try_room`, sin enlaces.

Los clientes sí cambian de informe. [El ejemplo](../bench/migration/results-c/B/routine/consumer/trust.json), [el trabajador](../bench/migration/results-c/B/routine/nexo/trust.json) y [los lotes](../bench/migration/results-c/B/routine/stream/trust.json) añaden `file_finish` y pasan respectivamente de 22 a 23, 21 a 22 y 14 a 15 símbolos del runtime. Cambian las cadenas de reserva de la escritura de archivos en `Save`, `Extract` y `TestPublish` del ejemplo, `Save`, `Pump` y `Run` del trabajador y `Main` de los lotes. La impresión hace que [Run](../bench/migration/results-c/B/routine/stream/costs.json) deje de recibir `no_block` por inferencia. No hay una promesa explícita rota.

Las [sondas de lenguaje](../bench/migration/probes.py) replican [#83](https://github.com/Hackerprod/Nexo/issues/83) en ambas revisiones. Con éxito genérico, `OrErr` pierde las garantías de reserva, E/S y espera tanto para [I64](../bench/migration/results-c/B/probes/OrErr-I64.json) como para [InitError](../bench/migration/results-c/B/probes/OrErr-compression.InitError.json). Con éxito concreto o con `MapErr` pasaron `Ok` y `Err` en ambos motores. En `TryFill` el éxito es `()`. Se conserva la traducción existente. La visibilidad de paquete nueva funciona y exponer el tipo interno da NX-E1310. La jerarquía privada actual ya protege el motor. Los controles de consola y cierre bajo `no_block` pasan de éxito a NX-E0413 y el control de escritura sin reservas pasa en ambos.

## Precisión y flujos

Cada compilador ejecutó el mismo cliente dirigido con `run --no-hot` y en nativo. Los 600.917 bytes de [aritmética](../bench/migration/results-c/B/probes/arithmetic.gz) dieron SHA-256 `89da9ded417740d1df8614b1c5f35ca9a3bfd700e300dd39d32cf01465510588` una vez descomprimidos. Se verificaron 16.384 accesos en ambos órdenes, 56 rechazos y el destino completo contra un modelo con `struct.pack_into` y `int.from_bytes`. Se cotejaron 300 sumas incrementales, con cinco semillas y cortes en los extremos y en el primer tercio. El vector `123456789` conservó CRC-32 `cbf43926` y Adler-32 `091e01de`. Pasó el control de ISIZE módulo 2³². Las 48 cotas con enteros anchos situaron el máximo en 9.221.683.496.175.544.441 para raw, seis bytes menos para zlib y 18 menos para gzip. El sucesor de cada uno dio `SizeOverflow`.

Los [76 casos dirigidos](../bench/migration/results-c/B/probes/jobs.gz) produjeron 330 avances correctos, 464 diagnósticos de paso, incluidos controles de estado y argumentos, y 76 resultados finales. Coincidieron [las trazas](../bench/migration/results-c/B/probes/steps.gz) de 41.088 bytes, SHA-256 `8c19aa0492ed32f762d1259ef1a5d82161351c55eb01313fd3dadd433212f181`, y los 285 bytes de salidas correctas en los cuatro procesos. La petición de diccionario nulo dio `Some(0)`. Los demás errores dirigidos dieron `None`. Los [2.880 casos con tres tramos de IDAT](../bench/migration/results-c/B/probes/idat.json) reprodujeron 1.080 éxitos, 720 errores Adler, 720 límites de entrada y 360 datos sobrantes. También pasaron los 90 casos de dos tramos y los controles independientes de CRC, Adler y filas.

Cada revisión verificó 726 lotes Nexo directos y los mismos 726 con ambas familias de constructores. Se comparó el texto de cada decisión y la longitud y SHA-256 de los archivos de entrada y salida. En los pares se contrastaron en Nexo cada paso, el destino completo y los centinelas. Pasaron 36.532 operaciones de lectura y límites, 4.026 de escritura con modelo de colas y lector de bits, 250 coincidencias externas, los cuatro rechazos de Go por nombres largos, los 15 PNG y los dos daños independientes. Los [registros de A](../bench/migration/results-c/A/cross/log.json) y [B](../bench/migration/results-c/B/cross/log.json) incluyen los resultados de ambas semillas y los programas probados.

| Semilla | Entradas cruzadas | Mutaciones | Aceptadas | Distancia en Rust | Banderas en Go | Símbolos 286/287 en libdeflate | Rama unitaria en libdeflate |
|---|---:|---:|---:|---:|---:|---:|---:|
| `0x19501952` | 1024 | 10.000 | 1821 | 62 | 1 | 1 | 0 |
| `0xd1950202` | 1024 | 10.000 | 1715 | 75 | 1 | 4 | 1 |

Las [145 discrepancias](../bench/migration/results-c/divergences.json) con motores externos coinciden con el histórico. Se verificaron los cursores, el historial insuficiente en cada una de las 137 distancias, las banderas reservadas de los dos gzip y los bits de las seis divergencias de libdeflate. Para estas seis se comprobó la reparación mínima, las sumas y la salida completa. Coincidieron Nexo y ambas zlib. Los [oráculos](../bench/migration/results-c/B/cross/versions.json) conservaron sus límites de 4 MiB por entrada y salida descomprimida y los lotes mutados de Nexo usaron 64 KiB de entrada y salida, 4096 bloques, 32 miembros y 16 KiB por cabecera. No se cambió Image.

## Cuotas, reservas y avance

La [sonda de límites](../bench/migration/limits.n.in) usó las cuotas públicas de 64 MiB de entrada y 256 MiB de salida, con pila de 8 MiB y espacio de direcciones de 128 MiB. Comprobó cada tramo sin retener toda la salida. En las doce operaciones de [A](../bench/migration/results-c/A/limits.json) y las doce de [B](../bench/migration/results-c/B/limits.json) pasaron el límite exacto y un byte menos. Al excederlo por un byte, ambas familias dieron `InputLimit` en el byte 67.108.864, bit 0, y `OutputLimit` en el byte 260.917, bit 5. Modificar después los límites del llamante mantuvo los del estado ya creado.

En Linux x86-64 con glibc 2.41, páginas de 4096, pila de 8 MiB, `MALLOC_ARENA_MAX=1` y `MALLOC_MMAP_THRESHOLD_=1`, se calibró cada ejecutable reteniendo 39.313.408 elementos U8. Los mínimos de espacio de direcciones coincidieron en ambas revisiones. El control una página por debajo falló y se comprobó aparte la denegación de 44.110 U8.

| Ruta | Mínimo en KiB | Resultado por revisión |
|---|---:|---|
| Clásica 0.1.0 y clásica 0.2.0 | 49.124 | 11 rechazos por versión con salida 101 |
| Recuperable 0.2.0 | 49.204 | 88 rechazos, 136 liberaciones del códec, 88 del cliente, 22 reconstrucciones zlib |
| Extensión con lista viva | 49.220 | 144 rechazos, 243 liberaciones del códec, 48 reconstrucciones |

La [tabla de A](../bench/migration/results-c/A/compat/pressure.tsv) y la [de B](../bench/migration/results-c/B/compat/pressure.tsv) reproducen las 44 filas del [original](../tests/init/pressure.tsv), SHA-256 `8ad82f30217fda9b2b051656ec33c2c7bb44a296701fbde20833038dfcc025d9`. En cada revisión hubo además 15 rechazos por límites negativos antes de reservar. Los registros de [A](../bench/migration/results-c/A/compat/log.json) y [B](../bench/migration/results-c/B/compat/log.json) distinguen mínimos y binarios. El [adaptador](../bench/migration/functional.py) cambia en la copia para B el SHA exigido por `compat.py` y mantiene las comprobaciones históricas.

La [extensión](../bench/migration/results-c/B/extra.json) combina los tres formatos con dos modos de lectura y dos estrategias. Por familia y compilador se aceptaron 384 combinaciones de cero y máximo I64 y se rechazaron 372 negativas antes de adquirir memoria. Se mantuvo una lista de 65.537 bytes llena con `i % 251` y se comprobaron todos sus bytes, longitud y capacidad tras cada construcción. En cada una de 48 posiciones de fallo hubo tres `ReserveFailed`, con límites cero, máximos y predeterminados. Los mapas de [presión](../bench/migration/results-c/B/traces/pressure.json.gz) y [extensión](../bench/migration/results-c/B/traces/extra.json.gz) muestran la devolución del prefijo antes de reconstruir en el mismo proceso. La denegación síncrona bajo estos ajustes del asignador no mide el máximo residente en uso ordinario ni garantiza respaldo físico posterior.

En ambas revisiones, el [auditor original](../bench/init/audit.c) y la [sonda de direcciones](../bench/migration/addresses.c) se aplicaron en procesos distintos al C emitido sin editar. Cada uno pasó con `-DNX_AUDIT -O2` y con `-DNX_AUDIT -O1 -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer`. Las dos ejecuciones produjeron la misma tabla en cada sonda. Las cifras siguientes corresponden a **una** configuración de GCC y una revisión.

| Comprobación | Estados | Reservas | Avances | Errores esperados |
|---|---:|---:|---:|---:|
| [Auditor original](../bench/migration/results-c/B/capacity.tsv) | 24 | 88 | 1.206.162 | 0 |
| [Direcciones en esas mismas tareas](../bench/migration/results-c/B/addresses.tsv) | 24 | 88 | 1.206.162 | 0 |
| Direcciones, destinos vacíos, reintentos y errores | 12 | 44 | 76 | 30 |

Se verificaron relleno inicial, semillas, índice de Fast a −1 y listas vacías de Store. La sonda guardó dirección, longitud, capacidad y ancho de cada lista. Ninguna tupla ni el contador `nx_allocs` cambió tras `Feed` o `Finish`, incluidos errores, reintento con un byte, `MaxOutput=0` y cierre repetido. Cada familia aportó seis estados adicionales, 22 reservas, 38 avances y 15 errores. La capacidad útil fue de 44.110 bytes en Decoder, 65.542 en Store y 753.670 en Fast, con 504, 248 y 248 bytes en línea. Así se mantienen los topes de 64 KiB del lector y 1 MiB del escritor. Los datos del cliente, los destinos, la pila y las constantes se contabilizan aparte.

Los ejecutables ordinarios de [construcción clásica](../bench/migration/results-c/B/traces/classic.json.gz) y [recuperable](../bench/migration/results-c/B/traces/checked.json.gz) completaron tres ciclos de mapas y liberaciones en cada una de las 18 configuraciones. En [P](../bench/migration/results-c/B/init.json) hubo 258, 514 y 258 avances a 4096 bytes para lectura, Store y Fast. El zlib de construcción empieza por SHA-256 `65e7a6ee` y el del [banco general](../bench/migration/results-c/B/cases.json) por `5e36dc47`. Ambos miden 7039 bytes y producen 1.049.600 bytes idénticos.

## Archivos y consola

Los [33 controles de A](../bench/migration/results-c/A/files.json) y los [33 de B](../bench/migration/results-c/B/files.json) incluyen una salida válida de longitud cero, salidas de 1, 65.535, 65.536, 65.537 y 202.041 bytes, varias entregas y dos miembros. Se distinguieron la entrada física vacía, la ausencia de entrada, el segundo miembro dañado, los datos sobrantes y los archivos ya ocupados. Se preservaron ambos centinelas de ocupación. Una tubería entregó 768 bytes descomprimidos antes de terminar el Adler. El destino solo apareció tras validar el cierre del flujo.

La [sonda del cierre real](../bench/migration/close.c) limita la devolución simulada de EIO a la ruta y al ordinal del temporal en el hijo. Se probó tanto en `run --no-hot` como en nativo. Por separado, la inyección de strace en nativo omitió la llamada al sistema. Ambas técnicas dieron las mismas decisiones. No se indujo un fallo físico de almacenamiento.

| Cierre de salida | A, bc58b9b | B, 07ac8865 |
|---|---|---|
| Primero, creación vacía | Publica con salida 0 | Sale con 1 y −9299, sin publicar, deja `.part` vacío |
| Segundo, entrega | Publica con salida 0 | Sale con 1 y −9299, sin publicar, borra `.part` |
| Tercero, control fuera de rango | Publica correctamente | Publica correctamente |

Se indujo EACCES en apertura y EIO en lectura, escritura y renombrado en copias privadas. Bajo un límite de archivo de un byte hubo una escritura real de un byte de cuatro y EFBIG al proseguir. En el doble fallo de renombrado y borrado quedó el temporal, se preservó el −9299 primario y se perdió el nombre en el diagnóstico. El borrado recibió EACCES. Son dos causas distintas de residuo. En el primer cierre de B el ejemplo aún no ha llegado a su bloque de limpieza. El fallo del ejemplo justifica estudiar el escritor único con cierre comprobado antes de publicar.

Las sondas de [A](../bench/migration/results-c/A/stdio.json) y [B](../bench/migration/results-c/B/stdio.json) verificaron la CLI y una lectura con 1 GiB de espacio de direcciones. Los doce controles de conservación de reserva del [caso #82](https://github.com/Hackerprod/Nexo/issues/82) dieron falso solo en el intérprete de A. Las pruebas adicionales ejercitaron crecimiento hasta 5120 bytes y fin de archivo. La consola conservó los 256 valores de byte. Con la tubería cerrada, el nativo de A murió por SIGPIPE. Los otros tres procesos dieron `Ok(())` al escribir y `Err(-9002)` al vaciar con salida 1. En ambos motores y revisiones, la escritura en `/dev/full` produjo −9207.

## Código emitido y controles del banco

Entre los doce cuerpos de C comparados en [A](../bench/migration/results-c/A/emitted.json) y [B](../bench/migration/results-c/B/emitted.json) cambiaron `Copia` de la prueba de referencia y `Raw_Copy`. Los otros diez, incluidos CRC e inicialización recuperable, coinciden. Las huellas de cuerpos aislados no acreditan que todo el ejecutable o su código máquina sean iguales. La sección de texto del trabajador pasó de 168.579 a 167.161 bytes y la del ejemplo de 108.233 a 109.367. En los constructores pasó de 140.719 a 140.137 en el clásico y de 143.687 a 143.557 en el recuperable. Los cuatro pasaron de 1672 a 1696 bytes de datos y conservaron 65.712 bytes de BSS.

Antes de medir coincidieron las 425 claves de [A](../bench/migration/results-c/A/cases.json) y [B](../bench/migration/results-c/B/cases.json), SHA-256 `6577b7e84b0b814c9849d566ccba11557a3cc2b2faf72297b00935151747d273`. Se cotejaron bytes, consumo, bloques, límites y sumas. Fast raw produjo el 0,64 % en Z, 1,13 % en P y 30,43 % en L, con referencias LZ77. R usó bloques almacenados. Store solo produjo almacenados. `Own`, los constructores y el ejemplo usan los límites públicos. En destino preasignado, flujos, archivos y RAM se usan 512 MiB de entrada y salida. El sumidero termina antes de construir.

En la [traza de lectura dinámica zlib de P](../bench/migration/results-c/B/io.json) se vieron 19 aperturas, y el trabajador registró una lista parcial de 1024 bytes. La [sonda de reservas](../bench/migration/save.c) en el C generado del ejemplo y del trabajador observó cero reservas para una entrega de cero bytes, cinco para 1, 1024 y 65.535, y cuatro para 65.536. El recuento incluye la escritura. Una vista debe poder evitar la reserva adicional del prefijo. La comparación de alternativas queda para después de este corte.

La [auditoría histórica](../bench/migration/results-c/A/history/log.json) reconstruyó 2180 casos, 19.620 muestras, 2664 controles de sumidero y 341 flujos de 0.1.0. Pasaron las siete alteraciones de los constructores y la verificación por Git de las dos series de 0.2.0, con los 243 + 135 lotes de C y 243 + 162 de D. Coincidieron los tres manifiestos con sus huellas externas. Se conservaron los datos originales sin repetir aquellas campañas.

## Procedimiento de medida

La [identidad de la serie](../bench/migration/results-c/system.json) fija la revisión del banco con el verificador publicado, `a82de5757f9f34ff0c2bda4d2373d3a22c5645d4`. El producto sigue siendo `21d0767`. El [verificador](verificacion-migracion.md) comprueba en el historial el SHA de cada uno de los 23 instrumentos y la reconstrucción de las claves y sus límites. Para reproducir el lanzamiento de C, usar una copia del repositorio con historial completo situada en ese commit exacto y seguir la [preparación y medida](../bench/migration/README.md) y después la [auditoría](verificacion-migracion.md#procedimiento). La [comprobación de la serie publicada](#comprobación-del-corte) tiene en cuenta la salida de error prevista.

La serie se lanzó el 30 de diciembre de 2026 a las 06:21 UTC, en CPU lógica 0 de un AMD EPYC 9V74 virtualizado. La máquina declaraba una cuota de cuatro CPU, 16 GiB de memoria, páginas de 4096 bytes, Linux 6.18.64 x86-64 y glibc 2.41. Se usaron Python 3.12.14, zlib 1.3.2 de Python, GCC 14.2.0 y binarios optimizados con `--no-hot`. La pila blanda era de 8 MiB y el límite de espacio de direcciones estaba desactivado. No se aplicaron los ajustes de presión en las medidas. Durante la ventana se reservó la CPU y se evitó compilar o probar otros paquetes. El entorno de cada nuevo hijo solo contiene `PATH=/usr/bin:/bin`, `LC_ALL=C` y `TZ=UTC`. Se usa caché del sistema de archivos sin exigir persistencia física.

La [selección](../bench/migration/results-c/selection.json) reúne 78 operaciones del banco general, 16 controles de sumidero y tres procesos de ejemplo. A ellos se añaden nueve grupos con las dos familias de constructores. Los [registros de la serie](../bench/migration/results-c/main.jsonl) se agrupan por ronda y clave. Se barajan por ronda con la semilla de C `0x1951c307` más la ronda. Se mantiene el índice de cada clave al ordenar la lista completa y se invierte el orden de las dos ramas según su paridad más la ronda. En construcción se alterna la familia que empieza y se invierte el orden de compiladores entre familias.

Los tiempos de los trabajadores se obtienen con `time.Ticks` sobre operaciones completas. El ejemplo acumula intervalos de `CLOCK_MONOTONIC` que incluyen arranque del hijo, apertura, cierre y publicación. Entre hijos se comprueban los bytes, el CRC y la ausencia de temporal, y se borra el resultado fuera del intervalo. El mínimo de 250 ms por lote también rige para las dos rondas de calentamiento. Para cada lote se guarda el máximo residente en KiB de `wait4`, con un control de proceso vacío y uno sin códec, ambos en procesos separados. En el ejemplo, el control de E/S reproduce las entregas y dos búferes en C, sin el inicio del runtime Nexo. No se restan máximos de procesos distintos.

La [tabla por clave](../bench/migration/results-c/summary.tsv) muestra las medianas de latencia por operación y tasa en MiB/s sin comprimir, la desviación absoluta mediana y los extremos. La [tabla de cocientes](../bench/migration/results-c/ratios.tsv) compara las latencias por ronda, con ambos órdenes, las dos mitades cronológicas y el intervalo entre los cocientes ordenados cuarto y decimotercero. El intervalo da una cobertura puntual del 97,873 % con pares independientes, continuos y de mediana común. Su límite inferior supera un umbral solo con al menos 13 de 16 pares por encima. La potencia es 59,81 % para probabilidad individual 0,8 y 93,16 % para 0,9. El orden, la deriva, los empates y las comparaciones múltiples limitan el alcance de estos intervalos.

Se repite la clave completa si la mediana pareada de tiempo supera 1,10, o si aumenta alguna mediana de RSS. La comparación de 8 y 128 MiB se interpreta solo en memoria. La réplica mantiene las dos escalas de RAM cuando hay alerta en alguna de ellas, usa semilla desplazada en 1000 e invierte el orden de partida. Un exceso de tiempo repetido bloquea la migración aunque el intervalo incluya 1. Si el intervalo incluye 1 no se atribuye ventaja y si alcanza 1,10 no se excluye una pérdida del 10 %.

## Resultado de tiempo

El [registro de eventos](../bench/migration/results-c/events.jsonl) muestra dos series completas sin reinicios. La principal duró de 06:21:10 a 06:43:31 UTC, con 1908 grupos, 4140 lotes y 3680 observaciones tras los calentamientos. Las [siete alertas de tiempo y 18 de RSS](../bench/migration/results-c/alerts.json) dieron 21 claves distintas tras incluir ambas escalas de RAM. La [réplica](../bench/migration/results-c/repeat.jsonl) duró de 06:43:33 a 06:48:05, con 378 grupos, 936 lotes y 832 observaciones útiles. Se conservaron todos los valores, incluso los atípicos.

Los cuatro pares que excedieron 1,10 en ambas series corresponden a **recuperable dividido por clásico dentro del mismo compilador**. La columna de intervalo indica los estadísticos de orden 4 y 13. Los valores se redondean aquí después de decidir con fracciones exactas.

| Operación | Compilador | Mediana inicial | MAD | Intervalo inicial | Mediana réplica | MAD | Intervalo réplica |
|---|---|---:|---:|---|---:|---:|---|
| Crear y liberar Decoder | A | 1,1167 | 0,1767 | 0,864–1,268 | 1,1728 | 0,1419 | 1,007–1,312 |
| Decoder con zlib vacío | B | 1,1967 | 0,1442 | 0,924–1,235 | 1,1608 | 0,1532 | 1,032–1,346 |
| Crear y liberar Store | A | 1,1056 | 0,1177 | 0,832–1,213 | 1,1581 | 0,1755 | 0,885–1,339 |
| Crear y liberar Store | B | 1,1639 | 0,1157 | 1,024–1,293 | 1,1497 | 0,2080 | 0,944–1,384 |

La creación de Store falló incluso en la revisión anterior. En B, las medianas en los dos órdenes fueron 1,043 y 1,223 al principio y 1,018 y 1,179 en la réplica. En esta última pasaron de 1,372 en los primeros ocho pares a 1,058 en los últimos ocho. La deriva y la amplitud de los intervalos impiden asignar a la operación un sobrecoste fijo. Los [criterios de la propuesta](propuesta-migracion.md#6-medida-pareada-y-condiciones-para-decidir) bloquean el PASS por repetición de la mediana aunque haya dispersión.

Los **cocientes de B sobre A** que activaron la réplica fueron los siguientes.

| Operación | Mediana inicial | Intervalo inicial | Mediana réplica | Intervalo réplica |
|---|---:|---|---:|---|
| Lectura dinámica de gzip Z en archivo | 1,1076 | 1,000–1,299 | 0,8944 | 0,731–1,041 |
| Decoder recuperable con zlib vacío | 1,1382 | 0,996–1,309 | 1,0843 | 0,956–1,291 |
| Sumidero de 4096, huella `8ffdf7e6` | 1,1196 | 0,980–1,222 | 0,9912 | 0,851–1,083 |

En la primera fila el límite inferior sin redondear fue 0,99958811. La réplica redujo los tres cocientes por debajo del umbral. En [las alertas de la segunda serie](../bench/migration/results-c/again.json) aparecen también tres excesos nuevos, sin el mismo exceso inicial. Crear el lector recuperable frente al clásico en B dio 1,0945 y 1,1290. Con entrada vacía, la comparación de lectores clásicos B/A dio 1,0686 y 1,1031, y la de recuperable frente a clásico en A dio 1,0901 y 1,1266. Esos pares se conservan junto a los cuatro bloqueos.

De los 121 contrastes temporales iniciales, 119 intervalos incluyen 1, 88 alcanzan 1,10 y en 51 las medianas por orden quedan a lados distintos de 1 o lo tocan. En 40 el cociente entre mitades se aparta de 1 en más del 10 %. Los 103 contrastes entre compiladores tienen 102 intervalos que incluyen 1 y 73 que alcanzan 1,10. Solo la lectura dinámica raw de P en archivo quedó enteramente por debajo de 1, con mediana 0,843 e intervalo 0,677–0,931. Esa observación puntual entre muchos contrastes no permite afirmar una mejora global ni equivalencia.

## Perfiles y causa posible

Los [16 perfiles](../bench/migration/results-c/profiles/index.json) cubren las cinco claves de tiempo en ambas ramas y las dos familias de los tres grupos de construcción. Se prepararon después del reloj con `-pg`. En gzip Z de archivo, CRC concentró el 80,65 % y el 90,48 % de las muestras atribuidas en A y B. En el sumidero el coste observado quedó en `Work`, que calcula FNV sin construir el códec. En los constructores destacó `Work` y en los lectores recuperables apareció además `TryNewTables`. La resolución de 10 ms y las pocas muestras de los casos breves limitan la atribución. No se trasladaron esos tiempos al banco ordinario.

Los [contadores de instrucciones](../bench/diagnostico/README.md) se obtuvieron sobre los **mismos ejecutables**, sin recompilar los trabajadores y sin reloj. Las 24 ejecuciones de diagnóstico procesaron tres ciclos cada una. Los recuentos de [cada tarea y familia](../bench/diagnostico/results-c/counts/counts.tsv) fueron iguales entre A y B. En `Work` el decremento inicial del puntero de pila fue de 4024 bytes en los cuatro binarios.

| Tarea, tres ciclos | Lecturas directas de pila, clásica → recuperable | Escrituras directas de pila | Bytes de `rep movs` |
|---|---:|---:|---:|
| Decoder, crear | 21 → 108 | 402 → 630 | 18.240 → 22.968 |
| Decoder, vacío | 126 → 198 | 498 → 738 | 28.896 → 33.624 |
| Store, crear | 60 → 222 | 204 → 417 | 0 → 0 |

En creación de Store aparecen 71 escrituras adicionales de pila por operación. En las dos tareas del lector hay 1576 bytes adicionales transferidos por `rep movs` por operación. Son recuentos propios de `Work`. Una función auxiliar puede quedar integrada o separada, como ocurre con las tablas del lector. Las listas siguen adquiriéndose una sola vez. Los recuentos prueban trabajo de traslado de valores en línea, sin duplicar sus búferes ni determinar por sí solos cuánto dura cada tarea.

El [mínimo de Nexo#87](https://github.com/Hackerprod/Nexo/issues/87) aísla un caso de ese coste. La [prueba independiente del paquete](../bench/diagnostico/README.md#mínimo-independiente) compara extraer con `?` y volver a empaquetar con `Ok(move state)` frente a devolver el mismo `Result`. En ambos compiladores la primera forma ejecuta tres transferencias adicionales de 408 bytes entre zonas de pila. Los valores de capacidad 4 en el intérprete y 2 en nativo satisfacen la petición de dos elementos y coinciden entre variantes en cada motor. El caso demuestra una oportunidad de optimización preexistente. No permite explicar por completo las cuatro alertas ni sustituir el resultado de las series por una estimación.

## Memoria máxima

De las 18 subidas iniciales de mediana, diez persistieron en el mismo par. Todas fueron B/A en compresión Fast. En el [detalle por clave](../bench/migration/results-c/ratios.tsv), `delta_rss_kib` es la diferencia de medianas de máximos residentes.

| Claves afectadas | Diferencia inicial en KiB | Diferencia de réplica en KiB |
|---|---:|---:|
| Memoria completa raw P y Z | +4 y +4 | +2 y +4 |
| Cuatro mensajes raw de 1 a 32.769 bytes | +4 cada uno | +4 cada uno |
| Flujo gzip L a 4096 y a 65.536 | +4 y +4 | +4 y +6 |
| Flujo zlib P a 65.536 | +4 | +4 |
| RAM gzip Z, 8 MiB | +4 | +4 |

Los demás aumentos iniciales se disiparon o cambiaron de signo. Las medianas de los controles vacíos en las diez claves fueron 384 KiB. En la réplica aparecieron además cuatro subidas nuevas de 38, 58, 108 y 50 KiB en constructores de flujos vacíos, con máximos de procesos distintos que también oscilan en los controles sin códec. Ninguna de las comparaciones de [8 contra 128 MiB](../bench/migration/results-c/growth.tsv) tuvo mayor mediana con más tráfico. En Fast Z se pasó de 2640 a 2584 KiB en A y de 2644 a 2584 en B en ambas series. Los controles sin códec de estas parejas dieron 1816 KiB. El tráfico crece reutilizando la fuente y el destino.

Las [66 capturas funcionales](../bench/diagnostico/results-c/pages/pages.tsv) observaron los mapas del hilo con el índice Fast todavía vivo. En memoria completa y mensajes la región de pila del trabajador tenía 12 KiB residentes en A y 16 en B en todas las capturas. En flujo, la escritura adicional del archivo de control elevó ambas a 16 KiB. Al eliminar ese archivo con [una operación de sumidero por clave y ejecutable](../bench/diagnostico/results-c/flow/pages.tsv), se observaron 12 KiB en A y 16 en B en los tres flujos y en las dos escalas de RAM. Coincidieron los otros mapas anónimos por clave. La pila inicial varió entre 8 y 16 KiB. Estas capturas puntuales bajo strace explican una diferencia a escala de página. No identifican el instante del máximo de cada hijo ordinario ni aíslan cada fluctuación de una mediana.

El [contraste de doce funciones del trabajador](../bench/diagnostico/results-c/layout.json) dio cuerpos de C idénticos en A y B, incluidos `Run`, `Main`, `Work` y `Encode`. Se comprobó por separado la diferencia conocida en `Raw_Copy`. La integración de funciones por GCC cambió en los ejecutables. En A las llamadas visibles para salida propia son `Main → Encode → NewEncoder` y para flujo `Main → Work → NewEncoder`. En B se observan `Main → Run → NewEncoder` y `Main → Run → Work → NewEncoder`. Los [prólogos](../bench/diagnostico/results-c/pages/index.json) muestran 1624 bytes para `Main` en A y 312 más 3144 en las dos funciones separadas de B. La disposición de estos marcos es compatible con la página adicional. Este resultado local de GCC no demuestra otra deficiencia del lenguaje ni crecimiento de las listas del códec.

## Comprobación del corte

La [carpeta de C](../bench/migration/results-c/SHA256SUMS) contiene 222 archivos además del manifiesto. Su SHA-256 externo es `6f3e678270fe6860e8dd876ffb66276d010e9a13d4080e79be966db820f3ae5c`. Los [diagnósticos separados](../bench/diagnostico/README.md) tienen su propio manifiesto. Desde la raíz del paquete, con historial completo y Python 3.12 sin `-O`, auditar como sigue.

```sh
set -eu
report=bench/migration/results-c
(cd "$report" && sha256sum --check SHA256SUMS && sha256sum SHA256SUMS)
python3 -B bench/test_verify_migration.py "$report" --owner C
python3 -B bench/verify_migration.py "$report" --owner C
```

El control negativo rechazó las 27 alteraciones y aceptó la copia restaurada. La última orden reconstruye los datos y **termina con estado 1 y `FAIL por exceso de tiempo repetido`**. Ese estado reproduce la decisión conservada. No se reescribieron las alertas, los resultados históricos ni el banco. No se cambia el ejemplo, el trabajador, la API o los bloqueos en este corte. El problema de limpieza del primer cierre queda abierto. Antes de evaluar los cambios se requiere revisar la solución de los excesos sin relajar el umbral y mantener la validación independiente de D.
