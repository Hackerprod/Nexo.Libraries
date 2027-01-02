# Archivos BMP y QOI por bloques

El paquete opcional `codecs` 0.3.0 trabaja con vistas, píxeles y presupuestos de `image` 0.3.0. Es un paquete Nexo puro. La lectura y la escritura reciben cortes de bytes en memoria. El consumidor decide dónde leer, qué conservar y cuándo publicar. No hace falta añadir el paquete a un proyecto que sólo use el núcleo.

## Incorporación al proyecto

Con los repositorios hermanos en el mismo nivel que el proyecto del consumidor, añadir las dependencias directas a `nexo.toml`.

```toml
[dependencies]
image = { path = "../Nexo.Image", version = "0.3.0" }
codecs = { path = "../Nexo.Image/codecs", version = "0.3.0" }
```

El paquete se ha verificado con [Nexo 0.9.0, bc58b9b](https://github.com/Hackerprod/Nexo/tree/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador). El manifiesto de `codecs` fija la carpeta hermana `Nexo.Compression` en 0.2.0. La integración cubre solo BMP y QOI. Desde `Nexo.Image/codecs`, ejecuta `python3 -B pair_verify.py --profile pair` para comparar los seis manifiestos y bloqueos y hacer `nexo lock --check` en cada raíz. Para validar la historia, pasa la raíz `Nexo.Image` de la exportación `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d` junto con Compression 0.1.0 de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`, mediante `python3 -B pair_verify.py --profile historical --root <exportación>/Nexo.Image`. Las dependencias internas de un paquete no conceden permiso para importarlas desde el cliente. Los [ejemplos](../examples/flow/README.md) muestran también cómo incorporar `ui`.

## Elección de ruta

| Objetivo | Llamada | Resultado y almacenamiento |
|---|---|---|
| Reconocer o limitar el formato de entrada | `Detect`, `Inspect` | Firma o cabecera, sin validar los datos restantes |
| Comprobar una entrada completa | `Verify<P>` | Metadatos tras validar hasta EOF, sin guardar el ráster |
| Abrir en memoria | `Decode`, `DecodeAs<P>` | Un búfer propio compacto en orden lógico superior primero |
| Cargar en memoria del cliente | `DecodeInto` | Usa el layout, desplazamiento y paso declarados |
| Calcular los límites de salida | `Plan<P>` | Cabecera, dimensiones, orden, cotas de archivo y tamaño de ráster |
| Medir la salida exacta | `Measure` | Valida los canales de la vista y cuenta todos los bytes |
| Guardar una vista | `Encode`, `EncodeInto` | Una lista propia o el prefijo válido del destino |
| Leer o escribir progresivamente | `NewReader`, `NewEncoder<P>` | Estados fijos y bloques reutilizables del llamante |

## Leer y volver a escribir

El ejemplo guarda en BMP con máscara de alfa, inspecciona y vuelve a codificar en QOI. El color del píxel completamente transparente se conserva.

```nexo
use std.test;
use image.Rgba8;
use codecs;

fn Main() -> Result<(),codecs.Error> {
    let src = test.Value(image.Adopt<Rgba8>(2,1,[173,7,9,0,0,0,255,128]));
    let bmp = codecs.Encode(src.AsView(),codecs.bmp.Bgra32())?;
    let info = codecs.Inspect(bmp)?;
    Print("{info.Width()} × {info.Height()}");
    let pixels = codecs.Decode(bmp)?;
    let qoi = codecs.Encode(pixels.AsView(),codecs.qoi.Srgb())?;
    let result = codecs.Decode(qoi)?;
    Print(move result.IntoBytes());
    return Ok(());
}
```
```salida
2 × 1
[173, 7, 9, 0, 0, 0, 255, 128]
```

## Escribir en un destino existente

La vista de entrada ocupa tres bytes activos. El destino contiene además espacio ajeno que el escritor no debe tocar. `MaxOwned=0` impide que el códec solicite resultados propios.

```nexo
use std.test;
use std.core;
use image.Rgb8;
use codecs;

fn Main() -> Result<(),codecs.Error> {
    let src = test.Value(image.Adopt<Rgb8>(1,1,[1,2,3]));
    var limits = codecs.DefaultLimits();
    limits.MaxOwned = 0;
    let spec = codecs.bmp.Bgr24();
    let n = codecs.Measure(src.AsView(),spec,limits)?;
    var bytes = core.FillList(U8(99),n+2);
    let written = codecs.EncodeInto(src.AsView(),spec,edit bytes[1..<n+1],limits)?;
    Print("{written} {bytes[0]} {bytes[55]} {bytes[n+1]}");
    return Ok(());
}
```
```salida
58 99 3 99
```

## Qué admite cada tipo

Leer el color con `Decode` devuelve `image.Buffer<image.Rgba8>`. La geometría y el tipo están en `image`. Los identificadores de archivo `codecs.bmp.Format()` y `codecs.qoi.Format()` son comparables y distintos de `image.Format`. Las funciones genéricas aceptan `P: image.Pixel8 and Copy and SuspendSafe`. Un tipo externo debe respetar la representación física que declara en `Kind()`. El códec trabaja directamente con los bytes que corresponden a esa representación.

| Tipo físico | Lectura en `Intent.Color` | Escritura |
|---|---|---|
| `Rgba8` | Conserva los cuatro canales, incluido el color RGB con alfa cero | RGB y alfa recto |
| `Rgb8` | Exige opacidad | Añade alfa 255 si el perfil lo precisa |
| `GrayAlpha8` | Exige igualdad de R, G y B | Replica Y en RGB y conserva A |
| `Gray8` | Exige igualdad de R, G y B y opacidad | Replica Y o entrega índices a `bmp.Indexed` |

Una muestra que no cabe da `Unrepresentable`. Para obtener luminancia, lee RGBA y llama a `ToGray8` o `ToGrayAlpha8` con la política adecuada. Cuando hay máscaras de más de ocho bits consulta `bmp.Details(info)?.ReducedPrecision` antes de elegir la ruta. El paquete interpreta los valores como canales rectos. La premultiplicación, la corrección gamma, la gestión de perfiles y la orientación por metadatos quedan fuera de esta versión.

### Inspección y memoria

Todas las operaciones que pueden fallar devuelven `Result<T, codecs.Error>`. Los parámetros opcionales de lectura son `limits: Limits = DefaultLimits()`, `only: Option<Format> = None` e `intent: Intent = Intent.Color` donde se indica. Con `only: Some(codecs.qoi.Format())`, la firma BMP da `UnexpectedFormat`. La detección usa los primeros bytes y termina al reconocer la firma.

| Llamada, con los argumentos opcionales al final | Resultado en éxito |
|---|---|
| `Detect(src)` | `Some(formato)` para `BM` o `qoif`, `None` para un prefijo que aún podría coincidir, incluido vacío. Si ya no puede coincidir devuelve `UnknownFormat`. |
| `Inspect(src, limits, only)` | `Info` independiente del respaldo. Acepta una cabecera sin el resto del archivo. |
| `Verify<P>(src, limits, only, intent)` | `Info` tras comprobar el archivo entero y la conversión a `P`. |
| `Decode(src, limits, only)` o `DecodeAs<P>(src, limits, only, intent)` | Búfer compacto de RGBA o `P` en orden lógico superior primero. |
| `DecodeInto(src, target, edit dst, limits, only, intent)` | `Info`. Infiere `P` de `target: image.Layout<P>` y escribe sólo sus filas activas. Requiere `Len(dst) ≥ target.End()`. |
| `Plan<P>(width, height, spec, limits)` | `PlanInfo` sin leer ninguna muestra. No garantiza que todos los píxeles se puedan escribir. |
| `Measure(v, spec, limits)` | Tamaño exacto en bytes, tras comprobar las muestras de la vista. |
| `Encode(v, spec, limits)` o `EncodeInto(v, spec, edit dst, limits)` | `Bytes` propios o el número de bytes válidos al inicio del destino. El sufijo queda intacto. |

`Info` y `PlanInfo` ofrecen `Format()`, `Width()`, `Height()`, `Order()`, `BitsPerPixel()`, `Alpha()`, `HeaderBytes()`, `MinFileBytes()` y `MaxFileBytes()`. El plan añade `RasterBytes()`, los bytes activos que espera del llamante. `Info.Suggested()` indica `Rgb8` para `Alpha.Absent` y `Rgba8` para `Alpha.Mask` o `Alpha.Possible`. `info.Layout<P>(intent)` devuelve una geometría compacta admitida por la política guardada. Comprueba intención y tipo antes de recorrer las muestras.

`DecodeInto` y `EncodeInto` validan por completo antes de tocar el destino. Un error conserva sus bytes, longitud y capacidad. En la entrada pueden usarse cortes de listas, arreglos o vistas, manteniendo vivo el respaldo. El compilador impide usar el mismo respaldo prestado como salida mutable.

### Etiquetas, paletas y clases

Para leer una máscara de clases usa `Intent.Indices` con `Gray8`. Sólo es válido en BMP de paleta. El resultado conserva el número de cada entrada, aunque varias tengan el mismo color. `bmp.Color(info,i)` devuelve el color RGB asociado y falla con `Image(OutOfBounds)` cuando el índice está fuera de la tabla.

```nexo
use std.test;
use image.Gray8;
use image.Rgb8;
use codecs;

fn Main() -> Result<(),codecs.Error> {
    let src = test.Value(image.Adopt<Gray8>(3,1,[1,0,1]));
    let table: Array<Rgb8,length:2> = [Rgb8(10,20,30),Rgb8(10,20,30)];
    let spec = codecs.bmp.Indexed(1,table)?;
    let file = codecs.Encode(src.AsView(),spec)?;
    let ids = codecs.DecodeAs<Gray8>(file,intent: codecs.Intent.Indices)?;
    Print(move ids.IntoBytes());
    return Ok(());
}
```
```salida
[1, 0, 1]
```

## Lectura y escritura por bloques

1. Crear el lector con `var r = codecs.NewReader(limits,only)?`. Pasar los tramos a `edit r.Header(src)`. Avanzar por `Consumed`. Si `Ready` es falso leer más, o llamar a `edit r.FinishHeader()` al llegar al fin físico de la entrada. Este cierre de una cabecera incompleta da `Truncated`.
2. Con `Ready` verdadero consultar `r.Info()?`. Conservar el sufijo del último bloque y abrir con `var d = move r.Open<P>(mode,intent)?`. La transferencia consume el lector aunque falle la selección del tipo. El modo predeterminado es `Mode.Whole`.
3. Para escribir usar `var e = codecs.NewEncoder<P>(width,height,spec,limits)?` y consultar `e.Plan().Order()`. Entregar bytes activos, sin huecos, en el orden del plan. `Order.TopDown` empieza en la fila cero y `Order.BottomUp` en la última. Para una vista se puede usar `v.Row(y)?`. Al transcodificar directamente, los órdenes físicos del lector y el escritor deben coincidir. En caso contrario hace falta otra disposición de acceso o almacenamiento.
4. Avanzar con `edit d.Feed(src,edit dst)` o `edit e.Feed(src,edit dst)`. La entrada puede ser vacía, la salida necesita al menos un byte. Cada llamada admite cortes dentro de una muestra. Los dos estados son dueños de su información pendiente. Los tramos consumidos se pueden modificar y reutilizar de inmediato.

En cada éxito utiliza sólo `dst[0..<step.Written]` y avanza el origen por `step.Consumed`. Ambas cuentas son de esta llamada. Un paso de lectura ofrece como máximo un tramo de fila. `Row` es su coordenada lógica desde arriba y `ByteX` el desplazamiento activo dentro de esa fila. En un layout con huecos, la primera posición es `target.Offset() + step.Row * target.Stride() + step.ByteX`. Sin salida se obtiene `Row = -1` y `ByteX = 0`.

| `step.Status` | Siguiente operación |
|---|---|
| `NeedInput` | Se agotó el origen ofrecido. Obtener otro bloque o declarar EOF con `Finish`. Una lectura corta positiva puede ir seguida de más datos. |
| `NeedOutput` | La salida se llenó. Entregarla y volver a presentar el sufijo de entrada, incluso si está vacío. |
| `RowEnd` | Se entregó el último byte activo de la fila. Sólo aparece en lectura y tiene prioridad sobre cualquier otro evento. Volver a presentar el sufijo, incluso vacío. |
| `End` | La operación terminó. Conservar la última salida de ese paso. |

`Finish(edit dst)` declara el fin de entrada una vez agotados los sufijos. Puede producir bytes. Si devuelve `NeedOutput` o `RowEnd` repetir `Finish` con otro destino. En esta fase `Feed` queda cerrado. Con un destino ajustado al último byte y sin salida pendiente se puede usar un byte de control para verificar el final.

`Mode.First` se detiene en el primer archivo y deja sin consumir el siguiente. `Mode.Whole` espera el final físico y rechaza cualquier byte sobrante. Las lecturas de memoria completa usan `Whole`. En escritura se exige exactamente la cantidad de bytes activos del plan. Un corte de entrada no cierra una repetición QOI.

Un destino vacío en fase activa da `InvalidArgument` y permite reintentar, incluso al llamar a `Finish`. Una fase incorrecta da `InvalidState` sin modificar el estado. Después de `End` o de un error de datos el estado queda cerrado. Descarta el destino de la llamada fallida. **El último `RowEnd` todavía no valida el archivo.** Todo fragmento recibido es provisional hasta `End`, por ejemplo, mientras falta comprobar relleno o el marcador QOI.

### Un bloque de salida de un byte

El archivo siguiente describe dos píxeles negros opacos. La cabecera llega junto al cuerpo y el destino obliga a reanudar dentro de cada píxel. El ejemplo sólo publica la cantidad de bytes una vez confirmado el final.

```nexo
use image.Rgba8;
use codecs;
use codecs.Status;

fn Main() -> Result<(),codecs.Error> {
    let src: Bytes = [113,111,105,102,0,0,0,2,0,0,0,1,4,0,193,0,0,0,0,0,0,0,1];
    var reader = codecs.NewReader()?;
    let head = edit reader.Header(src)?;
    if not head.Ready {
        edit reader.FinishHeader()?;
    }
    var decoder = move reader.Open<Rgba8>()?;
    var at = head.Consumed;
    var count = 0;
    var eof = false;
    var dst: Array<U8,length:1> = [0];
    while true {
        let result = if eof then (edit decoder.Finish(edit dst)) else (edit decoder.Feed(src[at..<Len(src)],edit dst));
        let step = result?;
        at += step.Consumed;
        count += step.Written;
        if step.Status == Status.End {
            break;
        }
        if step.Status == Status.NeedInput {
            eof = true;
        }
    }
    Print("{at} {count}");
    return Ok(());
}
```
```salida
23 8
```

Para un flujo completo de extremo a extremo, [files.n](../examples/flow/files.n) alimenta el escritor desde el lector, procesa escrituras y cierres y valida un archivo provisional antes de publicarlo. La [guía del ejemplo](../examples/flow/README.md) explica las restricciones de orden, temporales y publicación.

## BMP

Se reconoce el archivo `BM` completo. Los enteros multibyte están en orden de menor a mayor peso. El tamaño DIB de la tabla excluye los 14 bytes de cabecera de archivo. Consulta `codecs.bmp.Details(info)?` para acceder a `DibSize`, `Compression`, `Masks` y `Widths` en orden RGBA, `Stride` opcional, `PaletteSize`, `ColorSpace` opcional y `ReducedPrecision`.

| DIB y compresión | Perfiles de lectura |
|---|---|
| CORE 12 | Paletas 1, 4 u 8 con entradas BGR, o BGR24. Dimensiones U16 positivas, siempre inferior primero. |
| INFO 40, V4 108 y V5 124 con `BI_RGB` | Paletas 1, 4 u 8, RGB555 de 16 bits, BGR24 y BGRX32. |
| INFO 40, 52, 56, V4 y V5 con `BI_BITFIELDS` | 16 o 32 bits. Tres máscaras RGB externas en INFO. Internas desde 52. Se admite alfa interno desde 56. |
| INFO 40, V4 y V5 con `BI_RLE4` o `BI_RLE8` | 4 u 8 bits respectivamente, con tabla, altura positiva y fin de mapa explícito. |

El tamaño declarado debe coincidir con el fin del cuerpo. Se exige un plano, reservados a cero, dimensiones válidas, tablas completas y un desplazamiento inicial coherente. Se aceptan huecos anteriores al cuerpo que quepan en la cabecera admitida. Sin RLE cada fila física ocupa `4·ceil(ancho·bits/32)` bytes. Un `biSizeImage` cero se admite también con máscaras. La altura negativa indica orden superior primero. El relleno y los bits finales no usados se consumen sin exigir valor cero. Las paletas usan el bit o nibble alto primero. El cuarto byte de una entrada RGBQUAD debe ser cero y no proporciona alfa.

**Alfa y precisión.** En `BI_RGB` de 32 bits el cuarto byte se ignora, incluso cuando el programa que generó el BMP colocó allí valores de alfa. En ese perfil una declaración adicional de máscara alfa se rechaza por ambigua. Para conservar transparencia elige `Bgra32`. En `BI_BITFIELDS` las máscaras RGB son obligatorias, contiguas, disjuntas y contenidas en la palabra. Sin máscara de alfa la muestra es opaca. Con máscara manda su valor, incluso si todas las muestras tienen alfa cero.

En un canal de código `t` y máximo `m`, el lector devuelve `floor((255·t + floor(m/2))/m)`. Se comprueba la opacidad y la igualdad de los grises sobre las razones originales. Con más de ocho bits en cualquier canal consulta la bandera de reducción de precisión. Si se exige conservar todos los códigos de origen, rechaza ese caso antes de abrir el cuerpo.

**Paletas y RLE.** Se admiten paletas cortas con longitud indicada y se comprueba cada índice usado. En RLE los saltos, finales de línea abreviados y píxeles pendientes al fin del mapa producen el índice cero. Ese color puede ser distinto de negro. Las repeticiones y literales deben caber en la fila. Los desplazamientos deben terminar dentro del mapa. Se exige fin de mapa justo en la posición declarada, con o sin fin de línea previo. El cuerpo tiene longitud par y explícita. Un literal de `n` índices ocupa `ceil(n/2)` bytes empaquetados en RLE4 y `n` bytes en RLE8. Si esa cantidad de bytes es impar, debe seguir un byte de alineación. En RLE8 debe valer cero. En RLE4 se ignora su valor.

**Espacio de color y exclusiones.** V4 y V5 admiten sRGB, Windows y RGB calibrado como muestras sin conversión. La calibración se pierde al guardar. En V5 el desplazamiento y tamaño de perfil deben ser cero. Se rechazan ICC, perfiles enlazados, DIB 64 de OS/2, 2, 48 y 64 bits por píxel, CMYK, JPEG o PNG encapsulado y `BI_ALPHABITFIELDS`. El lector nunca abre rutas del archivo. Tampoco admite DIB aislado, icono ni puntero.

### Perfil de salida BMP

Todos los constructores siguientes se encuentran en `codecs.bmp` y aceptan como último argumento `order: codecs.Order = codecs.Order.BottomUp`. Para emitir desde arriba usa `codecs.Order.TopDown`. El escritor usa INFO de 40 bytes salvo el perfil de alfa V5, tamaño y longitud exactos, alineación a cuatro bytes por fila, reservados, huecos de bits y rellenos a cero. Las dimensiones se limitan a `1…2³¹−1` y el archivo a U32. No escribe RLE ni cuantiza fotos a paleta.

| Constructor | Representación del archivo |
|---|---|
| `Auto()` | `Gray8` usa una rampa de 256 grises. RGB usa BGR24. YA y RGBA usan BGRA V5. |
| `Bgr24()`, `Bgrx32()` | Exigen opacidad. En 32 bits X se escribe a cero. |
| `Bgra32()` | V5 con máscaras de ocho bits por canal, declaración sRGB y alfa recto. El llamante debe haber elegido ese espacio. |
| `Indexed(bits,colors)?` | Copia de 1 a `2^bits` entradas RGB para 1, 4 u 8 bits. Cada muestra Gray8 es un índice. |
| `Rgb555(precision)`, `Rgb565(precision)` | Exigen opacidad. El primero usa `BI_RGB` con el bit alto a cero. El segundo usa tres máscaras externas. |

En 555 y 565 se debe seleccionar `codecs.bmp.Precision.Exact` o `Round`. Para cada canal U8 de valor `c` se calcula `floor((c·m + 127)/255)`. `Exact` exige que la expansión devuelva `c`. Con `Round` el error máximo por canal tras la vuelta es de cuatro niveles con cinco bits y dos niveles con seis.

## QOI 1.0

La cabecera `qoif` ocupa 14 bytes. Las dimensiones son U32 positivas en orden de mayor a menor peso. Se admiten canales 3 o 4 y espacio 0 o 1. `codecs.qoi.Details(info)?` devuelve `Channels` y `Space`. Son datos descriptivos. Incluso con tres canales el lector mantiene RGBA y anuncia `Alpha.Possible`. Para preservar muestras desconocidas conviene abrir en RGBA.

El orden es siempre superior primero. El estado inicial tiene como anterior negro opaco y 64 entradas de negro transparente. Tras cada píxel se actualiza la posición `(3R + 5G + 7B + 11A) mod 64`. La tabla sigue activa entre bloques y filas. Se reconocen RGB, RGBA, INDEX, DIFF y LUMA con aritmética modular, y RUN de uno a 62 píxeles. RGB conserva el alfa anterior. Se rechazan dos INDEX consecutivos al mismo lugar y cualquier RUN que exceda el área. Tras la cantidad exacta de píxeles debe venir `00 00 00 00 00 00 00 01`. No se busca el marcador en medio de los datos.

Para escribir elige `codecs.qoi.Srgb()` o `codecs.qoi.Linear()`. La etiqueta no convierte los canales. Y y RGB anuncian tres canales, YA y RGBA anuncian cuatro. Un primer negro opaco se representa con DIFF `6a`. Las repeticiones se agrupan hasta 62, al cambiar de muestra o al recibir EOF. Un cambio sólo se decide después de aceptar la muestra completa. Para una muestra distinta se busca primero en la tabla, después se usa RGBA si cambia alfa, y con alfa constante se prueba DIFF, LUMA y RGB en ese orden.

## Presupuestos y costes

`DefaultLimits()` devuelve máximos inclusivos. Un valor negativo da `Image(InvalidLimits)` y cero permite coste cero. El estado toma una copia al crearse. Ajusta la política antes de entregársela.

| Campo | Valor inicial | Qué cuenta |
|---|---:|---|
| `Raster.MaxWidth` y `Raster.MaxHeight` | 32.768 cada uno | Dimensiones |
| `Raster.MaxPixels` | 67.108.864 | Píxeles, incluidos saltos y repeticiones |
| `Raster.MaxBytes` | 268.435.456 | Ráster activo y extensión `Span()` de una vista o destino completo, con huecos internos |
| `MaxFile` | 536.870.912 | Archivo consumido o generado desde la firma hasta el final |
| `MaxHeader` | 1.048.576 | Cabecera completa, incluido el hueco antes del cuerpo BMP |
| `MaxOwned` | 536.870.912 | Longitud solicitada para un resultado propio. El flujo y los destinos del llamante admiten cero. |
| `MaxWork` | 2.147.483.648 | Suma de trabajo lógico de todas las pasadas de una operación |

Con `p` píxeles y `F` bytes de archivo se presupuesta `F + p` por pasada. `Inspect` y `Plan` comprueban el mínimo de una pasada. `Verify`, `Measure` y el flujo usan una. `Decode`, `DecodeAs`, `DecodeInto`, `Encode` y `EncodeInto` presupuestan dos. Una consulta previa es otra operación. Un ejemplo de 2 × 1 en BGR24 ocupa `54 + 8 = 62` bytes. `DecodeAs<image.Rgb8>` necesita `MaxWork ≥ 128` y `MaxOwned ≥ 6`. Una aplicación con cuota compartida debe descontar por separado las llamadas de inspección y medida.

En BMP se conoce el tamaño exacto al admitir la cabecera. Para QOI los intervalos de longitud posible antes de aplicar la política son los siguientes.

| Ruta | Mínimo | Cota superior |
|---|---|---|
| Lector | `22 + ceil(p/62)` | `22 + 5·p` |
| Escritor | `23 + ceil((p−1)/62)` | `22 + (canales+1)·p` |

En QOI `MaxFileBytes()` devuelve `None` si esa cota superior no cabe en I64. Una cota alta no obliga a reservarla ni a rechazar una codificación más corta. El lector comprueba cada byte disponible. El escritor comprueba cada unidad completa antes de ponerla en cola, incluido el marcador de ocho bytes. No vuelve a cobrarla al vaciar la cola. Los límites de archivo y trabajo pueden alcanzarse tarde, después de producir datos.

**Espacio.** El flujo y las operaciones con destino prestado prometen `no_alloc, no_io, no_block, no_suspend`. Las rutas propietarias conservan las tres últimas promesas. Validan el origen antes de solicitar una única lista de longitud exacta, la inicializan dentro de la capacidad reservada y la entregan por transferencia. Una negativa comunicada por `TryReserve` produce `AllocationFailed`. `MaxOwned` no incluye la holgura del asignador ni garantiza páginas residentes. El sistema operativo puede interrumpir un proceso incluso después de aceptar una reserva.

En [la prueba de espacio](tests/space/README.md) sobre Linux x86-64, `Reader` ocupó 1.272 bytes, `Info` 1.088, `Spec` 800, `Decoder<P>` 1.616 y `Encoder<P>` 1.456. El sumidero de validación mide 4.096 bytes. No se retiene una fila completa en el flujo. Dos bloques de 65.536 bytes y un decodificador suman 132.688 bytes útiles. Para conectar ambos estados con tres bloques de ese tamaño se necesitan 199.680 bytes útiles. Hay que añadir respaldos vivos, copias de descripciones, pila, colas de E/S y runtime. El mayor total de marcos conocidos en la inspección de GCC fue 56.448 bytes. No es una cota certificada de la pila.

El tiempo de una pasada es `O(F + p + n)`, con `n` llamadas vacías. El llamante controla plazos, espera de E/S, concurrencia y posibles ciclos de sondeo. Para dimensionar bloques y procesos consulta el [banco](bench/README.md) y sus [resultados](bench/resultados.md).

## Interpretar los errores

`Error` contiene `Kind`, `Format` opcional, `Byte`, `Pixel`, `Field` y `Detail`. `Byte` es el cursor exclusivo de entrada. Al escribir cuenta bytes activos aceptados. Si se valida un grupo completo indica su final. Por ejemplo, un dato de canales inválido en una cabecera QOI completa se señala en el byte 14. `Pixel` es el índice físico de la muestra desde cero o −1 si no procede. `Field` precisa el campo u operación. En `Unsupported`, `Detail` conserva el valor rechazado. En los demás casos vale cero.

| Causa | Qué revisar |
|---|---|
| `UnknownFormat`, `UnexpectedFormat`, `Unsupported` | Firma desconocida, formato reconocido distinto del permitido o característica excluida. |
| `InvalidHeader`, `InvalidMask`, `InvalidPalette`, `SizeMismatch` | Campos contradictorios, máscaras, tabla o longitud declarada. |
| `Truncated`, `TrailingData` | Falta un byte al llegar al fin físico o quedan datos después de un archivo completo. |
| `InvalidRun`, `InvalidDelta`, `InvalidIndex`, `InvalidPadding`, `InvalidMarker` | Operación de cuerpo incompatible con los datos o el perfil. |
| `Image(causa)`, `Unrepresentable` | Geometría, desbordamiento, respaldo o muestra que no se puede representar sin una pérdida prohibida. |
| `FileLimit`, `HeaderLimit`, `WorkLimit`, `OwnedLimit`, `AllocationFailed` | Presupuesto lógico correspondiente o solicitud de reserva rechazada. |
| `InvalidState`, `InvalidArgument` | Fase del protocolo, tamaño de destino, tipo o combinación de opciones. |

Se comprueba primero el estado, después los argumentos. En lectura, si falta un byte al EOF se informa de truncamiento. Si está disponible se comprueban archivo, cabecera y trabajo antes de aceptarlo. Se validan perfil y geometría antes de entrar en los datos. En escritura se valida el ancho antes del alto, después el tipo y las opciones. Entre límites simultáneos prevalece archivo sobre trabajo. Las [pruebas de precedencia](tests/README.md#límites-específicos-y-prioridad) y las [tuplas de referencia](../docs/propuesta-03.md#diagnóstico-estable) detallan los casos con varias causas.

## Reproducir y ampliar

Ejecuta `nexo doc --json` desde `Nexo.Image/codecs` para consultar la API completa y `nexo test --doc` para ejecutar estos ejemplos. Los [controles de contrato](tests/README.md#contratos-instancias-y-paquetes) fijan la versión del compilador, las promesas, las rutas de reserva y las importaciones. Los [cruces de formatos](tests/external/README.md) recogen las diferencias de redondeo, alfa, relleno y validación respecto a Pillow, Rust, Go y la referencia C. Ninguno de esos motores participa en el producto.

Esta versión sólo admite BMP y QOI. Cada formato futuro necesita definir sus perfiles, presupuestos, metadatos y política de compatibilidad. Los constructores actuales conservan el alcance que se describe aquí.
