# Validación de Nexo.UI

## Etapa 2 · Flexbox en el eje principal

### Ejecución de C

[Plan y contratos de la etapa](docs/etapas/02-flex-plan.md). Base de Nexo.UI `e7493b6e5ba88af5e9d58c82d573c10cc696f835`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y con `origin/main` del clon de seguimiento tras el fetch. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Pruebas en Linux con GCC y G++ 14.2.0 y Python 3.12.14.

Desde la raíz se actualizó el bloqueo del consumidor con `(cd tests && nexo lock)` y se revisó `git diff -- tests/nexo.lock`. Solo cambió la huella de `ui`. El SHA-256 probado es `8fc7399342186d6d9f1f916635950f39855a36a4a5dd177d0ce7df87461b9ec7`. Estas comprobaciones no requieren regenerarlo.

```bash
export PATH=/workspace/scratch/target/release:$PATH
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
nexo check --costs --filter flex.ResolveLine
nexo fmt ui.n flex.n tests/{main,geometry,flexcases}.n --check
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

Cada columna de ejecución compara las filas de ese modo con C++20. Las cabeceras de sección quedan fuera del recuento. Las cifras de la prueba ampliada incluyen las del catálogo habitual.

| Serie | Casos Flex | Filas con `nexo run --no-hot` | Filas del ejecutable de `nexo build` | Diferencias por modo |
| --- | ---: | ---: | ---: | ---: |
| Etapa 1 en ambas pruebas | — | 8 390 | 8 390 | 0 |
| Etapa 2 habitual | 1 000 | 4 369 | 4 369 | 0 |
| Etapa 2 con `--stress` | 11 500 | 89 795 | 89 795 | 0 |

El [catálogo](scripts/flex_cases.py) habitual contiene 7 consultas de construcción, 22 de base, 18 de mínimo automático, 42 de tamaño hipotético y 911 de reparto. Las respuestas incluyen 2 478 filas de elementos y 891 de líneas con sus índices. Hay 21 errores esperados de tamaño hipotético y 39 de reparto. El barrido combina factores, límites y espacio en 700 consultas. La opción `--stress` añade 3 500 listas de hasta 10 elementos con semilla 72134 y tres resoluciones por lista.

El script verificó la biblioteca y el consumidor con `nexo check` y comprobó el bloqueo con `nexo lock --check`. Ejecutó `native/tests/test_flex_resolver.cpp` sin cambios y enlazó el [adaptador C++](tests/flex_reference.cpp) con el mismo objeto de `flex_resolver.cpp`. Ambos terminaron con código 0. El [comparador](scripts/compare.py) rechazó tres alteraciones separadas de la salida directa.

| Etapa y fila | Caso | Cambio rechazado |
| --- | --- | --- |
| 1, fila 2 | Geometría | +0 por −0 |
| 2, fila 34 | `grow`, elemento 0 | `Frozen` de verdadero a falso |
| 2, fila 34 | `grow`, elemento 0 | `Target` de 100 a 101 |

Los dos ejemplos del README se ejecutaron desde un consumidor temporal con una copia de `nexo.toml`, `ui.n`, `css.n`, `box.n` y `flex.n`. En ambos modos dieron `20.0 8.0 160.0 64.0` y `0..<2 110.0 80.0`. El informe estático confirmó que `flex.ResolveLine` no reserva memoria. Los cinco archivos Nexo comprobados pasaron el formato y los dos comandos de estado de los originales terminaron sin salida.

### Validación independiente de D

**PASS** tras revisar la implementación respecto del plan aprobado por B. En una copia independiente D repitió las dos series y obtuvo los recuentos anteriores en ambos modos. Las 8 390 filas de la primera etapa también coinciden byte a byte con la revisión anterior. D comprobó otros 6 000 casos Flex con la semilla 65302, con 8 249 filas por modo y cero diferencias. El comparador rechazó otras 15 alteraciones del ejecutable, incluidos cambios de índices, orden, tipos, errores y signo de infinito. El análisis de costes confirmó que `ResolveLine` no reserva memoria.

### Observaciones sobre la referencia

En una ejecución adicional y separada de 78 pruebas de AetherUI en Linux x86-64 pasaron 77. En `aether.flex-negative-space` fallan las dos comprobaciones de identidad de la ABI. La biblioteca informa versión 3604480 y capacidades 65535, frente a 2228224 y 127 esperados por ese test. El test de inversión `test_flex_reverse.cpp` tampoco se puede compilar con estas cabeceras porque exige un estilo calculado de 1 352 bytes y mide 1 424. La inversión y la ABI quedan fuera del contrato de esta etapa. La prueba original del resolutor sí pasa sin modificaciones.

## Etapa 1 · Geometría, longitudes y cajas

### Ejecución de C

- Nexo 0.9.0 compilado desde `b87b8031c08f1e1afec119aa438cf64d5ae7d989`. La consulta del clon de seguimiento confirmó la coincidencia de `origin/main` y `nexo.rev`.
- AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`.
- Huella de `ui` fijada en `tests/nexo.lock` tras ejecutar `nexo lock` desde `tests` con el paquete actualizado. SHA-256 `46a7e970763b6fa04c7d071949271a2a9345798e2a4dbc2004de2ac1e4f6b756`.

Comandos desde la raíz de Nexo.UI en el entorno de prueba.

```bash
export PATH=/workspace/scratch/target/debug:$PATH
NEXO_REPO=../scratch/seguimiento-c bash scripts/upstream.sh
bash scripts/check.sh
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

| Comprobación | Resultado |
| --- | --- |
| `nexo check` y `nexo lock --check` del consumidor | Sin errores ni cambios pendientes en el lock |
| `nexo run` frente a C++ | 8 390 filas, 0 diferencias |
| Ejecutable de `nexo build` frente a C++ | 8 390 filas, 0 diferencias |
| Control negativo en el directorio temporal | El comparador rechazó el cambio de +0 a −0 en la fila 2 de `run` |
| Estado de ambos árboles originales | Ambos comandos de estado sin salida |

Cada modo incluye las 8 326 filas de la serie original, 23 de geometría, 29 de longitudes y 12 de cajas adicionales. Se comparan indicadores exactos y patrones de bits F32. Los casos adicionales incluyen NaN, desbordamientos con entradas finitas, cancelación en F64 y espacio libre no finito con uno y dos márgenes automáticos.

También se copió el paquete a una carpeta temporal con solo `ui.n`, `css.n`, `box.n` y `nexo.toml`. Desde un consumidor hermano se ejecutó el ejemplo del README con `nexo run` y `nexo build -o demo && ./demo`. Ambos dieron `20.0 8.0 160.0 64.0`. El listado de `ldd ./demo` mostró únicamente las bibliotecas del sistema y el cargador.

### Corrección tras la revisión de D

La primera revisión detectó que `Vmin` y `Vmax` conservaban el signo del ancho cuando las dimensiones eran ceros de signo opuesto. La referencia probada conserva el signo de la altura. C cambió el orden de los argumentos de `Min` y `Max` y mantuvo el uso de la otra dimensión cuando una es NaN. Las filas 8 387 a 8 390 cubren las dos unidades en ambos órdenes y dan −0, −0, +0, +0. Los resultados y la huella de arriba corresponden a la repetición completa tras la corrección.
