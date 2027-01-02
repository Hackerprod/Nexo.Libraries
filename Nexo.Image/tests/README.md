# Verificar Nexo.Image 0.3.0

Desde `Nexo.Image/`, en Linux x86-64 con Nexo 0.9.0 [bc58b9b](https://github.com/Hackerprod/Nexo/tree/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador), GCC 14.2 y Python 3.12.14, usa una carpeta temporal nueva y distinta del paquete.

```sh
# NEXO_REF apunta al repositorio limpio de Nexo que produjo el ejecutable en PATH.
export NEXO_REF=/ruta/a/Nexo
work=$(mktemp -d)
python3.12 -m venv "$work/env"
"$work/env/bin/python" -m pip install -r tests/requirements.txt
"$work/env/bin/python" -B tests/verify.py "$work/salidas"
```

El proceso comprueba los bloqueos, costes, dependencias de confianza, documentación JSON, formato, pruebas de Nexo y ejemplos documentales. Contrasta `nexo run --no-hot` con `nexo build --no-hot --stack 8` en los nueve consumidores. Los seis proyectos previos conservan su versión 0.1.0 y los tres nuevos, examples/transform, tests/transform y bench/transform/nexo, declaran 0.2.0. Los nueve bloquean image 0.3.0. Los perfiles grandes usan el ejecutable. `tests/verify.py` comprueba versiones exactas y huellas, y deja los vectores, programas y diagnósticos en el directorio que recibe. No lee los resultados publicados como oráculo. Los formatos externos y el banco de trabajo tienen sus propios comparadores en `../bench/`.

Para ejecutar también las cadenas, los errores ordenados, las estimaciones, los oráculos de color, los filtros y la compatibilidad con el motor previo, sigue la [guía de transformaciones](transform/README.md). El comando completo incluye la comprobación anterior. Si acabas de ejecutar esa comprobación sobre estas fuentes, puedes reutilizar sus binarios en la misma carpeta.

```sh
export CARGO_TARGET_DIR="$work/target"
(cd bench/rust && cargo fetch --locked)
"$work/env/bin/python" -B tests/transform/run.py "$work/salidas" --verified
```

## Propiedades y oráculos

| Archivo | Prueba y criterio |
|---|---|
| [pixels.n](properties/pixels.n) | Los 256 grises, 65.536 parejas gris/alfa y el producto de canales en {0, 1, 127, 128, 254, 255} para RGB y RGBA. Se verifican 67.304 píxeles y 201.912 prefijos con tres sufijos. Se exige el píxel original tras empaquetar y el prefijo original seguido de ceros tras desempaquetar. Se vuelve a escribir la misma posición y se comprueban ambos caminos de expansión. `Sample` externo conserva los 256 grises. `Mark` falla exactamente 254 vueltas desde bytes. |
| [views.n](properties/views.n) | Las 320 ventanas del §5 de la [propuesta](../docs/propuesta.md), incluida la entrada sin último relleno, un byte menos y un sufijo. Préstamos de lista, arreglo y corte. Se contrastan todas las coordenadas, continuidad, geometría, recorte compuesto, edición, copia y expansión sobre destinos con otros pasos y orígenes. |
| [vectors.py](vectors.py) | Un cálculo escalar por coordenadas da el recorte exacto. Se compara byte a byte con NumPy, Pillow y libvips. NumPy exige memoria compartida y rechaza la entrada corta. Pillow recibe el último relleno completo y convierte también a RGBA. libvips recibe filas compactas, sin caché de operaciones, un hilo y salida materializada. |
| [overlap.n](properties/overlap.n) | En 42.000 traslados el modelo lee de una instantánea y contrasta el respaldo entero, incluidos los tres bytes previos, los cinco posteriores y el relleno. Hay 12.768 intersecciones, entre ellas 5.600 identidades. |
| [limits.n](properties/limits.n) | Errores, precedencia, inmutabilidad y cero llamadas al cierre tras un rechazo. Final exclusivo I64 máximo con origen 5 y dos recortes compuestos, paso máximo de una fila, tope elevado de 32.769 y rechazos antes de reservar. Python calcula con enteros sin límite 4.282 geometrías y 14.641 rectángulos sobre un padre de 5 × 4. Hay 150 rectángulos válidos, 6.897 con dimensiones inválidas y 7.594 fuera del padre. |
| [sequence.n](properties/sequence.n) | Cuatro series de 2.500 operaciones, una por formato, con `random.Random(731)` de Python. El modelo es una lista de filas con píxeles independientes. Después de cada operación se comparan errores, valor leído, número de llamadas y respaldo completo. Se observan 7.040 éxitos, 750 dimensiones inválidas, 2.033 salidas de rango y 177 incompatibilidades de tamaño. |
| [compile_fail/](compile_fail/) | 23 programas deben fallar por su código previsto. Se cubren préstamos que escapan, alias, retención de la fila, uso tras transferencia, privacidad, tipos, efectos del cierre, mutaciones de capas prestadas, construcción de auxiliares privados y alias de origen y destino. |

En los recortes, los 21.560 bytes directos deben tener SHA-256 `43e78a11d9c727e5d7caba0250deb032441dcc4aad22afb548bc8b7c95486a42`. Los 34.496 bytes RGBA deben tener `44b2e33c5ccf4d33db06fd9a66984ce9ff66b824d34cd54f83488a52fec270ec`. Las huellas de todos los demás vectores se fijan en [verify.py](verify.py). La verificación de bytes completos es adicional a las huellas.

Cada `sequenceB.bin` contiene el respaldo inicial, seguido de registros de once bytes y el respaldo esperado tras cada operación. Los once campos son operación, x, y, ancho, alto, x e y de destino, semilla del píxel, código esperado, primer canal leído y llamadas esperadas. Se suma 16 a los seis campos de geometría. El consumidor informa el número de operaciones verificadas. Se contrasta también con un registro manual de fila con x negativa en ambas vías y se comprueba el rechazo de un selector desconocido. La semilla 731 pertenece solo al generador de los vectores publicados. Si divergen el resultado o los bytes, se guarda el primer caso en `reduced/` como una única operación con el estado previo exacto. Se ejecuta esa reducción en ambas vías. No hubo divergencias en la corrida publicada.

## Controles de espacio

El [lanzador](../bench/launch.c) solo se compila para pruebas. Hace `fork`, `execv` y `wait4` de un hijo nuevo. Registra tiempos de usuario y sistema en microsegundos, máximo RSS absoluto en KiB, estado y vencimiento. En las pruebas de espacio se fija `MALLOC_ARENA_MAX=1` para evitar que arenas adicionales de glibc agoten el espacio virtual del ensayo. `RLIMIT_AS` limita direcciones, no RSS. Se dan tres segundos y 48 MiB al proceso de operaciones extremas y vectores geométricos. Un intento de reservar la salida de 256 MiB rechazada terminaría el proceso.

[storage/main.n](storage/main.n) ejecuta cuatro programas de control en el mismo binario. `pages` toca y lee los dos respaldos completos. `kernels` usa esos mismos tamaños con geometría, escritura, solapamiento, edición, copia y expansión. `transfer` repite 64 vueltas con una sola lista y valida el píxel marcador, la longitud y la capacidad cada vez. `clone` duplica deliberadamente el almacenamiento, altera una copia y comprueba ambas sumas. El comprobador de costes debe certificar `no_alloc` en `RoundTrip` y `Kernels`. Se verifican también las sumas independientes y las capacidades del ejecutable.

| Lado RGBA8 | Un respaldo en KiB | Transferencia | Copia deliberada | Dos respaldos tocados | Dos respaldos con operaciones |
|---:|---:|---:|---:|---:|---:|
| 1.024 | 4.096 | 4.608 | 8.832 | 8.832 | 8.704 |
| 2.048 | 16.384 | 17.024 | 33.408 | 33.408 | 33.408 |
| 4.096 | 65.536 | 66.176 | 131.712 | 131.712 | 131.712 |

Las últimas cuatro columnas conservan las observaciones de 0.1.0 en KiB. La comprobación actual repite las operaciones y verifica las cotas de espacio. Los valores pueden variar según el sistema. No se restan picos. Con un tope de direcciones de 96 MiB, la transferencia de 64 MiB termina y la duplicación deliberada sale con 101. Esta última es la única salida anómala que el verificador exige. El ensayo distingue una duplicación de la imagen. La cota de auxiliares del código se apoya además en los contratos y en que solo se guardan descriptores, cortes, índices y grupos de cuatro canales. Las listas de salida de `ToBuffer`, `ToRgba8` y `New` sí forman parte de sus costes.
