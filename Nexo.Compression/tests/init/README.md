# Constructores de 0.2.0

Desde la raíz de `Nexo.Compression`, usar Nexo 0.9.0 en la revisión `bc58b9b20bae1bdea09893579591d61b54f5f867`. Hace falta el historial de Git hasta `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`, la base de 0.1.0. El producto examinado es `1147d95239b5227ffa0959d5795058f60c9c80f6`. Las herramientas externas se usan solo para probar.

```sh
nexo version --verbose
nexo test
python3 -B tests/init/compat.py
work=$(mktemp -d)
python3 -B tests/init/pressure.py "$work"
cat "$work/pressure.tsv"
python3 -B tests/init/paired.py /ruta/a/las/distribuciones
```

## API y coste

[compat.py](compat.py) extrae la base con `git archive`. Compara las dos salidas de `nexo doc --json` sin las posiciones de línea. Pasaron los 26 elementos originales de los dos módulos, incluidas las 24 variantes de `Kind`. Solo se añadieron `InitError`, `TryNewDecoder` y `TryNewEncoder`. [classic.n](classic.n) compila el mismo `match` exhaustivo en ambas versiones. [pressure.n](pressure.n) distingue las dos ramas nuevas.

En `check --costs --json` los cuatro métodos de avance y los siete inicializadores de campos dieron `never`, `verified` y máximo cero. Los cuatro constructores tienen `maybe`, estimación sin máximo y las promesas `no_io, no_block, no_suspend`. El parámetro genérico de `TryFill` puede implicar una copia y da certeza `unknown`. Las tres instancias U8, U32 e I64 dan `maybe`. El informe enumera tanto `TryReserve` como el posible crecimiento de `Push`. La nueva operación de confianza de la biblioteca es `mem_try_room`. El paquete no tiene módulos de confianza propios.

En copias de los tres consumidores se verifica que un bloqueo de 0.1.0 falla frente a 0.2.0 y `check` indica NX-E1311. Tras `nexo lock` el bloqueo coincide byte por byte con la versión guardada. Se exigen `lock --check` y `build --no-hot`.

## Memoria insuficiente

[pressure.py](pressure.py) está preparado para Linux x86-64 con páginas de 4 KiB, glibc 2.41, strace 6.13 y `prlimit`. Deja los tres binarios, la extracción histórica, las trazas y una tabla en el directorio vacío indicado. No inyecta fallos ni modifica el motor. Compila con `--no-hot --stack 8` y ejecuta cada hijo con plazo de cinco segundos, sin volcados, `MALLOC_ARENA_MAX=1`, `MALLOC_MMAP_THRESHOLD_=1` y un límite de espacio de direcciones. Los programas leen `MODE` antes de reservar 39.313.408 U8 sin inicializarlos.

El control de arranque identifica el intento fallido del asignador pequeño de Nexo de apartar 64 GiB más 64 KiB. El mapa de 39.317.504 bytes de la lista retenida marca dónde empieza la prueba. Por búsqueda binaria se encuentra el menor límite que lo permite y se confirma su rechazo una página antes. Con el mínimo, una segunda lista de 44.110 U8 devuelve `Err(-9901)`. Un éxito a 65.536 KiB confirma el orden de los mapas de cada estado. Se suma al mínimo cada prefijo propio de esa secuencia para provocar el rechazo del elemento siguiente.

| Programa | Mínimo en KiB | SHA-256 del binario |
|---|---:|---|
| Clásico de 0.1.0 | 49.124 | `720bc1d4a4e462b52f48ad3130352f2fd681cd9d6180c2336aae2853c6c28dcd` |
| Clásico de 0.2.0 | 49.124 | `3fdd6745a9fd74d3d2b775f4fca9d7169d560287feec8ca9e264db9bfd2ed676` |
| Recuperable de 0.2.0 | 49.204 | `06118a2b93ea7365334264105ae62d8e22ea0187dcd1f735e830f8237e11d3e6` |

En [la tabla obtenida](pressure.tsv), D, S y F significan lector, Store y Fast. Cada fila corresponde a un proceso. La lista se numera desde uno. El límite y la extensión del mapa rechazado están en KiB. La columna `liberados` cuenta los mapas devueltos antes de los reintentos o de soltar la lista retenida. Los controles clásicos terminan con 101 en las once posiciones por versión.

Las trazas de `mmap,mremap,munmap,brk` exigen el prefijo exacto de concesiones, la denegación siguiente y las devoluciones en orden inverso por dirección y longitud. En este entorno cada rechazo recuperable generó cuatro intentos del mismo mapa, cada uno con un intento alternativo de 1 MiB. La prueba descarta crecimiento de `brk`, cambios de tamaño y solicitudes posteriores. Las llamadas del asignador pueden variar en otros entornos. Un patrón desconocido detiene la prueba.

- Sin búferes previos del cliente se observaron 44 rechazos y 68 liberaciones. Con dos listas propias de 65.536 y 1.025 U8 se repitieron esos 44 rechazos y las 68 liberaciones del códec, además de las 88 del cliente.
- En los 22 procesos se comprobó la capacidad de la lista retenida, se soltó y se terminó correctamente otro flujo zlib en el mismo proceso sin imprimir durante la presión.
- Los cinco límites negativos por separado en los tres estados dieron 15 errores `InvalidArgument` sin solicitar una sola lista. Los topes cero y máximo I64 produjeron las mismas reservas que los predeterminados.

## Equivalencia paso a paso

[paired.py](paired.py) requiere las [dependencias de los oráculos](../README.md#escritura-y-cruces-con-versiones-fijadas). En una copia temporal, [el adaptador](pair.n.in) construye dos estados y entrega a cada uno las mismas vistas de entrada y destinos con el mismo contenido. Compara el resultado íntegro y todos los bytes, incluso tras un fallo. Añade sus propios centinelas y conserva los del consumidor original, la sobrescritura de la entrada consumida, los sufijos y los controles de reintento y estado terminal. `Encode` y `Decode` conservan la ruta clásica.

Pasaron las 36.532 operaciones de lectura y límites y las 4.026 de escritura. Se verificaron los 15 cortes IDAT en ambos modos con destinos de 1, 2 y 7 bytes y dos bytes ajenos en `First`. También pasó la prueba específica de CRC, Adler y longitud de filas con el lector recuperable. `image/png` confirmó los 15 cortes y los dos fallos de integridad. Las lecturas externas dieron 250 coincidencias con Go y Python/zlib y los cuatro rechazos conocidos de nombres largos en Go.

Cada semilla cruzó 1.024 entradas con cuatro familias y GNU gzip y ejecutó 10.000 mutaciones. La base y el par reprodujeron los mismos recuentos y las [diferencias ya aisladas](../README.md). Se aceptaron 1.821 flujos con `0x19501952` y 1.715 con `0xd1950202`. No se observaron divergencias nuevas.
