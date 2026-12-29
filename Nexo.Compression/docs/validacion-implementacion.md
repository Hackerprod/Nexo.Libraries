# Nexo.Compression 0.1.0 · verificación independiente D

**Dictamen funcional del 29 de diciembre de 2026 · PASS** en `dd3c539d7ddfcf7b6ee67b6c2723dc0fcffcd8ca`. Pasan C1, C2 y la parte funcional de C3. El lector preserva el consumo exacto, valida la integridad y respeta los límites en las pruebas descritas. Ambos escritores generan flujos interoperables y deterministas, dentro de la cota y con las relaciones de tamaño previstas. No encontré un bloqueo funcional de la biblioteca.

**Alcance pendiente.** Queda abierta la revisión final de C3 y D. Falta repetir las mediciones de tiempo y RAM, comprobar sus datos crudos, métodos, tablas y documentación, y revisar los cambios posteriores a esta revisión. Los controles de capacidad y los topes de proceso de este informe no miden el rendimiento ni el RSS.

## Versiones y trazabilidad

Partí de dos copias de `git archive`. En `45c254a0715b0a9f3a87c45f221b3a46a9d57957` pasaron las pruebas publicadas. Una semilla adicional mostró que el clasificador de desacuerdos solo reconocía los códigos reservados de libdeflate en raw. Separé los casos y comprobé sus bytes contra los demás motores. La corrección hasta `dd3c539` solo afecta a `tests/{README.md,differential.py,blockscan.py,streams.py}`. Repetí las pruebas desde la segunda copia. Los dos ejecutables y el C emitido por Nexo fueron idénticos byte a byte entre revisiones. Los resultados adicionales del mismo códec se aplican a ambas.

Usé la [propuesta](propuesta.md) aprobada en [B](validacion-propuesta.md), con SHA-256 de propuesta `5e6aeb7c9dc40f55b9af9cea6dd7bccb04b2c562c28fad58e4ee56d0bb5b87c6`. Contrasté las firmas y los contratos de coste con la [guía de Nexo 0.9.0](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md), revisión `4badaa41d921902731fe644de9a8f8d27aefe680`. Los dos `nexo.lock` y el de mi consumidor independiente resuelven `compression` 0.1.0 con la misma huella `aa4a4fa7be3261b3c7e95c526150d0631aa80069e3f00c3a4eaef5f59f15fd8c`.

Linux x86-64 6.18.64, AMD EPYC 9V74, afinidad de las pruebas 0 y 1. GCC 14.2.0, Go 1.27.5, Rust 1.99.1, Python 3.12.14 con zlib 1.3.2, Pillow 13.0.0 y GNU gzip 1.13. Construí los oráculos fuera del paquete. Verifiqué las distribuciones locales contra las huellas publicadas en el §7, las versiones de las cabeceras y la versión enlazada de zlib.

