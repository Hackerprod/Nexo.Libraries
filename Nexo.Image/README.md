# Nexo.Image 0.3.0

Una ficha de 32 × 32 en un atlas RGBA8 de 4096 × 4096 se puede leer sin copiar ninguno de sus 64 MiB. `Sub` conserva el paso del atlas. `ToBuffer` independiza la ficha en 4096 bytes. `EditRows` presta 128 bytes cada vez para modificarla en su sitio.

La versión 0.3.0 añade el paquete opcional [`codecs`](codecs/README.md) para **leer y escribir BMP y QOI** en memoria y por bloques. El núcleo `image` mantiene las 200 firmas públicas de 0.2.0, incluidos recorte, orientaciones, giro libre, cambio de tamaño, composición, filtros, conversiones a gris y exportación de canales F32. Ambos paquetes son Nexo puro. La herramienta verificada es [Nexo 0.9.0, bc58b9b](https://github.com/Hackerprod/Nexo/tree/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador).

## Elegir el paquete

| Necesidad | Dependencias directas |
|---|---|
| Crear, prestar, transformar o componer píxeles | Sólo `image` 0.3.0, sin dependencias de terceros |
| Abrir una foto, guardar una ficha con alfa o convertir por bloques | `image` y `codecs` 0.3.0. El paquete opcional resuelve además `compression` 0.2.0 para sus operaciones binarias. |
| Integrar con Nexo.UI | Declarar también `ui` 0.1.0 en el consumidor que la use |

Los [ejemplos de aplicación](examples/flow/README.md) incluyen una máscara por índices, un atlas de paso impar, presentación UI, edición, exportación de tensores y un conversor con memoria acotada. Consulta la [guía de formatos](codecs/README.md) para elegir perfiles y límites, abrir y guardar imágenes o conservar los fragmentos de entrada pendientes. La salida por bloques se considera provisional hasta confirmar el fin del archivo.

Para comprobar la pareja actual BMP/QOI con Compression 0.2.0, desde `Nexo.Image/codecs` ejecuta `python3 -B pair_verify.py --profile pair`. Para una exportación histórica de `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d` con Compression 0.1.0 de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`, pasa su raíz `Nexo.Image` con `--profile historical --root <exportación>/Nexo.Image`. El verificador compara TOML y bloqueos y ejecuta `nexo lock --check` en cada una de las seis raíces sin escribirlos.

Para migrar una aplicación, ajusta su restricción de versión, conserva el nombre `image`, ejecuta `nexo lock` y revisa `nexo lock --check`. No hace falta importar los códecs en un proyecto que sólo procese píxeles. Para ejecutar las pruebas recursivas de este repositorio se necesitan las carpetas hermanas `Nexo.UI` y `Nexo.Compression` con las versiones indicadas. Cada versión anterior a 1.0 tiene su propio alcance de compatibilidad.

## Crear una miniatura

Una vista ofrece `Resize(320, 240, Sampler.Area)` para obtener una imagen independiente. Para una máscara de clases usa `Sampler.Nearest`. Si los colores deben mezclarse en luz lineal sRGB, cambia `Space` en la política. La [guía de transformaciones](docs/transformaciones.md) incluye una receta con destino reutilizable, la elección de bordes, las reglas del alfa y el cálculo del presupuesto.

| Quieres | Usa |
|---|---|
| Recortar sin reservar o independizar la selección | `Sub` presta la región y `Crop` devuelve otro dueño. |
| Combinar varios pasos | `Run` entrega la salida nueva. `Transform` edita el dueño y valida todos los pasos antes del primero. |
| Reutilizar memoria | Calcula `Estimate` y prepara la salida y `NewWorkspace`. Las llamadas sucesivas a `RunInto` no reservan. |
| Obtener un gris o un tensor | `ToGray8` descarta alfa, `ToGrayAlpha8` lo conserva y `ChannelsInto` escribe valores F32 en HWC o CHW. |

El [ejemplo ejecutable](examples/transform/main.n) cubre un icono para Nexo.UI, una ficha de atlas, un servidor con memoria reutilizable, un editor y un tensor. Para actualizar un proyecto que ya depende del paquete, ejecuta `nexo lock` y verifica con `nexo lock --check` desde el directorio de ese proyecto. Se conservan los tipos y contratos previos.

## Leer una columna y modificar otra

Añade la ruta local desde tu `nexo.toml`. El [consumidor](examples/consumer/main.n) incluye un proyecto ejecutable y su bloqueo.

```toml
[dependencies]
image = { path = "../Nexo.Image" }
```

```nexo
use image;
use image.Gray8;
use image.Rgba8;

fn Main() -> Result<(), image.Error> {
    var bytes: Bytes = [81, 1, 2, 83, 3, 4, 85];
    let layout = image.Strided<Gray8>(2, 2, stride: 3, offset: 1)?;
    let full = layout.Bind(bytes)?;
    let col = full.Sub(image.Rect(1, 0, 1, 2))?;
    let row = col.Row(1)?;
    AssertEq(row[0], U8(4));
    let rgba = col.ToRgba8()?;
    Drop(row);
    Drop(col);
    Drop(full);
    layout.EditRows(edit bytes, fn(y: view I64, line: edit Slice<U8>) {
        line[0] = U8(9 + y);
    })?;
    AssertEq(rgba.AsView().Get(0, 1)?, Rgba8(4, 4, 4, 255));
    Print(bytes);
    return Ok(());
}
```
```salida
[81, 9, 2, 83, 10, 4, 85]
```

El byte 81 precede a la imagen. Las filas son `[1, 2]` y `[3, 4]`, separadas por el byte 83. El sufijo 85 también queda intacto. La vista de la segunda columna mantiene prestado el respaldo completo. Para editarlo se cierran los préstamos en orden inverso con `Drop` o se dejan salir de ámbito. La copia RGBA vive por separado.

## Elegir el almacenamiento

| Necesidad | Operaciones |
|---|---|
| Calcular costes antes de reservar | `Tight<P>(width, height)` o `Strided<P>(width, height, stride, offset)` devuelven un `Layout<P>` validado. |
| Reutilizar un respaldo ajeno | `layout.Bind(data)` presta un `Array<U8>`, `Bytes` o `Slice<U8>` de al menos `layout.End()` bytes. El resultado es una `View<P>` ligada a los datos. |
| Crear o entregar una lista compacta | `New<P>(width, height)` inicializa todos los canales a cero. `Adopt<P>(width, height, move data)` exige longitud exacta y consume la lista incluso con error. Valida primero con `Tight` y `ByteLen()` si necesitas conservarla. |
| Leer un dueño o recuperar sus bytes | `b.AsView()` presta. `move b.IntoBytes()` conserva orden, longitud y capacidad. Usa `view`, `edit` o `move` en los parámetros. Una asignación ordinaria de un dueño puede duplicar sus datos. |
| Consultar una región | Los tres tipos ofrecen `Width()` y `Height()`. `Info()` devuelve la geometría del dueño o de la vista. `Sub(Rect(x, y, w, h))` sirve para una vista o una geometría, con origen local nuevo en (0, 0). |
| Acceder a píxeles o filas | `v.Get(x, y)` devuelve un píxel por valor. `v.Row(y)` presta los bytes activos de esa fila. `v.Contiguous()` presta todos los bytes activos en un solo tramo o da `None` si hay huecos. |
| Crear una salida independiente | `v.ToBuffer()` copia los bytes activos. `v.ToRgba8()` los expande. Ambas entregan un dueño compacto nuevo, también cuando la entrada ya es compacta y del mismo tipo. |
| Reutilizar una salida | `layout.CopyFrom(edit dst, src)` exige dimensiones iguales. `image.ExpandInto(src, target, edit dst)` requiere `Layout<Rgba8>` de las mismas dimensiones. Se admiten pasos y desplazamientos distintos. |

El almacenamiento es intercalado. Cada canal ocupa un byte y el alfa es recto. Se conservan incluso los colores ocultos por alfa cero. El acceso y la copia de píxeles no aplican curvas de transferencia ni normalización.

| Píxel | Bytes de entrada | Resultado RGBA8 |
|---|---|---|
| `Gray8` | Y | Y, Y, Y, 255 |
| `GrayAlpha8` | Y, A | Y, Y, Y, A |
| `Rgb8` | R, G, B | R, G, B, 255 |
| `Rgba8` | R, G, B, A | R, G, B, A |

Un tipo propio cumple `Pixel8 and Copy and SuspendSafe`. `Kind()` es constante. Los tres métodos son totales y deterministas. `Pack()` devuelve los canales seguidos por ceros hasta cuatro bytes y `Unpack(raw)` ignora los sobrantes. Exige las dos vueltas en tus pruebas. Al volver desde un píxel se recupera ese valor exacto. Al volver desde cualquier secuencia de cuatro bytes se conserva el prefijo activo y se completa con ceros. El compilador comprueba efectos. Las leyes de los datos corresponden al autor del tipo.

## Editar sin modificar los márgenes

Las coordenadas `I64` parten de la esquina superior izquierda, x hacia la derecha e y hacia abajo. Un `Rect` incluye su esquina y excluye los extremos derecho e inferior. Ancho y alto deben ser positivos. Se rechaza todo rectángulo que sobresalga, aunque sea por un píxel.

```nexo
use image;
use image.Gray8;

fn Main() -> Result<(), image.Error> {
    var atlas = image.New<Gray8>(5, 1)?;
    edit atlas.FillRect(image.Rect(1, 0, 2, 1), Gray8(3))?;
    edit atlas.Set(3, 0, Gray8(7))?;
    edit atlas.CopyWithin(image.Rect(1, 0, 3, 1), 2, 0)?;
    Print(move atlas.IntoBytes());
    return Ok(());
}
```
```salida
[0, 3, 3, 3, 7]
```

- Sobre el dueño usa `edit b.Set(x, y, pixel)`, `edit b.Fill(pixel)`, `edit b.FillRect(rect, pixel)`, `edit b.CopyFrom(src, x, y)` y `edit b.EditRows(rect, action)`. `Fill` sobre un dueño es infalible.
- Sobre otro respaldo usa `layout.Set(edit data, x, y, pixel)`, `layout.Fill(edit data, pixel)` y `layout.EditRows(edit data, action)`. Para limitar cualquiera a una selección, usa antes `layout.Sub(rect)`. Cada llamada comprueba la longitud del respaldo, que puede cambiar entre préstamos.
- `CopyFrom` y `ExpandInto` usan respaldos distintos. Para un traslado dentro de la misma imagen están `edit b.CopyWithin(rect, x, y)` y `layout.CopyWithin(edit data, rect, x, y)`. El resultado equivale a copiar una instantánea del origen. Se visitan primero las filas inferiores cuando se desplaza hacia abajo, o los bytes finales en desplazamientos horizontales a la derecha.
- `EditRows` llama a la función en orden ascendente desde cero. Cada préstamo editable dura una llamada y solo cubre la fila activa. La función puede modificar un contador capturado. Debe evitar reservas, E/S, esperas y suspensión, tanto al ejecutarse como al cerrarse. La creación del cierre es responsabilidad del llamante.

## Presupuesto y errores

`Tight`, `Strided`, `New`, `Adopt`, `ToBuffer` y `ToRgba8` admiten un último argumento `limits`. Los máximos inclusivos de `DefaultLimits()` son 32.768 por eje, 67.108.864 píxeles y 268.435.456 bytes. Con ellos cabe exactamente RGBA8 compacto de 8192 × 8192. Un cero prohíbe el uso del recurso. Cada salida se presupuesta por separado.

| Accesor de `Layout` | Cálculo |
|---|---|
| `Kind()` | Formato que fija el número b de canales. |
| `RowBytes()` | ancho × b |
| `ByteLen()` | alto × bytes activos por fila |
| `Span()` | (alto − 1) × `Stride()` + `RowBytes()`. Es la cuenta para `MaxBytes`. |
| `End()` | `Offset()` + `Span()`. El prefijo exige respaldo y el último relleno es opcional. |
| `IsContiguous()` | Una fila o paso igual al ancho activo de fila. |

Las operaciones de almacenamiento devuelven sus fallos en `image.Error`. Las transformaciones tienen su propio [tipo de error con índice](docs/transformaciones.md#presupuestos-y-fallos). Para el almacenamiento se comprueba en este orden.

1. Límites negativos, dimensiones no positivas, origen negativo o paso no positivo dan `InvalidLimits`, `InvalidDimensions`, `InvalidOffset` o `InvalidStride`.
2. Las cuentas de fila, píxeles, bytes activos, extensión y final deben caber en `I64` o se recibe `SizeOverflow`. Justo tras la fila se rechaza un paso menor con `InvalidStride`.
3. Siguen `WidthLimit`, `HeightLimit`, `PixelLimit` y `ByteLimit`. Un `Sub` válido hereda la admisión del padre, incluso si supera los topes de fábrica.
4. Una lista adoptada de longitud inexacta da `LengthMismatch`. Se exige el respaldo externo completo o se recibe `BufferTooShort`.
5. Se verifica la operación. Las dimensiones incompatibles dan `DimensionMismatch`, un rectángulo vacío o negativo da `InvalidDimensions` y una posición o una fila fuera de la región da `OutOfBounds`. En `CopyWithin` se valida primero el origen.

Un rechazo comprobable conserva el destino completo y llama cero veces al cierre. Las transferencias explícitas consumen sus argumentos. Las excepciones provocadas por código del consumidor quedan fuera de esta garantía. Planifica conjuntamente los respaldos vivos y sus capacidades. Los presupuestos lógicos no garantizan que haya RAM suficiente ni que sea recuperable un fallo del asignador.

### Por qué los índices siguen dentro de I64

La descripción interna de [geometry.n](geometry.n) solo se construye al validar dimensiones o al recortar otra región validada. Los campos que relacionan la descripción con un respaldo son privados. Las operaciones `Wrapping` en los accesores derivados dan exactamente el resultado matemático dentro de estas cotas, incluso si el usuario eleva todos los límites.

- Sea `M = 2⁶³ − 1`. Antes de multiplicar, `Validate` exige `w ≤ M / b`, `w ≤ M / h` y `r ≤ M / h` para `r = w × b`. Así caben la fila, el área y los bytes activos. Para el paso `s ≥ r > 0` y la altura positiva comprueba `h − 1 ≤ (M − r) / s`, luego `(h − 1) × s ≤ M − r` y el intervalo `z = (h − 1) × s + r` cabe. El origen `o` cumple `0 ≤ o ≤ M − z`. Por tanto el final exclusivo `o + z` cabe, y todos los productos y sumas parciales son no negativos.
- Para calcular `At(x, y)` se valida que `0 ≤ x < w` y `0 ≤ y < h`. Cada término está acotado por `x × b ≤ r − b` e `y × s ≤ z − r`. El origen del píxel queda como máximo en `o + z − b` y su último canal en `o + z − 1`. Una fila comienza en `At(0, y)` y acaba como máximo en `o + z`.
- Un recorte de tamaño positivo `u, v` exige `u ≤ w − x`, `v ≤ h − y`. Con su nuevo origen `At(x, y)`, su final es `o + (y + v − 1) × s + (x + u) × b ≤ o + z`. Su ancho activo, intervalo, superficie y número de bytes activos tampoco crecen. El mismo razonamiento sirve para recortes sucesivos y para las dos regiones de un traslado.
- `Buffer.Set` comprueba las coordenadas. El dueño nace con longitud exacta, sus operaciones de edición solo prestan cortes de tamaño fijo e `IntoBytes` lo consume. Para otros respaldos, `Layout.Set` sigue exigiendo la longitud antes de comprobar el punto.

## Cinco usos con datos completos

[El segundo consumidor](examples/uses/main.n) se ejecuta con `cd examples/uses` y `nexo run --no-hot`. Su segunda dependencia local, `ui`, pertenece solo al ejemplo.

| Función del ejemplo | Qué comprobar |
|---|---|
| `TestUi` | Un píxel transparente llega a `ui.RgbaFromBytes` con los cuatro canales divididos por 255 en F32. |
| `TestAtlas` | Editar una ficha conserva sus dos vecinas. Un desplazamiento posterior mueve columnas solapadas. |
| `TestServer` | Dos peticiones reutilizan una salida. Entre ellas una petición con un byte menos de presupuesto conserva la respuesta anterior. |
| `TestEditor` | El historial guarda una selección de 12 bytes. Modificar la selección después de restaurarla conserva el lienzo. |
| `TestTensor` | Una imagen RGB con paso impar se transforma en planos CHW con escala elegida por el consumidor. La máscara mantiene índices enteros. |

## Coste y comprobación

En las operaciones de almacenamiento de los cuatro píxeles incluidos, describir, prestar, consultar una fila o un píxel, escribir un píxel, entregar o recuperar una lista cuestan tiempo y espacio constantes. Copiar, rellenar y expandir recorren los bytes activos afectados con espacio auxiliar constante. La edición añade una llamada por fila más el trabajo del cierre. Estas rutas prometen `no_alloc, no_io, no_block, no_suspend`. `New`, `ToBuffer` y `ToRgba8` mantienen las tres últimas promesas, tardan tiempo lineal y reservan una lista de salida.

Comprueba también el proyecto que instancia los genéricos. En `examples/uses/`, `nexo check --costs` verifica por separado que `Serve` y `Channels` no reservan. La revisión indicada incorpora la corrección de [Nexo#73](https://github.com/Hackerprod/Nexo/issues/73). El verificador del núcleo exige también las cadenas de reserva transitiva de los atajos de transformación, además de sus promesas e instancias.

Desde `Nexo.Image/` se pueden consultar las firmas con `nexo doc` y ejecutar las comprobaciones siguientes.

```sh
nexo check
nexo check --costs
nexo check --trust
nexo test
nexo test --doc
nexo fmt . --check
nexo doc --json
cd examples/consumer
nexo lock --check
nexo run --no-hot
```

Para regenerar las pruebas exhaustivas, los vectores independientes y los controles de memoria sigue la [guía de verificación](tests/README.md). Los paquetes auxiliares y Python se usan únicamente al probar o medir.

### Resultados y reproducción

Las [pruebas de códecs](codecs/tests/README.md) cubren los bloques, la interoperabilidad, el espacio y los consumidores de esta entrega. El [banco de BMP y QOI](codecs/bench/README.md) conserva las dos series independientes de 350 procesos y sus controles. El [informe de C](codecs/bench/resultados.md) separa las observaciones de CPU con incertidumbre de los resultados de memoria.

La auditoría conjunta de ambas series no encontró diferencias reproducibles de CPU. En las condiciones del banco, el pico RSS de Nexo fue menor que el de Rust en seis rutas y mayor que el de la referencia C en las cuatro rutas QOI comparables. También fue menor que en Rust el aumento de páginas anónimas durante las dos rutas de escritura QOI. Estos datos describen las solicitudes y garantías concretas de cada ruta, incluido el coste de los procesos completos.

Para auditar los registros existentes sin volver a medir, desde `Nexo.Image` con Python 3.12.14 y los objetos Git de las revisiones señaladas, ejecuta

```sh
python -B codecs/bench/verify.py codecs/bench/results --replica codecs/bench/replica
python -B tests/history.py
```

La segunda orden comprueba los 66 archivos históricos en sus revisiones de publicación e incluye controles de alteración. Los [resultados de almacenamiento de 0.1.0](bench/README.md), sus [lecturas por fases](bench/fases/README.md) y el [banco de transformaciones de 0.2.0](bench/transform/resultados.md) pertenecen a sus fuentes originales. Los verificadores de esas series se ejecutan sobre exportaciones íntegras de dichas revisiones. La [guía de verificación](tests/README.md) explica la reproducción y el control de compatibilidad con compiladores anteriores.
