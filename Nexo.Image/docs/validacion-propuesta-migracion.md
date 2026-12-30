# Dictamen técnico sobre la migración de Nexo.Image 0.3.0

**PASS de B sobre la [propuesta](propuesta-migracion.md) de `2515ccf0766c927d6305116c336825d8a75d1783` · 30 de diciembre de 2026.** Las fuentes de partida admiten ambos compiladores. La corrección del cierre se observa directamente con cinco descriptores y un BMP con la fila superior primero. Las 200 firmas del núcleo y las 172 de los formatos se conservan. El diseño permite separar los efectos de compilador, dependencia e implementación.

Este dictamen autoriza la comparación de C en el paso 1. La aprobación de la migración completa corresponde a D. Siguen pendientes la serie pareada, las baterías completas de C y D, la integración de Compression 0.2.0 migrada con su propio PASS de D y los ensayos de sustitución. No hay aquí una conclusión de velocidad ni una autorización para modificar UI o añadir formatos.

## Identidad y orden de trabajo

Comprobé que la única diferencia respecto al [cierre de 0.3.0](validacion-implementacion-03.md) en `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d` es el documento de A, SHA-256 `abd2f9631ccc9d43179a002a999126d3e4b8a52b7304a5226e8d4251c97649a2`. Verifiqué los tres árboles del apartado 1. En dos exportaciones independientes del cierre cotejé los 613 archivos con sus objetos de Git, y cada ruta y su SHA-256 entre exportaciones. El diccionario de rutas relativas POSIX a huellas, serializado como [JSON canónico del verificador](../tests/contracts.py), dio `76a27941d7d7233332a9aab8f740518f59ed400d77a58cac3681bc82aef4109c` antes y después. Cada sonda adicional vivió fuera de esos árboles.

