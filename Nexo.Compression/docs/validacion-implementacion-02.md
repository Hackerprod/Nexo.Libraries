# Nexo.Compression 0.2.0 · validación independiente de la implementación

**D · PASS** en `669502c5b74348bd3a6842eabe272697e986f168`, 30 de diciembre de 2026. Las once reservas admiten rechazo síncrono y recuperación. La API anterior conserva sus resultados y contratos. En las dos series hubo mediciones que superaron el umbral de tiempo. **Ningún par y caso volvió a superar el 10 % en la repetición de su terna.** Dos alertas coincidieron en las series principales de C y D. La dispersión de los tiempos limita las conclusiones de rendimiento.

El dictamen corresponde a la [propuesta](propuesta-02.md) y a su [validación B](validacion-propuesta-02.md) con el compilador fijado. Cubre este paquete. La integración PNG, una revisión posterior del compilador y el avance de la rama principal quedan fuera del dictamen.

## Revisiones y entorno

Trabajé en extracciones de Git sin cambios de producto. Las revisiones se identifican por SHA completo.

| Componente | Revisión |
|---|---|
| Base 0.1.0 | `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` |
| Producto 0.2.0 | `1147d95239b5227ffa0959d5795058f60c9c80f6` |
| Arnés usado por C | `0d579a2bd7ebe0a4bab4ada2409514fdb4fbb0e8` |
| Entrega de C y arnés usado por D | `669502c5b74348bd3a6842eabe272697e986f168` |
| Nexo 0.9.0 según `nexo version --verbose`, sin cambios locales | `bc58b9b20bae1bdea09893579591d61b54f5f867` |

