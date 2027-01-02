# Pruebas del paquete opcional

El cliente importa `image` y `codecs` directamente. Con Nexo 0.9.0 `bc58b9b`, Python 3.12.14 y Pillow 13.0.0, desde `Nexo.Image` ejecutar

```sh
(cd codecs/tests && nexo lock --check && nexo test && nexo test --doc)
(cd codecs/tests && nexo run --no-hot)
python -B codecs/tests/exercise.py "$TMPDIR/corpus-03"
```

La última orden compila un ejecutable `--no-hot --stack 8` en la carpeta indicada. En la misma ejecución comprueba el manifiesto y llama al binario con `bounds` y `policy`. También admite `--exe` con un cliente ya construido. Las aserciones deben estar habilitadas. Usar siempre una carpeta nueva para conservar todo fallo.

## Datos y expectativas

En el [manifiesto](corpus.json) cada SHA-256 cubre el flujo de casos de una familia o sus veredictos en orden. Los errores esperados se expresan con sus seis componentes. El cliente comprueba los bytes completos, los cursores y las invariantes del protocolo. C verificó 12.880 casos.

| Familia | Casos | Comprobación |
|---|---:|---|
| [BMP](vectors.py) | 4.402 | CORE, INFO, 52, 56, V4, V5, paletas, huecos, ambos sentidos, residuos, máscaras, RLE y escritura |
| [QOI](qoi_vectors.py) | 478 | DIFF, LUMA, RUN, INDEX, RGB, RGBA, colisiones, muestras ocultas y espacios |
| [Mutaciones](mutation.py) | 8.000 | Dos lotes de 2.000 entradas distintas por formato, con semillas 3031 y 3032 |

Las 65.536 palabras de cada formato RGB555 y RGB565 se expanden mediante razones enteras exactas. En escritura se recorren los 256 valores de canal y se distinguen las políticas exacta y redondeada. Cada pareja LUMA y cada DIFF se ejercitan partiendo de valores que prueban el desbordamiento modular. El oráculo de mutaciones interpreta la estructura completa de la entrada, también cuando el cambio produce otra imagen válida. Los presupuestos por mutación son 64 KiB de archivo y cabecera, 4 MiB de ráster y 8.388.608 unidades de trabajo.

[parts.n](parts.n) fragmenta las entradas sin retener respaldo. Un total de 193 casos BMP y 71 QOI activan el barrido profundo. Los recuentos son 13.361 y 1.683 prefijos, además de 13.554 y 1.754 cortes, respectivamente. Se comprueban también fragmentos de un byte, cortes dirigidos y esperas vacías. Cada préstamo se protege con centinelas y se altera la porción ya consumida. En mutaciones se compara con una partición pseudoaleatoria independiente. Ante divergencia se conserva el primer caso y [exercise.py](exercise.py) intenta reducirlo por eliminación. No se encontró divergencia en la serie de C.

## Límites específicos y prioridad

[boundaries.n](boundaries.n) contrasta 1.492 combinaciones de longitudes y tipos para los mínimos QOI y 990 trazas de RUN, incluidos el EOF prematuro, el drenaje de la muestra diferida y el coste del marcador. Las pruebas de V5 con perfil excluido figuran en el generador de BMP.

[policy.n](policy.n) varía por separado los ocho recursos entre −1, cero, coste menos uno, coste exacto y coste más uno. Se comprueban los destinos propios y prestados, una o dos pasadas, el intervalo de respaldo y un extremo final en el máximo de I64. Las pruebas cubren la siguiente prioridad.

| Momento | Orden o condición comprobada |
|---|---|
| Estado | Un cierre o fase incompatible precede al destino vacío. El destino vacío sobre un estado activo admite reintento. |
| Antes de los datos | Límites negativos y espacio del respaldo de lectura. En escritura se verifica el eje horizontal antes del vertical y después el tipo y las opciones. |
| Byte de entrada | Primero EOF real, luego archivo, cabecera y trabajo. La firma se aísla en cuanto puede decidirse. |
| Cabecera fija | Campos del perfil, cuentas representables, estructura, ejes y píxeles, mínimo de archivo, cabecera y trabajo. Se comprueba en el fin de la parte fija, antes de consumir huecos. |
| Selección de salida | Geometría de píxel, intención, dimensiones y extensión de destino y cuota de resultado propio. Los índices exigen una tabla antes de comprobar el tipo gris. |
| Cuerpo y fin | Operación, representación, recuento y sobrante. El escritor comprueba el tamaño exacto antes de reservar o escribir. |
| Tras un rechazo completo | Se preservan valor, longitud y capacidad de la lista del cliente. Un fallo de datos cierra el estado. La transferencia de `Open` es irreversible. |

[promises.n](promises.n) usa las mismas firmas genéricas con los cuatro píxeles incorporados y un tipo externo. `Fixed` exige los cuatro efectos puros. `Owned` permite la reserva propia.

