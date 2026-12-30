# Memoria del lector y del escritor

Desde `Nexo.Image`, bajo Linux x86-64 con Python 3.12.14, Nexo 0.9.0 `bc58b9b` y GCC 14.2.0, en un directorio de trabajo aún inexistente y una CPU permitida por el sistema, ejecutar

```sh
python -B codecs/tests/space/run.py "$TMPDIR/prueba-espacio" --cpu 2
```

[Registro de C](space.json) sobre producto `6ca0577618231c07b648bd493e2faefc09a40ce9` con pruebas hasta `b5f2cd17`. El compilador dio SHA-256 `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910`. El registro incluye huellas de ejecutables, entradas y grafos de pila. Todos los hijos nativos tienen un plazo de 90 s, `MALLOC_ARENA_MAX=1`, sin volcados de memoria y con un límite de espacio virtual. Las pruebas con datos caben en tres bloques de 65.536 bytes y los estados del códec. La reserva solicitada al sistema, la capacidad de las listas, la pila y las páginas residentes son magnitudes distintas.

## Rechazos

Cada uno de los 12 casos corre en dos hijos. Uno usa el ejecutable normal. El segundo recompila una copia temporal de `--emit-c` con contadores en `nx_array_try`, la reserva de salida y las marcas de [main.n](main.n). El código fuente de producto no cambia. Las marcas contienen número de punto, contador del runtime, peticiones y tamaño adicional más reciente. Las parejas de capacidades reflejan petición y capacidad obtenida. El límite es 48 MiB, con 96 MiB en el control de 100.687.872 bytes.

- `Decode` y `DecodeAs<Rgba8>` intentaron reservar 67.108.864 bytes y devolvieron `AllocationFailed` al acabar los 270.623 bytes. Los controles de marcador inválido y presupuesto rechazado no llegaron a reservar. Pasaron la verificación y el flujo con `MaxOwned=0`.
- `Encode` conservó los 16.777.216 bytes de Y. Se midieron 67.109.002 de BGRA. Falló el intento de reserva exacta, se rechazó el presupuesto insuficiente sin solicitar memoria y el flujo de salida terminó.
- El control directo del asignador mantuvo los tres bytes y capacidad de la lista en ambos límites. Los productos extremos devolvieron errores de tamaño sin reservar.
- En cada hijo se comprueban después cuatro idas y vueltas. Las capacidades de archivo fueron 27, 28, 27 y 28 bytes. Las de ráster fueron 17, 34, 51 y 68. Se observó una petición por resultado propio y ninguna en los dos destinos prestados. El intérprete reprodujo los cuatro éxitos.

## Flujo

Los bloques se tocan al preparar (P). A partir de la mitad de la entrada activa se toma la muestra M en la siguiente frontera de bloque. F llega después de validar el final. Cada acuse del padre se envía tras leer `smaps_rollup`. Los intervalos entre las marcas 11 y 12 y entre 13 y 14 excluyen el protocolo de E/S y cubren los pasos con datos y el cierre. Los contadores se mantuvieron en ambas rutas instrumentadas. Dos hijos adicionales validaron archivos generados en Python para 4.097 × 8.192.

En la primera ejecución el kernel carecía de `task/PID/children`. Se conservaron los 24 controles completos. Para medir el flujo se obtuvo el PID por ejecutable y `PPid` y se verificó su afinidad. La tabla resume los 18 hijos de producto. Se usan medianas salvo el pico. Los tiempos incluyen lanzamiento, generación, validación, E/S y esperas. Para comparar motores se usa el banco separado.

| Formato | Ancho × alto | Bytes de archivo | Anónimas M en KiB | M−P en KiB | Pico de wait4 en KiB | Tiempo en ms |
|---|---|---:|---:|---:|---:|---:|
| BMP | 4.097 × 512 | 6.293.558 | 348 | 0 | 1.148 | 54,58 |
| BMP | 4.097 × 8.192 | 100.696.118 | 348 | 0 | 1.204 | 735,28 |
| BMP | 40.000.001 × 1 | 120.000.058 | 352 | 0 | 1.148 | 835,99 |
| QOI | 4.097 × 512 | 33.857 | 348 | 0 | 1.148 | 43,03 |
| QOI | 4.097 × 8.192 | 541.356 | 352 | 0 | 1.168 | 347,07 |
| QOI | 40.000.001 × 1 | 645.185 | 348 | 0 | 1.148 | 451,64 |

El máximo de `ru_maxrss` informado por el kernel puede quedar por debajo de una lectura puntual de `smaps_rollup`. Se conservan ambos valores sin corregirlos. Las diferencias de las medianas M entre alturas fueron 0 y 4 KiB, dentro de 256 KiB. Ninguna de las tres capacidades cambió.

## Estados y pila

En este destino `Reader`, `Info` y `Spec` midieron 1.272, 1.088 y 800 bytes. Para los cuatro tipos de píxel `Decoder<P>` midió 1.616 y `Encoder<P>` 1.456. Del grafo de GCC con `-fcallgraph-info=su` se suman los marcos conocidos de cada ruta, incluidos los dinámicos acotados. El mayor total fue 56.448 bytes desde `nx_thread`. Desde `Pair` se obtuvieron 33.712 para RGB y 33.600 para RGBA. El informe enumera las llamadas sin tamaño disponible, incluidas llamadas indirectas y bibliotecas del sistema. Este cálculo parcial no certifica el máximo total de la pila ni se generaliza a otras compilaciones.

## Reproducir el control de un estado concreto

```nexo
use std.mem;
use image.Rgba8;
use codecs;

fn Main() {
    let bytes = mem.SizeOf<codecs.Decoder<Rgba8>>();
    Print(bytes <= 4096);
}
```
```salida
true
```
