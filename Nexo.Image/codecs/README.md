# Archivos BMP y QOI por bloques

El paquete opcional `codecs` 0.3.0 trabaja con vistas, píxeles y presupuestos de `image` 0.3.0. Es un paquete Nexo puro. La lectura y la escritura reciben cortes de bytes en memoria. El consumidor decide dónde leer, qué conservar y cuándo publicar. No hace falta añadir el paquete a un proyecto que sólo use el núcleo.

## Incorporación al proyecto

Con los repositorios hermanos en el mismo nivel que el proyecto del consumidor, añadir las dependencias directas a `nexo.toml`.

```toml
[dependencies]
image = { path = "../Nexo.Image", version = "0.3.0" }
codecs = { path = "../Nexo.Image/codecs", version = "0.3.0" }
```

Se requiere la carpeta hermana `Nexo.Compression` con la versión 0.1.0. Ejecutar `nexo lock` y conservar `nexo.lock`. Las dependencias internas de un paquete no conceden permiso para importarlas desde el cliente. Los [ejemplos](../examples/flow/README.md) muestran también cómo incorporar `ui`.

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
