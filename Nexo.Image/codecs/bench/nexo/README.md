# Cliente Nexo del banco

Sin argumentos, `nexo run --no-hot` ejecuta una conversión BGR24 de un píxel y lee un byte por llamada. La ejecución medida necesita el [conductor](../README.md) para provocar las barreras, validar los volcados y distinguir memoria y CPU de cada fase.

La preparación interna usa `MapErr` con función literal y conserva las cuatro promesas en el genérico. En Nexo `bc58b9b`, [#83](https://github.com/Hackerprod/Nexo/issues/83) impide verificar el mismo patrón con `OrErr` sobre un resultado genérico aunque el nuevo error sea concreto. Volver a comprobar el caso al migrar de compilador.

El tamaño de la cabecera se puede consultar sin reservar la imagen.

```nexo
use std.test;
use image.Rgb8;
use codecs;

fn Main() {
    let bmp = test.Value(codecs.Plan<Rgb8>(1025,768,codecs.bmp.Bgr24()));
    Print("{bmp.HeaderBytes()} {bmp.MinFileBytes()} {bmp.RasterBytes()}");
}
```
```salida
54 2362422 2361600
```
