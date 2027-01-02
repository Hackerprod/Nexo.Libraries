# Reproducir las pruebas

En la raíz de `Nexo.Compression`, con Nexo 0.9.0 de la revisión `bc58b9b20bae1bdea09893579591d61b54f5f867`, ejecutar lo siguiente. Las pruebas Nexo y los ejemplos de documentación funcionan sin red y sin instalar los oráculos. Los lotes adicionales se probaron en Linux con Python 3.12.14, Go 1.27.5 y GNU gzip 1.13.

```sh
nexo check
nexo check --costs --json
nexo check --trust
nexo test
nexo test --doc
nexo fmt . --check
for client in tests/stream examples/consumer bench/nexo; do
    (cd "$client" && nexo lock --check && nexo build --no-hot)
done
python3 -B tests/matrix.py
python3 -B tests/readers.py
```

La [guía de 0.2.0](init/README.md) añade el contraste de API y efectos, la migración de bloqueos, las once posiciones de fallo y la comparación paso a paso de ambas familias con los oráculos. El [banco de constructores](../bench/init/README.md) comprueba también la capacidad y las reservas en cada avance.

- `vectors.n` fija vectores binarios, sumas, estados, límites y desplazamientos. `idat.n` comprueba el CRC de dos fragmentos y pasa los datos de ambos a un solo lector zlib. La salida esperada son las filas filtradas. El ejemplo limita la suma de los datos IDAT y exige la longitud exacta al terminar.
- `streams.py` construye por campos los bloques y sus respuestas esperadas. `wrappers.py` genera envolturas, incluidas cabeceras opcionales y errores aislados. `matrix.py` ejecuta [el consumidor compilado](stream/README.md) con todas las biparticiones y prefijos de los vectores de hasta 160 bytes, salidas de 1, 2, 7, 257 y 258 bytes y cortes pseudoaleatorios para los grandes. Compara los diagnósticos completos entre cortes, comprueba los prefijos y permite terminar en un miembro gzip completo. Los topes de cada lote evitan que una espera o una expansión excesiva pase inadvertida.
- `readers.py` compila el consumidor, el [ejemplo de archivos](../examples/consumer/README.md) y `oracle.go`. Contrasta los recuentos y todos los bytes obtenidos con Python/zlib y Go. Prueba con GNU gzip un archivo simple y otro concatenado. Además construye los 15 PNG con dos IDAT y verifica píxeles y dos controles de integridad con `image/png`.

## Diferencias de lectura

Los casos de la [propuesta](../docs/propuesta.md) tienen expectativas propias. La declaración de 31 o 32 distancias es válida si el flujo evita usar los códigos reservados. Se ensayan en Nexo por separado de los lectores que restringen la declaración a 30. Se valida la ventana de zlib aun con destino grande, se exige FHCRC cuando está presente y se rechazan los bytes ajenos a otro miembro en gzip completo.

`readers.py` también fija una diferencia observada con nombres gzip largos. El lector de Go 1.27.5 usa un búfer de 512 bytes que incluye el cero final (`compress/gzip/gunzip.go`, `Reader.buf` y `readString`). Acepta 511 bytes y rechaza 512. Los casos reducidos usan solo FNAME, letras N y el miembro mínimo de la propuesta. Tanto Python/zlib 1.3.2 como Nexo aceptan ambos. Nexo recorre FNAME y FCOMMENT hasta el terminador bajo el límite por cabecera, sin guardar estos bytes. Se prueba también una cabecera de exactamente 128 KiB.

## Escritura y cruces con versiones fijadas

`python3 -B tests/writer.py` compara el flujo byte por byte con un modelo alternativo de colas por índice de dispersión. Se cuentan hasta 16 visitas en el caso de colisiones. El modelo emite bits individuales y deshace el intento de bloque fijo si el tamaño favorece el almacenamiento. Incluye empates, cortes de bloque, distancias de 32768, límites y compartición de historial tras almacenamiento. `blockscan.py` inspecciona la estructura de las muestras válidas y sus códigos, incluidos los de 258 bytes, el relleno y el tipo de cada bloque. Los oráculos validan la salida completa por separado.

