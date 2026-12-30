# Nexo.Compression 0.2.0 · validación independiente de la propuesta de migración

## Dictamen vigente

**B · PASS en `e64a60c4122a3640b173bf0079e40cb50f123572` · 30 de diciembre de 2026.** La [propuesta corregida](propuesta-migracion.md) resuelve los cuatro puntos de la primera revisión. El cambio respecto de `e6e32d0fe99fd89b6893770f72943aed68922244` se limita a esa propuesta. Contrasté el diff con los fuentes y los registros de B de ambos compiladores. Se mantienen el producto, los clientes, los bloqueos, las entradas y los programas de ensayo. La revalidación fue documental, sin repetir las sondas.

| Punto revisado | Fundamento del cierre |
|---|---|
| [Límites por modo](propuesta-migracion.md#límites-efectivos-del-trabajador-original) | El §6 refleja los 512 MiB de entrada y salida de `Work` en destino preasignado, flujos, archivos y RAM. El sumidero retorna antes de construir el códec. `Own`, los constructores del banco y el ejemplo conservan los valores predeterminados. Los manifiestos y el verificador deben distinguir ambas configuraciones. Siguen exigidas las pruebas de 64 y 256 MiB. |
| [Comprobaciones de clientes](propuesta-migracion.md#3-compatibilidad-y-análisis-estático) | El §3 incluye costes, confianza, pruebas, ejemplos y formato en cada uno de los tres clientes, además de bloqueo, análisis y compilación. Se separan las salidas por revisión y cliente. En los registros anteriores, las cinco operaciones añadidas terminaron con código 0 en los seis pares de cliente y compilador. |
| [Efectos de OrErr](#identidad-api-y-compilador) | El §3 distingue éxito genérico de reemplazo concreto. Los tres diagnósticos de #83 coinciden para I64 y `InitError`. Se mantienen los controles positivos de éxito concreto y `MapErr` y la traducción de `Result<(), I64>` en `TryFill` con sus promesas. |
| [Capacidades y direcciones](#reserva-y-liberación) | El §5 conserva el auditor de éxito y exige por separado la sonda de direcciones, longitudes, capacidades, anchos y reservas en cada avance, incluidos errores y recorridos largos. Las 24 inspecciones históricas por serie y compilador se distinguen de los seis estados y 38 pasos de la sonda adicional por familia, compilador y configuración de GCC. C y D ampliarán esta última a los recorridos largos. |

C puede iniciar la comparación de compiladores con dos extracciones idénticas de `21d076782fa7366942353c1609618c8b67202fbd`. Debe publicar y confirmar ese corte antes de adaptar el ejemplo o el trabajador. El fallo de limpieza de `.part` sigue reproducido en las fuentes originales. La adopción del escritor, la no regresión y la validación independiente de D quedan pendientes.

## Historial del primer dictamen

**B · FAIL en `c806685e1c9c381aab787e2b91b8b40a9c21519c` · 30 de diciembre de 2026.** El procedimiento de medida contradice los límites del trabajador que se debe conservar intacto. Además, faltan comprobaciones por consumidor. La corrección pedida se limita a la [propuesta](propuesta-migracion.md). Los dos compiladores admiten el producto 0.2.0 sin adaptación. Confirmé en el ejemplo que un fallo al cerrar el temporal vacío deja ese archivo en disco con 07ac8865.

## Corrección requerida antes de C

1. **Presupuestos del primer par, §6.** La fila de RAM restringe los 512 MiB a ese ensayo. En [`Work`](../bench/nexo/main.n#L139-L159), tras la salida temprana del sumidero, se construye incondicionalmente `Limits(536870912, 536870912, 65536, 1024, 131072)`. Rige para destino preasignado, ambos flujos, archivos **y** RAM. [`Own`](../bench/nexo/main.n#L161-L167) usa los predeterminados en memoria completa y mensajes. También los usan el [banco de constructores](../bench/init/worker.n.in) y el [ejemplo](../examples/consumer/main.n). Solo RAM necesita exceder el máximo predeterminado de entrada para algunos casos. Reflejar la configuración efectiva de cada modo, conservar el trabajador y distinguir las pruebas de los máximos públicos de 64 y 256 MiB. Cambiar `Work` para ajustarlo a la frase impediría atribuir el resultado al compilador sobre las fuentes de partida.
2. **Clientes, §3.** El bucle comprueba bloqueo, análisis básico y compilación. La [puerta anterior](propuesta.md#L244) también exige costes, pruebas, ejemplos ejecutables y formato desde los consumidores pertinentes. Pasaron en los tres con ambos compiladores. Incorporarlos al procedimiento, con el registro de confianza de cada cliente separado del de la biblioteca. La ejecución desde la raíz incluye varios de esos ejemplos y pruebas, pero su informe de costes solo describe el códec.

Además, precisar en los §§3 y 5 dos controles que necesitan distinguirse para poder interpretar sus resultados. La incidencia #83 también se reproduce con el propio enum del paquete cuando el tipo de éxito es genérico. El auditor histórico de capacidad no verifica la identidad de los punteros ni recorre errores. Más abajo detallo cómo cubrir ambos extremos sin modificar el producto.

Para cada cliente, con un directorio de salidas externo y el compilador comprobado, ejecuté las siguientes operaciones. Guardé las salidas por revisión y cliente.

```sh
set -eu
for client in tests/stream examples/consumer bench/nexo; do
    (
        cd "$client"
        nexo lock --check
        nexo check
        nexo check --costs --json
        nexo check --trust --json
        nexo test
        nexo test --doc
        nexo fmt . --check
        nexo build --no-hot -o "$out/${client##*/}"
    )
done
```

## Identidad, API y compilador

Comparé el SHA de A con `21d076782fa7366942353c1609618c8b67202fbd`. En el paquete solo se añadió la propuesta. Extraje dos veces el árbol inicial `ccfea930d10c9d0f1ac21b13c909d3853d2548ec` mediante `git archive`. Los 175 archivos coincidieron antes y después de las sondas. El manifiesto producido desde cada raíz por `find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum` dio SHA-256 `3e3e971bb7c27ee05eb9381637c73978a4c2357316e93bbcc04f744848dfb390`. Los controles destructivos se hicieron sobre copias privadas y se comprobó la restauración.

Usé Linux 6.18.64 x86-64, páginas de 4096 bytes, glibc 2.41, GCC 14.2.0 y strace 6.13. Cotejé ruta activa, SHA-256, revisión del árbol y `nexo version --json` en ambas instalaciones de Nexo 0.9.0. Las dos indicaron `dirty=false`.

| Guía y revisión | SHA-256 del compilador |
|---|---|
| [bc58b9b20bae1bdea09893579591d61b54f5f867](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/GUIA.md) | `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910` |
| [07ac8865adada732f82f264d90a5fce9d33709a0](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md) | `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` |

En cada revisión pasaron `nexo check`, 20 pruebas, 7 ejemplos y el formato de 19 archivos. Cada cliente pasó además una prueba y un ejemplo en su directorio. Reproduje las tres huellas JSON de A, sin normalización. `nexo doc --all --json` dio en las dos `97ff9b71d7b41b3362cb95119b5ef33adeb1bd6e02b19a5dc6384d47369a5820`.

- Los 29 elementos de los dos módulos públicos mantienen las 24 variantes de `Kind`, las dos de `InitError` y las ocho funciones binarias. Un cliente con versión exacta 0.2.0 compiló. Exigir 0.1.0 produjo NX-E1311. Tanto `compression.engine.Min` como el campo privado `Decoder.closed` dieron NX-E1308. Pasó [compat.py](../tests/init/compat.py), incluida la transición de los tres bloqueos y la comparación de los 26 elementos previos. Al añadir un comentario en una copia de `engine.n`, los tres `lock --check` fallaron sin cambio de versión. Volvieron a pasar tras restaurarla.
- Las 119 funciones se repartieron en 90 `never/verified`, 25 `maybe/estimated`, tres `always/verified` y una `maybe/unknown`. Los cuatro avances y siete inicializadores no reservan. Los cuatro constructores pueden reservar. Las tres instancias de `TryFill` dan `maybe`. La confianza se limita a `std.prelude` y a los cuatro símbolos de A. Los dos clientes que prometían `no_alloc` al llamar a `TryNew` y el genérico con `TryReserve` dieron NX-E0412, con ruta hasta la reserva ([#73](https://github.com/Hackerprod/Nexo/issues/73)).
- Repetí [#83](https://github.com/Hackerprod/Nexo/issues/83) con `Result<T, I64>`, `T: Copy and SuspendSafe` e instancia I64. Con las cuatro promesas, tanto `move r.OrErr(42)` como `move r.OrErr(compression.InitError.InvalidArgument)` dan NX-E0412, NX-E0415 y NX-E0413 en ambos compiladores. Las versiones con éxito concreto I64 o con `MapErr` pasan y distinguen `Ok` y `Err`. [`TryFill`](../engine.n#L17-L27) traduce un `Result<(), I64>` con éxito concreto. También pasó mi genérico que reserva una `List<T>` y aplica `OrErr(-1)` al resultado de la reserva. No retirar contratos ni sustituir esa ruta.
- Los controles oficiales de salida y cierre implícito bajo `no_block` pasan en la base y dan NX-E0413 en el objetivo. Escribir sin reservar pasa en ambos. El de tipo de paquete en firma pública pasa de NX-E0002 a NX-E1310. El [control de tablas](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/tests/programas/tabla_junto_a_otra.n) pasa de NX-E1318 a éxito. Mantener el módulo privado, las tablas constantes y los movimientos de dueños.
- Revisé el C de `build --no-hot --emit-c`. En la vía rápida de [`Copia`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/tests/programas/numero_prestado.n) y en un bucle de [`Raw.Copy`](../engine/inflate.n) el objetivo lee una vez el índice editable y adelanta las comprobaciones de suma y rango del destino. En el cliente clásico los cuerpos emitidos de `CopyBytes`, `Crc`, `Tree_Build`, `Writer_Seal`, `InitReader`, `InitWriter` y ambos constructores coinciden. El CRC consulta la tabla estática. No se deduce una aceleración de este examen. Conservar la distinción entre vistas independientes y copias LZ77 solapadas.

## Precisión y compatibilidad de los flujos

Ejecuté un consumidor propio en `run --no-hot` y en nativo con cada compilador. Las cuatro salidas de 246.499 bytes dieron SHA-256 `4358cb87263b18baffbfdc7c8c839752472899a3b09ca5d54222614449c5c143`.

- Generé 2048 palabras desde 270549797 mediante `x = (1664525*x + 1013904223) mod 2³²`. A desplazamientos de 1 a 5 escribí los 16 bits bajos y la palabra completa en ambos órdenes y leí cada valor con el orden opuesto. Comparé números y los 18 bytes de cada destino con `struct.pack` e `int.from_bytes`. Pasaron 16.384 accesos y 56 rechazos sobre vistas un byte cortas, incluidos los extremos de I64, con error completo y destino intacto.
- Contrasté 100 sumas incrementales con `zlib.crc32` y una recurrencia Adler módulo 65521 por byte, conservando la semilla en vacío. Usé cinco semillas, longitudes 0 a 5, 127, 4095, 4096 y 4097, y corte en el tercio entero. Para 48 cotas utilicé enteros de Python y búsqueda binaria sobre I64. Los mayores tamaños admisibles fueron 9221683496175544441 en raw, 9221683496175544435 en zlib y 9221683496175544423 en gzip. Sus sucesores dieron `SizeOverflow`.
- Con ambos modos y familias, `78 20 00 00 00 00` da `DictionaryRequired` en el byte 6 con `Some(0)`. El destino vacío en estado activo da `InvalidArgument` y admite reintento. En estado terminal da `InvalidState`. Verifiqué también un zlib con dos bytes ajenos, consumo 9 en First y `TrailingData` en 9 con Whole.
- Con [el consumidor](../tests/stream/main.n) y con [el par de constructores](../tests/init/pair.n.in), cada compilador reprodujo los 2880 casos de tres tramos de [IDAT](../tests/idat.n). Los 120 pares de cortes, dos modos, tres destinos y cuatro variantes dieron 1080 éxitos, 720 `AdlerMismatch`, 720 `InputLimit` y 360 `TrailingData`. Usé límite 16 para observar el sufijo y 13 para forzar el rechazo de entrada.
- Añadí 176 operaciones con cortes de semilla `0xc30b`, longitudes de 0 a 65.537, los tres formatos, ambas estrategias, lectura y escritura cruzadas con zlib, sufijos gzip `1f`, `1f 00`, `1f 8b 09` y `00`, símbolos 286 y 287 y distancia sin historial. Coincidieron los resultados. Con el adaptador emparejado, `cases.bin` dio `386924f1c5344c72e6cb876859e2e1290d079f2f206ccde386a84d6b3190d236` y `actual.bin` dio `f1396de633615f6e3d7bd9bd9b9419958ae1e0cd3fa8533d751eb2d63c8f3c92` en ambos compiladores.

Contrasté los criterios con [RFC 1950 §2](https://www.rfc-editor.org/rfc/rfc1950.txt), [RFC 1951 §3.2](https://www.rfc-editor.org/rfc/rfc1951.txt), [RFC 1952 §2](https://www.rfc-editor.org/rfc/rfc1952.txt) y [PNG 3 §10](https://www.w3.org/TR/png-3/#10Compression). El sufijo está fuera del zlib, una pareja puede leerse a sí misma durante la copia, la integridad de gzip se comprueba por miembro y un corte IDAT puede caer dentro de Adler. El CRC cubre tipo y datos del fragmento. [Go](https://github.com/golang/go/blob/go1.27.5/src/compress/gzip/gunzip.go#L64-L145) requiere llegar a EOF para validar y conservar un lector de bytes para situarse entre miembros. [libdeflate](https://github.com/ebiggers/libdeflate/blob/v1.27/libdeflate.h#L295-L325) permite comprobar consumo y recorrer los miembros. Ninguno sustituye las expectativas propias de cursor y error.

## Reserva y liberación

En la base ejecuté [compat.py](../tests/init/compat.py) y [pressure.py](../tests/init/pressure.py) intactos, con `GIT_DIR` apuntando al historial al extraer 0.1.0. Para el objetivo, en una copia, cambié solo el literal `COMPILER` de `compat.py` por el SHA completo de 07ac8865. Comprobé además la ruta y huella del ejecutable antes de invocar los programas. Pasó el control de la CLI y de lectura bajo `ulimit -v 1048576` en ambas revisiones.

En los [procesos de presión](../tests/init/README.md), los mínimos recalibrados fueron 49.124 KiB para las dos rutas clásicas y 49.204 KiB para la recuperable en ambos compiladores. Las dos tablas de 44 filas coinciden con la [publicada](../tests/init/pressure.tsv), SHA-256 `8ad82f30217fda9b2b051656ec33c2c7bb44a296701fbde20833038dfcc025d9`. Por compilador pasaron las once posiciones de fallo, 22 controles clásicos con salida 101, 15 rechazos antes de adquirir memoria, 88 `ReserveFailed`, 136 liberaciones del códec, 88 del cliente y 22 reconstrucciones zlib en el mismo proceso.

Preparé [el cliente de constructores](../bench/init/worker.n.in) con cada familia, sustituyendo solo los dos nombres al activar `TryNew`. Generé P por la fórmula de filas, verifiqué cada entrada, captura, FNV, pasos y acumulador de las 18 configuraciones y las tres secuencias consecutivas de mapas por ejecutable y caso de [audit.py](../bench/init/audit.py). En P obtuve 258, 514 y 258 avances para lectura, Store y Fast a 4096. Corrí la sonda con `-DNX_AUDIT -O2` y con `-DNX_AUDIT -O1 -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer`. Cada serie por compilador dio 24 inspecciones, 88 reservas y 1.206.162 avances, sin diagnósticos. Las listas ocuparon 44.110, 65.542 y 753.670 bytes útiles y los estados en línea 504, 248 y 248 bytes, respectivamente.

[`inspect`](../bench/init/audit.c#L12-L21) solo comprueba la nulidad del puntero frente a longitud cero. [El bucle](../bench/init/audit.c#L89-L97) exige éxito antes de inspeccionar. Por ello añadí una sonda externa sobre el mismo C emitido sin editar. Guardé por lista dirección, longitud, capacidad y ancho, comprobé el relleno y exigí la misma tupla tras cada llamada, antes de destruir el estado. Incluí centinelas, un primer destino vacío, reintento con un byte, éxito o `MaxOutput=0`, y cierre repetido con destino vacío. Cada combinación de compilador, familia y opciones de GCC dio seis estados, 22 reservas, 38 pasos comprobados y 15 errores esperados, sin reservas adicionales ni cambios de direcciones. En C y D conviene aplicar esta comprobación también a los recorridos largos, preservando el auditor histórico.

[`TryReserve`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/prelude.n#L717-L729) y [`Vec::try_reserve`](https://github.com/rust-lang/rust/blob/1.99.1/library/alloc/src/vec/mod.rs#L1494-L1541) piden elementos adicionales y permiten sobrecapacidad. La igualdad observada entre capacidad y longitud depende de esta ejecución. [zlib](https://github.com/madler/zlib/blob/v1.4/zlib.h#L382-L405) puede diferir la adquisición de la ventana. Aquí debe quedar adquirida al construir para sostener `no_alloc`. Ni la denegación síncrona ni los mapas de estas pruebas estiman el RSS normal o garantizan respaldo físico posterior.

## E/S real, cierres simulados y decisión sobre el escritor

En una carpeta privada pasé al [ejemplo intacto](../examples/consumer/main.n) un zlib de nivel 1 para `ABCD`. El control publicó cuatro bytes y CRC 3675725989. Repetí la inyección de A con `strace -f -y -P` sobre el temporal. Además, adapté [el ensayo del compilador](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/tests/salida.rs) para seleccionar por ruta exacta y ordinal. En este último se ejecutó el cierre real antes de devolver un EIO simulado, tanto en nativo como con `run --no-hot`. No se provocó pérdida física de datos.

| Fallo en la salida del ejemplo | bc58b9b | 07ac8865 |
|---|---|---|
| Cierre primero, creación vacía | Publica, salida 0 | Sale con 1 y −9299, deja `.part`, sin publicar |
| Cierre segundo, entrega | Publica, salida 0 | Sale con 1 y −9299, elimina `.part`, sin publicar |
| Tercer ordinal, fuera de las dos aperturas | Publica correctamente | Publica correctamente |

- En una sonda de [`Writer`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/fs.n#L218-L241) con dos vistas, la salida fue `00 ff 80`. En nativo, bc58b9b detectó el fallo del duplicado, ignoró el del original y 07ac8865 cerró una vez y devolvió el fallo de ese descriptor ([#81](https://github.com/Hackerprod/Nexo/issues/81)). Exigir el cierre antes de publicar y soltar el dueño antes de limpiar. [Linux close(2)](https://man7.org/linux/man-pages/man2/close.2.html) explica el posible error tardío y el riesgo de reintentar el mismo descriptor.
- Comprobé una escritura parcial real bajo [`RLIMIT_FSIZE`](https://man7.org/linux/man-pages/man2/getrlimit.2.html) de un byte, con SIGXFSZ ignorada solo en el hijo. La traza nativa muestra [`write(2)`](https://man7.org/linux/man-pages/man2/write.2.html) de cuatro bytes con retorno 1 y otro de `BCD` con EFBIG. Bajo ambos motores y compiladores hubo error −9299 y no quedaron destino ni temporal. La escritura no vacía a `/dev/full` dio −9207.
- En nativo comprobé 0, 1, 65.535, 65.536 y 65.537 bytes de salida, destino y temporal preexistentes con centinela y una tubería que entregó un bloque almacenado antes de recibir el Adler. La publicación esperó al final. Inyecté EIO en lectura y en renombrado por separado. Se eliminó el temporal. Con EACCES adicional al borrar quedó el temporal y se conservó el −9299 primario. El último diagnóstico perdió el nombre del archivo. Registrar también el texto en ese caso doble.
- Repetí [la prueba de reserva en la entrada](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/tests/programas/leer_en_lo_reservado.n). Los doce controles de archivo y consola conservaron al menos 4096 en ambos nativos y en el intérprete nuevo. En el anterior los doce dieron falso ([#82](https://github.com/Hackerprod/Nexo/issues/82)). Los bytes y recuentos coinciden. La salida por consola conservó los valores 0 a 255. Con tubería cerrada el nativo anterior murió por SIGPIPE. El intérprete anterior y ambos motores nuevos permitieron registrar `Ok(())` al escribir y `Err(-9002)` al vaciar, con salida 1 ([#80](https://github.com/Hackerprod/Nexo/issues/80)). Mantener el protocolo de registros de los lotes.

La comparación posterior de vistas y escritor único está justificada. [#60](https://github.com/Hackerprod/Nexo/issues/60) y [#65](https://github.com/Hackerprod/Nexo/issues/65) ya tenían API en la base. La corrección de cierre afecta a la semántica real en 07ac8865. Un cambio de conteos declarado por el trabajador no demuestra que se hayan evitado aperturas y materializaciones. Exigir trazas y comprobación de reservas, las tres variantes sobre los mismos datos y el mismo compilador, los fallos de limpieza y la ausencia de regresión antes de adoptar. La comprobación previa de existencia no da exclusión entre escritores concurrentes.

## Ensayos posteriores y conservación del historial

Reconté en [cases.json](../bench/results/cases.json) las 425 claves de Nexo. El subconjunto de A contiene 78 del banco, más 18 de construcción y tres del ejemplo. Hay 16 controles distintos por ancho y huella para el sumidero. La lectura de P zlib en archivos tiene 19 aperturas y una copia de 1024 bytes. Sus 7039 bytes de entrada tienen SHA-256 que empieza por `5e36dc47`, frente a `65e7a6ee` en el banco de constructores. No intercambiarlos.

La cobertura puntual de los estadísticos de orden 4 y 13 es `1 − 2 × (1 + 16 + 120 + 560) / 65536`, un 97,873 % con pares independientes, continuos y de mediana común. La probabilidad de al menos 13 excesos en 16 es 59,81 % para probabilidad individual 0,8 y 93,16 % para 0,9. Conservar latencias por llamada, órdenes compensados, duración mínima de 250 ms, datos crudos, dispersión, controles de RSS y réplicas completas de todo exceso de mediana superior a 1,10. La regla de bloqueo por repetición no depende de que el intervalo excluya 1. Deriva, empates y pruebas múltiples limitan las conclusiones. Un intervalo amplio no acredita equivalencia.

Ejecuté la auditoría del §8 en extracciones por SHA. El [verificador de 0.1.0](../bench/verify.py) reprodujo 2180 casos, 19.620 muestras, 2664 controles de sumidero y 341 flujos. [El de 0.2.0](../bench/init/verify.py) aceptó ambas series con `--git` y se detectaron las siete alteraciones de [test_verify.py](../bench/init/test_verify.py). Los tres manifiestos y su contenido coincidieron con las [huellas externas de D](validacion-implementacion-02.md).

No reinicié campañas históricas ni medí tiempos de migración. La comparación completa de compiladores con fuentes iguales y el corte previo a cualquier adaptación siguen a cargo de C. Quedan también la matriz funcional completa, las extensiones de presión y límites, los cruces y las mediciones de las alternativas con réplica independiente de D. No se autoriza cambiar la API, la versión, los límites del producto ni las dependencias.