| Nexo 0.9.0 | SHA-256 del ejecutable comprobado |
|---|---|
| [bc58b9b20bae1bdea09893579591d61b54f5f867](https://github.com/Hackerprod/Nexo/tree/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador) | `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910` |
| [07ac8865adada732f82f264d90a5fce9d33709a0](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0/compilador) | `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` |

En Linux x86-64 y Python 3.12.14 comprobé la ruta activa, la revisión completa, `dirty=false` y el árbol limpio de cada compilador. Comparé la [guía](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md) y las [novedades](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/NOVEDADES.md) con los archivos efectivos. En `std` cambian `fs.n`, `prelude.n` y aparece `raw.n`. En `rt` cambian `nx_core.h`, `nx_hot.h`, `nx_net.h`, `nx_std.h` y `nx_vm.h`. Los resultados miden el conjunto que acompaña al compilador.

1. Para el primer contraste conservar [image](../nexo.toml) y [codecs](../codecs/nexo.toml) 0.3.0, Compression 0.1.0 y UI 0.1.0, los clientes, los datos y los bloqueos. Guardar el comportamiento de los controladores sin adaptar. Por ejemplo, el control `toolchain()` de [contracts.py](../tests/contracts.py) exige literalmente bc58b9b y el inventario histórico de `tests/transform` carece de `file_finish`. Un rechazo por esas razones debe quedar separado de los diagnósticos de producto.
2. Tras publicar ese corte y recibir confirmación, verificar el SHA y el árbol exactos de Compression 0.2.0 ya migrada y validada por D. Comprobar el rechazo por versión antes de actualizar la restricción en `codecs`. Regenerar con `nexo lock` allí y en sus cinco clientes, leer TOML, repetir la generación y comprobar los 15 bloqueos. Los otros nueve deben permanecer idénticos. En la copia de [negative.py](../codecs/tests/negative.py) y en [cross.py](../codecs/tests/cross.py) hay que cubrir el grafo real de módulos de esa dependencia. Hoy se enumeran expresamente la raíz y `engine`. Conservar los códecs opcionales y el núcleo sin dependencias.
3. Sólo entonces comparar cada sustitución sobre la pareja del paso 2 y evaluar la combinación si se acepta más de una. Mantener las pruebas del [núcleo aislado](../tests/compatible.py) en `4badaa41` y `fc1d71fd`, tanto históricas como actuales. En el cruce desde 0.2.0 retener el control de mero cambio de versión antes de cualquier cambio de módulos y la igualdad de ejecutables con rutas distintas y `--map-path`.

## Informes, clientes y costes reproducidos

En los 17 proyectos de cada exportación ejecuté `nexo check --json`, `nexo check --costs --json`, `nexo check --trust --json`, `nexo doc --json` y `nexo fmt . --check`. Pasaron los 15 `nexo lock --check`. Desde la raíz pasaron `nexo test --json` y `nexo test --doc --json` con 79 pruebas, incluidos los 23 rechazos esperados, y 13 ejemplos. Cotejé los registros por orden, archivo y prueba. Fuera de `ms` sólo varió el segundo campo de la salida de [TestJob](../bench/nexo/main.n), tiempo positivo. Los otros seis fueron `2`, `1184`, `4205`, `4205`, `0`, `0`.

- Los 17 informes de documentación coincidieron byte a byte. Así ocurrió también con costes y confianza de ambas bibliotecas. Reproduje las huellas públicas `f5e992624036376cb07afb9e3cb9a2071220a7ce59aec53ccad9e8b9066cd589` y `48434295ab057d8dd363cdaccb5fcbda48ff3b88330a09884707330af7898413`. Se preservan las [97 firmas previas](../tests/transform/api-01.json), los modos y las derivaciones.
- En el núcleo comprobé 198 funciones, 144 promesas `no_alloc` y las ocho cadenas del [inventario corregido](../tests/contracts.py). En [contracts.n](../tests/transform/contracts.n), `Borrowed` da `never` y `Make` da `maybe` tanto en la declaración como en las cuatro especializaciones. La mención a `never` para la cabecera de `Make` en la [guía anterior](../tests/transform/README.md) describe otra etapa de [#73](https://github.com/Hackerprod/Nexo/issues/73). Conviene fecharla al actualizar la guía.
- En los siete proyectos de formatos conté 259 funciones. De las 144 del producto, 140 dan `never/verified`. Sólo `Owned` presenta crecimiento directo, primero `TryReserve` y luego `Push`. Conservé las cadenas de `Decode`, `DecodeAs` y `Encode`. En la sonda de [gate.py](../codecs/tests/gate.py) pasaron los 25 genéricos por cinco tipos y las ocho mutaciones del inventario. Las siete declaraciones de cliente con certeza `unknown` tienen 52 usos, 45 `never` y siete `maybe`. Estos últimos se reparten entre `policy.Wrong` y `boundaries.Low`.
- En copias desechables pasaron los ocho controles de compilación de [negative.py](../codecs/tests/negative.py) con sus positivos, las tablas TOML incorrectas, la alteración de un auxiliar privado y la retirada de Compression. En una segunda copia con sólo los módulos raíz de `image`, su manifiesto y [el consumidor](../examples/consumer/main.n) también pasaron el bloqueo y la ejecución, con `[81, 9, 2, 83, 10, 4, 85]`. La suite recursiva sí necesita los proyectos opcionales.

Para las diferencias de cliente omití sólo `line, column, start, end, message`. Confirmé las 33 entradas de coste distintas en 15 proyectos. En 23 desaparece `no_block` de `keeps` y en diez cambia sólo el recorrido de asignación. Ninguna modifica `promises` ni `allocates`. De los caminos que ya no terminan en `SaveBytes → Open`, 17 llegan desde `WriteBytes`, cuatro desde `AppendBytes`, dos desde `Path.AppendBytes` y uno desde `Path.WriteBytes`. En el `Main` de [transporte](../codecs/tests/io/main.n) se añade el cambio de `Path.ReadBytes → LoadBytes` a `WriteBytes → SaveBytes` en la ruta de `Parts`.

En confianza hay 18 cambios en diez proyectos. `std.fs.RawFinish` aparece en seis y cambia de `view` a `edit` en transporte y `flow`. Ganan el efecto `block` cinco apariciones de `RawWrite`, tres de `RawFlush`, una de `RawWriteBytes` y una de `RawWriteError`. La referencia de verificación debe distinguir estas diferencias por proyecto y seguir rechazando cualquier ruta, símbolo o enlace ajeno.

## Sondas sobre el lenguaje y las alternativas

Tomé los [programas oficiales de 07ac8865](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/tests/programas) para ambas herramientas. Usé `run --no-hot`, `build --no-hot --stack 8 --map-path "$work=project"`, `--emit-c` por separado y las entradas y salidas de referencia.

| Caso | Evidencia y decisión |
|---|---|
| `numero_prestado`, `cuatro_bytes` | Las cuatro combinaciones de vía y revisión coinciden en la salida. El último caso termina con 101 en el índice 267, longitud 267, línea 11, columna 9. Es la cuarta escritura de la última vuelta. Encontré cuatro llamadas a `nx_put4` en el C nuevo del caso, sin contar la definición. En almacenamiento y transformaciones hay cinco por cliente, una en `FillRow`, tres en `ExpandRow` y una en `Repeat`. En formatos hay siete al sumarse `Nibbles` y otro `Repeat`. En la versión inicial conté cero. Sólo la serie nueva permitirá atribuir un cambio de velocidad. Mantener el orden de copia solapada, las cotas y los márgenes de [rows.n](../rows.n). |
| `tabla_junto_a_otra` y [#77](https://github.com/Hackerprod/Nexo/issues/77) | El original da `NX-E1318` con bc58b9b y pasa con 07ac8865. Conservando el prefijo anterior a `fn Antes` y las llamadas de `Main` que imprimen `Suma` y el búfer obtuve `129.0` y `[2, 2, 3]` en las cuatro vías. La lectura del bucle pasa de invocar `f2_mitades()` a usar la dirección de `sk2`. Para divisor 255 los 256 patrones de `math.Bits` coinciden con la división y con Python en binario64. Los enteros decimales con LF dan `ba292e6ac91c5bd8ee0a16f79561164d181f30e88ddd86cea0c2ff98503195c5`. Esto habilita probar la línea de [Gray](../interior.n), sin prejuzgar su adopción ni sustituir la curva sRGB. |
| `coste_generico` y [visibilidad](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/contrato) | `Nada` y `Leer` dan `never`, los otros cinco métodos de `Box` dan `maybe`, también en U8. El nuevo `d13_solo_el_paquete` produce `3 12`. El acceso externo y la fuga de tipo dan `NX-E1308` y `NX-E1310`. El anterior rechaza la sintaxis `pub(package)` y admite la fuga. Conservar la separación de módulos para mantener la compatibilidad. |
| Aritmética y listas | `math.Max(math.Min(a,b),b)` en I64 con las cuatro promesas pasó con ambos compiladores, incluso para `(9223372036854775807,−9)`. Validar todos los usuarios antes de quitar auxiliares. El umbral de [rational.n](../rational.n) es exactamente `floor((2⁶³−1)/130050) = 70 921 738 076 545`. `MulHigh` por sí solo no cubre acumulación y redondeo. Mantener `TryReserve` donde se promete un error recuperable y la política de los dueños antiguos. |

Reproduje [Nexo#83](https://github.com/Hackerprod/Nexo/issues/83) con `nexo check caso.n --costs --json` en ambos compiladores. La siguiente sonda externa falla con `NX-E0412`, `NX-E0415` y `NX-E0413` por la propagación de efectos de `OrErr` en el genérico.

```text
@derive(PartialEq, Format)
enum Code { Bad(I64) }
fn Convert<T: Copy and SuspendSafe>(r: move Result<T,I64>) -> Result<T,Code> with no_alloc, no_io, no_block, no_suspend {
    return move r.OrErr(Code.Bad(2));
}
fn Main() {
    let a: Result<U8,I64> = Ok(U8(3));
    let b: Result<U8,I64> = Err(-19);
    let c: Result<U8,I64> = Err(2);
    Print(Convert(move a));
    Print(Convert(move b));
    Print(Convert(move c));
}
```

Con `return move r.MapErr(fn(e: move I64) -> Code { return Code.Bad(e); });` y por separado con el `match move` que mueve el éxito y envuelve el error, la declaración y la instancia U8 dan `never`. Ambas rutas imprimen `Ok(3)`, `Err(Code.Bad(-19))` y `Err(Code.Bad(2))` en intérprete y nativo. Una sustitución constante perdería el −19 incluso si el análisis se corrigiera. En [Prepare](../codecs/bench/nexo/main.n) hay que conservar la causa. En [files.n](../examples/flow/files.n) siguen contando cuatro usos de `File` y ocho de `Data`.

## Precisión, cuotas y comportamiento observable

En un cliente independiente declaré las tres dependencias directas sólo para poder contrastar `compression.binary` con las operaciones de Image. La salida del cliente fue idéntica en intérprete y nativo con cada revisión.

- Para cada pareja `Read` y `Write` de `LittleU16`, `LittleU32` y `BigU32` usé siete bytes con valor 177 y anchura `b` de dos o cuatro. Crucé las posiciones `0, 1, 7−b, 8−b, −1, 2⁶³−1` con los campos todo cero, todo 255 y la secuencia desde 1 hasta `b`. Generé los enteros por separado con `int.from_bytes` en el orden del campo. En las 54 combinaciones comprobé la lectura de la referencia y la escritura contra los siete bytes. En error ambas funciones dan `compression.Error(compression.Kind.OutOfRange,pos,0,0,None)` sin cambiar ningún byte. Los tres envoltorios conservan `no_alloc, no_io, no_block, no_suspend` y `never`. Repetir con la nueva dependencia al llegar al paso 2.
- Con `M = 2⁶³−1`, `Strided<Gray8>(1,1,M,M−1)` da final exclusivo M. Aumentar el desplazamiento en uno da `SizeOverflow`. En ambos espacios de color, reducir por área el par RGBA `[(255,0,0,0),(0,0,255,255)]` a un píxel da `[0,0,255,128]`. En YA al pasar de dos a cinco con bilineal, el cuarto píxel de `[(255,5),(0,0)]` da `[255,1]` y con alfa inicial 4 da `[0,0]`. En `Convolve3` con `Clamp` sobre `[255,3]`, sólo el centro vale `1.0/6.0` y la salida es `[255,1]`. El producto exacto de 3 por ese coeficiente binario es algo menor que 0,5 y en F64 redondea a 0,5. Hay que mantener la [prueba de la rama de cobertura](../tests/transform/precision.py) y sus [resultados](../tests/transform/results/precision.json).
- En `ChannelsInto` HWC, la fila gris `[7,111]` con media `F32(127.125)` y escala `F32(1)/F32(255)` da `Bits32` iguales a `3203477810 3179381122`. Con `struct` comprobé la escala redondeada a binario32, la resta y producto en binario64 y una conversión final a binario32. Para el contraste con [image-rs](https://docs.rs/image/0.25.10/image/imageops/fn.resize.html) confirmé sus hipótesis de alfa premultiplicado y luz normalmente lineal. Comparar canales rectos sin igualarlas mezclaría dos contratos.
- Codifiqué el par RGBA anterior con `bmp.Bgra32()` y `qoi.Srgb()`. Con `MaxOwned=0`, `MaxWork=2×(longitud+2)−1` y `Strided<Rgba8>(2,1,11,1)`, `DecodeInto` conserva el destino completo de diez bytes, ocho 77 entre dos 99, y la capacidad. Para `Kind, Format, Byte, Pixel, Field, Detail` observé `WorkLimit, Some(BMP), 138, −1, FileSize, 0` y `WorkLimit, Some(QOI), 31, −1, Marker, 0`. Sumar uno al trabajo permite recuperar los ocho bytes originales, incluso el rojo oculto, sin tocar ambos 99 ni la capacidad. `DecodeAs<Rgba8>` sigue dando `OwnedLimit`.
- Con cabecera QOI de 3 × 1, tres canales, espacio 0 y marcador completo, los cuerpos hexadecimales `c0 7f 35` y `6a 7f 35` reconstruyen negro, gris de valor 1 y negro, todos opacos. El negro opaco vuelve desde la casilla 53. Contrasté [QOI 1.0](https://qoiformat.org/qoi-specification.pdf), misma huella que A, y [qoi.h](https://github.com/phoboslab/qoi/blob/ffb2d2cb74a1de60819b21b939f7209aa53e91c1/qoi.h), SHA-256 `7de6fca1a285b1c20d38f2723dec8b774eb9f144edb9710800a95feeea09375a`. El número de canales es informativo. La restricción de INDEX consecutivo igual recae sobre el codificador en la especificación. El [perfil de Nexo](../codecs/README.md) también la verifica al leer.
- Pasaron `policy` y `bounds` en `codecs/tests` en las cuatro vías, incluidas 1.492 combinaciones de mínimos y 990 trazas de repetición. Para el cruce externo emplear archivos válidos, por ejemplo `read bmp entrada.bmp salida.rgba 3 2 4` con la entrada siguiente. [El cliente](../codecs/tests/external/main.n) comprueba las dimensiones al leer y produce RGBA por `Decode`. La selección del tipo por número de canales se usa al escribir.

Quedan vigentes todos los casos del apartado 5 de A. Para C y D esto incluye las propiedades de almacenamiento y las 400 parejas ordenadas de fallos. Exigir los 27.521 casos de transformación, 36.024 prefijos y 3.787.256 canales con SHA-256 `b32c1fba05e60b95815691a71f1abb5aa7edc96b2a2f1d3f03e92dd8222d172a`, las 80.617 ventanas, 15.050 vectores aritméticos y controles D1–D3. La tolerancia de un nivel se restringe al [comparador externo](../tests/transform/compare.py) por etapa, sin acumular ni cruzar cero en la cobertura. Mantener aparte la igualdad de los bits F32 de las conversiones HWC y CHW. Entre ejecuciones de Nexo se exige exactitud. En formatos conservar los 12.880 casos, B1–B3, prefijos, cortes profundos y trazas por fragmento. El lector de un archivo completo debe comprobar el fin y conservar el destino en fallo. Para flujo incremental comparar también consumo, progreso y salida provisional. Mantener las 72 lecturas externas sobre los 38 archivos y las 30 sondas de [interoperabilidad](../codecs/tests/external/README.md).

## E/S y publicación con cinco descriptores

Reproduje el caso en Linux con un BMP de 24 bits sin compresión. La altura negativa sitúa primero la fila superior según [BITMAPINFOHEADER](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapinfoheader). Alineé cada fila de nueve bytes a doce con tres bytes de relleno distintos de cero. Desde `Nexo.Image`, con el compilador y su árbol de referencia emparejados, repetir en un directorio privado por caso y revisión.

```sh
work=$(mktemp -d)
here=$(cd .. && pwd)
(cd examples/flow && nexo build --no-hot --stack 8 --map-path "$here=project" -o "$work/flow")
python - "$work/input.bmp" <<'PY'
from pathlib import Path
import struct, sys
rows = [bytes((11 + 17*x + 37*y + 53*c) % 256
              for x in range(3) for c in (2, 1, 0)) + bytes([129, 128, 127])
        for y in range(2)]
head = struct.pack('<2sIIIIiiHHIIiiII', b'BM', 78, 0, 54, 40, 3, -2, 1, 24, 0, 24, 0, 0, 0, 0)
Path(sys.argv[1]).write_bytes(head + b''.join(rows))
PY
LC_ALL=C strace -f -yy -e trace=openat,read,write,close,dup,rename,renameat2,unlink,unlinkat \
  -o "$work/five.log" prlimit --nofile=5:5 -- "$work/flow" \
  "$work/input.bmp" "$work/private.tmp" "$work/result.qoi"
```

El límite se aplica al hijo. Con el límite aplicado también a `strace` se puede agotar antes la tubería del trazador. Para simular destino previo escribir primero `printf original > "$work/result.qoi"`. Para orden contrario invertir las filas y poner altura positiva. En ese control ambos devuelven `Err(Failure.Order)` antes de abrir el temporal.

| Límite y destino | bc58b9b | 07ac8865 |
|---|---|---|
| 4, libre | `Err(Failure.File(-9299))` | `Err(Failure.File(-9299))` |
| 5, libre | `Err(Failure.File(-9299))` | `Ok(36)` |
| 5, previo | `Err(Failure.File(-9299))` | `Err(Failure.File(-9203))` |
| 6, libre | `Ok(36)` | `Ok(36)` |
| 6, previo | `Err(Failure.File(-9203))` | `Err(Failure.File(-9203))` |

Con cinco, los descriptores 0…2 están ocupados, el BMP toma el 3 y el escritor el 4. Antes fallaba `dup(4)` con `EMFILE` y se retiraba el temporal. Ahora se escriben 22, 6 y 8 bytes, se cierra el 4 una sola vez sin duplicarlo y se cierra el 3. El programa vuelve a abrir el temporal para lectura en el 3, lee 36 bytes y EOF, cierra y renombra. En todos los éxitos comprobé los 18 canales RGB con Pillow y el QOI con SHA-256 `2fb398aef0880588ce2a767824cbea91968df27af3aee68b5a2d2997dccc1a62`. Nunca quedó el temporal ni cambió `original`. Con hueco de ceros y tamaño declarado ajustado, el comienzo de datos en 65.536 dio ese mismo QOI. En 65.537 dio `HeaderLimit, Some(BMP), 54, −1, Offset, 0`.

Para separar los fallos de cierre usé `strace -f -yy -P "$work/private.tmp" -e trace=openat,close,dup -e inject=close:error=EIO:when=1` ante el binario sin límite de descriptores, y verifiqué la inyección en la traza. El primer cierre fallido bloquea la publicación con −9299 en ambas versiones, también con destino previo. Con `when=2` la revisión antigua cierra el original después del duplicado y comunica éxito. Con la nueva, el segundo cierre filtrado por **ruta** ya es el del lector que verifica el archivo, abierto con `O_RDONLY`. Inyectar ahí da `Ok(36)`. Es importante identificar descriptor y modo. Un error en la propia relectura sí impide publicar. Inyecté por separado fallos en lectura inicial, escritura, relectura y cambio de nombre. Todos dieron −9299, sin salida nueva. También falló el límite de archivo de tres bytes con `SIGXFSZ` ignorada. Este control simula errores. No acredita persistencia en disco ni justifica reintentar [close(2)](https://man7.org/linux/man-pages/man2/close.2.html).

### Escritura, espera y lectura parcial

- En el modo `file` de [la sonda simple](../codecs/tests/io/main.n), con el destino creado y `prlimit --nofile=4:4 --`, comprobé los bytes `00 ff 0a 0d 41` en ambos nativos. El resultado pasa de `Err(-9299)` a `Ok(())`. Con el filtro anterior aplicado al destino y sin ese límite, antes se duplicaba 3 en 4. El fallo de cierre en 4 se informaba y el de 3 se ignoraba. Ahora el cierre de 3 fallido se informa y la inyección de un segundo cierre no llega a dispararse. En otra sonda, con `when=1+` para todos los cierres del destino, ejecuté `fs.WriteText(ruta,"abc")`, `fs.AppendText(ruta,"z")`, `fs.WriteBytes(ruta,[97,98,99])` y `fs.AppendBytes(ruta,[122])` sobre la misma ruta. Pasaron de cuatro `Ok(())` a cuatro `Err(-9299)` en ambos motores, con contenido final `abcz`.
- Los seis casos oficiales `p05_*puede_esperar*` y `Binary` con `no_block` pasan de aceptación a `NX-E0413`. [El cierre que escribe](../tests/compile_fail/efecto_escribir.n) mantiene `NX-E0415`. En `full` vi `anon_pipe_write` en un hilo de cada nativo con stdout lleno. Al drenar recibí exactamente 1.048.576 bytes `M` y `Ok(())` por stderr.
- Con salida sin lector, el nativo anterior y SIGPIPE predeterminada terminaba por señal 13, tanto en `stdout` como en `pipe`. Al ignorarla, con el intérprete o con la nueva revisión, `stdout` dio `Err(-9002)` y estado 1. En la FIFO, cerrado el lector tras `P` y antes de `GO`, se informó `Err(-9299)` y estado 0. Con `Print(i)` solo, `i` de 0 a 4.095 y disposición predeterminada, el nativo de ambas revisiones y el intérprete nuevo terminaron por señal 13. El intérprete anterior terminó con estado 1. Separar ese caso sin error previo de la prueba de limpieza.
- En `leer_en_lo_reservado` sólo el intérprete anterior pierde la capacidad. Amplié el caso con 69.633 bytes de valor `i mod 256`, por archivo y por stdin redirigida, `TryReserve(4096)`, primera lectura de hasta 4.093 y siguientes de hasta 65.536. Mi primer control suponía fragmentos iguales en ambos canales y falló en las cuatro vías. Corregí el control verificando cada byte por posición absoluta, longitud, capacidad y dos EOF por separado. Por archivo recibí `4093, 65536, 4, 0, 0`. Por consola el segundo bloque fue de 4.099 en el intérprete y 61.443 en nativo. En destino la capacidad de archivo terminó en 65.536 y la de consola en 8.192 y 61.443 respectivamente. El intérprete anterior acababa en cero por ambas vías. Los cortes observados son ejemplos válidos de lecturas parciales.

Conservar la [prueba completa de E/S](../codecs/tests/io/README.md) en C y D, con la FIFO irregular, la copia larga, la foto verificada en ambos órdenes de canales, los fallos de fin y el temporal ocupado. Los adaptadores hacen E/S. Las operaciones del producto deben preservar `no_io`.

## Memoria, calendario y criterios de decisión

Con `MALLOC_ARENA_MAX=1`, pila de 8 MiB y `RLIMIT_AS` de 48 MiB repetí los modos `sizes, extreme, small, prior` de [espacio](../codecs/tests/space/main.n). En ambas construcciones `Reader, Info, Spec` ocupan 1.272, 1.088 y 800 bytes. `Decoder` y `Encoder` ocupan 1.616 y 1.456 en los cuatro formatos de píxel. Tras `67108864 Err(-9901)` pasaron las cuatro vueltas con capacidades de archivo 27, 28, 27 y 28 y de píxeles 17, 34, 51 y 68.

Las capacidades no cuentan peticiones al asignador. Mantener los [contadores](../codecs/tests/space/audit.py) y las 13, siete y 46 pruebas del apartado 6 con plazos y límites originales, incluida la copia que debe fallar. Exigir exactamente 14.343 valores en el anillo bajo 20 MiB y el flujo por tres bloques de 65.536 con estados fijos. Para ancho 4.097 y alturas 512 y 8.192 exigir los dos contrastes de memoria anónima dentro de 256 KiB sin intercambio. Distinguir también el límite virtual, el pico de `wait4` y las instantáneas de [smaps_rollup](https://docs.kernel.org/filesystems/proc.html).

Verifiqué el calendario del apartado 7 sin ejecutar campañas. Con Python 3.12.14 numeré `j=0…34` concatenando nueve trabajos de almacenamiento, los 14 de transformación y los 12 de formatos. Anteponer a cada trabajo `(1,0),(2,1)` y añadir por mitad la lista de A barajada con `73000+100*h+j`. En cada ronda `r=0…25` barajar de nuevo `list(range(35))` con `74000+r`. Para cada trabajo en ese orden, tomar escala y orden de su posición r. Usé una instancia nueva de `random.Random` por semilla. Las 910 líneas ASCII `r,j,s,o` con LF, sin cabecera ni espacios, dan SHA-256 `1a71fa289fac0c6b307c52463b6392ba8f9844c334d6f73172e528cc59443523`. Son 1.820 hijos por ejecutor, 140 de calentamiento, aparte de 70 pilotos. Queda por publicar el calendario con identificadores y ciclos tras calibración.

- Para `t` positivo en ns el factor se calcula en enteros con `min(8192//n0, max(1, (80000000+t-1)//t))`. Detener la calibración si falla un reloj. En `i` el valor inicial 4 conserva la paridad para cualquier factor. En almacenamiento aplicar las 1.024 o dos operaciones por ciclo de [spec.py](../bench/spec.py). Volver a comprobar bytes, capacidades, sumas y paridad en las dos longitudes antes de medir. Preservar la misma calibración en D.
- [Fases](../bench/fases/instrument.py) y [transformación](../bench/transform/nexo/main.n) esperan `ReadLine` después de `Println`. Incorporar `test.Value(console.Flush())` entre ambos en las copias instrumentadas comunes, junto con los relojes de CPU del [protocolo de 0.3](propuesta-03.md#calendario-reproducible-y-controles). Conservar `ABPWESF`, cada acuse, la espera de 20 ms en E de ronda cero, el PID real y los cuatro relojes brutos. Comprobar `S.cpu_out ≤ cpuInicio ≤ cpuFin ≤ F.cpu_in`. Una lectura fallida de valor cero difiere de una duración nula entre dos lecturas válidas. Esta última se conserva como incierta.
- Recalculé los controles de páginas en bytes. Almacenamiento da `8×1920×1080+10×1079+36 = 16.599.626`. Transformación da `3851×1080−1+2573×720−1 = 6.011.638`. Formatos da `1024×768×4 = 3.145.728`. Exigir P−B dentro de ±10 % por lado y escala, sin intercambio. Sumar los márgenes de ambos lados, cada uno el máximo de 64 KiB y la mayor deriva absoluta S−E. Si B alcanza la mitad del pico, evitar atribuirlo al algoritmo.
- Conservar por mitad y en conjunto las [puertas históricas](../codecs/bench/README.md) y las adiciones de A. Marcar CPU incierta ante duración nula, resolución o vacío ≥5 %, espera ≥25 %, MAD relativa >5 %, mediana exterior a n inferior a 20 ms, cociente 2n/n fuera de [1,25, 3] o signos opuestos entre CPU interior y exterior. Una inversión por orden impide atribuir el efecto. Investigar toda mediana pareada adversa superior al 5 %, aumento de RAM fuera de margen y los umbrales anteriores de doble CPU o pico superior en más del 25 %.
- Con 12 pares por escala, el intervalo de la tercera a la décima diferencia ordenada cubre la mediana con probabilidad `1−2×(1+12+66)/4096 = 0,96142578125` bajo los supuestos de A. La exigencia de cinco signos coincidentes entre seis en cada mitad, escala y ejecutor forma ocho grupos. A probabilidad individual 0,9 de concordar e independencia, la probabilidad conjunta es 0,378817863 antes de aplicar los controles. Señalar la incertidumbre y cualquier dependencia temporal. No deducir equivalencia de una señal débil.

Tras el corte quedan las 12 rutas de formatos del paso 2 y la verificación de identidad de los demás ejecutables. Para la tabla de #77 fijar al menos `q, u, k, c` antes de medir. Ante cambios comunes incluir a cada usuario. Reutilizar evidencia únicamente con identidad demostrada de binarios, insumos, parámetros, entorno y compilador. Ante una diferencia formar pares nuevos consecutivos. Mantener los plazos de 10 y 20 segundos, intentos y descartes. Reanudar sólo posiciones pendientes con identidad comprobada.

## Auditoría histórica y alcance del PASS

Ejecuté en la exportación íntegra de `4b106d5` las dos órdenes siguientes, con acceso de lectura a los objetos de Git del repositorio.

```sh
python -B tests/history.py
python -B codecs/bench/verify.py codecs/bench/results --replica codecs/bench/replica
```

- [history.py](../tests/history.py) confirmó 45 y 21 archivos, 14 alteraciones por entrega, 3.960 rutas de corrección, 3.870 y 20.460 procesos, seis de aplicaciones y 252 de fases. En transformación, 406 hijos por ejecutor, 58 grupos y 30 contrastes en cada serie. Se conservan los diagnósticos históricos.
- [verify.py](../codecs/bench/verify.py) confirmó 350 hijos por serie de formatos, 50 grupos y 26 contrastes, con mutaciones rechazadas y referencia `237b4d436ce34b039ae99afbf7db50c918718e22`. En cada serie conté 47 grupos con CPU incierta.
- Además comparé por nombre y contenido todos los archivos con `git ls-tree -r` y `git cat-file blob` en las revisiones de publicación. Cada conjunto contiene seis archivos, incluido `SHA256SUMS`. En copias rechacé alteración, omisión, adición, sustitución por enlace y cambio de índice, con controles limpios antes y después de cada prueba.

| Serie de formatos | Revisión de publicación | SHA-256 del contenido descomprimido de `rows.jsonl.gz` |
|---|---|---|
| [C](../codecs/bench/results/) | `7178ae53f72446778a34e0e1ee79454c701c203a` | `575b03225992eb909459b9e798bed1c1f723d07204f51c0d31e2a68e36ed94e0` |
| [D](../codecs/bench/replica/) | `247567124d53a15daa87055422d9b1b6b8f428d0` | `4b66ec367ed98a75a9236a1795d5f828306d3a096ec48c153c2696322434a569` |

No reinicié ninguna campaña. Para la evidencia nueva, D debe poder reconstruir calendario, identidades, resultados y resúmenes desde los registros brutos y detectar las alteraciones del apartado 8, incluida la reutilización de C como réplica. Una señal incierta conserva su calificación. Una batería incompleta, pérdida de contrato, diferencia sin explicar o degradación reproducible sin decisión impide cerrar la migración.

**PASS de la propuesta sin corrección previa.** La limitación de #83 se sigue reproduciendo y las alternativas comprobadas permiten conservar las promesas y la causa del error. Este dictamen no aprueba todavía sustituciones ni resultados de rendimiento. La decisión sobre cada cambio requiere el contraste que le corresponde y el cierre independiente de D.