Para repetir los cruces de las cuatro familias se necesitan GCC y ar, Go, Rust, Cargo, gzip y dos distribuciones oficiales. Guardar en una carpeta los archivos siguientes, con los nombres de la tabla. El constructor comprueba sus huellas antes de extraer. Compila y enlaza las dos bibliotecas C estáticas con GCC `-O3 -DNDEBUG -std=gnu11`. El programa C usa la representación little-endian de Linux x86-64. Verifica los encabezados y la versión enlazada de zlib. Para libdeflate el archivo estático se compila en el mismo paso que su encabezado.

| Archivo local | Origen | SHA-256 |
|---|---|---|
| zlib.tar.gz | [zlib 1.4](https://zlib.net/fossils/zlib-1.4.tar.gz) | `02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584` |
| libdeflate.tar.gz | [libdeflate 1.27](https://github.com/ebiggers/libdeflate/releases/download/v1.27/libdeflate-1.27.tar.gz) | `fd87458fadf2cbac51d66762c81f41ed7c7a2bb42047f3c4e6cb74675bae9c72` |

```sh
cargo fetch --locked --manifest-path tests/rust/Cargo.toml
python3 -B tests/differential.py /ruta/a/la/carpeta
```

Cargo usa `--release --locked --offline` una vez poblada la caché. Se fijan flate2 1.2.0 sin características predeterminadas y el motor miniz_oxide 0.9.1. Se usaron Rust 1.99.1, GCC 14.2.0 y Go 1.27.5. Ninguno se enlaza al producto.

La semilla `0x19501952` genera 1024 entradas. Se cruzan las dos estrategias y los tres formatos en ambos sentidos, en modo completo y con centinela, y se comprueba la concatenación gzip con los cuatro motores y GNU gzip. Se ensayan además 10000 mutaciones distintas, con cortes variables frente a una pieza. Las operaciones incluyen truncamiento, inserción, cambio de bit, borrado y duplicación de bloques, miembros o tramos. Cada proceso de datos externos tiene límite de tiempo y de espacio de direcciones. Cada registro de los oráculos admite hasta 4 MiB de entrada y de salida descomprimida. Las mutaciones en Nexo tienen además máximos de 64 KiB de entrada, 64 KiB de salida, 4096 bloques, 32 miembros y 16 KiB por cabecera. Una espera, un cierre anormal o una divergencia sin clasificar hacen fallar el lote.

El ensayo produjo 1821 flujos válidos entre las 10000 mutaciones. Las decisiones y las salidas coincidieron con zlib 1.4 y Python/zlib 1.3.2. Los desacuerdos con los demás oráculos se conservan como pruebas.

- En 62 casos Rust aceptó una distancia sin historial válido. El vector mínimo `03 02 00` se rechaza antes de escribir. Go aceptó una bandera reservada de gzip.
- libdeflate 1.27 aceptó una longitud reservada con historial suficiente. Los casos reducidos `73 1c 03 00` y `73 1c 07 00` producen una A seguida de 258 copias en ese motor. Su tabla de `lib/deflate_decompress.c` asigna 258 también a 286 y 287. Los otros tres motores y Nexo los rechazan. El control de la mutación comprueba los ocho bits del símbolo y sustituye solo ese código por 285 para contrastar que el resultado coincide con el de libdeflate. Los dos casos se conservan en los tres formatos. La prueba incluye además el gzip de la mutación 218 con semilla independiente 0xd1950202. Tras la sustitución se validan de nuevo las sumas y todos los miembros y se comprueba que el símbolo fijo 285 termina exactamente en el cursor comunicado por Nexo.

La opción `--seed 0xd1950202` repite la serie independiente. En sus 10000 mutaciones hubo 1715 flujos válidos y coincidencia con ambas zlib. De las diferencias, 75 eran distancias aceptadas por Rust, una era una bandera reservada aceptada por Go, cuatro eran símbolos 286/287 en libdeflate y una era una rama de distancia sin asignar en ese motor. Los vectores raw `0dc081000000008020b6fca53e0b` y `0dc081000000008020b6fca53e0f` ejercitan, respectivamente, la rama válida y la inválida. Se conserva también el control de la rama del fin único del informe B. La clasificación de un desacuerdo de rama exige que cambiar solo el bit indicado por Nexo produzca exactamente la salida del otro motor, con sumas y consumo válidos, y que el analizador de bloques confirme una hoja de longitud uno sin hermana justo en ese cursor.