| Fuente | SHA-256 |
|---|---|
| [zlib 1.4](https://zlib.net/fossils/zlib-1.4.tar.gz) | `02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584` |
| [libdeflate 1.27](https://github.com/ebiggers/libdeflate/releases/download/v1.27/libdeflate-1.27.tar.gz) | `fd87458fadf2cbac51d66762c81f41ed7c7a2bb42047f3c4e6cb74675bae9c72` |
| [Cargo.lock](../tests/rust/Cargo.lock), flate2 1.2.0 sin características predeterminadas y miniz_oxide 0.9.1 | `3590d87d6bbee998c1f2ac939bc2803e8b5b456df073ad57895b8ddb94efe1c1` |

## Repetición desde la raíz del repositorio

Se necesita la caché Cargo del bloqueo y una ruta absoluta `ARCHIVOS` con `zlib.tar.gz` y `libdeflate.tar.gz` según la [guía de pruebas](../tests/README.md). Los programas Nexo y sus pruebas esenciales se pueden ejecutar sin estos oráculos. Usé `-O3 -DNDEBUG -std=gnu11` y enlace estático para las dos bibliotecas C, `go build` y `cargo build --release --locked --offline`.

```sh
set -eu
tmp=$(mktemp -d)
git archive dd3c539d7ddfcf7b6ee67b6c2723dc0fcffcd8ca Nexo.Compression | tar xf - -C "$tmp"
cd "$tmp/Nexo.Compression"
export CARGO_TARGET_DIR="$tmp/target"
for dir in . examples/consumer tests/stream
do
    (
        cd "$dir"
        nexo lock --check
        nexo check
        nexo check --costs
        nexo check --trust
        nexo test
        nexo test --doc
        nexo fmt . --check
    )
done
(cd examples/consumer && nexo build --no-hot -o "$tmp/consumer")
(cd tests/stream && nexo build --no-hot -o "$tmp/stream")
python3 -B tests/matrix.py --exe "$tmp/stream"
python3 -B tests/readers.py
python3 -B tests/writer.py
for seed in 0x19501952 0xd1950201 0xd1950202
do
    python3 -B tests/differential.py "$ARCHIVOS" --seed "$seed"
done
```

- La raíz pasó 16 pruebas Nexo, cinco ejemplos de documentación y el formato de 16 archivos. En cada consumidor se repitieron por separado una prueba y un ejemplo. Pasaron también los bloqueos y los controles de costes y confianza en los tres directorios.
- `nexo doc` publica la API solicitada y `compression.binary`. Los campos internos y `engine` quedan privados. `--trust` no registra módulos de confianza ni bibliotecas C en el producto. Identifica en la biblioteca estándar `list_append`, `list_room` y `mem_capacity`.
- `matrix.py` ejecutó 23.953 casos raw, 617 de límites raw, 2.240 zlib, 9.547 gzip y 175 de límites de envolturas, **36.532 en total**. `writer.py` ejecutó otros 4.026 casos. Se comprueban biparticiones, prefijos, destinos de 1, 2, 7, 257 y 258 bytes, cortes repetidos, reutilización de entrada, centinelas, progreso, drenaje y estados terminales. El consumidor exige el mismo diagnóstico completo en cortes distintos. Los lotes compilados tienen un tope de 40 s y 1 GiB de espacio de direcciones.
- Un tercer paquete con dependencia local comprobó, en `nexo test`, `nexo run --no-hot` y `nexo build --no-hot`, los cinco límites negativos en todos los formatos y estrategias, la copia de límites al construir, vistas de arreglos, rechazo de destinos vacíos con reintento, drenaje de `Finish`, `InvalidState`, rangos desde el mínimo de `I64` y rechazo de una pareja antes de copiarla.

## Lectura, consumo y errores

Contrasté [RFC 1951 §§3.1–3.3](https://www.rfc-editor.org/rfc/rfc1951.txt) con el orden de lectura de campos, la construcción canónica y el cruce del anillo. El acumulador solo toma el siguiente byte si los bits actuales no deciden el campo. La ruta de tabla exige que quepa la longitud de la hoja. Al alcanzar el fin, `First` deja el siguiente byte al consumidor. `Whole` exige el fin físico y comprueba todos los miembros gzip.

La matriz incluye LEN de 0 y 65.535, bloques comprimidos de más de 65.535 bytes de salida, los 29 códigos de longitud y 30 de distancia con sus extremos, 284 con extras 31, repeticiones 16–18 entre alfabetos, tablas degeneradas y ramas reservadas. Comprobé en particular los cursores de `07` y `03 02 00`, respectivamente `ReservedBlock` en (0, 3) e `InvalidDistance` en (1, 7). Con `00 01 00 fe ff 41 1b 05 00` y `MaxOutput=258`, el error es `OutputLimit` en (8, 0). La pareja completa de 258 no cabe después del primer byte.

### Series independientes

1. Enumeré las **65.536 cadenas raw de dos bytes**, como enteros de 16 bits en orden mayor primero. Solo las 64 que satisfacen `int.from_bytes(src, 'little') & 1023 == 3` forman un flujo completo. Todas dan vacío. También enumeré las **65.536 cabeceras zlib** seguidas de `03 00 00 00 00 01`. Obtuve 32 éxitos, 34 `DictionaryRequired` con identificador `03000000` hexadecimal y 65.470 `InvalidHeader`. Exigí el cursor en el primer byte si CM o CINFO eran inválidos, en el segundo si fallaba FCHECK y en el sexto para DICTID. Repetí cada entrada con `Job(op, src, 33)` y `Job(op, src, 1, (1, 1, len(src)))` de [matrix.py](../tests/matrix.py), operaciones 1 y 3. Ambos diagnósticos coincidieron. zlib C y Python confirmaron la aceptación, el consumo y los bytes.
2. Con `random.Random(0xd1950204)` construí 160 flujos raw, cada uno con un bloque almacenado de 32.760, 32.767, 32.768, 32.769 o 65.535 bytes y tres dinámicos consecutivos. Generé árboles completos dividiendo hojas hasta tener 286 longitudes literales, 30–32 distancias y 19 símbolos auxiliares. Alcancé profundidades 15, 15 y 7. Cada dinámico emitió 32 literales alternados con 32 parejas de longitud 258. Calculé los bytes esperados por repetición del sufijo, también con solapamiento. Añadí relleno a unos, 100 cortes por entrada y destinos de 5 y 191 bytes. Pasaron `Decode`, `Whole` y `First` con centinela y presupuestos exactos. Los cuatro motores aceptaron los 140 que declaran 30 distancias. En los otros 20 solo libdeflate y Nexo admitieron declarar 31 o 32 sin utilizar los símbolos reservados.
3. Para [RFC 1950 §2](https://www.rfc-editor.org/rfc/rfc1950.txt) probé las ocho ventanas, con historial de `n = 2^(8+CINFO)` bytes y distancia `n`, y también `n+1` cuando la distancia cabe en DEFLATE. Generé el historial con `(31*i+9) % 256`, lo almacené y emití un bloque fijo con 285 y la distancia ensayada. Construí FCHECK y Adler-32 correctos. En 15 archivos, con destino de 1 o 65.536 bytes y con `Decode`, Nexo coincidió con zlib 1.4 al recompilar `inflate.c` e `inffast.c` con `-DINFLATE_STRICT`. Las siete distancias excesivas dieron `InvalidDistance`. Python/zlib aceptó las 15 con destino amplio.
4. Para [RFC 1952 §2](https://www.rfc-editor.org/rfc/rfc1952.txt) enumeré los 256 valores de FLG en `First` y `Whole`. Incorporé los campos indicados por las banderas, bytes fuera de ASCII y FHCRC cuando correspondía. Las 32 combinaciones sin bits reservados entregaron una A. Las 224 restantes dieron `InvalidHeader` en (4, 0), miembro 1. Los cuatro motores leyeron también la concatenación de los 32 miembros distintos. El máximo de 31 miembros se detuvo al inicio del número 32. Tras un miembro válido comprobé `1f` truncado, `1f 00` y cero como sobrantes e `1f 8b 09` como cabecera inválida. CRC-32 incorrecto prevalece sobre ISIZE incorrecto.

## Oráculos y discrepancias

En cada serie se generan 1.024 entradas con los tres formatos y ambas estrategias. Las lecturas comprueban salida completa y consumo, también con centinela tras el primer flujo y al recorrer gzip concatenado. Por semilla se comparan 10.000 mutaciones distintas de hasta 64 KiB en Nexo, con y sin cortes. Los oráculos limitan cada entrada y salida descomprimida a 4 MiB. Python usa `eof`, `unused_data` y `unconsumed_tail` y pertenece a la familia zlib. Las dos zlib coincidieron con Nexo en las tres series de mutaciones.

| Semilla | Válidas | Rust acepta distancia inválida | Go acepta FLG reservado | libdeflate acepta 286 o 287 | libdeflate acepta rama ausente |
|---|---:|---:|---:|---:|---:|
| `0x19501952` | 1.821 | 62 | 1 | 1 | 0 |
| `0xd1950201` | 1.793 | 81 | 2 | 1 | 0 |
| `0xd1950202` | 1.715 | 75 | 1 | 4 | 1 |

- En la última semilla, el mutante gzip 218 contiene el símbolo 287 y Nexo lo rechaza en (26, 3), miembro 1. Verifiqué que cambiar solo ese código a 285 reproduce exactamente los 352 bytes de libdeflate y conserva las sumas válidas. Los casos raw reducidos `73 1c 03 00` y `73 1c 07 00` se conservan también con las envolturas.
- El mutante zlib 5103, `789cedc0b10000000080307f8e44c3e869b0aa181af1f5`, toma la rama 1 de una tabla de distancia con solo el código 0. Da `InvalidCode` en (18, 6). Cambiar `aa` por `8a` recupera 380 bytes `a3`. Lo reduje a `0dc081000000008020b6fca53e0f`, rechazado en (13, 3). Con último byte `0b`, todos devuelven `AAAA`. La [duplicación de ramas de libdeflate](https://github.com/ebiggers/libdeflate/blob/v1.27/lib/decompress_template.h#L378-L425) explica la aceptación adicional. La corrección del clasificador comprueba el bit o el símbolo exacto con el analizador de bloques y valida de nuevo consumo, bytes y sumas.
- `readers.py` dio 250 coincidencias con Go y Python/zlib y cuatro rechazos de nombres largos por Go. Se confirma el límite específico de Go de 511 bytes más terminador. Nexo recorre estos campos bajo `MaxHeader`. Rechaza FHCRC incorrecto y los ceros posteriores a gzip aunque otros motores los toleren.

## Integración y archivos

La prueba Nexo de [IDAT](../tests/idat.n) y Go verificaron los 15 cortes del zlib de dos filas. Añadí todos los pares `0 ≤ i ≤ j ≤ n` para tres IDAT, incluyendo fragmentos vacíos, con zlib de Python nivel 6 y las dos estrategias Nexo. Las longitudes 14, 14 y 17 dieron 411 archivos diferentes. Go y Pillow recuperaron siempre los píxeles `00 ff 80 7f`. Nexo entregó los seis bytes filtrados `00 00 ff 00 80 7f` con destino de un byte, límite exacto y dos bytes sobrantes en el último IDAT. El CRC del tipo y el zlib de ejemplo fue `d7db2d34`.

En cada fuente alteré por separado el CRC de IDAT y el último byte de Adler-32, regenerando el CRC en el segundo caso. Go rechazó los seis controles. En el par probado con Pillow, `verify()` detectó el CRC y `load()` entregó píxeles en ambos. La prueba Nexo distingue el error del fragmento del error de Adler. La validación de longitud exacta y CRC completo, incluso sobre el sobrante, pertenece al consumidor [PNG](https://www.w3.org/TR/png-3/#11IDAT).

El ejemplo compilado recuperó los cuatro archivos de `readers.py` y descartó los cuatro truncados. Añadí 67 ejecuciones de CLI con la semilla `0xd1950103`, archivos de 0, 1, 65.535, 65.536, 65.537, 131.072, 131.073 y 1.049.127 bytes, FIFO en tramos de 3.079, rutas UTF-8, errores de sistema, destino o temporal existentes y corrupción en un segundo miembro. Verifiqué todos los bytes y el CRC de los éxitos, y la ausencia de publicación o pérdida de archivos previos en los errores. El consumidor de lotes coincidió en texto y binario entre intérprete y ejecutable para 12 casos. La comprobación de nombres previa a la creación del temporal sigue requiriendo el directorio privado indicado por el ejemplo.

**Limitación del entorno.** El código de archivos conserva las reaperturas de [Nexo#60](https://github.com/Hackerprod/Nexo/issues/60) y materializa el prefijo parcial por [#65](https://github.com/Hackerprod/Nexo/issues/65). El intercambio binario usa archivos debido a [#66](https://github.com/Hackerprod/Nexo/issues/66). Reproduje [#67](https://github.com/Hackerprod/Nexo/issues/67) con `(ulimit -v 1048576; nexo --version)`. La CLI termina con 101 al intentar crear el hilo de pila virtual de 1 GiB antes de procesar los argumentos. Lo mismo ocurre con `check` y `run --no-hot` incluso en un programa que solo imprime texto. El ejecutable ya compilado funciona bajo ese tope y el intérprete de la sonda independiente funciona con `ulimit -v 1572864`. Es un límite de espacio de direcciones, distinto de la memoria residente.

## Escritura, tamaños y costes

Regeneré Z, R, L y P en Go siguiendo el §7 y las 16 salidas de referencia en C con zlib 1 fijo, zlib 6, libdeflate 1 y 6. Coincidieron los cuatro SHA-256 y los 16 tamaños de la propuesta. Leí esas 16 salidas en Nexo con ambos modos y en memoria. Para cada entrada comparé también las seis combinaciones de formato y estrategia entre `Encode` y dos particiones con `random.Random(0xd1950203)`, avances de 1 a 8.200 bytes, cortes duplicados y destinos de 193 y 8.191 bytes. El resultado fue idéntico byte a byte.

| Corpus | Original | Fast raw | Fast / original | Store raw | Parejas Fast | Bloques almacenados Fast |
|---|---:|---:|---:|---:|---:|---:|
| Z | 1.048.576 | 6.708 | 0,640 % | 1.048.736 | 4.064 | 0 |
| R | 1.048.576 | 1.048.736 | 100,015 % | 1.048.736 | 0 | 32 |
| L | 1.081.344 | 329.048 | 30,430 % | 1.081.509 | 122.349 | 0 |
| P | 1.049.600 | 11.897 | 1,133 % | 1.049.765 | 4.123 | 0 |

Los 40 archivos comprimidos de este cruce se comprobaron con cuatro motores en modo completo y con centinela, más `gzip -t` y `gzip -dc` en ocho gzip, **336 comprobaciones externas**. `Store` solo generó bloques almacenados. `Fast` cumple las tres metas de tamaño y almacena R. El modelo de colas de `writer.py` reproduce los bytes incluso bajo colisiones con 16 visitas, empates y referencias a 32.768 tras almacenamiento. El anillo de enlace se consulta antes de sobrescribir su ranura. El coste fijo elegido siempre es menor que la alternativa almacenada desde el mismo desplazamiento. Con hasta 42 bits de sobrecarga y siete pendientes caben los 32.774 bytes de la cola. La cota pública añade seis bytes por bloque y la envoltura.

### Comprobación de recursos

Los cuatro métodos de avance cumplen `no_alloc, no_io, no_block, no_suspend`. Comprobé las capacidades iniciales y tras los pasos, separando el estado escalar, la pila, las constantes, los búferes del llamante y la salida completa.

| Estado | Listas, en bytes | Capacidad lógica |
|---|---|---:|
| Lector | 32.768 + 318 + 8 × (1.084 + 128 + 166) | 44.110 |
| Fast | 65.536 + 4 × 32.768 + 2 × 8 × 32.768 + 32.774 | 753.670 |
| Store | 32.768 + 32.774 | 65.542 |

Como control adicional usé `nexo build --no-hot --emit-c` desde `tests/stream`. Incluí el C generado intacto en un arnés local con otro punto de entrada, GCC `-O1 -DNX_AUDIT -fsanitize=address,undefined -fno-sanitize-recover=all` y zlib 1.4. Comparé `nx_allocs` y las capacidades de `Raw.Payload` y `Writer.Payload` antes y después de cada paso. Los tamaños escalares de los estados, incluidos los descriptores de listas, fueron 504 y 272 bytes, respectivamente. El arnés es específico de esta revisión del generador.

- Con semilla `0xd00daa55` y el generador lineal de R contrasté 10.000 casos de endian, lecturas y escrituras inválidas sin mutación, ambas sumas con semilla y corte frente a zlib, ISIZE modular y `EncodedBound` frente a enteros de 128 bits. Los máximos de entrada para que la cota quepa en `I64` son 9221683496175544441, 9221683496175544435 y 9221683496175544423 en raw, zlib y gzip. El siguiente entero produce `SizeOverflow` en cada caso.
- Probé 4 MiB + 101 bytes de datos pseudoaleatorios, ceros, colisiones `ABC` seguidas del índice de 32 bits y bloques aleatorios alternados con su repetición. Recorrí los tres formatos, ambas estrategias, zlib externo almacenado, fijo o normal y salidas con un byte menos de presupuesto. Añadí ISIZE falso de `ffffffff` hexadecimal. Los destinos variaron entre 1 y 65.536 bytes. En 132 operaciones y **305.498 llamadas** no aumentó el contador de reservas ni cambió ninguna capacidad. Los sanitizadores no informaron de errores.
- Para los máximos predeterminados utilicé otro arnés con `-DNX_AUDIT -DNX_PLAIN`, `ulimit -v 98304`, 150 s de tope y destinos de 4.097 bytes. Una secuencia raw de 1.023 bloques almacenados de 65.535 ceros y uno final de 61.439 consumió exactamente 67.108.864 bytes y produjo 67.103.744. Un cero más en el último bloque dio `InputLimit` en (67108864, 0). Un gzip de 1.171.389 bytes generado por zlib 1.4 nivel 1 con 4.096 tramos de 65.536 ceros entregó 268.435.456 bytes y validó su tráiler. Añadir un cero antes del cierre dio `OutputLimit` en (1171380, 6). Los datos se comprobaron por partes, sin retener toda la salida.

Los controles adicionales usan programas temporales. Se indican los datos, transformaciones, versiones y parámetros para reconstruirlos. La matriz y los vectores reducidos de las discrepancias sí quedan incluidos en el repositorio. **D funcional · PASS. D final pendiente de las mediciones y su revisión.**
