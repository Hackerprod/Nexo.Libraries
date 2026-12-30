# Archivos, tuberías y aplicaciones

Desde `Nexo.Image`, con un directorio de trabajo inexistente, ejecutar

```sh
python -B codecs/tests/io/run.py "$TMPDIR/control-io" --photo /usr/share/matplotlib/mpl-data/sample_data/grace_hopper.jpg
```

Se requiere Linux con `/proc`, inspección de `wchan`, `strace` con inyección de errores permitida para hijos propios, Nexo 0.9.0 `bc58b9b`, Python 3.12.14, Pillow 13 y NumPy 2.3.5. La foto de prueba es el archivo `sample_data/grace_hopper.jpg` de Matplotlib. Su SHA-256 es `a8ca6d734765703b09728ab47fe59f473d93ae3967fc24c7c0288c3c7adb7130`. No se redistribuye la foto. La ruta de `--photo` puede apuntar a otra instalación con el mismo archivo. La opción `--built` reutiliza los dos ejecutables locales `iocheck` y `flow` para diagnóstico.

El [programa de prueba](main.n) usa sólo la biblioteca estándar. El [ejemplo](../../../examples/flow/README.md) separa los adaptadores de las promesas del producto. Las comprobaciones siguientes corresponden a C con el intérprete y los ejecutables nativos `--no-hot --stack 8` salvo donde se indica otro ámbito.

## Integridad y fallos

- Los cortes de bytes con centinelas preservaron `00 ff 0a 0d 41` al truncar, anexar, usar los métodos de `Path` y enviar a stdout. También se comprobó el tramo vacío y el cierre al retornar antes de tiempo. La copia reprodujo 131.330 bytes.
- Con límite nativo de archivo de tres bytes y `SIGXFSZ` ignorada, quedaron los tres primeros y `Write` devolvió `Err(-9299)`. El conversor probó por separado ese límite y un límite de cinco descriptores para provocar el fallo de `Finish` con entrada y salida abiertas. En ambos casos retiró el temporal. Cada rechazo se ensayó con destino nuevo y con documento anterior.
- Se rechazaron firma desconocida, relleno truncado, marcador final inválido, sufijo inesperado, cabecera excesiva, nombre temporal ya ocupado y destino existente. Ante orden incompatible el registro de apertura de `strace` no mostró el temporal.
- La FIFO de entrada se alimentó con tramos de 1, 3, 2, 17, 5, 2.011, 65 y 4.093 bytes. Se convirtió un BMP de 2.141 × 11 y 70.718 bytes en un QOI de 47.126 bytes. Pillow recuperó los canales de las 23.551 muestras. El SHA-256 de salida fue `e7720a5f6746d47ccb36eb6e482c2edbcbaf11e58b21644668ebc2941493998c`.
- Se abrió el BMP de la foto a 512 × 600. La prueba nativa contrastó los 1.843.200 valores en HWC y CHW contra NumPy. El oráculo empaquetado como `1024 + 4v` en U16 de menor byte primero dio SHA-256 `1c2659048a8f7075b0f6de77ac72809ffea743fd495e6b5c2a515257ff10bd46`.

## Límites de Nexo bc58b9b20bae1bdea09893579591d61b54f5f867

Los tres controles siguientes se refieren a la revisión afectada `bc58b9b`. Su comportamiento debe comprobarse de nuevo al cambiar de compilador.

1. [#79](https://github.com/Hackerprod/Nexo/issues/79). Una copia temporal con `no_block` aplicada a `Binary` pasa `check`. El hilo nativo quedó esperando en `anon_pipe_write` hasta el drenaje. Se recibieron 1.048.576 bytes. El adaptador de consola debe tratarse como potencialmente bloqueante.
2. [#80](https://github.com/Hackerprod/Nexo/issues/80). Sin lectores, el nativo termina por `SIGPIPE` con la disposición predeterminada, en stdout y en FIFO. Al ignorar la señal desde el padre y también en intérprete se obtuvo `Err(-9002)` en consola y `Err(-9299)` en archivo. En consola el runtime además terminó con estado 1. El padre aísla los hijos y retira las FIFO.
3. [#81](https://github.com/Hackerprod/Nexo/issues/81). Con cuatro descriptores y las tres corrientes estándar abiertas, la duplicación en `Finish` falló con `Err(-9299)`. En Linux, al inyectar `EIO` con `strace` en el primer cierre de un archivo de prueba preexistente se observó el mismo error. En el segundo cierre, el del original, se obtuvo `Ok(())`. Los archivos `close-1.log` y `close-2.log` se generan durante la ejecución. La simulación verifica la propagación de resultados de llamadas al sistema. No constituye una avería física ni una garantía de durabilidad.

Los bytes entregados a una tubería o a stdout son irrevocables. Para retener una respuesta hasta validar el final se debe usar primero un temporal en un directorio privado.

## Tramo vacío

Se puede entregar un prefijo vacío sin emitir centinelas. El ejemplo imprime una confirmación de texto después de comprobar el vaciado.

```nexo
use std.console;

fn Main() -> Result<(),I64> {
    let src: Bytes = [19,41];
    console.WriteBytes(src[1..<1])?;
    console.Flush()?;
    Print("ok");
    return Ok(());
}
```
```salida
ok
```
