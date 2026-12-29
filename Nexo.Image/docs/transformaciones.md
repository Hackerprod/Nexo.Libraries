# Transformar imágenes en memoria con Nexo.Image 0.2.0

Una receta es una secuencia de valores `Step`. Se aplica de izquierda a derecha sobre las dimensiones que dejó el paso anterior. Conserva el formato del píxel y cuantiza los canales a U8 al terminar cada paso. Para recortar sin materializar, empieza la receta sobre `Sub`. Para obtener un resultado independiente de un recorte usa `Crop`.

## Una miniatura en un destino reutilizable

Este consumidor parte de una imagen Y de 2 × 2, la reduce a una celda por área y la invierte. El valor intermedio es 3 porque la media 2,5 se redondea hacia arriba. El resultado es 252. La segunda ejecución reutiliza la misma lista de salida y el mismo espacio de trabajo.

```nexo
use std.core;
use std.test;
use image.Gray8;
use image.Step;
use image.Sampler;
use image.TransformError;

fn Main() -> Result<(), TransformError> {
    let bytes: Bytes = [1, 2, 3, 4];
    let layout = test.Value(image.Tight<Gray8>(2, 2));
    let src = test.Value(layout.Bind(bytes));
    let steps: Array<Step, length: 2> = [Step.Resize(1, 1, Sampler.Area), Step.Invert];
    let need = layout.Estimate(steps)?;
    var scratch = image.NewWorkspace(need);
    var out = core.FillList(U8(0), need.Output().ByteLen());
    for i in 0..<2 {
        image.RunInto(src, steps, need.Output(), edit out, edit scratch)?;
        AssertEq(out[0], U8(252));
    }
    return Ok(());
}
```

Para usarlo en un proyecto local consulta la [declaración de la dependencia](../README.md). El [consumidor completo](../examples/transform/main.n) incluye cinco ejemplos. Desde la raíz de Nexo.Image puedes ejecutarlos así.

```sh
work=$(mktemp -d)
cd examples/transform
nexo lock --check
nexo run --no-hot
nexo build --no-hot --stack 8 -o "$work/transform"
"$work/transform" all
```

| Ejemplo | Decisión que ilustra |
|---|---|
| Icono | Al combinar rojo transparente y azul opaco queda azul con alfa 128. Los fondos negro y blanco permiten comprobar los bordes. |
| Atlas | `Sub` aísla una ficha. `FlipX` y `Nearest` preservan incluso los índices ocultos por el alfa cero. |
| Servidor | Se valida el destino antes de escribir. Tras un rechazo se conserva la respuesta anterior. Una petición más pequeña deja intacto el sufijo. |
| Editor | Se guarda una selección, se deshace un cambio y se comparan vista previa y sustitución del dueño. El argumento `all` emplea la foto 500 × 680. |
| Tensor | La imagen usa `Area`. La máscara usa `Nearest`. El índice 255 sigue siendo una clase. |

## Elegir quién posee la salida

| Llamada | Propiedad y coste de reserva |
|---|---|
| `src.Run(steps, layers, policy)` | Devuelve un `Buffer<P>` compacto nuevo incluso para la receta vacía. Reserva salida y espacio temporal según la estimación. |
| `src.Apply(step, layers, policy)` | Un solo paso. Los atajos `Crop`, `Orient`, `Resize`, `Rotate` y `Over` también entregan un dueño independiente. |
| `image.RunInto(src, steps, target, edit out, edit scratch, layers, policy)` | Escribe el área activa del destino, que puede tener otro origen y paso. Comprueba todas las longitudes. Un espacio mayor sirve si cada una de sus tres listas es suficiente. |
| `edit b.ApplyLocal(step, layers, policy)` | Edita en el dueño sin reservar. Permite `Invert`, `Levels`, `Monochrome`, `Over` y las orientaciones `Identity`, `FlipX`, `FlipY` y `Half`. Los demás pasos dan `NeedsOutput`. |
| `edit b.Transform(steps, layers, policy)` | Valida toda la cadena primero. Para pasos locales reutiliza el dueño. Si algún paso necesita un resultado separado, sustituye el dueño al terminar. La receta vacía lo conserva. |

`layers` es un corte de descriptores de imagen y se omite si no se necesitan. Crea cada descriptor con `vista.AsLayer()` y conserva viva la vista mientras dure la receta. `Step.Over(0, x, y, opacidad)` elige la primera capa y la coloca sobre el fondo en las coordenadas indicadas. `src.Over(frente, x, y)` usa opacidad 255. Pueden mezclarse formatos. La parte fuera del lienzo se descarta. Si una capa procede del mismo respaldo que necesitas editar, independízala antes con `ToBuffer`.

## Píxeles, color y bordes

