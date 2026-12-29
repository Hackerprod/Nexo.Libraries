# Consumidor de pruebas por lotes

Desde la raíz del paquete, `python3 -B tests/matrix.py` compila este consumidor y crea sus archivos en un directorio temporal. Cada lote tiene 40 segundos y 1 GiB de espacio de direcciones en Linux. `nexo test` ejecuta los casos esenciales sin Python.

Cada caso de `cases.bin` empieza con nueve enteros de 32 bits en orden menor primero. Son operación, capacidad de salida, tamaño de entrada, cantidad de cortes y cinco límites en el orden de `Limits`. Siguen las posiciones absolutas de fin de fragmento, también de 32 bits, y los bytes. Los pares 0–1, 2–3 y 4–5 eligen raw, zlib y gzip. El par usa primero `First` y después `Whole`. Un corte repetido comprueba la entrada vacía. Se cambia cada byte consumido inmediatamente y se comprueban los centinelas y el final de cada destino.

El programa registra una línea por operación. En éxito indica consumo, longitud y añade los bytes a `actual.bin`. En fallo indica categoría, byte, bit, miembro e identificador. Este ejemplo comprueba el consumo de un flujo vacío con seis bits de relleno a uno.

```nexo
use compression;

fn Main() -> Result<(), compression.Error> {
    let src: Bytes = [3, 252, 31, 139];
    var dst: Bytes = [99];
    var decoder = compression.NewDecoder(compression.Format.Raw, compression.Mode.First, compression.DefaultLimits())?;
    let step = edit decoder.Feed(src, edit dst)?;
    AssertEq(step.Status, compression.Status.End);
    AssertEq(step.Written, 0);
    AssertEq(dst[0], U8(99));
    Print(step.Consumed);
    return Ok(());
}
```
```salida
2
```

Las operaciones 6–11 prueban además `Encoder` por partes, en el mismo orden de formatos, primero con `Fast` y después con `Store`. Las 12–17 prueban `Encode` y 18–23 prueban `Decode` en memoria. El consumidor comprueba también el rechazo de `Feed` mientras se drena `Finish`, la posibilidad de reintentar con un destino de longitud positiva y la cota del escritor para cada resultado.
