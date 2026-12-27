# Validación de Nexo.UI

## Etapa 8 · Coincidencias de selectores en el DOM

### Ejecución de C

[Plan aprobado por B](docs/etapas/08-coincidencias-plan.md), SHA-256 `457aef74339c37b82df38d59e7785471083104b820aacefabee0fd3d961f3c24`. El plan parte de Nexo.UI `3725740d3a13f432c257b3a6eea2add896b91a4f`. La copia de trabajo incorpora la norma de reporte de `a5dd506137584cfe61d1b5ef22a04f37b29d852e` y los archivos del borrador `f0d5ec54eea2a62f08ca2d7b0b50b1749dfd2fbe`. El bloqueo del consumidor solo cambió en la huella SHA-256 de `ui`, ahora `fda84fdd752bc027b1c3ac81ca990a29cbe6fe386dafc70ea5c91f81b8abdc87`.

Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y con `origin/main` tras actualizar el clon independiente. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0 y Python 3.12.14. Comandos desde la raíz de Nexo.UI.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
sha256sum docs/etapas/08-coincidencias-plan.md
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo fmt . --check
nexo check --costs
nexo check --trust
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --both
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

### Comprobaciones y resultados

El formateador comprobó 40 archivos Nexo. Pasaron `nexo check` en biblioteca y consumidor, `nexo lock --check` en el consumidor y las 12 pruebas internas. Las tres nuevas prueban los extremos de An+B hasta el máximo de `I64`, la frontera de `:has` y el uso de dos columnas para 512 niveles lógicos con alternativas laterales.

Se ejecutó el [consumidor común](tests/main.n) una vez por modo en cada serie. El script compartió la compilación de los adaptadores, las pruebas de los originales, los ejemplos y un solo ejecutable generado con `nexo build`. Cada serie conservó su entrada y su referencia. Se excluyen las cabeceras de sección en los recuentos. Ambos árboles originales terminaron sin cambios.

| Etapa | Habitual, run | Habitual, build | Ampliada, run | Ampliada, build | Diferencias por modo |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 · Geometría y cajas | 8 390 | 8 390 | 8 390 | 8 390 | 0 |
| 2 · Flex | 4 369 | 4 369 | 89 795 | 89 795 | 0 |
| 3 · Longitudes | 3 415 | 3 415 | 21 415 | 21 415 | 0 |
| 4 · Colores | 7 360 | 7 360 | 34 351 | 34 351 | 0 |
| 5 · DOM | 4 585 | 4 585 | 13 674 | 13 674 | 0 |
| 6 · HTML | 13 092 | 13 092 | 42 468 | 42 468 | 0 |
| 7 · Selectores | 88 784 | 88 784 | 264 430 | 264 430 | 0 |
| 8 · Coincidencias | 10 368 | 10 368 | 30 068 | 30 068 | 0 |
| Total | 140 363 | 140 363 | 504 591 | 504 591 | 0 |

Las etapas 2 a 7 conservaron, respectivamente, las semillas `72134`, `39173`, `48197`, `5052026`, `6062026` y `0x5E1EC707`. La serie habitual incluye 2 522 casos de HTML y 7 047 fuentes de selectores. La ampliada incluye 5 532 y 10 253 respectivamente.

El [catálogo de coincidencias](scripts/match_cases.py) parte de las 46 entradas de política HTML y los 26 nombres ordinarios de AetherUI, 37 expresiones de posiciones y el HTML y los 11 preámbulos de RegistrationView. El [adaptador de referencia](tests/match_reference.cpp) contrasta las dos sobrecargas de `selector_match` para el sujeto y cada visita, con contexto nuevo por consulta. El [consumidor](tests/matchcases.n) usa las cuatro funciones públicas y comprueba cada identidad antes de imprimirla. Cada fila de entrada da lugar a una fila de salida, a la que se suman los resultados de cada rama y, en las listas, una unión por consulta.

| Serie | Operaciones | Compilaciones incluidas | Consultas incluidas | Resultados de rama | Uniones | Filas |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Habitual | 7 622 | 2 087 | 2 248 | 2 652 | 94 | 10 368 |
| Ampliada | 19 522 | 5 287 | 5 448 | 8 152 | 2 394 | 30 068 |

En cada serie se comprobaron siete fallos de compilación y dos preámbulos válidos sin ramas. La semilla `827031` añadió 3 200 consultas distintas en 100 árboles con ediciones. De las consultas aleatorias, 1 222 acertaron sobre el sujeto y 1 978 dieron falso. En un ensayo temporal adicional con semilla `821034`, 80 árboles de 22 nodos de autor se sometieron a 1 154 separaciones y 725 inserciones o movimientos. Se probaron 3 200 listas de tres ramas con argumentos anidados desde tres pares de sujeto y raíz por lista. Las 9 600 consultas produjeron 59 026 filas idénticas a las de AetherUI por modo.

El [comparador](scripts/compare.py) rechazó 45 alteraciones independientes por serie. A las 37 anteriores se añadieron en la etapa 8 las de respuesta puntual, índice, cantidad e identidad de la fila 7, unión de la fila 10, orden y duplicado de la fila 23 y publicación de una lista vacía de la fila 38. [Otras 40 copias alteradas](scripts/match_negative.py) por serie probaron el rechazo de catálogos, operaciones, referencias, resultados y límites imposibles incluso al alterar simultáneamente las tres salidas. Se ensayaron por separado en ambos modos la ausencia o vaciado de la sección, truncamientos, falta de salto final, filas extra, desorden y cantidades excesivas. Otra prueba temporal alteró 27 campos de topología, compilación y resultados en cada modo por separado y en las tres salidas a la vez. Los 81 intentos fueron rechazados con diagnóstico de etapa 8.

El [script de verificación](scripts/check.sh) compiló una vez cada objeto del analizador y evaluador nativos, con aserciones activas y `-O1` para el evaluador y las dos pruebas de caché. Pasaron los originales anteriores, incluidas las 242 254 comprobaciones de selectores de la etapa 7. Los siete originales adicionales pasaron sin fallos.

