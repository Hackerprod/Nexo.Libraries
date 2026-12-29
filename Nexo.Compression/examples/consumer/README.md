# Descomprimir por partes

Desde este directorio, ejecutar `nexo build --no-hot -o consumer` y después `./consumer gzip entrada.gz salida`. Los otros formatos son `raw` y `zlib`. El programa cuenta bytes, calcula CRC-32 y comprueba el archivo completo. Solo publica `salida` después de `End`.

Usar una carpeta propia sin escritores concurrentes. El ejemplo comprueba antes que no existan `salida` ni `salida.part`. La comprobación y la creación son operaciones independientes. Un error del códec o del archivo durante la lectura provoca un intento de borrar el temporal. Se distingue el fallo del códec por su categoría y cursor.

Una lectura corta puede ir seguida de otra. Solo cero inicia `Finish`. Con `NeedOutput` se vuelve a usar la entrada desde `Consumed`. Al escribir, `fs.AppendBytes` abre el archivo para cada tramo. El ejemplo pasa la lista original para 64 KiB y materializa una lista del prefijo para una entrega parcial.

Este caso muestra la misma comprobación de final en memoria, con un flujo que representa una A.

```nexo
use compression;

fn Main() -> Result<(), compression.Error> {
    let data: Bytes = [120, 1, 115, 4, 0, 0, 66, 0, 66];
    let result = compression.Decode(compression.Format.Zlib, data, compression.DefaultLimits())?;
    Print(result);
    return Ok(());
}
```
```salida
[65]
```