- Las ocho orientaciones son `Identity`, `FlipX`, `Half`, `FlipY`, `Transpose`, `Right`, `Transverse` y `Left`. Un giro libre usa grados positivos en sentido horario. `Canvas.Keep` recorta o extiende alrededor del centro. `Expand` amplía el lienzo. Elige `Interpolation.Nearest` o `Bilinear`.
- `Resize` recibe ancho y alto exactos. Usa `Nearest` para etiquetas, `Area` para promediar superficies, `Bilinear` para mezclar cuatro muestras, `CatmullRom` para soporte de cuatro celdas por eje y `Lanczos3` para seis. Un tamaño idéntico conserva cada byte. Una mezcla con alfa usa color asociado durante el cálculo y entrega color recto. Si se cuantiza a cobertura cero, la mezcla escribe negro transparente.
- `Edge.Clamp` repite el extremo, `Mirror` refleja sin repetirlo y `Zero` aporta cero. El borde pertenece a la vista o salida previa de la receta. Una subvista nunca incorpora a sus vecinos del atlas.
- Por omisión se opera sobre valores codificados. Para usar luz lineal cambia `p.Space = image.Space.LinearSrgb` en una política creada con `var p = image.DefaultPolicy()`. La media de blanco y negro opacos pasa de 128 a 188. El alfa siempre expresa cobertura. La inversión actúa sobre el byte codificado.
- `Levels(gain, bias)` admite ganancia de 0 a 16 y desplazamiento de −1 a 1. `Monochrome` mantiene el formato. Las conversiones explícitas `ToGray8` y `ToGrayAlpha8` producen uno y dos canales. El rojo puro da 54 en codificado y 127 en lineal. La primera conversión conserva la luminancia del color oculto. La segunda conserva o añade el alfa.
- `Convolve3` aplica nueve coeficientes por filas, en el intervalo [−64, 64], con la matriz girada respecto de la correlación. `Blur` y `Sharpen` aceptan radios enteros de 1 a 64 y sigma entre 0,25 y 32. El enfoque admite intensidad de 0 a 4, usa el desenfoque aún sin cuantizar y mantiene el alfa original. Todos los parámetros reales deben ser finitos.

`image.ChannelsInto(src, edit dst, order, means, scales)` escribe exactamente ancho × alto × canales valores F32. Los nombres que admite el formateador de Nexo son `ChannelOrder.Hwc` para HWC, intercalado, y `ChannelOrder.Chw` para CHW, planos consecutivos. El orden de canales es el del píxel. Entrega una media y escala F32 por canal, incluso si hay alfa. El cálculo es `F32((F64(byte) − F64(media)) × F64(escala))`. La comprobación de rango incluye los extremos 0 y 255. Para etiquetas usa media cero y escala uno. La exportación trabaja con los bytes originales independientemente de `Space`.

## Presupuestos y fallos

`DefaultPolicy()` aplica `DefaultLimits()` a cada resultado, admite 64 pasos y 16 capas y limita el auxiliar a 512 MiB, el conjunto vivo a 1 GiB y el trabajo a 536.870.912 contribuciones. Son topes inclusivos. El usuario puede ajustarlos, incluido `p.Limits.MaxBytes`. Al girar o cambiar de tamaño cada eje de entrada y salida tiene además un máximo de 2³⁰.

`layout.Estimate(steps, layers, policy)` no lee píxeles ni reserva. Ajusta cada límite antes de crear un dueño. La salida compacta está en `Output()`. Los máximos por paridad de los pasos intermedios son `FirstBytes()` y `SecondBytes()`. Para un filtro de radio r, ancho w y b canales, el anillo y los pesos necesitan (2r + 1) × (wb + 1) valores F64. `Values()` expresa el máximo, `ScratchBytes()` suma los dos máximos de bytes y ocho veces ese valor. Cuando los tres son cero sirve `image.EmptyWorkspace()`.

`LiveBytes()` suma los intervalos de entrada y capas, el auxiliar requerido y la salida compacta. Cada entrada de capa cuenta aunque comparta memoria. Con destino externo se cobra su intervalo real, que incluye los huecos entre filas. En una edición exclusivamente local se cobran dueño y capas. La capacidad sobrante de una lista, el asignador y la pila quedan fuera del presupuesto lógico. `Work()` acota contribuciones por píxel y no predice tiempo de CPU.

La receta completa del editor requiere 1.360.000 y 1.228.800 bytes intermedios, 6.405 valores F64, 2.640.040 bytes auxiliares, 4.311.336 simultáneos y 2.343.200 contribuciones. El paso de salida 1.283 en lugar de 1.280 añade 717 bytes simultáneos.

Los errores de transformación se devuelven como `TransformError`. `StepIndex` empieza en cero y vale −1 para problemas generales o del destino. `Cause` distingue los fallos del presupuesto, parámetros, índices de capas, edición y espacio insuficiente. Los errores del núcleo siguen disponibles en `TransformCause.Image(Error)`. Un rechazo validable preserva el destino y los auxiliares. Consulta la [precedencia completa y las fórmulas](propuesta-02.md#5-previsión-límites-y-ejecución) y las [pruebas adversas](../tests/transform/README.md).
