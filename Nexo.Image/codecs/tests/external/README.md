# Interoperabilidad del perfil 0.3.0

Este cliente guarda archivos reales mediante la API Nexo y lee los que generan motores independientes. [interop.json](interop.json) contiene las huellas de 38 archivos y los veredictos completos de otras 30 sondas. Para cada sonda conserva también todos los bytes del archivo en hexadecimal. Los nombres de motor en el registro son N para Nexo, P para Pillow, R para Rust, G para Go y C para la referencia QOI. La expectativa sobre el perfil se calcula con enteros en Python, antes de contrastar con los otros motores.

Desde `Nexo.Image`, con un directorio de resultados inexistente y la [referencia C](https://github.com/phoboslab/qoi/blob/ffb2d2cb74a1de60819b21b939f7209aa53e91c1/qoi.h) en un directorio externo de herramientas, ejecutar

```sh
python -B codecs/tests/external/run.py "$TMPDIR/cruce" --header "$HERRAMIENTAS/qoi.h"
```

Se comprueba la huella SHA-256 `7de6fca1a285b1c20d38f2723dec8b774eb9f144edb9710800a95feeea09375a` de la cabecera C. Versiones de C para esta prueba en Linux x86-64

- Nexo 0.9.0 `bc58b9b`, compilación `--no-hot --stack 8`.
- Python 3.12.14 con Pillow 13.0.0.
- GCC 14.2.0, `-O3 -DNDEBUG`.
- Rust 1.99.1 con el [bloqueo del banco](../../bench/rust/Cargo.lock), `image 0.25.10` para BMP y QOI y `qoi 0.4.1`. Se usa `cargo build --release --locked --bin interop`.
- Go 1.27.5 con `golang.org/x/image/bmp` de `v0.49.0` y `-mod=readonly`.

La primera compilación necesita las dependencias de Cargo y Go en caché o acceso a sus registros. Las lecturas y escrituras se aíslan en hijos con 1 GiB de direcciones, 8 MiB por archivo, cinco segundos de CPU y doce de plazo. Ningún motor ajeno interviene en el producto. El control opcional de pyvips 3.2.0 con libvips 8.18.8, un trabajador y caché desactivada, no encontró cargador de memoria para BGR24, V5 BGRA32 ni QOI. Se registra el diagnóstico y se excluye de las comprobaciones de contenido.

## Resultados del cruce

1. El escritor Nexo produjo 24 archivos idénticos al modelo independiente, incluidos ambos órdenes BMP, tablas completas de 1, 4 y 8 bits, BGR24, BGRX32, BGRA V5, RGB555, RGB565, QOI en ambos espacios, RGB, RGBA y color oculto. Para BMP, Pillow, Rust y Go coincidieron en todas las muestras comunes de 1, 4, 8, 24 y 32 bits. Para QOI coincidieron Pillow, Rust y C. El patrón incluye 63 negros opacos iniciales y otra repetición al final.
2. En RGB555 y RGB565 Rust coincide con el redondeo racional. Pillow calcula el suelo de la expansión de cada canal. Se verifican sus resultados por separado con el cálculo exacto y se prueban también los ocho vértices del cubo RGB, donde ambos coinciden. Go comunica que no soporta 16 bits. La palabra `1041` en RGB555 distingue 33 de 32 en rojo.
3. Nexo leyó los 14 archivos de terceros y coincidió con el modelo completo y con la entrada interpretada según el perfil de archivo. Los BMP RGBA que producen Pillow y Go usan INFO de 32 bits `BI_RGB`, de modo que se conserva el color y el cuarto byte se ignora. Rust escribe V4 con máscara de alfa. Para QOI se comprobaron las dos cifras de canales en los tres motores y la etiqueta real de cada escritor.

## Sondas reducidas

- En QOI la cifra de canales es descriptiva. `hint` conserva el alfa en Nexo y C. Pillow lo fuerza a opaco y Rust rechaza el marcador. En `cache-run` Pillow y Rust no recuperan el negro opaco de la tabla. La primera operación DIFF de `cache-diff` evita la diferencia. En `replace` Rust conserva el color que la reinserción tras INDEX debía reemplazar.
- Los tres motores externos aceptan el RUN excesivo de `over` y el INDEX consecutivo duplicado de `double-index`. Pillow y C también devuelven píxeles en `marker` y `absent`. Nexo rechaza los cuatro casos con las posiciones del registro.
- En BMP de 56 bytes de DIB, Go no dispone de lector. El índice inválido de `index-63` produce negro en Pillow y Rust. En `wide` el oráculo da `00bf01ff`, Rust devuelve `00c000ff` y Pillow y Go no admiten la distribución. En `alpha-round` el alfa redondea a 255 y la máscara sigue indicando cobertura parcial.
- En los saltos RLE Rust deja negro en los huecos. Nexo y Pillow usan el color del índice cero. El relleno distinto de cero de RLE8 en `pad-146` provoca `InvalidPadding` en Nexo. RLE4 admite el byte de alineación de `odd`. Para RLE Go informa de perfil no soportado.
- En `contradiction`, V5 declara a la vez `BI_RGB` y una máscara de alfa. Pillow y Rust ignoran ese alfa. Go lo usa. Nexo comunica `Unsupported` con el valor de la máscara.

## Ejemplo ejecutable

Un solo byte DIFF que no altera los canales emite el negro opaco inicial antes del marcador.

```nexo
use std.test;
use codecs;

fn Main() {
    let qoi: Bytes = [113,111,105,102,0,0,0,1,0,0,0,1,4,0,106,0,0,0,0,0,0,0,1];
    let decoded = test.Value(codecs.Decode(qoi));
    Print(move decoded.IntoBytes());
}
```
```salida
[0, 0, 0, 255]
```