## Ejemplo comprobado

El lector acepta que la firma y el resto de la cabecera lleguen en llamadas distintas.

```nexo
use std.test;
use codecs;

fn Main() {
    let src: Bytes = [113,111,105,102,0,0,0,2,0,0,0,1,4,0,193];
    var reader = test.Value(codecs.NewReader());
    let a = test.Value(edit reader.Header(src[0..<2]));
    let b = test.Value(edit reader.Header(src[2..<15]));
    Print("{a.Consumed} {a.Ready} {b.Consumed} {b.Ready}");
}
```
```salida
2 false 12 true
```

Los controles adicionales se documentan en [memoria](space/README.md), [interoperabilidad](external/README.md) y [archivos, consola y aplicaciones](io/README.md). El [banco](../bench/README.md) usa un calendario aparte.

## Integración con Compression 0.2.0

El cierre de Image 0.3.0 con Compression 0.2.0 se conserva separado de la campaña histórica 0.1.0. El verificador estructural está en [`../pair_verify.py`](../pair_verify.py). Desde `Nexo.Image/codecs`, `python3 -B pair_verify.py --profile pair` comprueba la candidata. Para una exportación histórica íntegra, pasa la raíz `Nexo.Image` con `python3 -B pair_verify.py --profile historical --root <exportación>/Nexo.Image`. La raíz de `--root` es `Nexo.Image`, mientras el script permanece en `Nexo.Image/codecs`. El verificador contrasta los TOML exactos y ejecuta `nexo lock --check` desde cada raíz antes de imprimir `PASS`. Esa orden no regenera bloqueos. La validación histórica por `--root` conserva la exportación 0.1.0 intacta. Los perfiles cruzados y los controles físicos de dependencia sustituida o ausente deben rechazarse también con `python3 -O`.

La matriz única está en [`external/pair.n`](external/pair.n). Sus cinco pruebas `TestPairQ1`–`TestPairB3` se ejecutan desde `Nexo.Image/codecs/tests/external` con `taskset -c 0,1 nexo test --json pair.n --filter TestPair`. El módulo publica `RunPairMatrix`, que llama a esas mismas cinco pruebas. Un wrapper nativo temporal importa ese módulo y solo invoca `RunPairMatrix`, de modo que el cliente ejecuta la matriz completa sin copiar casos ni competir con `Main` de `external/main.n`. H1 está guardada como fuente y plantilla en [`docs/pareja-03-c/h1`](../../docs/pareja-03-c/h1). Allí no hay un `nexo.toml` activo. Para repetirla desde la raíz del repositorio, crea una extracción temporal de Compression 0.2.0 y el paquete de prueba, y copia la plantilla como manifiesto

```sh
REPO=$(pwd)
TMP=$(mktemp -d)
git archive abfc86cf20937765b556d5c750f87aaba596b0fd Nexo.Compression | tar -x -C "$TMP"
mkdir "$TMP/h1"
cp Nexo.Image/docs/pareja-03-c/h1/main.n "$TMP/h1/main.n"
cp Nexo.Image/docs/pareja-03-c/h1/nexo.toml.in "$TMP/h1/nexo.toml"
cd "$TMP/h1"
export NEXO_CACHE=no
nexo lock
diff -u "$REPO/Nexo.Image/docs/pareja-03-c/h1/nexo.lock.expected" nexo.lock
nexo lock --check
nexo fmt main.n --check
taskset -c 0,1 nexo test --json main.n --filter TestH1
```

Así se comprueban lectura, escritura, orden de bytes, rangos y respaldo intacto en una carpeta temporal. Esta sonda no añade una dependencia directa de Compression a consumidores de Image.

