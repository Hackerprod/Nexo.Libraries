# Validación de Nexo.UI

## Etapa 3 · Longitudes CSS, literales y `calc()`

### Ejecución de C

[Plan aprobado por B](docs/etapas/03-longitudes-plan.md). Base de Nexo.UI `ee9692e419134ab26446ee201079cf0dbcf0a46f`. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y `origin/main` tras actualizar las referencias del clon de seguimiento. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0 y Python 3.12.14.

Comandos desde la raíz. La actualización del bloqueo cambió solo la huella de `ui`, que quedó en `bf778166dd5215624288d1878cfa5b048811c3fea80917416a26301057835220`. Las dos series se ejecutan con el bloqueo ya actualizado.

```bash
export PATH=/workspace/scratch/target/release:$PATH
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo check --costs --filter css
nexo check --trust
nexo fmt css.n css/*.n tests/{main,flexcases,lengthcases}.n --check
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

Cada modo se contrastó por separado con el código original de AetherUI. Se excluyen las cabeceras de las tres secciones. La serie ampliada incluye los casos habituales.

| Etapa | Serie | Filas de `nexo run --no-hot` | Filas del ejecutable de `nexo build` | Diferencias por modo |
| --- | --- | ---: | ---: | ---: |
| 1 · Geometría y cajas | Ambas | 8 390 | 8 390 | 0 |
| 2 · Flex | Habitual | 4 369 | 4 369 | 0 |
| 2 · Flex | Ampliada | 89 795 | 89 795 | 0 |
| 3 · Longitudes | Habitual | 3 415 | 3 415 | 0 |
| 3 · Longitudes | Ampliada | 21 415 | 21 415 | 0 |

El [catálogo de longitudes](scripts/length_cases.py) contiene 55 consultas de unidad y 560 entradas de texto. Cada entrada se analiza como literal, como longitud pública y como longitud interna y `calc()` con y sin llamadas anidadas. La serie habitual dio 1 235 éxitos y 2 180 rechazos. Con `--stress`, la semilla 39173 añade 1 000 combinaciones, 1 000 mutaciones y 1 000 literales para las mismas seis consultas por entrada. Flex conserva las 1 000 consultas habituales y 10 500 adicionales con semilla 72134.

El [adaptador](tests/length_reference.cpp) enlaza directamente con `css_length.cpp`. Para cada dimensión se contrastaron la variante, todos los coeficientes y tres resoluciones escaladas, incluidos los signos de cero. `calc(50% - 8px)` dio 192 con referencia 400 y escala 4. De los 17 valores exactos `2^-1022 − i × 2^-1078`, ambas bibliotecas aceptaron como literales los índices 0 a 4 y 16. El [consumidor](tests/lengthcases.n) verificó además el rechazo de NaN y ambos infinitos como argumento de unidad y probó 8 192 grupos adicionales, completos e incompletos, con paréntesis y con llamadas anidadas. Los casos profundos se ejecutaron solo en Nexo para evitar agotar la pila recursiva de la referencia.

Fuera de los recuentos del catálogo, ambos modos rechazaron entradas sin la marca de longitudes o con cualquiera de las dos secciones de entrada vacía. Una prueba adicional con 539 escrituras decimales de subnormales y vecinos, a partir de 9 mantisas dirigidas y 40 aleatorias con semilla 39201, dio cero diferencias por modo frente a C++.

Las dos series comprobaron el bloqueo del consumidor con `nexo lock --check`, la biblioteca y el consumidor con `nexo check` y el formato de los siete archivos Nexo modificados o añadidos. Pasaron sin cambios los originales `test_flex_resolver.cpp`, `test_css_calc_trivia.cpp` y `test_css_numeric_conversion.cpp`. El último informó de 351 comprobaciones y cero fallos.

El comparador rechazó los seis cambios por separado en copias de la salida directa. Cada diagnóstico identificó etapa, modo, caso, fila y ambos resultados.

| Etapa y fila | Caso | Cambio rechazado |
| --- | --- | --- |
| 1, fila 2 | Geometría | +0 por −0 |
| 2, fila 34 | `grow`, elemento 0 | `Frozen` de verdadero a falso |
| 2, fila 34 | `grow`, elemento 0 | `Target` de 100 a 101 |
| 3, fila 1 525 | `unit-px` | Unidad px por em |
| 3, fila 757 | `round-literal` | Último bit de `Original` de 0 a 1 |
| 3, fila 4 | `half-calc0` | Coeficiente de −8 px a +8 px |

Los tres ejemplos de [README.md](README.md) se ejecutaron con una copia aislada del paquete, incluidos sus submódulos Nexo. Las salidas en ambos modos fueron `20.0 8.0 160.0 64.0`, `0..<2 110.0 80.0` y `192.0`. El análisis de costes confirmó que la identificación de unidades y las operaciones de suma, producto y escala no reservan memoria. La pila de grupos y las conversiones pueden reservar. El informe de confianza de la biblioteca no detectó módulos de confianza ni bibliotecas de C. Ambos comandos de estado de los originales terminaron sin salida.

### Validación independiente de D

**PASS** con la huella indicada. En una copia separada D reprodujo ambas series sin diferencias, los controles, los ejemplos y las 351 comprobaciones de conversión del original. La regeneración del bloqueo dejó el mismo contenido. Otras 10 141 consultas por modo con semilla 900301 dieron 2 123 éxitos y 8 018 rechazos idénticos a los de AetherUI. Incluyeron empates entre valores de `F64`, subnormales, aritmética, comentarios y NUL. El comparador detectó diez alteraciones adicionales y el consumidor rechazó las secciones incompletas.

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