| Prueba de AetherUI | Comprobaciones |
| --- | ---: |
| `test_selector_attribute_case` | 9 305 |
| `test_selector_attribute_values` | 68 906 |
| `test_selector_dom_boundary` | 50 |
| `test_selector_ancestor_ids` | 474 |
| `test_selector_adjacent_cache` | 1 742 141 |
| `test_selector_nth_cache` | 2 049 812 |
| `test_class_token_consumers`, 25 pares de configuraciones regionales | 14 501 |
| Total | 3 885 189 |

El [consumidor aislado](scripts/examples.py) comprobó por separado los ocho ejemplos del [README](README.md) y los ejecutó juntos en ambos modos sin AetherUI. El nuevo ejemplo imprimió `true 2 true`, con `menu` y `save` en ese orden. Se reprodujeron los rechazos de propiedad y privacidad, uno `NX-E0201` y tres `NX-E1308`.

### Costes, memoria y límites

Los [controles Nexo](tests/matchchecks.n) comprueban referencias ajenas, propietarios destruidos, traslado, reemplazo, ediciones y ramas y listas conservadas. En ambos modos de la serie ampliada, una cadena de 10 000 elementos `a` y un `b` final dio 10 000 resultados para `a:has(b)`, 9 999 para `a:has(a > b)` y ninguno para `a:has(.missing)`. Entre 10 000 hermanos alternados con texto y comentarios se verificaron los identificadores en orden antes y después de mover el primero al final. Se probaron además 10 000 tipos distintos, 10 000 niveles de cada función `:is`, `:not` y `:has`, 10 000 pasos y 10 000 ramas. Se combinaron 512 nodos con 512 niveles y se buscaron patrones repetitivos de 100 001 bytes sobre valores de 200 001, con y sin plegado ASCII.

`nexo check --costs` confirmó que `Nth`, `Identity`, `Accept`, `Follow`, `Has` y `Combine` no reservan. La construcción del plan, las filas del árbol, el mapa de primeras etiquetas cuando se necesita, las pilas explícitas, las columnas y la salida sí pueden reservar. Para `*=` con más de 16 bytes se prepara una tabla de prefijos KMP por operando, reutilizada en todas las filas. El informe `--trust` no encontró módulos de confianza ni bibliotecas de C en la biblioteca.

Cada enlace de la componente se visita un número constante de veces para preparar filas en preorden. El evaluador solo expande las ramas alcanzables. Una o dos pasadas por relación propagan la mayor profundidad de inicio. Una pasada inversa permite exigir en `:has` que ese inicio sea más profundo que el sujeto. Se evalúa primero el operando de mayor necesidad de columnas. Solo un empate exige otra columna, por lo que cada aumento requiere al menos el doble de hojas. Para `N` nodos, `S` pasos, términos y ramas, `L` bytes de patrones largos y `R` resultados, el trabajo estructural amortizado es `O(N × (S + 1) + L + R)` y el espacio con resultados es `O(S + L + N × (1 + log(S + 1)) + R)`. A ese trabajo se suman las consultas de atributos, el recorrido de bytes y el cálculo de hashes de las claves. Se supone coste esperado constante de las operaciones de mapa, aparte de sus claves.

