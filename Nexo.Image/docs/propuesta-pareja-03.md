# Cierre de la pareja Image 0.3.0 y Compression 0.2.0

**A para revisión de B.** Se comprueba solo la integración de `compression 0.2.0` en `Nexo.Image/codecs 0.3.0`, con el código de Image y el compilador Nexo 0.9.0 `bc58b9b20bae1bdea09893579591d61b54f5f867` fijados. No habilita una migración nueva ni PNG.

Los PASS separados que se reutilizan son Image D-PASS `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d` sobre `9b17bcf45d35339af9b16ecd5c631606958622db`, y Compression D-PASS `21d076782fa7366942353c1609618c8b67202fbd` sobre `669502c5b74348bd3a6842eabe272697e986f168`. Ambos usaron el mismo compilador `bc58b9b20bae1bdea09893579591d61b54f5f867`. Cualquier resultado de este cierre se identifica por su propio SHA y no se agrega a esos dictámenes.

## Fuentes primarias

- La [guía de Nexo en bc58b9b, sección de versiones fijadas](https://github.com/Hackerprod/Nexo/blob/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador/GUIA.md#versiones-fijadas) define la versión exacta en `nexo.toml`, la huella del lock local y `nexo lock --check`. Esa regla explica las aristas afectadas y permite detectar locks obsoletos. No se traslada la semántica de otra versión del compilador.
- El `binary.n` de Compression en [`21d0767`](https://github.com/Hackerprod/Nexo.Libraries/blob/21d076782fa7366942353c1609618c8b67202fbd/Nexo.Compression/binary.n) y [`669502c`](https://github.com/Hackerprod/Nexo.Libraries/blob/669502c5b74348bd3a6842eabe272697e986f168/Nexo.Compression/binary.n) tiene el mismo SHA-256 `1a61a88402a817a897cd803cd01bf08ee11cbf6b619575d2094c42a6ef80e6a7`. Esto respalda estabilidad del módulo de bytes, pero no demuestra resolución, consumidores, ni integración.
- La [especificación QOI 1.0](https://qoiformat.org/qoi-specification.pdf) define ancho y alto como U32 BE en `[4,8)` y `[8,12)`, firma y marcador como bytes. Microsoft documenta los campos BMP en [FILEHEADER](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapfileheader), [INFOHEADER](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapinfoheader) y [V5](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapv5header). Se usan para formar oráculos exactos, no para ampliar los perfiles admitidos.
- [RFC 1951](https://www.rfc-editor.org/rfc/rfc1951.txt) especifica DEFLATE. Sus operaciones de compresión no son llamadas por BMP/QOI. No se incluyen zlib, gzip, CRC ni PNG en esta integración.

## Árboles, pins y consumidores

Los objetos de referencia quedan fijados así: Image base `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d`; Compression 0.1.0 de la base `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`; y Compression 0.2.0 integrado en `abfc86cf20937765b556d5c750f87aaba596b0fd`. En la propuesta de C solo cambia el pin de `Nexo.Image/codecs/nexo.toml` a `compression 0.2.0`; Image continúa en 0.3.0. Los árboles `Nexo.Compression` de `abfc86c` y del D-PASS `21d0767` son iguales. No cambiar fuentes de Compression, Image, ni las API públicas.

C y D verificarán estas seis raíces y locks, con versión, ruta, aristas y checksum esperados antes y después:

| Raíz | Identidades cambiadas esperadas |
|---|---|
| `Nexo.Image/codecs` | `compression` |
| `Nexo.Image/codecs/tests` | `codecs`, `compression` |
| `Nexo.Image/codecs/tests/external` | `codecs`, `compression` |
| `Nexo.Image/codecs/tests/space` | `codecs`, `compression` |
| `Nexo.Image/codecs/bench/nexo` | `codecs`, `compression` |
| `Nexo.Image/examples/flow` | `codecs`, `compression` |

Huella esperada de Compression 0.2.0 `0dc4a296e84b227365c4dea5aba7d5ddede1b420a31f369e1c3c42752f959ca7`; de codecs 0.3.0 `73f884ea1ec3b6316b1a8b40dbe9db801b57efdab41151b3747dda53a8754b0e`. Las dependencias restantes y sus rutas deben seguir siendo las de cada manifiesto. No incluir `codecs/tests/io`, que no declara dependencias, ni alterar locks de Rust/Cargo.

Dos controles negativos son obligatorios en C y D. Primero, cada lock de la lista debe fallar contra el grafo 0.2.0 antes de regenerarse y pasar después. Segundo, con manifiesto codecs que fija 0.2.0 y el árbol Compression 0.1.0, `nexo check --json` debe señalar el requisito en `nexo.toml`. Registrar salidas y código. También comprobar un cliente externo que declara solo `codecs`, sin declaración directa de Compression: su API pública compila, pero intentar importar `compression.binary` falla con `NX-E1311` y `codecs.internal` con `NX-E1308`. Retirar temporalmente Compression debe dejar funcional el consumidor solo de `image`, y hacer que `codecs` falle por dependencia ausente (`NX-E1321`); esa sonda va en copia temporal.

Actualizar los pins y las rutas de verificación en las guías activas `Nexo.Image/README.md`, `Nexo.Image/codecs/README.md`, `Nexo.Image/codecs/tests/README.md` y `Nexo.Image/codecs/bench/README.md`. Los verificadores activos `Nexo.Image/codecs/tests/gate.py` y `Nexo.Image/codecs/bench/build.py::dependencies()` también exigen hoy 0.1.0. Deben reconocer el grafo de la pareja y validar sus identidades exactas. Mantener la receta histórica por SHA: las órdenes de la campaña 0.1.0 se ejecutan únicamente sobre una exportación intacta de `4b106d5`, con la Compression 0.1.0 de `142e0be`. Ningún cambio debe reescribir sus datos ni redefinir la identidad de sus fuentes. Se puede agregar un modo de pareja o verificador nuevo. Si se adapta un verificador, conservar validable el original mediante su SHA de archivo y prueba contra la exportación histórica. Fijar en cada guía qué comando usa la extracción histórica y qué comando valida la pareja candidata. No afirmar que las campañas históricas prueban el pin nuevo.

## Superficie, pruebas y contratos de reserva

`codecs/internal/fields.n` llama a `ReadLittleU16`, `ReadLittleU32`, `WriteLittleU16`, `WriteLittleU32`. `codecs/internal/qoiformat.n` llama a `ReadBigU32`, `WriteBigU32`. `codecs/internal/raw.n` lee muestras BMP de 16/32 bits con palabras LE; `output.n` escribe RGB565 con `WriteLittleU16`. Los auxiliares reciben rebanadas ya comprobadas por el códec.

Distinguir las APIs que reservan memoria de las que usan almacenamiento prestado. `DecodeInto` y `EncodeInto` prometen `no_alloc` y sirven para medir el contrato de reserva de esta matriz. `Decode`, `DecodeAs` y `Encode` devuelven buffers propios y conservan su contrato de reserva aprobado, que incluye memoria propia. No exigir `no_alloc` a estas últimas. La preparación/lectura del archivo de oráculo, sus copias y la asignación del conductor quedan fuera de la llamada medida. Probar en la llamada concreta, no inferir el contrato por el nombre de códec.

Vectors de oráculo y resultados completos:

| ID | Operación y vector exacto | Éxito/error esperado | Guardas y rechazo |
|---|---|---|---|
| Q1 | QOI RGB, entrada de píxel `12 34 56`, dimensiones 1×1, espacio 0. `EncodeInto` produce exactamente 26 bytes: `71 6f 69 66 00 00 00 01 00 00 00 01 03 00 fe 12 34 56 00 00 00 00 00 00 00 01`. Después `DecodeInto` produce `12 34 56 ff`. | Archivo entero exacto y RGBA `12 34 56 ff`. | 16 bytes de guarda a cada lado. `EncodeInto` con corte de 25 bytes, incluido entre guardas, debe devolver `Error(Kind.Image(image.Error.BufferTooShort), Some(qoi.Format()), 3, -1, Field.FileSize, 0)` y conservar todos los bytes del destino. El destino exacto de 26 permite evaluar `no_alloc`. |
| Q2 | QOI RGBA, 1×1, espacio 0. Archivo de 27 bytes `71 6f 69 66 00 00 00 01 00 00 00 01 04 00 ff 11 22 33 44 00 00 00 00 00 00 00 01`. `DecodeInto` completo da `11 22 33 44`. | Byte-identidad de 27 bytes de entrada, píxel exacto. | Cada prefijo indicado abajo en buffer rodeado por guardas. `DecodeInto` debe errar sin escribir al destino. |
| B1 | BMP BGR24 superior primero, pixel RGB `12 34 56`, ancho/alto 1×1, archivo 58 bytes, DIB 40, planes 1, bpp 24, `BI_RGB`, pixel offset 54, tamaño de imagen 4, resolución/colores restantes cero. Los 4 bytes de raster son `56 34 12 00`. | `EncodeInto` compara todos los bytes con la serialización `struct`; `DecodeInto` devuelve `12 34 56 ff`. | Guardas 16 bytes en ambos destinos; exactitud de largo y respaldo. |
| B2 | BMP RGB565 superior primero, pixel RGB `ff 00 00`, 1×1, archivo 70 bytes, DIB 40, planes 1, bpp 16, compresión `BI_BITFIELDS` 3, pixel offset 66, tamaño imagen 4. Máscaras en 54/58/62: `00 f8 00 00`, `e0 07 00 00`, `1f 00 00 00`. Raster de cuatro bytes `00 f8 00 00`. | Archivo entero según `struct`. Al leer, resultado cuantizado rojo RGB565 documentado. | `EncodeInto` con destino de 69 bytes devuelve `Error(Kind.Image(image.Error.BufferTooShort), Some(bmp.Format()), 3, -1, Field.FileSize, 0)` y deja intacto el respaldo completo. Con destino de 70 compara bytes. Lectura y escritura tienen guardas de 16 bytes. |
| B3 | BMP V5 enmascarado 32-bit, 142 bytes: `BM`, tamaño 142, reserved 0, offset raster 138. DIB 124; width/height 1, planes 1, bpp 32, compresión 3, imagen 4. Máscaras LE en offset 54/58/62/66 son `00 00 ff 00`, `00 ff 00 00`, `ff 00 00 00`, `00 00 00 ff`. Color space sRGB `0x73524742` LE en offset 70 (`42 47 52 73`). Otros campos no citados cero. Raster en offset 138 es `33 22 11 44`. | `DecodeInto` da RGBA `11 22 33 44`; entrada completa coincide con vector. | Guardas. En prefijos 56 y 139–141, error `Kind=Truncated`, `Byte=Len(prefijo)`, `Detail=0`, sin escritura. Tupla completa abajo. |
| H1 | Sonda interna de U16/U32 LE y U32 BE: valores no simétricos en slices y offsets válidos, comparar por byte; cortes cortos/desplazados para lectura y escritura. | Lectura y bytes serializados coinciden con oráculo entero. | Lectura/escritura fuera de rango devuelve `OutOfRange`; buffer de escritura intacto. Esta sonda auxiliar no sustituye errores públicos. |

Tuplas de rechazo público exactas `(Kind, Format, Byte, Pixel, Field, Detail)`:

| Caso/prefijo | Tupla esperada |
|---|---|
| Q2, longitudes 0–3 | `(Truncated, None, n, -1, Signature, 0)` |
| Q2, 4–7 | `(Truncated, QOI, n, -1, Width, 0)` |
| Q2, 8–11 | `(Truncated, QOI, n, -1, Height, 0)` |
| Q2, 12 | `(Truncated, QOI, 12, -1, Channels, 0)` |
| Q2, 13 | `(Truncated, QOI, 13, -1, ColorSpace, 0)` |
| Q2, 14–18 | `(Truncated, QOI, n, 0, Operation, 0)` |
| Q2, 19–26 | `(Truncated, QOI, n, -1, Marker, 0)` |
| B3, 56 | `(Truncated, BMP, 56, -1, Dib, 0)` |
| B3, 139–141 | `(Truncated, BMP, n, 0, Raster, 0)` |

`n` es la longitud exacta del prefijo. En todos los rechazos no se crea archivo de salida ni cambia el destino prestado. B confirmó ambos archivos completos Q2/B3 dan `11 22 33 44`. Las salidas Encode de Q1/B1/B2 se comparan por archivo completo, no por solo cabecera o tamaño.

## Receta acotada y reproducible para C y D

En `Nexo.Image/codecs`, C y D ejecutan por separado para la base y la pareja: `nexo lock --check`, `nexo check --json`, `nexo check --costs --json`, `nexo check --trust --json`, y `nexo doc --json`, junto con `nexo doc compression.binary --json`. Las TOML se cargan con `tomllib`, no con `nexo fmt`. Ejecutar formato solo para fuentes `.n` nuevas o modificadas, enumeradas por archivo. Si no cambió ningún `.n`, registrar que no hay archivo Nexo que formatear. Comprobar los 6 grafos estructuralmente, no solo por el exit status del lock.

Comandos exactos de prueba documentada para el consumidor externo, desde `Nexo.Image/codecs/tests/external`, son `nexo test --json main.n --filter TestBlue`, `nexo test --doc --json README.md` y `nexo fmt main.n --check`. En la copia revisada dieron un caso, un ejemplo y formato limpio. En la raíz `codecs`, no invocar `nexo test --json codecs.n`: esa raíz no declara pruebas y devolvió código 2 con cero tests. Tampoco usar `nexo test` ni `test --doc` sin archivo/filtro desde raíz alguna porque recorren subcarpetas, incluido `codecs/tests/io`. Para Q1–B3/H1, C agrega en `tests/external/pair.n` pruebas `TestPairQ1`, `TestPairQ2`, `TestPairB1`, `TestPairB2`, `TestPairB3`, `TestPairHelpers`, y el comando preciso es `nexo test --json pair.n --filter TestPair` desde `tests/external`; debe contabilizar exactamente seis pruebas. Los tests usan `EncodeInto`/`DecodeInto` con slices y guardas, no wrappers que convierten el buffer a dueño. D corre sus seis tests en su extracción limpia, con los mismos vectores fijados aquí. Esta unidad no cuenta ni invoca la suite completa del paquete.

Las llamadas a validadores también son acotadas. Para el objeto histórico `4b106d5`, desde `Nexo.Image/codecs/tests`: `python3 -B -c "import gate; gate.validate_packages('codecs')"`; desde `Nexo.Image/codecs/bench`: `python3 -B -c "import build; build.dependencies()"`. Verifiqué ambas órdenes con Nexo en PATH y `NEXO_CACHE=no`, salieron 0. Son funciones históricas y no validan el candidato nuevo. En la propuesta de C, `gate.py` y `bench/build.py` conservan esos puntos de entrada para el modo histórico y exponen verificación dirigida de pareja en un archivo nuevo `pair_verify.py`. Desde `Nexo.Image/codecs`, C/D ejecutan `python3 -B pair_verify.py --profile historical` sobre la exportación de `4b106d5` y `python3 -B pair_verify.py --profile pair` sobre la candidata. `pair_verify.py` debe devolver 0 solo con manifiesto/locks/versiones/rutas/aristas/checksums esperados para el perfil elegido y fallar con cualquiera de los grafos cruzados. Es un verificador nuevo y acotado que C añade junto a `gate.py`, no una orden que se afirme existente antes de C. No invocar `gate.py` como script: su `verify()` recorre siete proyectos, formato, tests, docs, e incluye `tests/io`. No construir ni ejecutar el banco entero. El verificador candidato solo lee el árbol y no debe modificar locks. C guarda la salida y estado de cada invocación.

C comprueba los dos controles negativos por el `check --json` directo en la configuración cruzada y locks obsoletos en cada raíz; cada orden, raíz, filtro, número esperado y código se registra por separado. También compila/ejecuta un consumidor que solo declara `codecs`, comprueba el uso de la API pública y los rechazos internos `NX-E1311`/`NX-E1308`; corre el control de `image` solo y Compression ausente en directorio temporal. D parte del SHA íntegro de C, verifica base/candidata sin compartir caché o locks modificados, repite el mismo grafo, los seis tests dirigidos, el test `TestBlue` y ejemplo explícitos, negativos, API, guardas, oráculos, errores y comparación de artefactos cargables. El expediente por ejecución consigna SHA de inputs, oráculos, fuentes, toolchain, ejecutables, sistema, opciones, backend, órdenes, salidas, códigos, memoria y límites. No sumar ni intercambiar evidencias de los dos pins.

## Coste del cambio y falsos positivos

La igualdad de `binary.n` y la comparación de funcionalidad pueden justificar cerrar la pareja sin ventana de tiempos, pero no prueban el binario final. Construir los dos clientes nativos externos de Q1–B3, una vez con pin 0.1.0 y otra con pin 0.2.0, usando mismos fuentes, compilador, opciones y datos. Separar preparación/resolución/compilación del proceso ya construido. Comparar secciones ELF cargables (`PT_LOAD`) byte a byte, instrucciones y datos alcanzables, metadatos de relocación relevante y código generado de esos helpers; ignorar `.strtab`, `.comment`, rutas y otros metadatos no cargables. Huellas de ejecutable completo pueden diferir sin constituir cambio funcional. Si un segmento cargable o una función alcanzable difiere, reducir la primera diferencia a ruta y caso de tabla y añadir exactamente ese caso antes de concluir. Un cambio en BMP debe incluir B2/B3; un cambio en QOI debe incluir Q1/Q2.

Comparar efectos/capacidades de asignación y guardas en los casos dirigidos. El conjunto de lectura/escritura de cabeceras y píxeles de un elemento debe ser `no_alloc`; cualquier diferencia o reserva inesperada se investiga. La RSS/pico se registra como descripción de esos mismos procesos, con línea base del consumidor sin operación y mismo límite, pero sin elevar una lectura aislada a conclusión de mejora. Tiempo de construcción/resolución se reporta aparte de CPU del ejecutable. Solo con autorización expresa para ventana formal de CPU se toman series pareadas de las operaciones dirigidas, con repeticiones, control vacío, orden, CPU, datos, versiones, valores brutos, mediana, dispersión y criterio de incertidumbre fijados antes de empezar. Sin autorización no se toman relojes. Si el código y datos cargables no cambian, contratos/guardas no cambian y el ruido/memoria no admite resolución, declarar la conclusión de coste limitada a ausencia de diferencia estructural observada; no decir que el cambio cuesta cero ni extrapolar a campañas anteriores.

## Evidencia y frontera

Mantener un expediente nuevo de C y uno de D, separados por SHA. El paquete contiene la propuesta aprobada, actualización de guías y validadores activos, oráculos/casos mínimos, resultados completos, manifiestos y locks, además de comparación estructural/costes. Los originales históricos siguen verificables por sus SHA y exportación exacta. Este cierre solo concluye la integración de la dependencia opcional de BMP/QOI en `codecs 0.3.0` sobre Nexo `bc58b9b`; no abre PNG ni otra migración.