El compilador tiene SHA-256 `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910`. Usé Linux x86-64 6.18.64, páginas de 4 KiB, glibc 2.41, GCC 14.2.0, strace 6.13, Python 3.12.14 con zlib 1.3.2, Rust y Cargo 1.99.1, Go 1.27.5 y GNU gzip 1.13. Cotejé las dos distribuciones de [zlib 1.4 y libdeflate 1.27](../tests/README.md#escritura-y-cruces-con-versiones-fijadas) por SHA-256. Rust usó los bloqueos del proyecto en modo desconectado.

## Compatibilidad y coste de las llamadas

- Pasaron `nexo check`, `check --costs --json`, `check --trust --json`, `test`, `test --doc` y `fmt . --check`. La base dio 17 pruebas, 6 ejemplos y 17 archivos formateados. La candidata dio 20 pruebas, 7 ejemplos y 19 archivos formateados.
- Comparé los dos módulos de `nexo doc --json` sin los números de línea. Los 26 elementos originales se conservaron. Solo se añadieron `InitError`, `TryNewDecoder` y `TryNewEncoder`. Compilé el [cliente anterior](../tests/init/classic.n) con coincidencia exhaustiva de los 24 casos de `Kind` en las dos versiones y un consumidor externo con los dos casos de `InitError`. Intentar importar los auxiliares de `engine` produjo NX-E1308.
- En `examples/consumer`, `tests/stream` y `bench/nexo` pasaron `lock --check` y `build --no-hot` en ambas versiones. Los bloqueos antiguos frente a la versión nueva fallaron y `check` dio NX-E1311. Tras `nexo lock` en copias, los tres archivos coincidieron byte por byte con los publicados. La huella SHA-256 del paquete es `0dc4a296e84b227365c4dea5aba7d5ddede1b420a31f369e1c3c42752f959ca7`.
- De las 119 funciones del informe de costes se conservaron en las 102 anteriores las promesas, la clasificación de reservas, la certeza y el máximo. Los cuatro métodos de avance (`Feed` y `Finish`) y los siete inicializadores comunes dan `never`, `verified`, máximo 0 y `no_alloc, no_io, no_block, no_suspend`. Los cuatro constructores dan `maybe`, `estimated`, sin máximo, con las tres últimas promesas. `TryFill<T>` tiene certeza `unknown` por una posible copia de T. U8, U32 e I64 dan `maybe`. El análisis contempla la reserva y el crecimiento posible de `Push`.
- Al añadir `no_alloc` a dos consumidores de los constructores nuevos obtuve NX-E0412 con la ruta transitiva hasta `TryReserve`. También lo obtuve con una función genérica que solo reserva dos elementos y se instancia para U8, control de [Nexo#73](https://github.com/Hackerprod/Nexo/issues/73). El único símbolo adicional de confianza es `mem_try_room` en `std.prelude`. El paquete carece de módulos propios de confianza y de enlaces C. No detecté defectos nuevos de Nexo.

En el [código público](../compression.n), ambos constructores llaman primero a `engine.Validate`. En [TryFill](../engine.n) cada lista vacía pide una sola vez capacidad en elementos, traduce el fallo a `ReserveFailed` y solo después de aceptar inserta los escalares. Seguí los retornos con `?` y las transferencias con `move` hasta el estado final. La ruta clásica conserva `FillList`. `Decode` y `Encode` conservan la construcción clásica. El cambio a inicializadores compartidos respeta las fases, contadores, semillas y ventanas de la base.

## Rechazo real y recuperación

Ejecuté [pressure.py](../tests/init/pressure.py) en procesos nativos con pila de 8 MiB, sin recarga ni volcado, con plazo de cinco segundos, `MALLOC_ARENA_MAX=1`, `MALLOC_MMAP_THRESHOLD_=1` y `RLIMIT_AS` calibrado por binario. Coincidieron los tres ejecutables por SHA-256, los mínimos de 49.124, 49.124 y 49.204 KiB y las 44 filas de [pressure.tsv](../tests/init/pressure.tsv). Leí también las trazas con otro analizador, separando el arranque por el mapa de 39.317.504 bytes de la lista retenida.

| Estado | Elementos en orden | Bytes útiles | En línea, bytes | Mapas en KiB | Topes de rechazo recuperable sin cliente, KiB |
|---|---|---:|---:|---|---|
| Lector | U8 × 32.768, I64 × 1.084, 128 y 166, U8 × 318 | 44.110 | 504 | 36 + 12 + 4 + 4 + 4 | 49.204, 49.240, 49.252, 49.256, 49.260 |
| Store | U8 × 32.768 y 32.774 | 65.542 | 248 | 36 + 36 | 49.204, 49.240 |
| Fast | U8 × 65.536, U32 × 32.768, I64 × 65.536, U8 × 32.774 | 753.670 | 248 | 68 + 132 + 516 + 36 | 49.204, 49.272, 49.404, 49.920 |

Los controles clásicos terminaron con 101 en cada posición por versión. En la ruta recuperable hubo 88 rechazos, 136 liberaciones del códec y 88 del cliente. Comprobé el prefijo concedido, la siguiente denegación con los reintentos internos, la devolución por dirección y tamaño y la ausencia de solicitudes posteriores del códec. No hubo crecimiento de `brk` ni `mremap`. Cada uno de los 22 procesos soltó la lista retenida, completó un flujo zlib y terminó con código 0. Los 15 límites negativos individuales devolvieron `InvalidArgument` antes de solicitar memoria.

**Sonda independiente de D.** Mantuve viva una segunda lista de 65.537 U8 llena con `i % 251`. Comprobé su capacidad y cada byte tras cada rechazo y al terminar. Con la misma configuración el mínimo fue 49.276 KiB. Al sumar los prefijos de mapas de la tabla, los tres formatos con First, Whole, Fast y Store dieron 48 combinaciones de formato, ruta y posición. En cada combinación usé sucesivamente cinco límites cero, cinco máximos I64 y los predeterminados.

- Los 144 rechazos dieron `ReserveFailed` y liberaron las 243 reservas previas del códec. Tras soltar la lista de presión, los 48 procesos completaron otro flujo de un byte (`41` hexadecimal). Comparé los paquetes con bloques almacenados o fijos, comprobé el fin, los centinelas y el estado cerrado. Puse a cero los límites del llamante tras construir para verificar que el estado ya tenía copia. Conservé la segunda lista hasta el final.
- Con el tope mínimo recorrí las 31 combinaciones no vacías de campos en el mínimo I64 con los demás a cero. Las 12 rutas dieron **372 errores por API** sin petición de memoria. La nueva dio `InitError.InvalidArgument` y la anterior `Error(Kind.InvalidArgument, 0, 0, 0, None)`. Como control adicional probé cuatro flujos correctos con `nexo run --no-hot`.

La recuperación cubre el rechazo síncrono de una reserva interna durante la construcción. Quedan fuera el arranque, la pila, los búferes del cliente, las copias posteriores y la memoria que el sistema conceda y después no pueda respaldar. Los tamaños de mapa dependen del asignador y el límite de espacio virtual. La capacidad de las listas podría ser mayor en otro ejecutable.

## Bytes, estados y límites

En una extracción auxiliar monté el [adaptador emparejado](../tests/init/pair.n.in) sobre `tests/stream` como hace [paired.py](../tests/init/paired.py). Usé las mismas vistas de entrada, cortes y destinos en ambas familias y comprobé el resultado completo, los bytes tras éxito o fallo, los sufijos, las llamadas de cierre y los reintentos con destino vacío. Las operaciones de memoria completa siguieron pasando por la API anterior.

| Prueba | Resultado de D |
|---|---|
| Matriz de lectura y límites | 23.953 raw, 617 límites raw, 2.240 zlib, 9.547 gzip y 175 límites de envolturas. Total de 36.532 |
| Escritura | 4.026 operaciones con el modelo de bloques y límites. Las cuatro entradas largas del banco cumplieron sus cotas |
| Lectores externos y archivos | 250 coincidencias con Go y Python/zlib. Los cuatro rechazos de nombres largos en Go son los [documentados](../tests/README.md#diferencias-de-lectura). Cuatro archivos recuperados y cuatro truncados sin publicar |
| Dos IDAT | 90 casos en ambos modos. Pasaron CRC, Adler y longitud de filas con `TryNewDecoder`. Go `image/png` confirmó los 15 cortes y dos errores de integridad |
| Tres tramos de datos IDAT | 2.880 casos por ejecutable, con igualdad en la base, la clásica actual y el adaptador. De ellos 1.080 éxitos, 720 `AdlerMismatch`, 720 `InputLimit` y 360 `TrailingData` |

El último control recorre los 120 pares de cortes `0 ≤ a ≤ b ≤ 14` del [vector de dos filas](../tests/idat.n), incluidos tramos vacíos, con destinos de 1, 2 y 7 bytes en First y Whole. Usé el original, un cambio del último byte de `ff` a `fe`, dos bytes ajenos `de ad` y un límite de entrada de 13 en lugar de 14. First dejó intacto el sufijo.

**Cruces nuevos.** En la copia emparejada ejecuté `tests/differential.py` con semilla `0xd20261230`, distinta de las de C. Se cruzaron 1.024 entradas en ambos sentidos con zlib 1.4, libdeflate 1.27, Go y flate2 1.2.0 con miniz_oxide 0.9.1. También se verificó gzip concatenado con GNU gzip. En las 10.000 mutaciones únicas hubo 1.771 aceptaciones y 8.229 rechazos. Nexo coincidió con ambas zlib. Los [vectores reducidos ya existentes](../tests/README.md#escritura-y-cruces-con-versiones-fijadas) se comprobaron aparte.

De los 363 casos con `InvalidDistance`, el lector Rust aceptó 75. Aislé ese subconjunto y leí sus códigos y bits extra con otro lector de DEFLATE. Los 75 eran raw, 61 en bloques fijos y 14 en dinámicos. Procedían de 37 borrados, 21 inserciones, 9 cambios de bit y 8 duplicaciones. En todos, la distancia excedía el historial ya producido. Coincidieron los 75 cursores de Nexo tras la distancia y los rechazos de la base, Go, libdeflate y ambas zlib.

[RFC 1951 §3.2.3](https://www.rfc-editor.org/rfc/rfc1951#section-3.2.3) permite solapamiento y referencias a bloques previos, pero prohíbe apuntar antes del principio de la salida. Aquí no hay diccionario preestablecido. En la mutación 976, contando desde cero, `03 03 00` pide cinco bytes a distancia uno sin historial. Rust entregó cinco ceros y Nexo devolvió `InvalidDistance` en byte 1, bit 7. Se trata de una diferencia de aceptación del lector externo.

### Inspección de memoria por paso

La [auditoría del banco](../bench/init/audit.c) confirmó 132 reservas y 1.809.243 avances en 36 inspecciones por serie, con tramos de 4.096 y 7 bytes. Coincidieron los [controles de C](../bench/init/results/capacity.tsv) y [D](../bench/init/replica/capacity.tsv). Las 27 trazas previas al cronometraje verificaron tres ciclos consecutivos de adquisición y liberación en cada binario que después se midió.

Añadí un arnés externo sobre el C emitido intacto para las tres rutas. Con `NX_AUDIT` y GCC en `-O2` y en `-O1 -fsanitize=address,undefined -fno-sanitize-recover=all`, comprobé cada campo inicial, direcciones, longitudes, capacidades y contador de reservas. Los escalares ocupan 1, 4 y 8 bytes para U8, U32 e I64. El relleno fue cero salvo el índice Fast a −1. Store mantuvo listas vacías para tokens e índice. Los inicios fueron 0 y 32.768 respectivamente.

- Por ejecutable ensayé las 32 combinaciones de cero y máximo I64 y 31 combinaciones negativas por cada una de las 12 rutas. Añadí 900 flujos con cierres, cortes, errores y límites. Usé vacío, una A, 129 repeticiones de AB, un bloque pseudoaleatorio de 32.768 bytes repetido tres veces más sus primeros 17 bytes, 65.537 letras a y 33 repeticiones de `abcqabcx` seguido de 257 copias de `abracadabra`. Usé la semilla de D y zlib de Python en niveles 0, 1 y 6.
- Varié los destinos entre 1, 2, 3, 7, 13, 255, 257, 258, 4.096 y 31 bytes e incluí el destino vacío. Por ejecutable hubo 1.284 construcciones correctas, 5.748 reservas, 372 argumentos inválidos y **287.359 llamadas**. De los 900 flujos, 258 terminaron con éxito y 642 con diagnóstico. Las listas mantuvieron dirección, longitud y capacidad, sin aumentar las reservas durante el avance ni el cierre. Comparé cada paso, error y destino completo entre los seis ejecutables. Los registros de 142.295.234 bytes tuvieron el mismo SHA-256, `0eaa5d607169c96869a2abdeea9b2ffbc8a7bad5898a94edd7e30279dd8695e2`. Los sanitizadores no dieron diagnósticos.

## Coste de construir y liberar

La auditoría reprodujo los [datos de C](../bench/init/results/summary.tsv) a partir de sus 243 lotes principales y 135 de réplica. Hice una sola serie independiente con el [protocolo acordado](../bench/init/README.md#protocolo). Se conservan los [243 lotes principales](../bench/init/replica/samples.tsv), los [162 de repetición](../bench/init/replica/replica.tsv) y los [perfiles](../bench/init/replica/profile) de D. Las dos campañas quedaron separadas. El archivo principal de D tiene SHA-256 `ab87afd617329f28649afd0642c7be8feb1f2f18cca507145bf5a251cc07a6a2` y el de repetición, `ce659b232d101099f71b07e24fc6714a63cb1376b4527b84b11f7efd7538fdf0`.

En D la ventana de medida y perfilado fue de 02:54:00 a 02:56:16 UTC. Usé la CPU lógica 2 de un AMD EPYC 9V74, con afinidad fija, sin otras campañas de la sesión, con el asignador habitual y sin trazas durante el cronometraje. Los [metadatos](../bench/init/replica/system.json) registran el entorno, las opciones y la semilla. Cada lote superó o igualó los 250 ms. Dos rondas de calentamiento y siete medidas dieron 189 lotes útiles en la principal y 126 en la repetición. Hubo 33.351.862 operaciones incluidas las de calentamiento, con un control sin códec en un proceso nuevo por lote.

Recalculé orden y rotación de ternas, consumos, pasos, FNV-1a, acumuladores, RSS, tasas, medianas y desviaciones absolutas medianas (MAD) con un programa ajeno al planificador y al verificador. Regeneré P mediante `(x + 3*y) % 256` con filtro cero por fila. Verifiqué el zlib externo de 7.039 bytes, la salida de 1.049.600 bytes, el final sin sobrante y Adler-32. Un segundo modelo con códigos canónicos, colas de 16 candidatos e inclusión del relleno en el coste reprodujo byte por byte ambas escrituras. Para P obtuvo 33 bloques almacenados y 1.049.771 bytes en Store, y 33 fijos con 4.123 parejas y 11.903 bytes en Fast. En vacío se obtuvieron 11 y 8 bytes.

### Resultados de D

Medianas de la [serie principal](../bench/init/replica/summary.tsv) en orden **base 0.1.0 / clásica 0.2.0 / recuperable 0.2.0**. El flujo P cuenta bytes originales. Las dos tareas sin carga útil se expresan en microsegundos por operación.

| Estado | Crear y soltar, µs | Flujo vacío, µs | P, MiB/s | P, RSS mediano en KiB | P, control en KiB |
|---|---:|---:|---:|---:|---:|
| Lector | 1,128 / 1,072 / 1,340 | 1,359 / 1,233 / 1,883 | 270,43 / 253,73 / 239,93 | 896 / 896 / 896 | 896 / 788 / 896 |
| Store | 1,309 / 1,294 / 1,174 | 1,220 / 1,309 / 1,317 | 246,26 / 267,87 / 283,70 | 1.792 en las tres | 1.792 en las tres |
| Fast | 12,500 / 14,011 / 13,488 | 16,034 / 13,203 / 11,710 | 169,36 / 136,10 / 142,01 | 2.560 en las tres | 1.792 en las tres |

El RSS es el máximo por proceso. Incluye programa, pila, datos residentes y asignador. El lanzador vacío dio 384 KiB. En la creación aislada de Fast los máximos medianos fueron 1.652 / 1.652 / 1.556 KiB, y en la repetición 1.652 / 1.556 / 1.652 KiB. La dispersión alcanza también los controles. La capacidad, las reservas y la memoria del estado en línea se conservaron en todas las rutas. No encontré un crecimiento de memoria atribuible a los constructores.

El criterio de alarma usa la mediana de siete cocientes de tiempos por operación emparejados por ronda. La tabla recoge todos los excesos iniciales de D y su repetición, en mediana ± MAD. Se conservan los [30 pares con sus rondas](../bench/init/replica/ratios.tsv).

| Caso | Par | Principal | Repetición |
|---|---|---:|---:|
| Lector, P | recuperable/clásica | 1,104 ± 0,146 | 1,047 ± 0,075 |
| Lector, crear | clásica/base | 1,101 ± 0,031 | 1,076 ± 0,081 |
| Lector, crear | recuperable/clásica | 1,250 ± 0,215 | 1,071 ± 0,127 |
| Lector, vacío | recuperable/clásica | 1,503 ± 0,232 | 1,028 ± 0,081 |
| Fast, P | clásica/base | 1,259 ± 0,146 | 0,978 ± 0,103 |
| Fast, crear | recuperable/clásica | 1,111 ± 0,126 | 0,846 ± 0,094 |
| Store, P | recuperable/clásica | 1,138 ± 0,136 | 1,050 ± 0,129 |

Las [cinco alertas iniciales de C](../bench/init/results/ratios.tsv) abarcaron cinco ternas y las siete de D, seis. En dos pares hubo alerta en **ambas series principales**. En Fast sobre P, clásica/base pasó de 1,165 a 1,028 en C y de 1,259 a 0,978 en D. En Store sobre P, recuperable/clásica pasó de 1,104 a 0,871 y de 1,138 a 1,050. Como referencia descriptiva, las medianas de las 28 rondas reunidas por par son 1,041 y 1,025. La decisión sigue la repetición por terna prevista en el protocolo.

Otros dos excesos aparecieron solo en la repetición, ambos en clásica/base. En C fue Store sobre P con 1,138 frente a 1,050 inicialmente. En D fue el lector vacío con 1,169 frente a 1,004. Ningún exceso persistió dentro de la misma serie para el mismo par y caso. Estas mediciones no demuestran igualdad de velocidad ni permiten garantizar una ventaja pequeña.

Los perfiles de D atribuyeron a `Writer_Seal` entre el 73,54 % y el 81,82 % de las muestras de Fast sobre P. En lectura y Store recuperables sobre P, `Adler32` recibió el 56,25 % y el 60,61 %. Los seis perfiles recuperables contaron 5, 2 o 4 llamadas a `nx_array_try` por operación según el estado. El perfil breve de creación de Fast clásica carecía de muestras de tiempo. Guardé el [original](../bench/init/replica/profile/F-create-classic.txt) y el [ampliado de cinco segundos](../bench/init/replica/profile/extended-F-create-classic.txt). Este último tuvo 369.938 operaciones y apenas dos muestras de 10 ms. Los perfiles instrumentados quedan fuera de los tiempos comparados.

## Integridad y auditoría sin cronometraje

Contrasté las [huellas de compilación de C](../bench/init/results/build.json) y [D](../bench/init/replica/build.json) con las extracciones por SHA. Coincidieron lanzador, tres trabajadores, C emitido, entradas, salidas y contadores de capacidad. Los seis auxiliares de auditoría incorporan la ruta absoluta de `audit.c`. Tras cotejar su contenido con el archivo extraído, reproduje sus huellas originales usando la ruta de C para la compilación de los sanitizadores y la ruta de diagnóstico equivalente para los demás. Los ejecutables cronometrados coincidieron directamente. Comprobé también las huellas de los dos binarios de perfil ampliado.

La auditoría histórica se hizo sobre la base, conservando el verificador, las pruebas, las tablas, los registros y sus huellas. No reinicié esa campaña. Contrasté las 43 fuentes, los 13 archivos de cada versión del piloto y los 341 grupos de flujos por SHA-256. Recalculé las 19.620 muestras de 2.180 configuraciones, los 2.664 controles de sumidero, 354 grupos de comparación, 198 muestras del piloto, 108 de perfil y 18 de réplica. El verificador original reconstruyó los nueve informes y tablas y rechazó el cruce de los datos antiguos con los archivos fuente de 0.2.0.

En copias desechables introduje diez alteraciones históricas y veinte en la serie de C, actualizando también la huella del archivo alterado salvo al probar el manifiesto. Los verificadores rechazaron las 30 y aceptaron las copias restauradas. Cubrí orden, muestras ausentes, duración, resultados, identidad, controles de memoria, cruces, perfiles, umbral, salidas binarias y tablas. Pasaron asimismo las siete alteraciones de [test_verify.py](../bench/init/test_verify.py).

| Manifiesto | Archivos comprobados | SHA-256 del manifiesto |
|---|---:|---|
| [Histórico](../bench/results/SHA256SUMS) | 28 | `5b0da5f2b4c38f1316019775a3b3144a8432818783ace6da2a279961bd78bf9e` |
| [C](../bench/init/results/SHA256SUMS) | 28 | `1f149f40afc5dcc220d5a6b9d87def0366cba23dbdcad3d7c5941ccf8d13de42` |
| [D](../bench/init/replica/SHA256SUMS) | 31 | `ea73579f740c2e68d9dd6c1831862656362ebcc23b2e145fd2ddf61174c5db09` |

Para comprobar los datos guardados desde la raíz del repositorio con el historial de Git y la versión validada, ejecutar lo siguiente. Las sondas auxiliares descritas en este informe se hicieron en directorios temporales. Los archivos de la réplica se verifican con el programa de la entrega.

```sh
set -eu
dest=$(mktemp -d)
git archive 142e0be56c4ead06e9ec0c28fc455f3c37dfa58b -- Nexo.Compression | tar -xf - -C "$dest"
(cd "$dest/Nexo.Compression" && python3 -B bench/verify.py && cd bench/results && sha256sum --check SHA256SUMS)
cd Nexo.Compression
python3 -B bench/init/test_verify.py
for series in results replica; do
    python3 -B bench/init/verify.py "bench/init/$series" --git
    (cd "bench/init/$series" && sha256sum --check SHA256SUMS)
done
```