La [implementación C y su índice de evidencias](../../docs/implementacion-pareja-03-c.md) registra los negativos, salidas, códigos y comparación ELF. Los comandos históricos que siguen pertenecen a `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d` con Compression 0.1.0 de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`.

## Contratos, instancias y paquetes

Desde `Nexo.Image`, con el árbol limpio de la revisión `bc58b9b20bae1bdea09893579591d61b54f5f867` en `NEXO_REF` y su ejecutable en `PATH`, las órdenes siguientes reproducen el verificador histórico de Image 0.3.0 con Compression 0.1.0. Ejecutarlas sobre una exportación íntegra de `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d`, junto con Compression 0.1.0 de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. La candidata con Compression 0.2.0 se valida mediante `python3 -B pair_verify.py --profile pair` desde `codecs`; para la historia se usará `python3 -B pair_verify.py --profile historical --root <exportación-4b106d5>/Nexo.Image`. Los detalles del cierre se publican en [propuesta](../../docs/propuesta-pareja-03.md) y [dictamen B](../../docs/validacion-propuesta-pareja-03.md).



```sh
python -B codecs/tests/gate.py
python -B codecs/tests/cross.py
```

[gate.py](gate.py) lee el [inventario fijo](inventory.json). Verifica las versiones, rutas, dependencias transitivas y huellas realmente resueltas. Ejecuta `check`, `check --costs --json`, `check --trust --json`, `doc --json`, `fmt . --check`, `test` y `test --doc` por proyecto, además de `lock --check` donde hay dependencias. Hay 144 funciones en el producto y 56, 4, 15, 7, 12 y 21 en los clientes de pruebas, motores externos, espacio, transporte, banco y aplicaciones, respectivamente.

- **Firmas.** Las claves incluyen módulo, declaración y clase. Los 140 elementos de `codecs`, 22 de `codecs.bmp` y 10 de `codecs.qoi` incluyen variantes, campos públicos, derivaciones, métodos, tipos, valores predeterminados y contratos. Huella conjunta `48434295ab057d8dd363cdaccb5fcbda48ff3b88330a09884707330af7898413`.
- **Efectos.** 140 de las 144 funciones prometen `no_alloc, no_io, no_block, no_suspend` y dan `never/verified`. Las otras cuatro prometen las tres últimas y dan `maybe/estimated`. `Decode` delega en `DecodeAs<Rgba8>`. `DecodeAs` y `Encode` delegan en `Owned`. Sólo este auxiliar muestra sitios directos de crecimiento, primero `List<U8>.TryReserve`, después `List<U8>.Push`. La inicialización de una lista con espacio reservado no necesita ampliarla. Los [contadores del nativo](space/README.md) verifican esa propiedad. Se comparan las cadenas íntegras de llamadas en orden y con multiplicidad. Las funciones de prueba, consola, archivos o reloj figuran por separado.
- **Especialización.** Se contrasta el cliente real y, para observar las 25 funciones genéricas dentro del propio paquete, una copia que incorpora ese cliente como módulo privado. Las cinco instancias de cada función conservan el diagnóstico de asignación. En esta revisión, [Nexo#83](https://github.com/Hackerprod/Nexo/issues/83) puede impedir demostrar las promesas al convertir un error genérico con `OrErr`. El [cliente del banco](../bench/nexo/main.n) usa `MapErr` con una función literal y comprueba sus promesas. Al migrar el compilador se debe volver a contrastar el caso.
- **Confianza.** Sólo hay declaraciones de runtime de la estándar, sin enlaces adicionales. El informe del paquete incluye `std.prelude.BitsOf`, `OfBits`, `HighOf`, `LeadingZeros`, `ListRoom`, `ListTry`, `AddAll`, `List<T>.Capacity` y `std.math.LeadingZeros`. El conjunto incluye las dependencias cargadas en el paquete. No implica que cada llamada recorra todas esas funciones.
- **Inventario.** Las huellas de costes y confianza cubren las estructuras JSON, omitiendo posiciones y texto del mensaje diagnóstico. Se usa SHA-256 de JSON UTF-8, claves ordenadas, `ensure_ascii=False`, sin espacios extra y un único LF final. El inventario de estos siete proyectos tiene huella `e39fd2fc77ea61d36aa20d43ecfb5429eb0f6fe7e30da736e1012d717c1ee11e`. Se comprueban ocho mutaciones precedidas de un control limpio, incluidas una ruta directa, una duplicada y una ausente.

[negative.py](negative.py) ejercita en un directorio desechable ocho rechazos de compilación y su control positivo. Cambiar una dependencia directa por una meramente transitiva, importar el módulo privado, leer un campo privado, reutilizar un estado transferido, retener un corte local, editar el origen prestado o confundir píxeles debe fallar por el diagnóstico previsto. Se corrompen también las tablas TOML, se cambia un auxiliar privado y se retira la carpeta de compresión. El consumidor exclusivo de `image` sigue funcionando en este último caso.

[cross.py](cross.py) requiere el objeto Git `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. Verifica una exportación de 0.2.0, simula el cambio de versión sin tocar los módulos y regenera los nueve bloqueos. Después añade un paquete mínimo con tabla, cabecera, importación de `compression.binary`, submódulo privado, préstamos y transferencia. El consumidor de esta sonda usa `Estimate`, `EmptyWorkspace` y `RunInto` de la versión anterior. La salida en intérprete y en dos compilaciones con `--no-hot --stack 8 --map-path` fue `16909060 4 [11, 254, 253, 252, 4, 11] 1162 8 1 8`. Los dos ejecutables de esta sonda en rutas absolutas distintas coincidieron en SHA-256 `6f9a15c32c3b15275469375a5923d2e54d03cdf2d36105719bc4ca29d756b427` en el entorno de C. Los 1.162 bytes corresponden al estado de prueba. Las [medidas reales del producto](space/README.md) se toman por separado.
