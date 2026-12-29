# Validación independiente de la propuesta de Nexo.Compression 0.1.0

## Dictamen vigente del 29 de diciembre de 2026

**Resultado B · PASS** para la propuesta completa en `282a95105088b1a20f1a3fbb09f2d3a405a01818`. El SHA-256 de `docs/propuesta.md` es `5e6aeb7c9dc40f55b9af9cea6dd7bccb04b2c562c28fad58e4ee56d0bb5b87c6`. Queda resuelto el único bloqueo y procede avanzar a C1.

El commit de corrección modifica únicamente la propuesta. Comparé su contenido con `01b17af` byte por byte. Solo cambiaron las celdas de operaciones de las líneas 63 y 64. Ahora enumeran las ocho llamadas de la tabla del §1 del informe inicial, con el prefijo `binary.` y sus argumentos. Los contratos, el resto de la API, los vectores, los límites y los criterios de aceptación permanecen idénticos.

Extraje las ocho firmas de la propuesta corregida y repetí la sonda de dos paquetes con Nexo 0.9.0, revisión `4badaa41`. Regeneré el bloqueo del consumidor y pasaron `nexo lock --check`, `nexo check`, `nexo check --costs`, las dos pruebas, el ejemplo de documentación y `nexo fmt . --check` en los cuatro archivos, sin avisos de nombres. El consumidor llamó a las ocho operaciones. Tanto `nexo run --no-hot` como el ejecutable de `nexo build --no-hot` devolvieron `bytes=65539 sum=8355876 calls=261 ring=32768 tail=[5, 12, 19]`.

Repetí los 52 vectores, los seis controles estructurales y los 15 cortes PNG. Regeneré también el corpus y las 16 salidas raw con sus 48 lecturas cruzadas. Las huellas, tamaños, consumos y diferencias entre lectores coincidieron con el informe inicial. Este dictamen aprueba el diseño y la viabilidad de la interfaz. En C y D quedan las pruebas del códec real y sus mediciones.

---

## Histórico de la primera revisión

**Resultado B · FAIL** en el commit `01b17af5d979522cc110e89c42dbd4c325f64819`. El único bloqueo que encontré es reproducible antes de implementar el códec. Los ocho nombres públicos de enteros binarios del §2 hacen fallar el control obligatorio de formato del §8. Comprobé una corrección en dos paquetes temporales.

La propuesta revisada el 29 de diciembre de 2026 tiene SHA-256 `6e2b9ba62d73036193dd3584aa5a1bab332a9eba54ad085cf97dd0b5304b0a21`. Regeneré vectores, PNG y corpus desde las fórmulas publicadas y comprobé los motores externos con programas propios. Concuerdan las cuatro huellas, los 16 tamaños y las divergencias descritas. Los ensayos Nexo ejercitan firmas y estados simulados. Las propiedades del códec, las tasas de compresión de `Fast` y las mediciones de Nexo.Compression se comprobarán en C y D.

## 1. Bloqueo y corrección verificable

