# Oráculo del bit de Error en zlib +1

Este suplemento queda separado de la cápsula de 711 miembros. No modifica producto ni repite clientes compilados. Resuelve solo el cursor de bits de la salida `OutputLimit` ya registrada.

El oráculo recorre el fixture válido `zlib-plus1.bin` con `Nexo.Compression/tests/blockscan.py` y sus tablas de campos DEFLATE de `tests/streams.py`. Cuenta la salida de cada literal y match. Antes de completar el primer match que excede el máximo registra el cursor después de leer el símbolo de longitud, su extra, el símbolo de distancia y su extra. Suma los 16 bits de la cabecera zlib. En paralelo, `zlib.decompressobj` consume el flujo completo con salida drenada en tramos de 1 MiB y exige EOF sin datos sobrantes. El script rechaza `python -O/-OO` porque el lector reutilizado contiene aserciones.

Reproducción:

```sh
python3 ../supplement66/probes/make-limit-fixtures.py "$WORK/fixtures"
python3 resolve_error_bit.py "$WORK/fixtures/zlib-plus1.bin"
```

El fixture debe medir 260,923 bytes, SHA-256 `52fa16ae60a9673e4165fb0c42d3394fab09d5d510dfd4be3fee5ef65d0f7457`, y descomprimir 268,435,457 bytes hasta EOF. El parser identifica el bloque final 63 y el match que empieza con 268,435,328 bytes ya producidos, longitud 129 y distancia 1. El campo termina en el cursor global 2,087,349 bits, es decir byte 260,918 bit 5. Completar el match alcanzaría 268,435,457; por eso el límite 268,435,456 se decide en ese campo antes de copiarlo. Coincide con `Error.Byte=260918, Bit=5` de ambos clientes.

`result.json` guarda el resultado reproducible. `SHA256SUMS` sella este suplemento pequeño por separado. El control no da evidencia de memoria, rendimiento ni comportamiento de otros flujos.
