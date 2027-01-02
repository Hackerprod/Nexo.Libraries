# De archivos BMP y QOI a consumidores de imagen

El ejemplo usa `image`, `codecs` y `ui` como dependencias directas. `compression` llega a través de `codecs`. En el directorio de este ejemplo, con Nexo 0.9.0 `bc58b9b`, ejecutar

```sh
nexo lock --check
nexo test
nexo run --no-hot
nexo build --no-hot --stack 8 -o "$TMPDIR/flow"
```

## Consumidores en memoria

[apps.n](apps.n) contiene cinco casos breves.

- El icono conserva sus componentes RGB incluso con alfa cero al recorrer un BMP con máscara de alfa o un QOI. Se pasan los canales rectos a `ui.RgbaFromBytes` y se compone la vista sobre blanco y negro.
- La ficha de atlas ocupa dos por dos píxeles. Se guarda desde una vista con paso de 13 bytes. El archivo coincide con el de los 16 bytes activos compactos.
- La máscara conserva los índices de una paleta con dos colores repetidos. `Intent.Indices` y la ampliación por vecino más próximo conservan las clases. También se prueba `Label`, una implementación externa de `Pixel8` con disposición de gris.
- El editor inspecciona el BMP, lo decodifica, lo orienta hacia la derecha y calcula el tamaño exacto del QOI. Un destino con un byte menos se conserva intacto. Tras guardar y abrir con espacio suficiente se verifican orientación y píxeles.
- `ChannelsInto` transforma únicamente la imagen de color. El ejemplo usa medias 1, 2 y 3, y escalas 0,25, −0,5 y 1. Se validan las disposiciones HWC y CHW. Las etiquetas quedan fuera de la normalización.

## Conversión por bloques

Con un archivo BMP de filas superiores primero, o un QOI, y un directorio privado recién creado, usar

```sh
dir=$(mktemp -d)
"$TMPDIR/flow" entrada.bmp "$dir/parcial" "$dir/salida.qoi"
```

El ejemplo espera tres nombres distintos. El temporal y la salida deben ser nuevos. El resultado `Ok(n)` indica el número de bytes del archivo publicado. El programa muestra el resultado como texto en stdout. `Err(Failure.Data(...))` conserva la tupla del códec, `Err(Failure.File(...))` conserva el código de E/S y `Err(Failure.Order)` exige cambiar de estrategia. Para BMP inferior primero se puede cargar el ráster completo, sujeto al presupuesto, y escribir la vista. El ejemplo de flujo evita guardar una fila de tamaño arbitrario. El perfil de salida etiqueta las muestras como sRGB sin realizar gestión de color. Use este ejemplo con datos que admitan esa etiqueta.

En [files.n](files.n), `Start` procesa la firma y la cabecera con los límites del servidor. El plan del escritor debe recorrer las filas en el mismo sentido antes de abrir el temporal. Se limita cada archivo a 64 MiB, cada cabecera a 64 KiB, el trabajo a 268.435.456 unidades por operación y las listas de resultado de los códecs a cero. Se conservan los límites de ráster predeterminados.

`Next` retiene el sufijo de la lectura hasta consumirlo. Una lectura corta positiva puede ir seguida de más datos. Sólo el cero inicia `Finish`. El bloque de entrada mide 4.093 bytes, el de canales 2.051 y el de salida 4.091. Pueden partir muestras y filas. Cada tramo de archivo se escribe una sola vez. Ante un error puede haberse transferido un prefijo, por lo que se abandona el temporal. La salida se considera provisional hasta alcanzar `End` del lector en `Whole`, vaciar el escritor, comprobar `move dst.Finish()`, verificar la longitud y volver a validar el archivo por bloques. La publicación mediante `fs.Rename` exige que el destino siga ausente.

El programa limpia el temporal al recibir un error. El responsable del directorio debe poder limpiarlo también si el proceso es terminado por una señal. El ejemplo supone que nadie más puede crear o sustituir entradas en ese directorio. La comprobación de existencia seguida de apertura no es una creación exclusiva del sistema operativo. No se garantiza protección ante carreras en directorios compartidos, reemplazo atómico ni persistencia física.

Véanse los [controles de E/S y fotografía](../../codecs/tests/io/README.md), incluidos los límites observados del runtime.

## Prueba de un píxel

```nexo
use std.test;
use image.Rgba8;
use codecs;

fn Main() {
    let b = test.Value(image.Adopt<Rgba8>(1,1,[7,5,3,0]));
    let archivo = test.Value(codecs.Encode(b.AsView(),codecs.qoi.Srgb()));
    let copia = test.Value(codecs.Decode(archivo));
    Print(move copia.IntoBytes());
}
```
```salida
[7, 5, 3, 0]
```