La [guía de Nexo en la revisión fijada](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md#L2886-L2889) documenta la convención de nombres públicos. `fmt` avisa sin renombrar y `--check` contabiliza el aviso como fallo. Reproducción mínima en un directorio de prueba con Nexo 0.9.0 y el commit `4badaa41d921902731fe644de9a8f8d27aefe680` del compilador.

```sh
printf '%s\n' 'pub fn ReadU16LE() with no_alloc, no_io {}' > nombre.n
nexo check nombre.n
nexo fmt nombre.n
nexo fmt nombre.n --check
```

`check` da éxito. El último comando devuelve 1 y sugiere `ReadU16le`. Al repetirlo con las ocho funciones y el consumidor, el resultado fue `4 archivos, 0 sin formato, 8 nombres fuera de la convención`. Los parámetros y los tipos de retorno compilan correctamente.

**Cambio solicitado a A**. Fijar en el §2 ocho nombres que pasen el formateador y mantenerlos en las referencias a la API. Probé esta familia completa con los tipos propuestos.

| Tipo | Lectura | Escritura |
|---|---|---|
| `U16` | `ReadLittleU16`, `ReadBigU16` | `WriteLittleU16`, `WriteBigU16` |
| `U32` | `ReadLittleU32`, `ReadBigU32` | `WriteLittleU32`, `WriteBigU32` |

También pasan las declaraciones con sufijos `le` y `be` en minúsculas. La elección entre familias es de estilo. El criterio de cierre es que la declaración y la llamada externa de las ocho operaciones acordadas pasen `nexo check`, `nexo fmt . --check` y la compilación del consumidor con su bloqueo actualizado. La causa corresponde al diseño de la API propuesta. El formateador respetó el comportamiento documentado.

## 2. Sonda real de la interfaz en Nexo

Creé dos paquetes temporales. El primero usó el manifiesto del §2, `pub mod binary`, un módulo privado `engine`, estados con campos privados y métodos `edit`. El segundo, en `examples/consumer`, declaró `compression = { path = "../.." }`. Probé `compression.Format`, los demás enumerados, `Limits`, `Step`, `Error` con `Option<U32>` y `@derive(Format, PartialEq)`, ambos constructores, sumas con semilla opcional, llamadas completas, cota y los ocho accesos binarios. En las operaciones sin lógica de flujo usé respuestas de prueba para verificar solo los tipos.

El estado de prueba copiaba datos a través de un anillo de 32.768 bytes. Alimenté 65.539 bytes `(7*i+5) mod 256`, en tramos de hasta 503 y destino de 257 entre dos centinelas. Sobrescribí la entrada consumida inmediatamente. Verifiqué los prefijos, reenvío de sufijos, entrada vacía, destino vacío y reintento, dos vueltas de anillo, tres entregas de un byte en `Finish`, rechazo de `Feed` durante el drenaje y rechazo de un segundo final. Tanto `nexo run --no-hot` como el ejecutable de `nexo build --no-hot` dieron la misma línea antes y después del cambio de nombres.

```text
bytes=65539 sum=8355876 calls=261 ring=32768 tail=[5, 12, 19]
```

En ambos paquetes pasaron `nexo check`, `nexo check --costs` y las pruebas. El consumidor pasó `nexo lock --check` después de generar su `nexo.lock`. Con los nombres de la tabla, pasaron las dos funciones `Test`, un ejemplo de vistas con `nexo test --doc` y `nexo fmt . --check` en los cuatro archivos. El comprobador de costes verificó `no_alloc, no_io, no_block, no_suspend` en los cuatro métodos de paso simulados. Detectó las reservas del constructor y la materialización de la salida propia.

Contrasté [vistas y desplazamientos](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md#L870-L950), [FillList](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/core.n#L32-L39), [Append, Reserve y Capacity](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/prelude.n#L708-L724) y [archivos](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/fs.n#L189-L211). Las vistas recibidas se pueden reutilizar al volver. `WriteBytes` y `AppendBytes` reciben `view Bytes`, y el lector puede dar bloques cortos antes de EOF. En el banco de archivos procede contabilizar la materialización de prefijos y las reaperturas indicadas en el §4.

## 3. Contraste normativo y de interoperabilidad

Leí las especificaciones y las versiones de los motores consultadas en línea. Las decisiones que dependen del perfil elegido merecen pruebas explícitas.

- [RFC 1951, §§3.1.1, 3.2 y 3.3](https://www.rfc-editor.org/rfc/rfc1951.txt) permite limitar el escritor. El lector ha de admitir bloques comprimidos arbitrariamente largos dentro del presupuesto, referencias entre bloques y copias solapadas. Los campos viajan desde el bit bajo y los códigos en orden canónico desde el alto. Las erratas [7764](https://www.rfc-editor.org/errata/eid7764) y [8429](https://www.rfc-editor.org/errata/eid8429) figuran como *Reported*. Comprobé con datos asimétricos la interpretación de los extras y con un árbol sin distancias la segunda cuestión.
- [RFC 1950, §§2.2 y 2.3](https://www.rfc-editor.org/rfc/rfc1950.txt) respalda comprobar CMF, FLG, ventana, FDICT y Adler-32. Los bytes siguientes a Adler-32 pertenecen al consumidor. Es coherente exigir ausencia de sobrante en `Whole` y admitirlo en `First`.
- [RFC 1952, §§2.2 y 2.3.1](https://www.rfc-editor.org/rfc/rfc1952.txt) establece miembros contiguos y bits reservados a cero. Saltar los datos opacos de FEXTRA por XLEN basta para este lector. Verificar también FHCRC, CRC-32 e ISIZE es una garantía adicional válida. Cada miembro empieza con historial vacío.
- [zlib 1.4](https://zlib.net/manual.html), [inftrees.c](https://github.com/madler/zlib/blob/v1.4/inftrees.c#L126-L148) e [inflate.c](https://github.com/madler/zlib/blob/v1.4/inflate.c#L798-L895) confirman las reglas de completitud y la restricción habitual de 30 distancias declaradas. [libdeflate 1.27](https://github.com/ebiggers/libdeflate/blob/v1.27/libdeflate.h#L257-L323) entrega el consumo del primer flujo o miembro al tener éxito y [omite FHCRC](https://github.com/ebiggers/libdeflate/blob/v1.27/lib/gzip_decompress.c#L100-L122).
- Contrasté los contratos de [Go flate](https://pkg.go.dev/compress/flate#NewReader), [gzip](https://pkg.go.dev/compress/gzip#Reader.Multistream) y [zlib](https://pkg.go.dev/compress/zlib#NewReaderDict), [flate2](https://docs.rs/flate2/1.2.0/flate2/), [miniz_oxide](https://docs.rs/miniz_oxide/0.9.1/miniz_oxide/inflate/stream/fn.inflate.html), [Python zlib](https://docs.python.org/3/library/zlib.html#zlib.Decompress.eof) y [GNU gzip 1.14](https://ftp.gnu.org/gnu/gzip/gzip-1.14.tar.gz), apartado *Advanced usage* de `doc/gzip.texi`. El ejecutable GNU de las pruebas fue 1.13.

### Método y resultados

Probé 52 entradas de base, 35 raw, 5 zlib y 12 gzip, más seis controles estructurales. Construí las secuencias de bits con enteros de ancho explícito, salidas de referencia por repetición cíclica y envolturas con sumas independientes. Comparé los bytes completos y el consumo al tener éxito. Cada proceso de prueba disponía de 4 s. Los adaptadores C, Go, Rust y Python limitaron la salida a 4 MiB, muy por encima de los vectores ensayados.

Usé zlib C 1.3.1 y 1.4 con `inflateInit2` y ventanas −15, 15 y 31, libdeflate 1.23 y 1.27 con `*_decompress_ex`, Go 1.27.5 con `bytes.Reader` y `Multistream(false)` o lectura completa, Rust 1.99.1 con `flate2 =1.2.0` en `bufread`, sin características predeterminadas y con `miniz_oxide =0.9.1` seleccionado, y Python 3.12.14 con `decompressobj` y zlib 1.3.2. Python comparte familia con zlib C. En gzip añadí `gzip -dc`, `-t` y `-l` para la concatenación.

| Entrada o control | Observación independiente y consecuencia |
|---|---|
| `03 00`, `03 fc`, `73 04 00`, `01 01 00 fe ff 41` | Todos produjeron vacío, vacío, `41` y `41`. Con `03 fc 1f 8b` consumieron dos bytes. |
| Cero almacenado seguido de `1b 05 00` o `1b f9 00 00` | Todos produjeron 259 ceros. Aceptar 284 con extras 31 es la extensión anunciada. Emitir 285 para 258. |
| `03 02 00` | Solo el lector Rust ensayado devolvió `00 00 00`. Rechazar la distancia sin historial antes de copiar. |
| Dinámicos del §6 | Con 1 o 30 posiciones de distancia todos devolvieron `41`. Con 31 o 32 ambas libdeflate devolvieron `41` y los otros lectores fallaron. Aceptar la declaración de hasta 32. Todos aceptaron el literal sin distancias y el fin único. |
| Distancias 1, 2, 3, 31, 256, 257, 16.385, 32.767 y 32.768 | Todos produjeron exactamente `n+258` bytes. Para 31 obtuve el final `1b 95 06 00`. Para 32.768 consumieron 32.778 y devolvieron 33.026. |
| Cabecera `08 1d`, distancias 256 y 257 | Todos los lectores normales aceptaron ambas con destino amplio. Recompilé zlib 1.4 con `-DINFLATE_STRICT`. Dio 514 bytes para la primera y `Z_DATA_ERROR` por distancia para la segunda. Es viable exigir la ventana declarada. |
| `78 01 73 04 00 00 42 00 42 1f 8b` y FDICT del §6 | En el primero todos consumieron nueve y dejaron dos. Con DICTID 1 solo Go aceptó. El perfil acordado debe informar `DictionaryRequired` aunque el diccionario sea vacío. |
| Gzip de dos miembros de 21 bytes | Todos los lectores de primer miembro devolvieron `41` y dejaron 21 bytes. Go en modo completo y GNU devolvieron `41 41`. `gzip -l` mostró 42 comprimidos y 1 descomprimido. |
| Gzip de 38 bytes con todas las opciones | Recalculé FHCRC `3e6a` sobre 25 bytes. Todos aceptaron `6a 3e`. Al cambiarlo a `6a 3f` solo las dos libdeflate aceptaron. |
| FLG `20`, tres ceros finales, segundo miembro defectuoso | Go aceptó la bandera reservada. GNU toleró los tres ceros. Con CRC erróneo en el segundo miembro GNU entregó `41 41` y salió con 1. La salida incremental sigue siendo provisional hasta confirmar el final. |
| Límites de bloque | Todos aceptaron LEN=65.535 en 65.540 bytes almacenados. Un bloque fijo de 419 bytes con un literal y 256 parejas de 258 a distancia uno produjo 66.049 bytes. |
| Tipo 3, LEN/NLEN malo, fin truncado, reservados | Todos rechazaron `07`, `01 01 00 ff ff 41`, `03`, `1b 03 00`, `1b 07 00`, `73 04 3e 00` y `73 04 7e 00`. Los cuatro últimos ejercitan 286, 287, distancia 30 y distancia 31. |

**Controles añadidos**. `05 83 25 01 00 00 00 80 fe ef ed 38 0c` usa 18, 17 y 16, con una repetición de seis longitudes de dos bits que cruza del alfabeto literal al de distancias. Todos devolvieron `fd`. Cambiar el segundo byte a `81` excede la tabla y todos lo rechazaron. También fallaron el auxiliar vacío `05 00 00 00`, HLIT excesivo `f5 00 00 00` y CINFO=8 con FCHECK válido `88 1c 73 04 00 00 42 00 42`.

Detecté otra divergencia. En el dinámico del §6 con solo el símbolo 256 y una longitud de distancia cero, el flujo ocupa 42 bytes. Cambiar el último byte de `00` a `02` elige la rama sin asignar. Las dos libdeflate devolvieron vacío, y zlib, Go y Rust rechazaron el flujo. El [constructor de tablas de libdeflate](https://github.com/ebiggers/libdeflate/blob/v1.27/lib/decompress_template.h#L378-L425) documenta esa duplicación. La regla del §3 ya exige tratar la rama como inválida. Conviene guardar el caso como regresión con `InvalidCode`.

## 4. Consumo, errores y límites

Los tres estados de `Step` más `Err` bastan. Comprobé con Python todas las biparticiones de `03 fc`, del zlib de nueve bytes y del gzip de 21 bytes, seguidos de `1f 8b`. En 3, 10 y 22 cortes respectivamente, `eof` se alcanzó al terminar el flujo, el centinela quedó en `unused_data` y `unconsumed_tail` quedó vacío. La implementación Nexo aún deberá demostrar esto con salidas pequeñas, también cuando su vía rápida anticipe bits.

| Situación | Regla que debe observar el consumidor |
|---|---|
| `Feed` y `NeedInput` | Entregar primero los bytes escritos. Se agotó el fragmento. Si era vacío, se puede obtener `(0,0)` y hay que cambiar la entrada o señalar EOF. |
| `Feed` y `NeedOutput` | La vista positiva está llena. Reenviar desde `Consumed`, aunque el sufijo sea vacío. Una copia solapada puede escribir sin consumir. |
| `First` y `End` | El final puede llegar en `Feed`. Usar también el último prefijo escrito, guardar el sufijo y no llamar a `Finish`. |
| `Whole` y escritor | Al agotar fuente y sufijos, `Finish` solo puede dar `NeedOutput`, `End` o error. Con `NeedOutput` escribe al menos un byte y consume cero. Repetir `Finish`. Una segunda cabecera gzip incompleta impide confirmar el archivo. |
| Error o estado terminal | En `Err` se descarta el destino de esa llamada. Un error de flujo o `End` impide avanzar. Un destino vacío en estado activo admite reintento. |

Con entrada y destino positivos siempre disminuye el sufijo, se escribe, se termina o hay error. Un bucle que repita `Feed` vacío tras `NeedInput` puede no avanzar. Los máximos son acumulados, salvo la cabecera por miembro. En particular, al igualar `MaxOutput` aún se debe procesar un fin y su tráiler con una vista física positiva. Con `MaxInput=9`, el zlib seguido de centinela debe poder terminar en `First` sin cobrar los dos bytes externos. Los límites de salida y de miembros no se deducen de ISIZE ni se reinician al concatenar.

**Precisiones útiles para C, sin bloqueo adicional**. Fijaría en pruebas el valor de `Member` en raw, zlib y errores de argumentos, así como la prioridad cuando varias restricciones coinciden. Ejemplos útiles son `MaxInput=MaxHeader` bajo una cabecera incompleta y los sufijos `1f`, `1f 00` y `1f 8b 09` tras un primer gzip correcto. Para el primero ya procede `Truncated`. Para los otros dos conviene fijar el punto de reconocimiento de un nuevo miembro y distinguir `TrailingData` de `InvalidHeader`. Verificar la misma variante y cursor con el byte decisivo en fragmentos distintos. En raw, `07` prueba el tipo reservado tras tres bits y `03 02 00` la distancia sin historial tras quince. El cursor lógico es, respectivamente, byte 0 bit 3 y byte 1 bit 7. La validación de rangos binarios debe hacer las comparaciones previas a `Len-at`, especialmente para −1 e `I64` máximo.

### Coste y aritmética comprobados

- Para un desplazamiento inicial de 0 a 7, el bloque almacenado añade respectivamente 40, 39, 38, 37, 36, 35, 42 y 41 bits. El fijo elegido, con el coste de fin y la alineación aplicable, cuesta a lo sumo la alternativa almacenada desde ese mismo desplazamiento. Por suma, `n + 6*max(1,ceil(n/32768)) + envoltura` cubre el flujo, incluso para vacío. Con hasta siete bits pendientes, la cola de un bloque de 32.768 bytes puede contener como máximo 32.774 bytes completos. Hay que drenar cabecera y tráiler aparte.
- Con enteros de precisión arbitraria hallé los mayores `n` cuya cota cabe en `I64`. Para raw, zlib y gzip son `9221683496175544441`, `9221683496175544435` y `9221683496175544423`. Los tres dan `9223372036854775807`. El siguiente entero en cada caso exige `SizeOverflow`. Reservar según esta cota para toda entrada desperdiciaría memoria.
- El lector dispone de margen bajo 64 KiB. Un ejemplo de distribución usa 32.768 bytes de historial, 318 longitudes, 339 símbolos `U16`, tres conjuntos de 40 contadores o índices `U16` y tablas rápidas de 512 y 64 entradas `U32`. Suman 36.308 bytes. Es una estimación de viabilidad. Los acumuladores de validación deben poder representar 32.768 plazas y detectar valores negativos.
- En otra sonda Nexo, `mem.SizeOf` dio 1, 2, 4 y 8 bytes para `U8`, `U16`, `U32` e `I64`. `core.FillList` dio capacidades 32.768, 32.768, 32.768, 32.768, 32.768 y 32.774 para cabezas, enlaces, tokens, historial, bloque y cola. El producto por los tamaños sumó **753.670 bytes** en intérprete y ejecutable, dentro del MiB lógico. Aún se debe controlar la memoria residente y el crecimiento real de cada estado.
- El máximo de exploración es `32768*16*258 = 135266304` comparaciones de bytes por bloque lleno como cota conservadora. Es importante probar colisiones. Una vista de entrada pequeña no fracciona por sí misma la búsqueda de un bloque ya lleno. Se puede acotar la memoria sin prometer una latencia pequeña por llamada.
- La cota del segundo acumulador de Adler a 4.096 bytes es 2.408.114.175. Cabe en `U32`. Probé en Nexo `WrappingMul`, `ShiftRight(17)`, `WrappingAdd` al cruzar 2³² y consulta de una tabla `comptime` bajo `no_alloc`. Confirmé externamente `cbf43926` y `091e01de` para `123456789`, incluidos los diez cortes, y 0 y 1 para vacío.

## 5. PNG de dos filas

[PNG 3 §5.5](https://www.w3.org/TR/png-3/#5CRC-algorithm), [§10](https://www.w3.org/TR/png-3/#10Compression) y [§11.2.3](https://www.w3.org/TR/png-3/#11IDAT) permiten cortar el zlib en cualquier byte, incluso en Adler-32. Los IDAT han de ser consecutivos. El CRC de cada fragmento cubre tipo y datos. El lector de Image debe comprobarlo incluso sobre sobrante del último IDAT que decida ignorar. Se prohíbe FDICT. El límite de salida del códec debe acompañarse de igualdad exacta de filas y de un límite independiente sobre todos los datos IDAT.

Reconstruí IHDR de 2 × 2, grises de 8 bits, sin entrelazado, dos IDAT e IEND. Para `78 01 63 60 f8 cf d0 50 0f 00 05 81 01 ff` obtuve las dos filas filtradas `00 00 ff 00 80 7f`, Adler-32 `058101ff` y CRC-32 de `IDAT` con todo el flujo `d7db2d34`. Cada división de 0 a 14 produjo un PNG de 83 bytes. Go 1.27.5 con `image/png` y Pillow 13.0.0 recuperaron en **15 de 15** los píxeles `00 ff 80 7f`.

| Control con corte 12 | Go | Pillow |
|---|---|---|
| Invertir el bit bajo del CRC del primer IDAT | Error de suma PNG | `verify()` detectó el CRC. `load()` entregó píxeles. |
| Invertir el bit bajo del último byte de Adler y regenerar el CRC del IDAT | Error de suma zlib | `verify()` y `load()` aceptaron. |
| Añadir `de af` en el último IDAT y recalcular el CRC | Cuatro píxeles correctos | Cuatro píxeles correctos |

Los resultados de Pillow justifican usar verificaciones específicas de las dos capas en las pruebas negativas. El uso de un solo `Mode.First` y de límites exactos sirve para Image. Si el flujo termina justo antes de un IDAT vacío aún queda validar el fragmento, sin volver a llamar al estado cerrado.

## 6. Corpus y banco de medida

Descargué de nuevo [zlib 1.4](https://zlib.net/fossils/zlib-1.4.tar.gz) y [libdeflate 1.27](https://github.com/ebiggers/libdeflate/releases/download/v1.27/libdeflate-1.27.tar.gz). Contrasté versiones y sumas con los metadatos públicos de [madler/zlib](https://api.github.com/repos/madler/zlib/releases/tags/v1.4) y [ebiggers/libdeflate](https://api.github.com/repos/ebiggers/libdeflate/releases/tags/v1.27). Los SHA-256 respectivos fueron `02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584` y `fd87458fadf2cbac51d66762c81f41ed7c7a2bb42047f3c4e6cb74675bae9c72`. Construí ambas bibliotecas estáticas con GCC 14.2.0 y `-O3`. Para el contraste antiguo usé zlib 1.3.1 del sistema y libdeflate 1.23 estática.

Regeneré Z, R, L y P en Go a partir del §7. R usa desbordamiento natural de `uint32`, L usa `%08d,GET,/asset/%03d,200,%04d\n` y P tiene 1.024 filas de 1.025 bytes. Los SHA-256 de entrada fueron los siguientes.

| Caso | Bytes | SHA-256 |
|---|---:|---|
| Z | 1.048.576 | `30e14955ebf1352266dc2ff8067e68104607e750abb9d3b36582b8af909fcb58` |
| R | 1.048.576 | `8ffdf7e6cfde155ab118e1f70435db9efd0e96745e674854895edd173fc591ca` |
| L | 1.081.344 | `8af2bc349f2270701e7e883674adc9dd3028e0302a714dedcd9c8576e7abfdff` |
| P | 1.049.600 | `efd6be7107d622bbdb37fd3daf10a7fc3a34ff2831aed8c3aecdb96083e9e73a` |

Usé `deflateInit2` con método 8, ventana −15, memoria 8 y una llamada `Z_FINISH`. Con libdeflate usé `libdeflate_deflate_compress`. Las columnas de tamaños expresan bytes raw. La última indica el primer BTYPE en el orden de las cuatro columnas.

| Caso | zlib 1 fijo | zlib 6 normal | libdeflate 1 | libdeflate 6 | BTYPE |
|---|---:|---:|---:|---:|---|
| Z | 10.166 | 1.033 | 1.220 | 1.070 | 1, 2, 2, 2 |
| R | 1.048.896 | 1.048.896 | 1.048.661 | 1.048.666 | 0, 0, 0, 0 |
| L | 351.452 | 221.896 | 234.494 | 174.489 | 1, 2, 2, 2 |
| P | 19.302 | 7.033 | 7.237 | 7.067 | 1, 2, 2, 2 |

Cada uno de los 16 archivos se leyó con Go, Rust y la otra biblioteca C. Las 48 lecturas consumieron la entrada exacta y devolvieron todos los bytes originales. BTYPE confirma por qué el nivel o `Z_FIXED` por sí solos no garantizan una muestra de tipo determinado.

### Prueba piloto del método

Ejercité una sola fila de descompresión raw con tamaño conocido, sobre P comprimido con zlib 6. El archivo de 7.033 bytes tiene SHA-256 `945e33ff51eb8b489c538b4c36f36bc131902b46e4f0488daf17c960cf5539ad`. Usé Linux x86-64 6.18.64, AMD EPYC 9V74, afinidad `taskset -c 2`, un trabajador, cuota global de cuatro CPU y 16 GiB. Ambos motores recibieron entrada residente y destino preasignado y tocado. Incluí construcción, lectura y destrucción del estado en cada llamada. Fuera del intervalo verifiqué ambos recuentos y los 1.049.600 bytes por comparación completa.

Dos calentamientos y siete rondas en procesos nuevos, con orden barajado por `random.Random(0x4217)`, acumularon al menos 100 ms de `CLOCK_MONOTONIC` por lote y motor. Registré `VmHWM` del proceso, incluido el control con los mismos datos, destino y salida esperada residentes. [time.Ticks](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/time.n#L5-L6) permite usar el mismo tipo de reloj en Nexo.

| Motor | Mediana µs/llamada | MAD µs | MiB/s sin comprimir | Mediana VmHWM KiB |
|---|---:|---:|---:|---:|
| zlib 1.4 | 89,773 | 6,792 | 11.150,1 | 2.792 |
| libdeflate 1.27 | 53,977 | 6,388 | 18.544,4 | 2.808 |
| Control | — | — | — | 2.788 |

Pares de nanosegundos acumulados y llamadas, en orden de ronda, para recalcular las dos medianas.

```text
zlib        100065652/1287 100005724/951 100158719/1207 100013788/978 100007322/1114 100057313/1176 100024399/1058
libdeflate  100002105/2046 100033516/2102 100021212/2229 100014891/1565 100020061/1853 100008642/1622 100029984/1838
```

Es una prueba local de viabilidad. La memoria residente del control casi alcanza las cifras de ambos motores. No cabe deducir de la resta el tamaño de sus estructuras internas. Esta única entrada muy repetitiva y caliente en caché tampoco caracteriza el rendimiento general.

El plan del §7 permite una comparación justa si mantiene separadas las series con salida conocida, memoria completa, flujo y archivos. Para Go y Rust hay que registrar qué tamaño de fragmento controla de verdad el adaptador. Conviene medir frente al mismo sumidero, declarar si existe copia adicional y omitir una fila común cuando un motor no pueda cumplir el trabajo, por ejemplo validar varios miembros o comprobar FHCRC. Los objetivos de tamaño para `Fast` son contrastables. Aún faltan las mediciones reales para valorar velocidad, RAM y compresión en Nexo.

## Cierre

Se pueden conservar el núcleo incremental, los perfiles de formato y el plan de pruebas. Para repetir B basta revisar la corrección de las ocho denominaciones y verificar la interfaz pública acordada con el consumidor y la herramienta de formato. El resto de observaciones sirve para concretar pruebas en C.

**Veredicto para `01b17af5d979522cc110e89c42dbd4c325f64819` · FAIL**
