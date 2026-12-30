# Pruebas del paquete opcional

El cliente importa `image` y `codecs` directamente. Con Nexo 0.9.0 `bc58b9b`, Python 3.12.14 y Pillow 13.0.0, desde `Nexo.Image` ejecutar

```sh
(cd codecs/tests && nexo lock --check && nexo test && nexo test --doc)
(cd codecs/tests && nexo run --no-hot)
python -B codecs/tests/exercise.py "$TMPDIR/corpus-03"
```

La última orden compila un ejecutable `--no-hot --stack 8` en la carpeta indicada. En la misma ejecución comprueba el manifiesto y llama al binario con `bounds` y `policy`. También admite `--exe` con un cliente ya construido. Las aserciones deben estar habilitadas. Usar siempre una carpeta nueva para conservar todo fallo.

## Datos y expectativas

En el [manifiesto](corpus.json) cada SHA-256 cubre el flujo de casos de una familia o sus veredictos en orden. Los errores esperados se expresan con sus seis componentes. El cliente comprueba los bytes completos, los cursores y las invariantes del protocolo. C verificó 12.880 casos.

| Familia | Casos | Comprobación |
|---|---:|---|
| [BMP](vectors.py) | 4.402 | CORE, INFO, 52, 56, V4, V5, paletas, huecos, ambos sentidos, residuos, máscaras, RLE y escritura |
| [QOI](qoi_vectors.py) | 478 | DIFF, LUMA, RUN, INDEX, RGB, RGBA, colisiones, muestras ocultas y espacios |
| [Mutaciones](mutation.py) | 8.000 | Dos lotes de 2.000 entradas distintas por formato, con semillas 3031 y 3032 |

Las 65.536 palabras de cada formato RGB555 y RGB565 se expanden mediante razones enteras exactas. En escritura se recorren los 256 valores de canal y se distinguen las políticas exacta y redondeada. Cada pareja LUMA y cada DIFF se ejercitan partiendo de valores que prueban el desbordamiento modular. El oráculo de mutaciones interpreta la estructura completa de la entrada, también cuando el cambio produce otra imagen válida. Los presupuestos por mutación son 64 KiB de archivo y cabecera, 4 MiB de ráster y 8.388.608 unidades de trabajo.

[parts.n](parts.n) fragmenta las entradas sin retener respaldo. Un total de 193 casos BMP y 71 QOI activan el barrido profundo. Los recuentos son 13.361 y 1.683 prefijos, además de 13.554 y 1.754 cortes, respectivamente. Se comprueban también fragmentos de un byte, cortes dirigidos y esperas vacías. Cada préstamo se protege con centinelas y se altera la porción ya consumida. En mutaciones se compara con una partición pseudoaleatoria independiente. Ante divergencia se conserva el primer caso y [exercise.py](exercise.py) intenta reducirlo por eliminación. No se encontró divergencia en la serie de C.

## Límites específicos y prioridad

[boundaries.n](boundaries.n) contrasta 1.492 combinaciones de longitudes y tipos para los mínimos QOI y 990 trazas de RUN, incluidos el EOF prematuro, el drenaje de la muestra diferida y el coste del marcador. Las pruebas de V5 con perfil excluido figuran en el generador de BMP.

[policy.n](policy.n) varía por separado los ocho recursos entre −1, cero, coste menos uno, coste exacto y coste más uno. Se comprueban los destinos propios y prestados, una o dos pasadas, el intervalo de respaldo y un extremo final en el máximo de I64. Las pruebas cubren la siguiente prioridad.

| Momento | Orden o condición comprobada |
|---|---|
| Estado | Un cierre o fase incompatible precede al destino vacío. El destino vacío sobre un estado activo admite reintento. |
| Antes de los datos | Límites negativos y espacio del respaldo de lectura. En escritura se verifica el eje horizontal antes del vertical y después el tipo y las opciones. |
| Byte de entrada | Primero EOF real, luego archivo, cabecera y trabajo. La firma se aísla en cuanto puede decidirse. |
| Cabecera fija | Campos del perfil, cuentas representables, estructura, ejes y píxeles, mínimo de archivo, cabecera y trabajo. Se comprueba en el fin de la parte fija, antes de consumir huecos. |
| Selección de salida | Geometría de píxel, intención, dimensiones y extensión de destino y cuota de resultado propio. Los índices exigen una tabla antes de comprobar el tipo gris. |
| Cuerpo y fin | Operación, representación, recuento y sobrante. El escritor comprueba el tamaño exacto antes de reservar o escribir. |
| Tras un rechazo completo | Se preservan valor, longitud y capacidad de la lista del cliente. Un fallo de datos cierra el estado. La transferencia de `Open` es irreversible. |

[promises.n](promises.n) usa las mismas firmas genéricas con los cuatro píxeles incorporados y un tipo externo. `Fixed` exige los cuatro efectos puros. `Owned` permite la reserva propia.

## Ejemplo comprobado

El lector acepta que la firma y el resto de la cabecera lleguen en llamadas distintas.

```nexo
use std.test;
use codecs;

fn Main() {
    let src: Bytes = [113,111,105,102,0,0,0,2,0,0,0,1,4,0,193];
    var reader = test.Value(codecs.NewReader());
    let a = test.Value(edit reader.Header(src[0..<2]));
    let b = test.Value(edit reader.Header(src[2..<15]));
    Print("{a.Consumed} {a.Ready} {b.Consumed} {b.Ready}");
}
```
```salida
2 false 12 true
```

Los controles adicionales se documentan en [memoria](space/README.md), [interoperabilidad](external/README.md) y [archivos, consola y aplicaciones](io/README.md). El [banco](../bench/README.md) usa un calendario aparte.
