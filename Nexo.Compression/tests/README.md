# Reproducir las pruebas

En la raíz de `Nexo.Compression`, con Nexo 0.9.0 de la revisión `4badaa41`, ejecutar lo siguiente. Las pruebas Nexo y los ejemplos de documentación funcionan sin red y sin instalar los oráculos. Los lotes adicionales se probaron en Linux con Python 3.12.14, Go 1.27.5 y GNU gzip 1.13.

```sh
nexo check
nexo check --costs
nexo test
nexo test --doc
nexo fmt . --check
(cd tests/stream && nexo lock --check)
(cd examples/consumer && nexo lock --check)
python3 -B tests/matrix.py
python3 -B tests/readers.py
```

- `vectors.n` fija vectores binarios, sumas, estados, límites y desplazamientos. `idat.n` comprueba el CRC de dos fragmentos y pasa los datos de ambos a un solo lector zlib. La salida esperada son las filas filtradas. El ejemplo limita la suma de los datos IDAT y exige la longitud exacta al terminar.
- `streams.py` construye por campos los bloques y sus respuestas esperadas. `wrappers.py` genera envolturas, incluidas cabeceras opcionales y errores aislados. `matrix.py` ejecuta [el consumidor compilado](stream/README.md) con todas las biparticiones y prefijos de los vectores de hasta 160 bytes, salidas de 1, 2, 7, 257 y 258 bytes y cortes pseudoaleatorios para los grandes. Compara los diagnósticos completos entre cortes, comprueba los prefijos y permite terminar en un miembro gzip completo. Los topes de cada lote evitan que una espera o una expansión excesiva pase inadvertida.
- `readers.py` compila el consumidor, el [ejemplo de archivos](../examples/consumer/README.md) y `oracle.go`. Contrasta los recuentos y todos los bytes obtenidos con Python/zlib y Go. Prueba con GNU gzip un archivo simple y otro concatenado. Además construye los 15 PNG con dos IDAT y verifica píxeles y dos controles de integridad con `image/png`.

## Diferencias de lectura

Los casos de la [propuesta](../docs/propuesta.md) tienen expectativas propias. La declaración de 31 o 32 distancias es válida si el flujo evita usar los códigos reservados. Se ensayan en Nexo por separado de los lectores que restringen la declaración a 30. Se valida la ventana de zlib aun con destino grande, se exige FHCRC cuando está presente y se rechazan los bytes ajenos a otro miembro en gzip completo.

`readers.py` también fija una diferencia observada con nombres gzip largos. El lector de Go 1.27.5 usa un búfer de 512 bytes que incluye el cero final (`compress/gzip/gunzip.go`, `Reader.buf` y `readString`). Acepta 511 bytes y rechaza 512. Los casos reducidos usan solo FNAME, letras N y el miembro mínimo de la propuesta. Tanto Python/zlib 1.3.2 como Nexo aceptan ambos. Nexo recorre FNAME y FCOMMENT hasta el terminador bajo el límite por cabecera, sin guardar estos bytes. Se prueba también una cabecera de exactamente 128 KiB.