La [incidencia Nexo #5](https://github.com/Hackerprod/Nexo/issues/5) limita el préstamo mutable simultáneo de dos posiciones de una misma lista. En [`Evaluate`](selector/evaluation.n) las columnas son `List<List<I64>>`. Se extrae la segunda con `Replace`, se combinan ambas y se devuelve por `move` a su posición. Durante la operación esa ranura queda vacía. Se conserva el almacenamiento de la columna y se evita copiar las filas. En la revisión de Nexo indicada se reprodujo `NX-E1105` con `Combine(edit columns[0], edit columns[1])` y se comprobó que la extracción temporal permite modificar ambas listas.

La medición del [consumidor completo](tests/main.n) abarca la ejecución y la E/S de cada serie. Se excluyen la generación de catálogos, la construcción del ejecutable y la comparación. Se usaron el reloj monotónico y el máximo residente del proceso hijo en Linux. Otras pruebas se ejecutaban en paralelo.

| Serie | Modo | Segundos | Pico residente en KiB |
| --- | --- | ---: | ---: |
| Habitual | run | 23,665 | 37 024 |
| Habitual | build | 0,219 | 8 448 |
| Ampliada | run | 82,467 | 59 516 |
| Ampliada | build | 0,919 | 26 632 |

Una medición aislada con un consumidor temporal de `nexo build` construyó la cadena anterior y compiló `a:has(a > b)` en 1,603 ms. Tras un calentamiento se midieron 21 llamadas a `FindAll` con `std.time.Ticks`, dejando la comprobación del orden de los 9 999 resultados fuera del intervalo. Mediana de 0,798 ms, mínimo de 0,736 y máximo de 1,145. El máximo residente del proceso completo fue de 10 240 KiB según `getrusage`. Son mediciones de este entorno, sin umbral de aceptación.

### Equivalencia de las tres invocaciones

La coordinación ejecutó `bash scripts/check.sh` y `bash scripts/check.sh --stress` por separado sobre los mismos 80 archivos. Antes de actualizar este registro, el SHA-256 del manifiesto de archivos en orden de ruta era `1639fa8524877754301ce5dbc356118b056bbfac70676f92598ed2654ccf3ae4` en ambas copias. Comparadas con `--both`, coincidieron todos los recuentos, los diagnósticos de los controles y las ocho huellas, emparejando siempre el mismo canal y serie. Las etapas numéricas iniciales admiten distintas representaciones textuales de una misma magnitud.

| Serie | Canal | SHA-256 |
| --- | --- | --- |
| Habitual | `input` | `226bb78599dad53762a3f374a50a4b7358697f2a306ac77450234fd7e0d2118e` |
| Habitual | `expected` | `8f6cee9c465d19f3c55f54c1e007b82135da176eba807ac93f1682a4bde2bc87` |
| Habitual | `run` | `d72aaeb96a22e7db55f9ca30eb223c039c793fb6c5fc0f39f11dd4ba1af33359` |
| Habitual | `build` | `d72aaeb96a22e7db55f9ca30eb223c039c793fb6c5fc0f39f11dd4ba1af33359` |
| Ampliada | `input` | `a003e1bdd790105f47463b4534575e482b602ec19aa2a5e59e334cf74c685c04` |
| Ampliada | `expected` | `ea5949c3174faa9299b4e8a298b966fdebd868f8be8a3b0e89fea8cc4bf7b1e0` |
| Ampliada | `run` | `d984e35ae45d62eaa0322660ab0dcbd38892827ee2e1ff194fba44e4dd505c0d` |
| Ampliada | `build` | `d984e35ae45d62eaa0322660ab0dcbd38892827ee2e1ff194fba44e4dd505c0d` |

### Validación independiente de D

**PASS** sobre los 80 archivos de la revisión `932e3e1b410bcf617938bd0360968081fdc1aa512bca05cdf9565d51c3191331` (SHA-256 del manifiesto ordenado antes de añadir este dictamen). D repitió `bash scripts/check.sh --both` y verificó las 140 363 y 504 591 filas por modo sin diferencias. Los diagnósticos, recuentos y ocho huellas coinciden con las ejecuciones independientes. En un ensayo adicional de D con semilla `17290008`, las 4 316 consultas produjeron 33 613 filas idénticas, con 1 915 aciertos puntuales. El comparador rechazó 150 alteraciones más. D reprodujo la limitación [#5](https://github.com/Hackerprod/Nexo/issues/5) y comprobó la solución con `Replace` y `move`.

Como comprobación adicional, un consumidor aislado recorrió 357 documentos, incluidas 347 entradas HTML del repositorio y el ejemplo de registro. Contrastó los resultados de 41 334 ramas compiladas con `selector_match` del original, con 5 032 060 pares de elemento y rama y 326 881 aciertos. Se ensayaron también cambios de estado, atributos, separaciones y reinserciones, hermanos, posiciones y anclajes de `:has`. Hubo coincidencia exacta en ejecución directa y compilada.

La misma comprobación y el consumidor común de la serie ampliada pasaron también al compilar con GCC, AddressSanitizer, detección de fugas y UndefinedBehaviorSanitizer. El consumidor común reprodujo las 504 591 filas y la huella de salida de la tabla. Estos controles externos complementan las pruebas versionadas.

## Etapa 7 · Compilación de selectores CSS

### Ejecución de C

[Plan aprobado por B](docs/etapas/07-selectores-plan.md), SHA-256 `ee30ccd13366a78300b6f6c998322917c3bfc41e9b2806e2485457c034c7bb17`. Base de Nexo.UI `53c120c282c03081af2c412bab5a43305e1f948a`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y la referencia `origin/main` del clon independiente. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0 y Python 3.12.14.

El SHA-256 de `ui` probado en el bloqueo del consumidor es `478297249463b617c39d6e6742f44b4c9240617f80a1c9f21b7b58c4a2dbf59f`. Solo cambió esa huella en `tests/nexo.lock`. El formateador reunió en una línea cada llamada a `Insets` de `Resolve` y `Border` en `box.n`. Se conservaron los argumentos y su orden. La consulta de `NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh` confirmó la coincidencia a las 19:12:58 UTC del 27 de diciembre de 2026 en el clon de seguimiento. Comprobaciones desde la raíz de Nexo.UI.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
git -C ../Nexo-seguimiento rev-parse origin/main
sha256sum docs/etapas/07-selectores-plan.md
nexo fmt box.n
nexo fmt . --check
(cd tests && nexo lock)
git diff -- box.n tests/nexo.lock
nexo check --costs
nexo check --trust
(cd tests && nexo check --costs --filter selectorchecks.Walk)
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

En las dos series pasaron el formato de los 34 archivos Nexo, `nexo check` en la biblioteca y el consumidor, `nexo lock --check` en el consumidor y las nueve pruebas de `nexo test`. A las seis anteriores se suman `selector.tokens.TestSelectorTokens`, `selector.parser.TestSelectorRollback` y `selector.parser.TestSelectorRecovery`. Los dos árboles originales terminaron sin cambios.

Cada serie genera un catálogo por etapa, ejecuta una vez el [consumidor común](tests/main.n) con `nexo run --no-hot`, compila una vez con `nexo build` y ejecuta el binario. Se compara cada salida con la misma referencia nativa. Las cifras excluyen las cabeceras de sección. La serie ampliada contiene la habitual.

| Etapa | Habitual, run | Habitual, build | Ampliada, run | Ampliada, build | Diferencias por modo |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 · Geometría y cajas | 8 390 | 8 390 | 8 390 | 8 390 | 0 |
| 2 · Flex | 4 369 | 4 369 | 89 795 | 89 795 | 0 |
| 3 · Longitudes | 3 415 | 3 415 | 21 415 | 21 415 | 0 |
| 4 · Colores | 7 360 | 7 360 | 34 351 | 34 351 | 0 |
| 5 · DOM | 4 585 | 4 585 | 13 674 | 13 674 | 0 |
| 6 · HTML | 13 092 | 13 092 | 42 468 | 42 468 | 0 |
| 7 · Selectores | 88 784 | 88 784 | 264 430 | 264 430 | 0 |
| Total | 129 995 | 129 995 | 474 523 | 474 523 | 0 |

Se conservaron los 2 522 y 5 532 casos de HTML y las semillas `72134`, `39173`, `48197`, `5052026` y `6062026` de las etapas 2 a 6. El [catálogo de selectores](scripts/selector_cases.py) incluye las cinco tablas de pseudos y los 46 atributos extraídos de AetherUI, los 11 preámbulos de RegistrationView con sus blancos finales, los 128 bytes ASCII en diez posiciones y las fronteras de 32 niveles y 65 536 bytes. La semilla `0x5E1EC707` genera 3 200 fuentes distintas entre sí de hasta 1 024 bytes. Otras seis entradas amplían los comentarios a 200 000 bytes y 10 000 comentarios consecutivos, y las magnitudes a 100 000 dígitos de ceros iniciales o de desbordamiento.

| Serie | Fuentes | Éxitos de Compile | Éxitos de CompileList | Éxitos de CompilePrelude | Éxitos del perfil |
| --- | ---: | ---: | ---: | ---: | ---: |
| Habitual | 7 047 | 3 256 | 4 168 | 3 914 | 2 400 |
| Ampliada | 10 253 | 3 352 | 6 988 | 5 682 | 3 934 |

El [adaptador C++](tests/selector_reference.cpp) llama a las cinco entradas nativas y comprueba con un centinela la publicación y el reinicio del diagnóstico. El [consumidor Nexo](tests/selectorcases.n) lee exclusivamente la API pública. Ambos contrastan el predicado del perfil con la compilación estricta y comprueban la universalidad del anclaje y el orden de especificidad entre ramas consecutivas. Hubo 257 preámbulos válidos sin ramas en cada serie. La ampliada produjo 41 012 cabeceras de operación, 65 886 filas de selector, 81 602 de paso, 29 093 de atributo y 46 837 de pseudo.

El [comparador](scripts/compare.py) rechazó los 26 cambios previos y otros 11 en copias independientes de filas de la misma pasada. En las filas 144 a 149 de `control-tree` detectó cambios de éxito, descarte, especificidad, dependencias, anclaje, relación, orden de IDs, modo del atributo, coeficiente An+B y presencia de un argumento vacío. En la fila 162 de `control-scroll` detectó el cambio de calificador. En una prueba temporal se rechazaron también ocho catálogos incorrectos y doce alteraciones de la estructura aplicadas por separado a cada modo y a las tres salidas a la vez, 44 rechazos adicionales. Un ensayo temporal de combinaciones léxicas y contextos con semilla `707117` añadió 31 136 fuentes distintas y 193 514 filas idénticas entre el ejecutable y C++.

Cada serie comparte un objeto de `selector_parser.cpp` entre el adaptador y los diez originales. Se reutilizan los objetos de CSS, color y ABI de las etapas previas. Los originales previos y los diez de la tabla finalizaron correctamente con las aserciones activas. H5 también ejercita medios y fallos de reserva del original.

| Prueba original | Comprobaciones |
| --- | ---: |
| `test_has_strict_list_parser` | 7 949 |
| `test_has_pseudo_element_parser` | 199 273 |
| `test_pseudo_name_parser`, modo completo | 13 896 |
| `test_selector_comments_parser` | 10 915 |
| `test_selector_escape_parser` | 337 |
| `test_selector_identifier_start_parser` | 2 670 |
| `test_selector_multiple_ids_parser` | 559 |
| `test_forgiving_empty_list_parser` | 5 645 |
| `test_selector_list_rule` | 962 |
| `h5_core_tests` | 48 |
| Total | 242 254 |

Los [controles propios de Nexo](tests/selectorchecks.n) verifican índices, transferencias, textos y referencias que sobreviven al origen, cambios con `PrepareUnique`, compilaciones intercaladas y los dos ejemplos de metadatos del plan. En ambos modos ampliados se recorrieron 10 000 niveles de `:is` y de `:has`, además de validar relativos profundos, el fallo interior de `:not`, cierres incompatibles, 10 000 pasos, 10 000 ramas, 10 000 IDs y la recuperación tras descartar una rama grande. Se conservaron 32 fuentes de más de 24 bytes seguidas de NUL y sufijos independientes de 1 MiB. En otra ejecución aislada, un binario que conservó 192 prefijos de 29 bytes y 96 resultados tras descartar ramas de 10 000 selectores alcanzó 10 592 KiB de memoria residente máxima según `getrusage` en Linux. Es una observación de ese proceso, sin garantía de recuperación ante agotamiento de memoria.

El trabajo amortizado y el espacio son lineales en la entrada efectiva y los datos construidos. Se delimita el prefijo antes de reservar. Una pasada enlaza aperturas, cierres y comas. La lectura semántica salta directamente al fin de cada función y entra en sus intervalos mediante marcos explícitos. Cada parte relativa de `:has` se inicia en su intervalo. Los cuerpos de An+B admiten un número constante de pasadas y carecen de subanálisis lógico. Cada paso se invierte una vez en su lista. Cada registro se confirma o se retira hasta la marca, incluyendo los argumentos ya cerrados. Si se retiraron filas, una compactación al publicar evita retener la capacidad sobrante de las tablas. La última referencia libera listas de profundidad fija sin seguir los índices lógicos.

El informe de costes confirmó las 17 consultas públicas y el recorrido `selectorchecks.Walk` sin reservas. El constructor puede reservar para índices, marcos, tablas, búferes y valores compartidos. El informe de confianza de la biblioteca no encontró módulos de confianza ni bibliotecas de C. Los siete ejemplos de [README.md](README.md) pasaron individualmente y se ejecutaron juntos en ambos modos con una copia del paquete sin AetherUI. La nueva salida fue `true 1 save 1 1 2`. El consumidor aislado recibió un rechazo `NX-E0201` y tres `NX-E1308`, incluido el intento de construir un selector desde fuera del módulo.

### Validación independiente de D

**PASS** para la biblioteca `478297249463b617c39d6e6742f44b4c9240617f80a1c9f21b7b58c4a2dbf59f`. D repitió las dos series con 129 995 y 474 523 filas idénticas por modo. Pasaron nueve pruebas Nexo, 242 254 comprobaciones de los diez originales, 37 controles negativos y los siete ejemplos con sus cuatro rechazos. La verificación de costes confirmó las 17 consultas y el recorrido sin reservas. Los 34 archivos Nexo pasaron el formato. D comparó `box.n` byte por byte con el resultado de formatear la base y reprodujo el bloqueo en una copia.

Con semilla `7072026`, D obtuvo 957 132 filas idénticas en C++, ejecución directa y compilada para otras 50 000 fuentes. El comparador rechazó 96 alteraciones adicionales. Se probaron 50 000 niveles de `:has` con dos ramas por nivel y 128 compilaciones retenidas tras recortar sufijos de 1 MiB y descartar ramas de 20 001 selectores. El ensayo de memoria virtual de 64 MiB usó una pila de 512 KiB y `MALLOC_ARENA_MAX=1`. Las cargas también pasaron con el entorno normal de Nexo sin ese límite.

Otra comparación, con lectura completa del árbol, cubrió 168 342 consultas y 445 214 filas sin diferencias en ambos modos ni avisos de ASan o UBSan. Un consumidor recorrió 150 000 niveles combinados y compiló 50 001 pasos y 50 001 ramas. Nexo reserva por defecto 256 MiB de pila virtual para su hilo. Para comprobar el tamaño efectivo se repitieron en ejecutables temporales los ensayos de profundidad de las etapas 5, 6 y 7 limitando la pila de ese hilo a 512 KiB mediante el enlazador. Las tres cargas pasaron sin cambios en la biblioteca.

## Etapa 6 · Análisis de HTML y reemplazo del documento

### Ejecución de C

[Plan aprobado por B](docs/etapas/06-html-plan.md), SHA-256 `5841c0af63fd4247c13edfb75779e82b0a42434df5f20b91b7eb644afb3f38f1`. Base de Nexo.UI `a7a967b24b1cea4b3f713a255883bf72c9ee9404`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y con `origin/main` del clon independiente de seguimiento. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0, Python 3.12.14.

La actualización del bloqueo del consumidor cambió únicamente la huella de `ui`. El SHA-256 probado de la biblioteca es `85cb6f8064abcdcb5b7669639fd67892ca3f911713c5912c0595b3139b41240b`. La consulta de `NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh` se gestionó por separado y se comprobó la referencia del clon de seguimiento. Los comandos de validación parten de la raíz.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
git -C ../Nexo-seguimiento rev-parse origin/main
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo check
nexo test
(cd tests && nexo lock --check && nexo check)
nexo check --costs
nexo check --trust
nexo fmt ui.n css.n css/*.n dom.n dom/*.n dom/html/*.n tests/{main,flexcases,lengthcases,codec,colorcases,domcases,domchecks,htmlcases,htmlchecks}.n --check
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

El [consumidor](tests/main.n) se ejecuta con `nexo run --no-hot` y se compila una sola vez con `nexo build` por serie. El [comparador](scripts/compare.py) lee la referencia una vez y contrasta por separado cada salida con ella. Las filas excluyen las cabeceras de sección. En HTML cada caso aporta una fila de consultas y una por nodo, incluida la raíz. La serie ampliada incluye toda la habitual.

| Etapa | Serie | Filas directas | Filas compiladas | Diferencias por modo |
| --- | --- | ---: | ---: | ---: |
| 1 · Geometría y cajas | Ambas | 8 390 | 8 390 | 0 |
| 2 · Flex | Habitual | 4 369 | 4 369 | 0 |
| 2 · Flex | Ampliada | 89 795 | 89 795 | 0 |
| 3 · Longitudes | Habitual | 3 415 | 3 415 | 0 |
| 3 · Longitudes | Ampliada | 21 415 | 21 415 | 0 |
| 4 · Colores | Habitual | 7 360 | 7 360 | 0 |
| 4 · Colores | Ampliada | 34 351 | 34 351 | 0 |
| 5 · DOM | Habitual | 4 585 | 4 585 | 0 |
| 5 · DOM | Ampliada | 13 674 | 13 674 | 0 |
| 6 · HTML | Habitual, 2 522 casos | 13 092 | 13 092 | 0 |
| 6 · HTML | Ampliada, 5 532 casos | 42 468 | 42 468 | 0 |
| Total | Habitual | 41 211 | 41 211 | 0 |
| Total | Ampliada | 210 093 | 210 093 | 0 |

El [catálogo HTML](scripts/html_cases.py) habitual incluye 2 490 análisis en documentos nuevos, 10 reemplazos y 22 operaciones de creación o edición manual. Recorre los 251 nombres extraídos de la cabecera C++, las referencias numéricas, los límites ASCII y las entradas incompletas en cada modo. Incorpora los dos formularios de acceso, la vista de registro y el panel de AetherUI sin modificar sus bytes. Se verificó por separado la correspondencia exacta de las 251 entradas y las 32 sustituciones C1 con la cabecera original. Se compararon los textos y atributos de esos archivos, incluidos estilos, expresiones y eventos, sin ejecutar código de plantilla, cascada ni distribución.

Con semilla `6062026`, la serie ampliada aporta 3 000 fuentes aleatorias distintas hasta el primer NUL, en grupos de un análisis y cuatro reemplazos. Los otros diez casos adicionales son la página completa de validación de Flexbox, cuatro referencias con al menos 100 000 dígitos, un comentario largo y 4 096 falsos cierres en cada uno de los cuatro modos de texto especial. Se conservaron las semillas `72134`, `39173`, `48197` y `5052026` de Flex, longitudes, colores y DOM. Durante el ajuste del catálogo el control de recuentos rechazó la serie preliminar de 42 034 filas al exigir ya 42 468. Las cifras de la tabla corresponden a las dos ejecuciones completas posteriores con el catálogo definitivo.

El [adaptador HTML](tests/html_reference.cpp) usa directamente la API de AetherUI y comparte los cinco objetos nativos con el adaptador de DOM y los originales. Pasaron las pruebas previas y las nueve pruebas nuevas sin cambios.

| Original en `native/tests` | Comprobaciones | Fallos |
| --- | ---: | ---: |
| `test_html_comments.cpp` | 258 881 | 0 |
| `test_html_end_tag_suffix.cpp` | 494 455 | 0 |
| `test_html_numeric_references.cpp` | 595 164 | 0 |
| `test_html_pre_leading_lf.cpp` | 11 120 | 0 |
| `test_html_raw_text.cpp` | 262 536 | 0 |
| `test_html_rcdata.cpp` | 2 765 404 | 0 |
| `test_html_source_newlines.cpp` | 22 406 | 0 |
| `test_html_start_tag_eof.cpp` | 111 771 | 0 |
| `test_html_tag_names.cpp` | 1 017 | 0 |
| Total | 4 522 754 | 0 |

Una ejecución adicional del adaptador y las cinco unidades originales con `-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer`, `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` y `UBSAN_OPTIONS=halt_on_error=1` reprodujo las 42 468 filas sin diagnósticos.

Las [pruebas de Nexo](tests/htmlchecks.n) comprobaron en ambos modos la transferencia, la invalidez de identificadores de la raíz, hijos y ramas separadas tras reemplazar, la conservación de las cadenas y los 32 bits de estado de la raíz. Se probó también un sufijo de más de 1 MiB tras NUL. En la serie ampliada se probaron más de 1 MiB de texto con y sin CR, profundidad de 10 000 elementos con otros 10 000 cierres ajenos y el cierre de todos los niveles, 10 001 hijos directos y 4 097 atributos con duplicados y un primer nombre de 40 960 bytes. Bajo un ancestro de nombre de 100 000 bytes se reconocieron 10 000 pares `<y></y>` y el cierre en mayúsculas. Quedaron dos hijos directos de la raíz, con número de estilo 10 002 para `z`. Las cargas gigantes se verifican en memoria sin pasar los árboles profundos por las consultas recursivas nativas.

`nexo test` detectó y superó las tres pruebas previas y `dom.html.TestKeyCollision`, `dom.html.entities.TestReferenceBounds` y `dom.html.tokens.TestTokenLimits`. El formato pasó en 21 archivos. La revisión de costes confirmó `no_alloc` en `Key.Hash`, la búsqueda de referencias y las rutinas de avance léxico. El hash se calcula al leer el nombre y se conserva en los dos mapas. `Rebuild` consulta el campo guardado y la igualdad comprueba el nombre completo incluso con colisiones. Cada marco de la pila entra y sale como máximo una vez. Con dispersión ordinaria el coste esperado es lineal en bytes y nodos más la ordenación de atributos. Con k nombres distintos de B bytes por apertura, la mezcla admite O(k log(k + 1)) comparaciones y O(B log(k + 1)) bytes examinados. El espacio es lineal. El informe estático señala las reservas de construcción del documento, del texto y de las colecciones. La tabla de nombres se calcula en compilación. `--trust` enumeró 15 operaciones internas de memoria de la biblioteca estándar, sin módulos de confianza ni bibliotecas C.

Se rechazaron 26 controles negativos de filas independientes, los 17 previos y 9 cambios de HTML que alteran versión, consulta de ID, orden de hijos, atributo ganador, número de estilo, padre, texto decodificado, comentario y texto literal. Una comprobación temporal adicional rechazó 76 variantes de catálogo o salida con filas inválidas, ausentes, repetidas, sobrantes, desordenadas o incoherentes. El consumidor rechazó once entradas inválidas en cada modo y aceptó el control válido.

Los [seis ejemplos](scripts/examples.py) pasaron `nexo check` individualmente desde una copia con el manifiesto y los módulos de producción, sin AetherUI. En ejecución conjunta, cada bloque con su propio `Main`, las seis salidas exactas en ambos modos fueron `20.0 8.0 160.0 64.0`, `0..<2 110.0 80.0`, `192.0`, `1.0 0.25 1.0 0.0`, `Guardar true false` y `Café & té 2 false`. Se mantuvieron los rechazos `NX-E0201` al copiar un documento y `NX-E1308` al fabricar un nodo o acceder a `dom.html.Fill`. Ambos árboles originales terminaron sin cambios.

### Validación independiente de D

**PASS** para la biblioteca `85cb6f8064abcdcb5b7669639fd67892ca3f911713c5912c0595b3139b41240b`. D confirmó las 41 211 y 210 093 filas por modo sin diferencias. Pasaron las seis pruebas internas, 4 522 754 comprobaciones de los nueve originales HTML por serie, 26 controles negativos, seis ejemplos y los rechazos de compilación previstos.

D añadió 13 137 operaciones con semilla `13062026`, que dieron 70 733 filas idénticas por modo. La referencia C++ y el consumidor Nexo compilado pasaron con ASan y UBSan en esta serie y en la ampliada. Otro consumidor realizó 2 048 reemplazos consecutivos. El comparador rechazó 207 alteraciones y el lector rechazó 16 entradas inválidas por modo.

En una comparación adicional entraron 95 191 fuentes, incluidas las 347 páginas HTML de AetherUI, referencias de caracteres, fragmentos de pruebas y combinaciones de cierres y comentarios. Los 582 972 nodos, incluidos los documentos, coincidieron con la biblioteca original en ambos modos. Se probaron también 4 096 reemplazos, 100 000 niveles con cierres ajenos, hasta 320 000 pares de etiquetas bajo un nombre largo y un sufijo de 16 MiB tras NUL. La lectura se detiene en NUL incluso al detectar retornos de carro. El consumidor que conecta atributos del DOM con medidas, colores y Flex pasó 4 002 comprobaciones desde HTML.

Los 21 archivos previstos pasaron el formato. Al extender la comprobación a los 24 archivos Nexo, D reprodujo en `box.n` un aviso de formato que ya existía en la base `a7a967b2`. El archivo permaneció intacto en esta etapa.

## Etapa 5 · Árbol DOM, documento, nodos y elementos

### Ejecución de C

[Plan aprobado por B](docs/etapas/05-dom-plan.md), SHA-256 `5cd0283a6b58884adcc4aefdb2639d356e27c261be4632dc66d8d639d82a72a7`. Base de Nexo.UI `67527509793dd39f1620c929ea72796869f934db`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y con `origin/main` del clon de seguimiento. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0 y Python 3.12.14.

Comandos desde la raíz. El consumidor conserva su dependencia local. En `tests/nexo.lock` cambió solo la huella de `ui` a `sha256:35a1ce0481182ac6b6edc58f60ace520f5763c2cc6b7514de2b87306d671873d`.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo check
(cd tests && nexo check && nexo lock --check)
nexo test
nexo check --costs
nexo check --trust
nexo fmt ui.n css.n css/*.n dom.n dom/*.n tests/{main,flexcases,lengthcases,codec,colorcases,domcases,domchecks}.n --check
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

Cada columna compara las filas de ese modo con los originales C++20, sin contar cabeceras. La serie ampliada incluye la habitual.

| Etapa | Serie | Filas de `nexo run --no-hot` | Filas del ejecutable de `nexo build` | Diferencias por modo |
| --- | --- | ---: | ---: | ---: |
| 1 · Geometría y cajas | Ambas | 8 390 | 8 390 | 0 |
| 2 · Flex | Habitual | 4 369 | 4 369 | 0 |
| 2 · Flex | Ampliada | 89 795 | 89 795 | 0 |
| 3 · Longitudes | Habitual | 3 415 | 3 415 | 0 |
| 3 · Longitudes | Ampliada | 21 415 | 21 415 | 0 |
| 4 · Colores | Habitual | 7 360 | 7 360 | 0 |
| 4 · Colores | Ampliada | 34 351 | 34 351 | 0 |
| 5 · DOM | Habitual | 4 585 | 4 585 | 0 |
| 5 · DOM | Ampliada | 13 674 | 13 674 | 0 |

El [catálogo DOM](scripts/dom_cases.py) incluye 29 documentos habituales y 258 comprobaciones del documento junto con las de sus nodos, incluidos los separados. La serie ampliada añade cuatro bosques de 24 nodos más la raíz. Con semilla 5052026 se ejecutan 1 300 pasos por bosque y una comprobación completa inicial y cada 50 pasos. Los 5 200 pasos aleatorios más la preparación y las comprobaciones añaden 9 089 filas. Las semillas anteriores son 72134 para Flex, 39173 para longitudes y 48197 para colores.

El [adaptador C++](tests/dom_reference.cpp) comparó primero un documento manual mixto con el resultado del analizador HTML de AetherUI. Coincidieron tipo, texto, etiqueta, orden y número de estilo de cada nodo. La versión manual fue 0 y la del análisis fue 1. Se reutilizaron los mismos cinco objetos de AetherUI en el adaptador y las cuatro pruebas originales de DOM, sin cambios.

| Prueba de AetherUI | Resultado |
| --- | --- |
| `test_dom_mutation_boundary.cpp` | Superada |
| `test_dom_id_order.cpp` | 125 comprobaciones, 0 fallos |
| `test_html_attribute_case.cpp` | 2 055 comprobaciones, 0 fallos |
| `test_html_space_tokens.cpp` | 658 736 comprobaciones, 0 fallos |

También pasaron las pruebas originales de las etapas anteriores. Una ejecución adicional del adaptador con los cinco originales compilados con `-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer`, `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` y `UBSAN_OPTIONS=halt_on_error=1` dio las mismas 13 674 filas, sin diagnósticos.

En ambos modos, las [pruebas propias](tests/domchecks.n) cubrieron claves de mapa, nodos de otros documentos y de un documento ya liberado, transferencia con `move`, cadenas conservadas, errores específicos, índices fuera de `int32_t` y límites de `I64`. También construyeron, consultaron, reordenaron y soltaron una cadena de 10 000 nodos y una raíz con 10 000 hijos. `nexo test` detectó y superó `dom.TestOwnerAndBounds`, `dom.TestNonreciprocalRemove` y `css.tokens.TestBoundedNumber`. El análisis de costes confirmó que las 26 consultas del módulo, `RemoveChild` y `SetState` no reservan memoria. El informe de confianza no encontró módulos de confianza ni bibliotecas C, y enumeró 14 operaciones internas de memoria de la biblioteca estándar.

El [comparador](scripts/compare.py) validó completas las dos salidas por serie y rechazó 17 alteraciones en copias independientes de filas de la salida directa. A los once controles previos se añadieron el orden de los hijos (fila 281), el ganador de ID (282), el rechazo de ciclo (652), la ausencia frente al valor vacío (3 124), un byte de atributo (3 131) y la máscara de estado (4 574). Cada rechazo identificó etapa, modo, caso, fila y ambos resultados.

En una comprobación temporal se probaron 27 salidas DOM mal formadas, primero alterando solo la de Nexo y luego ambas salidas. Se rechazaron las 54 comparaciones y otras 17 entradas de catálogo mal formadas. Una serie adicional con semilla 6543210 generó 500 pares de nombres y valores con mayúsculas, acentos, caracteres suplementarios, NUL y separadores blancos. Sus 4 504 filas coincidieron en ambos modos con el adaptador instrumentado.

Los cinco ejemplos del README pasaron en los dos modos con una copia aislada del paquete. El nuevo imprimió `Guardar true false`. En el mismo consumidor, copiar el documento produjo `NX-E0201` y construir un nodo por sus campos privados produjo `NX-E1308`. Las comprobaciones de biblioteca, consumidor, formato y bloqueo terminaron sin errores. Los dos comandos de estado de los originales terminaron sin salida.

### Validación independiente de D

**PASS** en la revisión de la biblioteca `35a1ce0481182ac6b6edc58f60ace520f5763c2cc6b7514de2b87306d671873d`. D repitió las dos series por separado. Las 28 119 y 167 625 filas por modo coincidieron con AetherUI. Pasaron los cuatro originales de DOM, los 17 controles negativos, los cinco ejemplos, los dos rechazos de compilación y las comprobaciones de formato, costes, confianza y pruebas internas.

D comprobó también 10 661 filas con la semilla `11052291`. Las 24 335 filas de DOM de esta prueba y la ampliada pasaron con ASan y UBSan tanto en el adaptador como en el C emitido por Nexo. El comparador rechazó 76 comparaciones alteradas y 17 entradas inválidas. D verificó 4 096 referencias de documentos liberados, la edición de una copia de cadena compartida y una rama de 25 002 nodos con 512 KiB de pila en el ejecutable.

Un consumidor adicional reprodujo 15 021 ediciones frente a la biblioteca original y obtuvo las mismas 20 171 filas en ambos modos. También recorrió una cadena de 100 000 nodos junto con 50 000 hermanos. Otro ejemplo leyó medidas y colores desde atributos, calculó las cajas y el eje principal Flex y repitió los cálculos tras mover un elemento. Pasaron 4 002 comprobaciones por modo para 2 001 anchos de ventana. El consumidor conectó los valores manualmente, sin cascada CSS.

## Etapa 4 · Colores CSS y `currentColor`

### Ejecución de C

[Plan aprobado por B](docs/etapas/04-color-plan.md). Base de Nexo.UI `9933b5fd21b4d97c1be7d44b8949f88ece8af3ca`. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, coincidente con `nexo.rev` y `origin/main` del clon de seguimiento tras actualizarlo. Linux 6.18.64 x86-64, glibc 2.41, GCC y G++ 14.2.0 y Python 3.12.14.

Comandos desde la raíz. En `tests/nexo.lock` cambió solo la huella de `ui`. SHA-256 probado `9b9c151691c97fb360261cd228eb928cf490494bd462d48c6ba82cddbe06289b`.

```bash
export PATH=/workspace/scratch/target/release:$PATH
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo test
nexo check --costs
nexo check --trust
nexo fmt ui.n css.n css/*.n tests/{main,flexcases,lengthcases,codec,colorcases}.n --check
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --stress
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

Cada modo se comparó por separado con los originales C++20. Los recuentos excluyen cabeceras y la serie ampliada incluye la habitual.

| Etapa | Serie | Filas de `nexo run --no-hot` | Filas del ejecutable de `nexo build` | Diferencias por modo |
| --- | --- | ---: | ---: | ---: |
| 1 · Geometría y cajas | Ambas | 8 390 | 8 390 | 0 |
| 2 · Flex | Habitual | 4 369 | 4 369 | 0 |
| 2 · Flex | Ampliada | 89 795 | 89 795 | 0 |
| 3 · Longitudes | Habitual | 3 415 | 3 415 | 0 |
| 3 · Longitudes | Ampliada | 21 415 | 21 415 | 0 |
| 4 · Colores | Habitual | 7 360 | 7 360 | 0 |
| 4 · Colores | Ampliada | 34 351 | 34 351 | 0 |

El [catálogo de color](scripts/color_cases.py) recorre los 256 valores de cada canal por separado, con 1 024 construcciones desde bytes. Las tres entradas recibieron los mismos 2 112 textos habituales y 11 109 en la serie ampliada. La serie habitual dio 3 547 éxitos y 3 813 rechazos. La ampliada dio 17 727 éxitos y 16 624 rechazos. Con semilla 48197 se añadieron 2 400 funciones válidas, 2 400 mutaciones, 400 grupos de empates y vecinos decimales y 1 800 tonos. Las otras semillas de `--stress` fueron 72134 para Flex y 39173 para longitudes.

El [adaptador](tests/color_reference.cpp) comprueba la puesta a cero al fallar la API pública y la conservación de la salida al fallar la estricta. Consulta `bi_try_color` y `resolve_symbolic_colors` en las fuentes de estilo. El [consumidor](tests/colorcases.n) resolvió cada valor de estilo válido con los contextos `#12345680` y `#fe437600`. Comparó los canales concretos y los dos resultados por sus bits, incluido el signo de cero. El alfa de `rgba(10,20,30,0.5000000298023224)` dio `0x3f000001` y el empate `0.5000000298023223876953125` dio `0x3f000000`.

Se ejecutaron sin cambios `test_flex_resolver.cpp` y `test_css_calc_trivia.cpp`. Los objetos originales de `color_rgba.cpp` y `css_variable_tokens.cpp` se compilaron una vez por serie para el adaptador y las cuatro pruebas siguientes.

| Prueba original | Comprobaciones | Fallos |
| --- | ---: | ---: |
| `test_css_numeric_conversion.cpp` | 351 | 0 |
| `test_named_colors.cpp` | 3 326 | 0 |
| `test_rgb_tokens.cpp` | 497 | 0 |
| `test_color_modern.cpp` | 299 | 0 |

El comparador rechazó las once alteraciones en copias independientes de la salida directa, con etapa, modo, caso, fila y ambos resultados. Se conservaron los seis controles anteriores de signo de cero, congelación, objetivo, unidad, original y coeficiente. Los cinco nuevos se detallan a continuación.

| Fila de color | Caso | Cambio rechazado |
| ---: | --- | --- |
| 3 770 | `symbol-rgba` | Fallo por éxito |
| 3 772 | `symbol-color` | Símbolo por concreto |
| 3 776 | `zero-alpha-rgba` | Verde de cero al menor subnormal positivo |
| 6 348 | `round-alpha-strict` | Último bit del alfa de 1 a 0 |
| 3 775 | `same-context-color` | Alfa de la segunda resolución de un concreto a cero |

Fuera del catálogo, otras 20 700 consultas por modo con semilla 802741 dieron 8 006 éxitos y 12 694 rechazos idénticos a C++. Incluyeron tokens contiguos, decimales largos, tonos y comentarios exteriores. Ambos modos rechazaron cinco entradas incompletas al retirar por separado cada una de las tres secciones de datos o una de las dos marcas. También se comprobó el rechazo de cinco canales inválidos aun cuando fueran iguales en ambos archivos de salida, con valores 2, −1, infinito, NaN y el menor subnormal positivo de `F64`.

Pasaron `nexo check` en biblioteca y consumidor, `nexo lock --check` en el consumidor y la revisión de formato de los 12 archivos Nexo. El análisis de costes comprobó que `RgbaFromBytes`, `ResolveColor`, la consulta de nombres y el cálculo de HSL no reservan memoria. La conversión decimal puede reservar. El informe de confianza de la biblioteca no detectó módulos de confianza ni bibliotecas de C. Los cuatro ejemplos del README dieron `20.0 8.0 160.0 64.0`, `0..<2 110.0 80.0`, `192.0` y `1.0 0.25 1.0 0.0` en los dos modos con una copia aislada del paquete. Ambos comandos de estado de los originales terminaron sin salida.

### Corrección tras la revisión de D

D encontró un caso de espacio auxiliar sin acotar. Si el punto de una fracción caía en el byte 127 de una función estricta, `text.NumberAt` podía leer y copiar las cifras posteriores al límite. El [lector](css/tokens.n) ahora entrega a la conversión solo las cifras delimitadas si la lectura podría prolongarse, incluidos el punto y el exponente. La nueva prueba `css.tokens.TestBoundedNumber` fallaba con `1.5` al acotar la lectura a los dos primeros bytes. Tras la corrección pasó con las cinco terminaciones probadas. El consumidor también rechaza en ambos modos la entrada grande de D con el punto antes, justo en el límite y después.

Para medir el caso en Linux se construyó una vez por proceso la cadena de `StrictLimit` en [tests/colorcases.n](tests/colorcases.n), con 1 048 576 ceros tras el empate de `F64`. Se llamó a `ParseLegacyRgbaStrict` tres veces sobre la misma cadena en un consumidor aislado. Con `MALLOC_MMAP_THRESHOLD_=131072 strace -f -e trace=mmap nexo run --no-hot` se contaron las llamadas `mmap(NULL, 1052672`. Para 119, 120 y 121 espacios tras `rgba(` se observaron 2, 5 y 2 llamadas antes del cambio y 2, 2 y 2 después. La prueba de Nexo del lector se ejecuta en cada serie sin necesitar `strace`.

### Validación independiente de D

**PASS** sobre la huella corregida `9b9c151691c97fb360261cd228eb928cf490494bd462d48c6ba82cddbe06289b`. D reprodujo la regresión de memoria antes y después del cambio y confirmó los resultados de ambas series, los once controles negativos y los cuatro ejemplos. Otros dos barridos con semillas 412062 y 412063 sumaron 68 637 consultas por modo, sin diferencias con la referencia. Incluyeron tonos de la forma 360 × 2^k y sus vecinos, porcentajes próximos a empates y tokens contiguos.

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
