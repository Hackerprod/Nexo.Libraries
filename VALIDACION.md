# Validación de Nexo.UI

## Etapa 10 · Propiedades personalizadas y sustitución de `var()` por ámbito

### Ejecución de C

[Plan aprobado por B](docs/etapas/10-variables-plan.md), SHA-256 `51502c0464842d8260e96646bb95ba4fa74fb6a9503e41d2151f85212363e656`. Base Nexo.UI `e00a579896093ad42936f9429000508275c4f79b`. En [el bloqueo](tests/nexo.lock) solo cambió el SHA-256 de `ui`, de `a11c193d158a16ce41a4e21ad435422f8ae47f8b6abf64fc78c051425b623ecb` a `23f692d4cbfc8612532ed0727667b2c1736c3af2ff5d33117c7775616be13555`.

D encontró dos fallos en la primera entrega de C, árbol `8a28076562f65fd773d299d79b5e2991b69601c370e91988590a79349937115c` y paquete `ca772a63607221402138bf7d65ec301392c4ebeb7abfff42813a42b592238357`. Una clave corta conservaba una reserva grande tras `Replace` y el comparador aceptaba ciertas respuestas contradictorias si se cambiaban por igual en los tres flujos. Esta segunda ejecución de C conserva el plan y la API. Incluye controles de ambas regresiones.

Nexo 0.9.0 `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, igual a `nexo.rev` y a `origin/main` del clon de seguimiento actualizado por coordinación. Ejecutable SHA-256 `bb3e94db8b8981eeef0fff01ae9955a7809aa6b7c4833d7ef89063f0e392a0fd`. AetherUI `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Originales limpios. Linux 6.18.64 x86-64, AMD EPYC 9V74, cuota de cuatro CPU y 16 GiB, glibc 2.41, GCC y G++ 14.2.0, CMake 3.31.6 y Python 3.12.14.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
command -v nexo
nexo version
cat nexo.rev
git -C ../Nexo-seguimiento rev-parse origin/main
sha256sum "$(command -v nexo)" docs/etapas/10-variables-plan.md
(cd tests && nexo lock && nexo lock --check && nexo check)
git diff -- tests/nexo.lock
nexo fmt . --check
nexo check
nexo test --timeout 240 --json
nexo check --costs --json
nexo check --trust --json
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --both
AETHER=../AetherUI CXX=g++ bash scripts/check-variable-runtime.sh
git diff --check
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

[El control de pruebas](scripts/internal.py) exigió los 30 nombres completos, una vez cada uno con `passed = true`, 30 éxitos, cero fallos, `errors` vacío y salida 0. Se conservan las 20 anteriores. `declaration.textual.TestUnicodeEscapes` pasó a `textual.TestUnicodeEscapes` y `declaration.lexer.TestLexicalTails` a `lexer.TestLexicalTails` al pasar [el lector](lexer.n) y [el auxiliar UTF-8](textual.n) al ámbito privado común. Las diez nuevas cubrieron el mismo token con intervalos y cargos exactos, canales compartidos, terminal literal, generaciones, colisiones, aritmética de cobros, adquisición y dos patrones de activación. El control rechazó en copias temporales la ausencia de una prueba, una duplicación, una prueba fallida, errores declarados, dos totales falsos, la pérdida de una promesa y un enlace externo añadido. Se verificó el formato de 55 archivos y pasaron ambos paquetes, incluido [RepeatedSiblings](tests/htmlchecks.n).

### Referencia e integración del motor

[El adaptador diferencial](tests/variable_reference.cpp) usó los ganadores de `compile_direct` y `style_source_compile_inline` o las fuentes explícitas de cada operación. El [puente](tests/declaration_bridge.cpp) siguió siendo la única unidad con `style_source_compiler.cpp`. La comprobación se hizo con localidad C, aserciones activas, C++20, `-pthread -ffunction-sections -fdata-sections` y `-Wl,--gc-sections`.

- El adaptador enlazó los objetos `style_source_compiler`, `selector_parser`, `rule_index`, `media_condition`, `css_variable_tokens`, `css_length`, `linear_gradient`, `color_rgba`, `aether_abi`, `variable_resolver`, `custom_property_scope`, `frozen_runtime_metadata` y `frozen_c_string`. Los originales de ámbitos y fronteras y el control parcial de cadenas compartieron `css_variable_tokens` y los últimos cuatro objetos.
- [Las dos referencias](tests/variable_original.h) compararon raíces, consumidores, estados, texto, agotamiento y saldo. Se creó un presupuesto independiente en cada ruta para cada cálculo. Se congelaron los terminales y se comprobaron también las funciones de cálculo completo con presupuesto predeterminado. En un fallo, las dos rutas vaciaron el texto centinela del consumidor.
- [El control del motor](scripts/check-variable-runtime.sh) construyó en un directorio temporal limpio `aether_core` y ocho objetivos originales con `BUILD_TESTING` y `AETHERUI_BUILD_TESTS` activos, tipo de compilación vacío y `-UNDEBUG`. Se comprobaron las opciones de cada objetivo y los resúmenes de los binarios. Las cifras nativas se cuentan aparte.

| Original completo | Resultado |
| --- | --- |
| `test_computed_custom_property_scope.cpp` | 7 937 comprobaciones |
| `test_css_variable_boundaries.cpp` | 57 991 comprobaciones |
| `test_css_variable_strings.cpp` | G1–G12, identificadores decodificados y `measured5` |
| `test_custom_property_case.cpp` | 3 312 comprobaciones |
| `test_inherited_custom_properties.cpp` | Resúmenes de 18 y 183 comprobaciones, cero fallos |
| `test_shorthand_var.cpp` | `shorthand-with-var resolves to gradient` |
| `test_tailwind_var_chains.cpp` | 98 casos y 1 692 comprobaciones |
| `test_backdrop_blur_semantics.cpp` | 208 casos y 8 071 comprobaciones activas |

[El observador](tests/variable_runtime.cpp) se enlazó con los 109 objetos del núcleo para acceder a `style_runtime_set_value_audit` con visibilidad oculta. Se usó `work = nullptr` sin filtro. En los [14 casos compartidos](scripts/variable_events.py) coincidieron 28 ámbitos normales identificados por nombres locales exclusivos y 21 eventos de valor por nodo, destino, fuente y resultado o ausencia. Se comprobaron además los ámbitos vacíos sin marca, uno por caso con hoja y siete cuando solo había atributos. Los dos nombres de backdrop dieron cinco eventos unificados, cuatro con texto diferente del normal. Se cubrieron padre e hijo, hojas y atributos, alias, palabras globales, ciclos, alternativa, vacío, `width` y `margin`. No se exigió evento para `content`.

La biblioteca recibe los ganadores ya seleccionados. Siguen pendientes las decisiones de cascada, el registro y las gramáticas de destino, el recorte por propiedad individual, las consecuencias sobre el estilo y el dibujo. La incertidumbre tipográfica futura tendrá que conservar información sobre definiciones ocultas además del índice visible.

### Paridad en las diez etapas

[El verificador común](scripts/check.sh) generó una entrada y una referencia por serie y reutilizó el binario optimizado de `nexo build --no-hot`. Corrió una vez por serie el consumidor con `nexo run --no-hot` y una vez el binario. [El comparador](scripts/compare.py) contrastó cada modo con la referencia. Las cifras excluyen las cabeceras de sección. Hubo cero discrepancias. Al cortar cada fichero antes de `@variables` se recuperaron las ocho huellas publicadas en la etapa 9.

| Etapa | Habitual por modo | Ampliada por modo |
| --- | ---: | ---: |
| 1 · Geometría y cajas | 8 390 | 8 390 |
| 2 · Flex | 4 369 | 89 795 |
| 3 · Longitudes | 3 415 | 21 415 |
| 4 · Colores | 7 360 | 34 351 |
| 5 · DOM | 4 585 | 13 674 |
| 6 · HTML | 13 092 | 42 468 |
| 7 · Selectores | 88 784 | 264 430 |
| 8 · Coincidencias | 10 368 | 30 068 |
| 9 · Declaraciones | 32 142 | 265 742 |
| Subtotal anterior | 172 505 | 770 333 |
| 10 · Variables | 116 628 | 750 853 |
| **Total** | **289 133** | **1 521 186** |

Las etapas 2 a 9 conservaron, en orden, las semillas `72134`, `39173`, `48197`, `5052026`, `6062026`, `0x5E1EC707`, `827031` y `927031`. Se mantuvieron los 2 522 y 5 532 casos de HTML y los 3 942 y 8 972 de declaraciones. Los 11 cuerpos de RegistrationView aportaron 45 declaraciones en ambas series.

| [Variables](scripts/variable_cases.py) | Habitual | Ampliada |
| --- | ---: | ---: |
| Escenarios | 2 003 | 6 019 |
| Operaciones | 13 212 | 65 585 |
| Versiones identificadas | 2 141 | 14 264 |
| Resultados | 101 413 | 679 249 |
| Válidos | 44 468 | 264 049 |
| Inválidos | 1 445 | 178 420 |
| Agotados | 42 540 | 151 088 |
| Ausencias | 12 960 | 85 692 |

Los 41 fragmentos originales dieron 1 681 parejas y 6 724 consultas con comprobación de la secuencia de tokens normalizada en C++. Hubo además 21 pares de salida explícita y 25 particiones en tres tramos de CDO y CDC. Se incluyeron reinserción durante tres generaciones, nombres escapados, NUL explícito, cadenas, URL, alternativas opacas, herencia, dos vistas, las 24 permutaciones del ciclo superpuesto y seis de la cadena de alias. Para los seis cuerpos con duplicados de `test_custom_property_case.cpp` se comprobó primero el error de `Collect` y después se descartó por posición el perdedor documentado.

Se hicieron 76 barridos, incluidos los cinco de `budgets()` del original. Tras medir cada coste `C` frente a una cota pequeña se contrastaron los saldos iniciales de 0 a `C + 1`, 42 533 intentos adicionales. Para el consumidor vacío bastaron seis unidades, con saldo cero válido. Con `9223372036854775808` y `18446744073709551615` sobraron `9223372036854775802` y `18446744073709551609`. Con `--x:ok` y 260 unidades, `var(--x)` se agotó con 207 disponibles. Un terminal inyectado en pruebas internas con `var(--missing,ok)` se insertó literalmente. En copias temporales se cotejaron también los saldos de ese ejemplo con `freeze_custom_scope`, 1 047 952 al insertarlo y 1 048 106 al consultar el texto como consumidor.

La ampliada añadió 16 cargas dirigidas y 4 000 escenarios aleatorios distintos de uno a cinco niveles, semilla `1027031`. Sus 28 000 consultas dieron 1 384 válidas vacías, 10 004 válidas no vacías, 9 015 inválidas, 2 642 agotadas sin saldo y 4 955 agotadas con saldo. Hubo 4 000 recuperaciones con alternativa y 4 383 diferencias de texto entre vistas de raíces publicadas.

[El esquema de variables](scripts/variable_compare.py) comprobó la identidad y continuidad de las operaciones, las lecturas de versiones retenidas, la igualdad de raíz, terminal local y terminal visible en cada publicación y los límites del productor de cada respuesta. En cada serie se rechazaron 80 alteraciones de filas, 61 anteriores y 19 nuevas, además de 40 copias de coincidencias, 80 de declaraciones y [171 de variables](scripts/variable_negative.py) inválidas. Los lectores de C++, Nexo directo y Nexo compilado rechazaron cada uno 19 presupuestos y 13 recetas inválidas. Pasaron [los diez ejemplos aislados](scripts/examples.py) y su ejecución conjunta en ambos modos, incluido `20px 90px 7px`. Se exigieron un rechazo `NX-E0201` y cinco `NX-E1308`, incluidos los intentos de fabricar `Sources` y `Scope` fuera del módulo.

De las 171 copias de variables, 18 añadieron contradicciones comunes a los tres flujos a partir de proyecciones de `root-budgets`. Se cotejaron las raíces de `R`, de cada intento de `Y` y de `C` con el mismo lote, padre, nombre, canal y límites. Los consumidores se compararon por versión, canal, texto efectivo y límites incluso tras preparar otro lote. Se exigió igualdad entre canales cuando se pudo establecer que sus entradas coincidían. Una raíz presente válida requiere profundidad mínima uno y una fuente explícita con `Initial` nunca produce ese estado. También se rechazaron por separado los seis ejemplos de D con `R` antes y después de `C`, `Q` repetida, profundidad cero, `Initial` y canales compartidos. El comparador conserva las respuestas observadas sin ejecutar de nuevo la sustitución.

Fuera de las series, siete escenarios temporales dieron 348 filas idénticas entre C++, ejecución directa y el C emitido con sanitizadores. Se combinaron `D`, `I` y `P`, liberación del padre, cambio de lote y textos con el mismo prefijo hasta NUL. Una raíz con el mismo texto en ambas vistas conservó saldos distintos, 1 048 518 y 1 047 694. Al consumir ese terminal en el hijo quedaron 1 048 173 en ambas. Se rechazaron 60 alteraciones comunes de valor o saldo sin confundir estos casos con los de terminales distintos.

### Profundidad, memoria y saldo

- [El índice de ámbitos](variable.n) conserva el nivel actual y el de cada terminal visible. El último incremento de `I64` y la infracción siguiente se comprobaron antes de sumar. Para la búsqueda se compara la distancia con el cociente entre el saldo y el coste de un fallo de nivel. Solo se multiplican niveles completos pagables y se intenta por separado el primer nivel incompleto. [El resolutor](variable/engine.n) contrastó 55 386 combinaciones con cargos escalares y los cinco extremos sintéticos de `U64` del plan. Una definición del nivel uno sigue visible con el nivel máximo aunque la búsqueda cobrada se agote.
- Se comprobaron 100 000 niveles vacíos, una rama hermana conservada, redefinición reciente y consulta tras liberar la rama profunda. Una cadena de 10 000 fuentes dio `end` y saldo 12 095 284 con profundidad 10 000, fallo semántico con saldo 12 195 362 a 9 999 y agotamiento con saldo 2 al restaurar el trabajo predeterminado. También se contrastaron 20 000 bloques, 10 000 alternativas, un árbol doble de profundidad 20, expansión a ambos lados de 65 536 bytes y 45 000 escapes de cada ancho solicitado.
- Bajo 4 096 fuentes, repetir la misma dependencia vacía 2 048, 4 096 y 8 192 veces dejó saldos 14 257 812, 13 411 988 y 11 720 340. Los contadores privados dieron `4096 + repeticiones` altas y otras tantas bajas, cero activas al final, máximo 4 097 activas y 4 097 retenidas. Dos raíces independientes con 4 096 dependencias distintas en serie dieron 4 097 altas y bajas cada una, máximo dos activas, 4 097 retenidas por cálculo y saldo 14 915 974. Los tres índices distinguieron 64 claves con hash forzado idéntico.
- En una copia temporal de `(cd tests && nexo build --no-hot --emit-c)` recompilada con GCC `-O2` se redujeron `NX_STACK_BYTES` y `NX_STACK_MARGIN` a 512 y 64 KiB. `pthread_getattr_np` y `pthread_attr_getstacksize` comprobaron 524 288 bytes en el hilo de entrada. El binario instrumentado reprodujo las 750 853 filas de variables. Los marcos y cierres forman listas explícitas. Construcción, consulta y liberación de una versión recorren a lo sumo la profundidad del índice por ruta, independiente del número de generaciones, sin una cadena de punteros de padre.
- En esa misma copia se contaron 4 756 739 lecturas de adquisición en 63 406 llamadas. Cada `ByteAt` exigió un cargo previo y ninguna lectura siguió al primer NUL. En la fuente `ok`, NUL y 16 MiB más, se leyeron tres bytes o solo uno con trabajo uno. Para la clave de 24 bytes, `Add` ejecutó una sola compactación con `CompactName`, el búfer original de 16 MiB se liberó antes de las tres llamadas a `Lookup` y la clave compacta se liberó al final.
- Para las cuatro preparaciones con la clave de 1 MiB al principio o al final y otros 4 095 nombres, se contaron 28 hashes textuales, cuatro entradas y 24 consultas por nombre. Hubo 86 llamadas al hash guardado, cuyo cuerpo devuelve un campo entero. Cada terminal dio `x`. Para las 5 000 raíces de 32 bytes y una adicional agotada se vio una pasada de publicación de 5 001 entradas, 15 003 cálculos incluyendo las proyecciones aisladas en dos vistas y ninguna función de copia de la lista de entradas en el C generado.

[La prueba de retención](tests/variablememory.n) ejercitó `Prepare` y `Collect` con una porción de `SliceBytes` y con un texto entero de `Replace`. En la revisión fijada, reducir 16 777 240 bytes a 24 mediante `Replace` conserva la capacidad de 16 777 240. Al usar `Append` sobre una cadena vacía el texto entero se compartía con esa reserva. [La sonda](scripts/variable_memory.py) observó la última liberación de las tres entradas de cada combinación en una copia temporal de `nexo build --no-hot --emit-c variablememory.n`. Al conservar solo el hijo y las respuestas, los 12 búferes originales ya se habían liberado. Los 36 resultados comprobados ocuparon 24 bytes útiles con capacidad de 24, incluidos errores de nombre, raíces, consultas heredadas y consumidores en las dos vistas. También se verificaron los textos con `nexo run --no-hot variablememory.n`.

La sonda rechazó el paquete anterior. Otras cinco copias temporales conservaron de una en una la entrada de la clave de `Add`, la de `DuplicateName`, la de `InvalidName`, la del resultado de un consumidor y la de un terminal. La sonda rechazó cada copia por conservar el origen de 16 MiB antes de consultar la versión retenida. Una sexta copia devolvió un texto de 24 bytes procedente de una reserva nueva de 25. Se liberaron los orígenes y la comprobación de capacidad detectó el byte sobrante. La instrumentación depende de la representación del C emitido y exige encontrar cada punto de observación una sola vez.

El árbol doble publicó `--a3` válido vacío y `--a20` agotado con saldo 126. El fallo de trabajo alcanzó al hijo y al nieto pese a la alternativa. Una redefinición local produjo `fixed` y dejó el fallo en la rama previa, también con dos vistas.

### Costes, confianza e incidencias de Nexo

Todas las entradas públicas nuevas prometen `no_io`. En `nexo check --costs --json`, `declaration.TokenAt`, `declaration.HasVariable`, `variable.Defaults` y `variable.LocalCount` dieron `allocates = never`, `certainty = verified`, cero sitios, máximo cero y promesas `no_alloc` y `no_io`. También dieron cero sitios `Key.Hash`, `Local`, `Lookup`, `Charge` y `Length`. `Empty` tiene una reserva verificada. Se estimaron un sitio en `CompactName`, cuatro en `Add`, dos en `Collect`, uno en `Prepare`, dos en cada una de `Compute` y `Publish` de ámbitos, nueve en `engine.Run`, uno en cada operación de alta y baja y uno en `Balance`. En [la salida](variable/output.n) se estimaron cuatro en `Literal`, tres en `Join`, dos en `Decode` y uno en `Compact`. Los sitios incluyen llamadas y posibles crecimientos. Son datos estáticos, independientes de los bytes retenidos.

`nexo check --trust --json` conservó los 17 símbolos de `std.prelude` y `std.arena`, sin bibliotecas externas de producción. Se contrastaron las operaciones de préstamo, copia y actualización con `std/prelude.n`, `std/persistent.n` y `std/shared.n`. La prueba de compatibilidad `d09_lista_y_mapa_persistentes.n`, migrada en copia temporal con `nexo fmt --migrate`, reprodujo en ambos modos la salida esperada con 3 000 claves y conservación de la versión anterior.

Con dispersión habitual, preparar `K` entradas cuesta en promedio amortizado `O(S + K)` para `S` bytes inspeccionados. Una resolución con presupuesto `W` e índice de altura `H` cuesta `O((W + 1) × (H + 1))` más la selección inicial de clave en `Root`. `Compute` suma las resoluciones e inserciones por vista efectiva y el avance de nivel, constante incluso si está vacío. Indexar y conservar las claves cuesta sus bytes aunque la operación se agote. Las colisiones pueden requerir sondeos y comparaciones de claves completas. `PersistentMap` divide por hasta 16 niveles y puede conservar un grupo de colisiones. Se comparten las rutas sin cambios, se copian los nodos modificados que estuvieran compartidos y al soltar la última referencia se liberan los nodos que quedan sin dueño.

La memoria viva incluye entradas, claves, resultados compactos y nodos compartidos contados una vez. Los valores de los bloques y de `Sources` pueden retener textos mayores. El índice de fuentes también guarda las claves omitidas hasta descartarlo. Los marcos, cierres, activos y bloques crecen según lo procesado, sin reservar el presupuesto por adelantado. La sustitución repetida puede volver a explorar el mismo texto. No se garantiza tiempo lineal en los bytes de entrada ni recuperación ante falta de memoria.

Se verificaron en GitHub los enlaces y el estado abierto de las incidencias de Nexo #3 a #30 en esta revisión.

| Incidencias | Tratamiento y coste |
| --- | --- |
| [#3](https://github.com/Hackerprod/Nexo/issues/3), [#17](https://github.com/Hackerprod/Nexo/issues/17) | Se comprobó el tamaño efectivo del hilo en una copia de `--emit-c` y se compiló el C directamente para separar sus diagnósticos. La serie ordinaria usa la herramienta sin instrumentar. |
| [#5](https://github.com/Hackerprod/Nexo/issues/5), [#7](https://github.com/Hackerprod/Nexo/issues/7), [#8](https://github.com/Hackerprod/Nexo/issues/8), [#9](https://github.com/Hackerprod/Nexo/issues/9) | `Pop` y `move` para cambiar de marco. Lectura y emisión seguras de UTF-8, por byte para tramos de texto, y `Append` por vista de bytes al transferir una salida. |
| [#10](https://github.com/Hackerprod/Nexo/issues/10), [#12](https://github.com/Hackerprod/Nexo/issues/12), [#19](https://github.com/Hackerprod/Nexo/issues/19), [#20](https://github.com/Hackerprod/Nexo/issues/20) | Baja lógica con índice `-1` en lugar de `Map.Remove`. Se retienen todas las claves activadas, incluso retiradas, hasta terminar la operación. Se paga el hash guardado por clave y un mapa auxiliar de posiciones junto a la lista densa para evitar materializar copias al recorrer las fuentes. |
| [#13](https://github.com/Hackerprod/Nexo/issues/13) | `text_slice` declara efecto de reserva y su explicación indica memoria compartida. `run` copia el intervalo con `to_owned` en `src/rt.rs`. `build` copia hasta 23 bytes para porciones estrictas y puede compartir las mayores según `rt/nx_core.h` y `rt/nx_std.h`. Se mantienen índices en los marcos y se compactan las claves una vez durante la preparación. |
| [#29](https://github.com/Hackerprod/Nexo/issues/29), [#30](https://github.com/Hackerprod/Nexo/issues/30) | `CompactName` usa `"".Concat(name)`. Solo el primer operando puede reutilizarse en `src/interp.rs:719–727` y `rt/nx_core.h:749–769`. La copia de los bytes útiles se paga una vez por nombre de entrada, incluso si ya era compacto. El índice, la lista, ambas vistas y el diagnóstico de duplicado reutilizan la clave. También se compacta el nombre inválido. Los valores salen de `Bytes.ToText`. |
| [#16](https://github.com/Hackerprod/Nexo/issues/16), [#26](https://github.com/Hackerprod/Nexo/issues/26) | Sin fin explícito para `IndexOf`, el consumidor adquiere hasta `min(Work, ByteLen)` bytes con un cargo por lectura y otro por el terminador implícito si se alcanza. El hexadecimal conserva CR finales sin `String.Lines`. |
| [#11](https://github.com/Hackerprod/Nexo/issues/11), [#21](https://github.com/Hackerprod/Nexo/issues/21), [#22](https://github.com/Hackerprod/Nexo/issues/22) | [El consumidor](tests/variablecases.n) lee `U64` por dígitos con comprobación previa del rango. Pruebas libres sin parámetros, nombres reconocibles y cotejo exacto del JSON. |
| [#23](https://github.com/Hackerprod/Nexo/issues/23), [#24](https://github.com/Hackerprod/Nexo/issues/24), [#27](https://github.com/Hackerprod/Nexo/issues/27) | Condiciones de serialización directas, sin listas de registros o textos constantes. Un solo lector genérico especializa `Current`, `Read` y el recorrido de blancos para omitir llamadas de cobro vacías en la ruta libre. Persisten llamadas en los puntos de cobro lógico sin recargar un byte. |
| [#4](https://github.com/Hackerprod/Nexo/issues/4), [#6](https://github.com/Hackerprod/Nexo/issues/6), [#14](https://github.com/Hackerprod/Nexo/issues/14), [#15](https://github.com/Hackerprod/Nexo/issues/15), [#18](https://github.com/Hackerprod/Nexo/issues/18), [#25](https://github.com/Hackerprod/Nexo/issues/25), [#28](https://github.com/Hackerprod/Nexo/issues/28) | Se conserva la cobertura numérica anterior. La sustitución conserva los números como texto. |

### Tiempo de pared y pico residente

Las mediciones del consumidor completo incluyen arranque y E/S, con una ejecución por modo y serie. Excluyen generación, compilación y comparación. La máquina tenía otras comprobaciones en curso. Se midieron el reloj monótono y el pico residente del proceso hijo en Linux, en KiB. El pico puede incluir memoria previa a `exec` y no equivale a la memoria viva de los ámbitos ni a la reserva virtual de pila de 256 MiB del hilo ordinario.

| Serie | Modo | Tiempo, s | Pico, KiB |
| --- | --- | ---: | ---: |
| Habitual | `run` | 39,697 | 45 588 |
| Habitual | `build` | 0,322 | 8 448 |
| Ampliada | `run` | 284,967 | 135 728 |
| Ampliada | `build` | 3,182 | 54 620 |

[Las dos cargas separadas](scripts/variable_measure.py) se extrajeron del catálogo ampliado. Se reutilizó el mismo binario optimizado con `--variables`, una ejecución de calentamiento y diez medidas por carga alternando el orden. [El lanzador](tests/variable_measure.cpp) midió desde `fork` hasta `wait4`, incluidos arranque y E/S, con cotejo posterior de cada salida completa. Se indican mediana y cuartiles primero y tercero.

| Carga en `build` | Tiempo, ms | Pico, KiB |
| --- | ---: | ---: |
| `scope-load`, 100 000 niveles vacíos, hermano y consultas | 6,023 [5,175–6,483] | 1 572 [1 545–1 653] |
| `repeat-8192`, 4 096 fuentes y 8 192 llamadas a la misma dependencia | 10,143 [9,005–13,182] | 3 984 [3 881–4 064] |

### Huellas de los flujos completos

| Serie | Fichero | SHA-256 |
| --- | --- | --- |
| Habitual | `input` | `618e503d7e4a3cf6f430f4a3def3e809b4a00cb56db67c089d318977a8466d16` |
| Habitual | `expected` | `9ac8f5d04987f126dfd93c7406c83351084df923c6bf23814f75a0215f92ef51` |
| Habitual | `run` | `4a80c2e940e901dbde86f6376882645630d926c2b1df2592572311ddccf897a6` |
| Habitual | `build` | `4a80c2e940e901dbde86f6376882645630d926c2b1df2592572311ddccf897a6` |
| Ampliada | `input` | `4c0c74235b6eda306b7934b804d25948dd5c4192ec3ea375320d73e502df59e6` |
| Ampliada | `expected` | `f4e821b03a81fd9951ac8a7b3404917f13237efe1ce51453d03fc33bb90c19eb` |
| Ampliada | `run` | `9cb245d8be2fa624e38ec3a2d73e5af446207d01caaed8dd4d4e247d84f70a04` |
| Ampliada | `build` | `9cb245d8be2fa624e38ec3a2d73e5af446207d01caaed8dd4d4e247d84f70a04` |

La salida ampliada de Nexo coincidió además en dos comprobaciones temporales del C generado. Una ejecutó las diez etapas con la pila de 512 KiB e instrumentación descritas arriba. La otra usó GCC `-O1 -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer` sobre el C sin modificar, con detección de fugas y sin diagnósticos. La referencia C++ tiene otra huella por el formato numérico de las primeras etapas. Desde `@variables` los tres flujos fueron idénticos byte a byte.

### Validación independiente de D

**PASS**. En la segunda revisión, D verificó el manifiesto de 117 archivos `c9eaaf6d64931028ac0022d28ec8d24f8ad08f3b000d63918f7f37b8e9d00ede` antes de añadir este dictamen, el plan aprobado por B, el bloqueo y el paquete `23f692d4cbfc8612532ed0727667b2c1736c3af2ff5d33117c7775616be13555`. Repitió las series habitual y ampliada con `bash scripts/check.sh --both` y la integración con `bash scripts/check-variable-runtime.sh`. Coincidieron las ocho huellas y los recuentos de las diez etapas en los dos modos. En la serie ampliada el intérprete tardó 300,197 s con un pico de 135 768 KiB y el compilado 2,747 s con 54 436 KiB. D reprodujo la salida con ASan y UBSan y, por separado, con 256 KiB de pila. Una cadena de 65 536 niveles superó seis comprobaciones con 128 KiB.

Para los fallos de la primera entrega, la sonda propia de D cubrió 48 combinaciones de doce tamaños de 4 a 65 bytes, `Prepare` y `Collect`, `SliceBytes` y `Replace`. Tras descartar las listas, tanto en compilación ordinaria como con `NX_ATOMIC` se habían liberado los 120 búferes grandes. Se verificaron 240 nombres y 294 resultados compactos. La alteración de la raíz en `inherited-1`, operación 8 R, fue rechazada en la fila 65 349 del flujo de variables, incluso al cambiar del mismo modo las tres salidas. Cuando los tres textos modificados son idénticos, el diagnóstico señala la operación y la fila actual, pero no muestra el valor de la operación anterior que la contradice.

Las cuatro baterías propias de D sumaron 677 casos, 70 212 operaciones y 202 922 filas. Se rechazaron además 1 344 contradicciones de saldo en resultados válidos e inválidos y 300 en agotamientos. En un segundo montaje de AetherUI, un observador separado del adaptador comprobó los 14 escenarios de integración con 28 ámbitos, 67 terminales normales y 21 eventos. En 48 escenarios adicionales coincidieron 96 ámbitos, 244 terminales y 144 eventos, 48 por cada una de las tres propiedades observadas.

La comprobación complementaria de coordinación comparó byte a byte 1 937 501 filas por modo con la referencia original. Fueron 1 497 433 del lector de declaraciones, 392 215 de variables, 45 207 de ramas y 2 646 de la vista de registro. Coincidieron en ejecución directa, compilada y con ASan y UBSan. Otra serie de 1 886 parejas de consultas de medios y 15 entornos produjo 28 290 lecturas con 9 278 cambios en los valores. En esta serie AetherUI decidió qué consultas se cumplían y proporcionó la referencia, tanto con un documento persistente como con uno nuevo en cada paso. Nexo.UI procesó las declaraciones ganadoras y la herencia de cinco propiedades personalizadas. El archivo entregado con los datos y los consumidores, `paridad-etapa-10.zip`, tiene SHA-256 `4556599c329f40c03dddcea014c5d57c12f42ea6add7519d6bc9aa6fbbabc37b`.

También se rechazaron 1 342 alteraciones por modo, 178 contradicciones entre operaciones y 133 manipulaciones de los informes de pruebas, costes y confianza. La salida ampliada conservó la misma huella en depuración y con 512 KiB de pila. Para ocho claves de 27 bytes con colas de 4 MiB eliminadas con `Replace`, la variación de `VmSize` entre antes de construir los ámbitos y después de descartar las fuentes pasó de 32 800 KiB a 0 KiB. Es memoria virtual en este entorno. La comprobación de los búferes en el C emitido verifica la liberación independientemente de glibc.

Para medir el efecto del lector común frente a `e00a579`, se alternó el orden de las dos versiones en una CPU fija. Con 24 parejas compiladas se redujo la mediana del tiempo relativo por pareja en las seis entradas. En los 11 cuerpos con 45 declaraciones de la vista de registro se redujo un 18,39 % y con 16 000 espacios antes de una letra un 26,96 %. El intérprete mostró mayor variación. Para la vista de registro el cambio fue −7,06 % en 18 parejas y +2,32 % en otras 36 con tandas más largas. No se concluye una mejora general en ese modo. La segunda serie directa registró limitación de CPU en tres parejas de la variante ampliada de la vista de registro.

D reprodujo también [Nexo #31](https://github.com/Hackerprod/Nexo/issues/31). Con el ejecutable ordinario, `text_append` pudo aprovechar espacio sobrante aun cuando había dos referencias al búfer. Con `NX_ATOMIC` se observaron dos búferes en el mismo caso. En ambos se preservaron los contenidos. La explicación de `--trust` por sí sola no determina la retención. Las incidencias de Nexo [#3](https://github.com/Hackerprod/Nexo/issues/3) a [#31](https://github.com/Hackerprod/Nexo/issues/31) seguían abiertas en la revisión probada.

## Ajuste del índice de etiquetas HTML

### Ejecución de C

[Plan aprobado por B](docs/etapas/06-indice-html-plan.md), SHA-256 `9e7bfe80c7a32d5accb2d1951114be1bf337090985d7a384eadf6bb39d4cadde`. Base de las tres comparaciones, Nexo.UI `898934b3ed0f185598029cdfc09435a71caf9509` con `ui` `4ab69b18199bda517ebad514c9ec25d5989da047a0bd10199e4ebe61a7b2ada8`. Manifiesto de los 97 archivos probados antes de añadir este registro, `647b155ad9873ab97165aa4dac4c6997e3ea63c08b25f2d67649099f0eebeae4`.

1. **Primera candidata**, `397955bf82704cec52664547570f493cdcce97cd173a4db4cc4930cb1ea7d051`. Marcaba las bajas y compactaba el mapa. Con un padre y 1 024, 8 192 y 32 768 hermanos únicos tardó un 7,0 %, 7,6 % y 8,5 % más. Con 32 antepasados y 24 000 únicos el aumento llegó al 17,2 %.
2. **Segunda candidata**, `961416ec34705f035918f96e0039800bf8df304c3725c96e5b374493dce8ca73`. Difería la inserción de la cima. Con 4 096 antepasados y 1 024 hermanos iguales redujo el tiempo un 82,5 %. Sin hermanos, en 24 parejas de 320 análisis, pasó de 1,021470 a 1,306568 ms. La mediana de los cocientes emparejados empeoró un 21,1 % y en el otro consumidor un 9,7 %. Con el nombre largo y 10 000 hermanos únicos con un hijo cada uno, empeoró un 4,3 %. Con 24 000 hermanos únicos con hijo bajo un solo padre hubo 3 428 compactaciones y resultados dispares según el consumidor.
3. **Tercera candidata**, `a11c193d158a16ce41a4e21ad435422f8ae47f8b6abf64fc78c051425b623ecb`, único cambio en [el bloqueo](tests/nexo.lock). La [pila privada](dom/html.n) guarda la cima de cada nombre y el orden de las primeras aperturas activas. Al retirar un sufijo, una celda vaciada queda fuera de los recorridos necesarios para alcanzar las cimas que quedan. El crecimiento conserva ese orden. No se tocaron el léxico, los atributos, las claves, la API ni los contratos públicos.

Nexo 0.9.0 `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, igual a `nexo.rev` y a `origin/main` del clon de seguimiento tras `fetch`. Ejecutable SHA-256 `bb3e94db8b8981eeef0fff01ae9955a7809aa6b7c4833d7ef89063f0e392a0fd`. AetherUI `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Originales limpios. Linux 6.18.64 x86-64, AMD EPYC 9V74, glibc 2.41, GCC y G++ 14.2.0, Python 3.12.14.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch/chtmlv3
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
command -v nexo
nexo version
sha256sum "$(command -v nexo)" docs/etapas/06-indice-html-plan.md
(cd tests && nexo lock && nexo lock --check)
git diff -- tests/nexo.lock
nexo fmt . --check
nexo check --costs
nexo check --trust
git ls-files -co --exclude-standard -z | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum
AETHER=../AetherUI CXX=g++ taskset -c 0,2,3,4 bash scripts/check.sh --both
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

### Pruebas del índice y del lector

`dom.html.TestOpenIndex` contrastó cada paso con una pila independiente y búsqueda inversa. Verificó el padre, cada marco, todos los homónimos anteriores, las cimas de 49 claves incluidas las ausentes, las celdas ocupadas y su orden. Con hashes idénticos de 64 bits a uno y con hashes que comparten los tres bits bajos, creció de 8 a 128 celdas. Cubrió el paso de la última celda a la cero, la retirada de sufijos, la reutilización tras volver a raíz y una traza de 1 024 operaciones con semilla `6062026`. En copias temporales se ejecutaron las dos pruebas internas de la pila y las claves en ambos modos. La prueba del índice rechazó 11 alteraciones, entre ellas perder la vuelta a cero, reconstruir por última aparición, omitir la restauración y dejar una celda retirada ocupada.

[RepeatedSiblings](tests/htmlchecks.n) verificó iterativamente los 4 096 antepasados, los 1 024 hermanos, el cierre ajeno dentro de `b`, el hijo `t`, el hermano de raíz `z` con estilo 5 123, los enlaces, la versión y el reemplazo. Con ambas versiones y en ambos modos coincidieron con el adaptador C++ los árboles completos de las 47 operaciones adicionales de la segunda candidata (11 223 filas) y de las cinco páginas (13 969 filas). El consumidor iterativo comprobó los nodos, estilos, enlaces y reemplazos de 34 fuentes sintéticas, incluidas las profundas.

### Sondeos, reservas e incidencias

Se verificaron los enlaces y el estado abierto de [#10](https://github.com/Hackerprod/Nexo/issues/10), [#12](https://github.com/Hackerprod/Nexo/issues/12), [#19](https://github.com/Hackerprod/Nexo/issues/19), [#20](https://github.com/Hackerprod/Nexo/issues/20), [#21](https://github.com/Hackerprod/Nexo/issues/21) y [#22](https://github.com/Hackerprod/Nexo/issues/22). La prueba tiene nombre detectable y carece de parámetros. En las reproducciones aisladas de `Map` persistieron los 11 cálculos del hash de una clave larga inicial frente a uno al final, la retención tras `Remove` hasta `Clear`, `NX-E1501` en el recorrido directo y `NX-E0412` con `Values` y `no_alloc`.

En copias de `nexo build main.n --no-hot --emit-c` recompiladas con `gcc -O2` se contaron las lecturas de `slots` de la pila, sin los mapas de atributos. El ensayo de #10 deja abiertos los 4 096 antepasados. Cada documento conservó un hijo de raíz y el número previsto de hijos del último antepasado.

| Pares | Base, y | Candidata, y | Base, y con k | Candidata, y con k |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 39 283 | 23 168 | 39 283 | 23 168 |
| 1 | 39 289 | 23 169 | 39 307 | 23 172 |
| 256 | 435 193 | 23 424 | 803 425 | 24 192 |
| 512 | 1 617 313 | 23 680 | 3 126 595 | 25 216 |
| 1 024 | 6 374 719 | 24 192 | 6 506 528 | 27 264 |

En el prefijo, la base leyó 21 592 celdas al buscar, 10 785 al insertar y 6 906 al reconstruir. Para 1 024 pares simples fueron 4 245 216, 1 066 691 y 6 906, más 1 055 906 en el segundo recorrido de `Remove`. En el prefijo de la candidata hubo 10 811 lecturas de búsqueda y, al crecer, 5 451 de tablas anteriores y 6 906 de tablas nuevas. Aparte, `order` recibió 4 096 inserciones y, al crecer, 5 451 lecturas y otras tantas escrituras. Cada par simple añadió una lectura de `slots` y una inserción y extracción de `order`. Con hijo, cuatro lecturas y dos inserciones y extracciones. Tras cada uno de los 3 586 pares se cotejó byte por byte el contenido lógico de ambas listas con el prefijo. No creció `slots`.

Los nombres de 100 000 letras se procesaron dos veces por documento para calcular el hash, al abrir y al cerrar con mayúsculas, incluso con otros 4 096 antepasados distintos y diez duplicaciones. Al cerrar 7, 8, 15 y 16 padres de nombres largos bajo un antepasado todavía activo, ninguna celda los señalaba. Sus datos seguían en el DOM. `--costs` verificó cero reservas para `Key.Hash`, `Locate`, `LocateValue` y `Close`. `Grow` tiene un sitio posible y `Enter` cuatro, incluido el crecimiento. `--trust` enumeró 17 operaciones de memoria de la biblioteca, sin módulos de confianza ni bibliotecas de C.

### Tiempos de ParseHtml

Copias aisladas y consumidores idénticos compilados con `nexo build main.n --no-hot --cc gcc` sin instrumentación. Se usó `std.time.Ticks` alrededor de `dom.ParseHtml`, con preparación, comprobación y liberación fuera del intervalo. Para cada carga se alternó el orden de los ejecutables en la CPU 1. Se excluyeron dos parejas iniciales y el primer análisis de cada proceso. Las 684 parejas medidas abarcaron 2 599 períodos del grupo de CPU, sin limitación. Se guardaron las muestras por proceso, tiempos de CPU y diferencias de `cpu.stat`. Las 1 508 filas de datos de `samples.csv` incluyen las parejas de calentamiento. Las 210 de `summary.csv` desglosan los tiempos del análisis y de CPU por orden y en conjunto. La ejecución de `--both` fue posterior.

Cada carga sintética indica antepasados + hermanos. `k` señala un hijo adicional por hermano. En las filas «Largo» se abrieron 10 000 hermanos bajo un antepasado cuyo nombre tenía 100 000 letras. Los tiempos son medianas en ms por análisis con cuartiles primero y tercero entre corchetes. Se calculó Δ como `100 × (mediana(candidata/base) − 1)` sobre los cocientes de cada pareja. BC empieza por la base y CB por la candidata. Una victoria es una pareja en que la candidata tarda menos.

| Carga | Análisis × parejas | Base, ms | Candidata, ms | Victorias | Δ (%) | BC / CB (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 096 + 1 024 y | 8 × 24 | 7,794 [7,216–8,151] | 1,069 [1,011–1,154] | 24 | −85,5 | −85,3 / −86,0 |
| 4 096 + 1 024 y con k | 8 × 24 | 7,864 [7,297–8,707] | 1,183 [1,073–1,281] | 24 | −85,4 | −85,0 / −85,7 |
| 4 096 sin hermanos, memoria | 320 × 24 | 0,938 [0,921–0,970] | 0,779 [0,754–0,816] | 24 | −19,1 | −17,0 / −19,7 |
| 4 096 sin hermanos, archivo | 320 × 24 | 0,874 [0,863–0,906] | 0,812 [0,799–0,831] | 20 | −7,7 | −8,0 / −7,5 |
| 2 048 sin hermanos, memoria | 280 × 24 | 0,468 [0,457–0,499] | 0,377 [0,370–0,404] | 23 | −19,4 | −19,4 / −19,9 |
| 8 192 sin hermanos, memoria | 100 × 24 | 2,035 [1,950–2,127] | 1,580 [1,550–1,611] | 24 | −22,5 | −23,1 / −21,8 |
| 4 096 + 1 y | 220 × 24 | 1,078 [1,040–1,127] | 0,921 [0,875–0,994] | 22 | −16,8 | −12,6 / −19,1 |
| 10 000 homónimos | 96 × 24 | 2,585 [2,446–2,803] | 1,972 [1,878–2,087] | 24 | −24,3 | −25,3 / −24,1 |
| Largo, únicos con k | 64 × 24 | 5,697 [5,081–6,022] | 3,947 [3,774–4,171] | 24 | −28,7 | −28,7 / −28,5 |
| 1 + 1 024 únicos | 110 × 24 | 0,211 [0,202–0,233] | 0,155 [0,140–0,176] | 23 | −25,7 | −26,2 / −24,2 |
| 1 + 8 192 únicos | 24 × 24 | 1,907 [1,775–2,046] | 1,405 [1,260–1,503] | 23 | −28,3 | −30,2 / −27,3 |
| 1 + 32 768 únicos | 6 × 24 | 7,411 [7,084–8,259] | 5,384 [5,209–6,037] | 22 | −28,1 | −28,5 / −28,1 |
| 1 + 24 000 de 12 nombres | 8 × 24 | 4,678 [4,488–5,316] | 3,772 [3,299–4,310] | 22 | −21,1 | −24,8 / −11,4 |
| 32 + 24 000 únicos | 8 × 24 | 5,592 [5,270–6,114] | 4,137 [3,892–4,801] | 22 | −27,8 | −27,7 / −27,8 |
| 1 + 24 000 p0 | 8 × 24 | 4,633 [4,388–5,112] | 2,945 [2,795–3,562] | 23 | −37,4 | −38,6 / −36,5 |
| 1 + 24 000 únicos con k | 48 × 24 | 10,566 [10,062–11,042] | 6,911 [6,520–7,117] | 24 | −33,5 | −34,7 / −32,6 |
| 32 + 24 000 únicos con k | 32 × 24 | 13,906 [13,297–14,427] | 7,126 [6,563–7,614] | 24 | −49,2 | −49,8 / −48,2 |
| 0 + 24 000 únicos con k | 48 × 24 | 10,241 [9,709–10,724] | 6,484 [6,274–6,879] | 24 | −35,2 | −35,2 / −35,5 |
| 0 + 24 000 p0 con k | 48 × 24 | 9,249 [8,494–10,068] | 5,884 [5,497–6,231] | 24 | −37,5 | −36,2 / −38,4 |
| 1 + 24 000 p0 con k | 48 × 24 | 8,819 [8,465–9,661] | 5,847 [5,599–6,310] | 24 | −35,9 | −35,9 / −34,9 |
| 32 + 24 000 p0 con k | 32 × 24 | 13,216 [13,054–13,729] | 5,784 [5,588–6,214] | 24 | −56,4 | −55,4 / −57,4 |
| 4 096 + 256 y | 32 × 12 | 1,393 [1,380–1,419] | 0,876 [0,848–0,881] | 12 | −38,2 | −38,6 / −37,3 |
| 4 096 + 512 y | 32 × 12 | 2,590 [2,577–2,680] | 0,888 [0,877–0,907] | 12 | −65,6 | −65,7 / −65,5 |
| 4 096 + 1 024 alternos | 20 × 12 | 4,340 [4,295–4,473] | 0,946 [0,926–0,964] | 12 | −78,3 | −78,2 / −78,3 |
| 4 096 + 256 alternos | 20 × 12 | 1,254 [1,214–1,294] | 0,945 [0,922–0,960] | 12 | −26,8 | −27,5 / −23,5 |
| 4 096 + 512 alternos | 20 × 12 | 1,941 [1,906–1,981] | 0,951 [0,930–0,957] | 12 | −50,6 | −49,7 / −53,5 |
| Largo, únicos | 16 × 12 | 2,651 [2,503–2,682] | 1,983 [1,958–2,068] | 12 | −21,1 | −24,7 / −20,0 |
| Largo, y | 16 × 12 | 2,687 [2,633–2,783] | 1,819 [1,762–2,384] | 12 | −30,5 | −32,3 / −19,3 |
| Largo, y con k | 16 × 12 | 4,524 [4,068–4,790] | 3,457 [3,147–3,617] | 12 | −23,7 | −22,7 / −24,3 |
| Login estático | 12000 × 12 | 0,00682 [0,00642–0,00696] | 0,00607 [0,00581–0,00639] | 12 | −10,9 | −10,7 / −10,9 |
| Login interactivo | 12000 × 12 | 0,00556 [0,00532–0,00572] | 0,00492 [0,00481–0,00510] | 11 | −10,0 | −11,8 / −8,9 |
| Registro | 12000 × 12 | 0,00681 [0,00664–0,00714] | 0,00626 [0,00610–0,00649] | 12 | −7,5 | −6,5 / −11,8 |
| Panel | 12000 × 12 | 0,00848 [0,00809–0,00894] | 0,00838 [0,00811–0,00858] | 7 | −3,2 | 0,3 / −7,7 |
| Flexbox | 48 × 12 | 4,559 [4,454–4,646] | 4,001 [3,723–4,124] | 11 | −14,4 | −15,0 / −14,3 |
| Panel (repetición) | 48000 × 24 | 0,00820 [0,00773–0,00877] | 0,00730 [0,00701–0,00760] | 21 | −10,8 | −10,1 / −12,5 |

La primera medición del panel dio signos distintos según el orden. Al repetir sin otras cargas, con tandas cuatro veces más largas y 24 parejas, mejoró en ambos órdenes. En las otras 33 cargas mejoró en ambos órdenes en la primera pasada. Para 4 096 antepasados y 1 024 pares simples, la mediana de CPU del proceso completo fue de 72,1065 ms para la base y 12,0165 ms para la candidata. El tiempo de proceso incluye preparación, calentamiento y control de la salida. Los resultados corresponden al equipo y a las entradas indicados. No se fijaron umbrales de tiempo en las pruebas.

### Memoria de la pila y del proceso

En el C generado, `sizeof(Open)` pasó de 112 a 104 bytes. El marco mantuvo sus 72 bytes. El descriptor del índice pasó de 56 a 48 bytes. Cada celda de `slots` ocupa 8 bytes, cada entrada de `entries` de la base 48 y cada elemento de `order` 8. Se observaron las capacidades físicas al abrir y cerrar y con ambas tablas vivas en cada crecimiento. Se excluyeron los encabezados del asignador, las cadenas y el propio DOM de los totales de vectores. Se verificaron `slots.Len() ≤ max(8, 3D)`, `cap(order) ≤ max(4, 2D)` y `cap(frames) ≤ max(4, 2H)` para los máximos de nombres distintos D y profundidad H.

Capacidades en elementos, en orden `frames / slots / entries` para la base y `frames / slots / order` para la candidata. Los máximos de bytes son simultáneos. El pico del índice incluye la tabla antigua hasta la transferencia de la nueva y el de los tres vectores añade los marcos.

| Carga | Capacidades base | Capacidades candidata | Pico índice, B / C (bytes) | Pico tres vectores, B / C (bytes) |
| --- | ---: | ---: | ---: | ---: |
| Cadena 4 096 | 4096 / 8192 / 4096 | 4096 / 8192 / 4096 | 262 144 / 131 072 | 557 056 / 425 984 |
| 4 096 + 1 024 y | 8192 / 8192 / 8192 | 8192 / 8192 / 8192 | 458 752 / 131 072 | 1 048 576 / 720 896 |
| 4 096 + 1 024 y con k | 8192 / 16384 / 8192 | 8192 / 8192 / 8192 | 524 288 / 131 072 | 1 114 112 / 720 896 |
| Cadena 8 192 | 8192 / 16384 / 8192 | 8192 / 16384 / 8192 | 524 288 / 262 144 | 1 114 112 / 851 968 |
| 10 000 homónimos | 16384 / 8 / 4 | 16384 / 8 / 4 | 256 / 96 | 1 179 904 / 1 179 744 |
| 0 + 24 000 únicos con k | 4 / 8 / 8 | 4 / 8 / 4 | 448 / 96 | 736 / 384 |
| 32 + 24 000 únicos con k | 64 / 128 / 128 | 64 / 64 / 64 | 7 168 / 1 024 | 11 776 / 5 632 |
| Largo, únicos con k | 4 / 8 / 8 | 4 / 8 / 4 | 448 / 96 | 736 / 384 |
| Ambos login y registro | 4 / 16 / 8 | 4 / 8 / 4 | 512 / 96 | 800 / 384 |
| Panel | 8 / 16 / 8 | 8 / 8 / 4 | 512 / 96 | 1 088 / 672 |
| Flexbox | 16 / 32 / 32 | 16 / 16 / 16 | 1 792 / 256 | 2 944 / 1 408 |

Durante las primeras 4 096 aperturas, la duplicación mayor de `slots` solapó 4 096 y 8 192 celdas (98 304 bytes). Con el primer hermano se duplicaron las capacidades físicas de `frames` y `order` de 4 096 a 8 192. Aumentaron sus reservas en 294 912 y 32 768 bytes respectivamente. Los hermanos posteriores las reutilizaron. El coste constante por par observado en #10 se refiere a los sondeos.

El pico residente del proceso completo se midió con `wait4` en KiB para 39 entradas. Por entrada y pasada se tomaron tres parejas compiladas (mediana), una en ejecución directa y sendos controles que preparaban la misma fuente sin llamar al analizador. La primera pasada, con limitación de CPU del grupo, dio una mediana de las diferencias de 0 KiB en compilado y +380 KiB en directo (+336 KiB en la preparación directa). Se conservó y se repitió invirtiendo el orden inicial. En la repetición solo un control de preparación registró limitación y se midió de nuevo la pareja. La tabla recoge la segunda pasada. Las columnas indican base / candidata.

| Carga | Preparación compilada | Con DOM compilado | Preparación directa | Con DOM directo |
| --- | ---: | ---: | ---: | ---: |
| Cadena 4 096, archivo de 27 571 bytes | 768 / 768 | 2 176 / 2 048 | 26 616 / 26 900 | 26 680 / 26 884 |
| 4 096 + 1 024 y | 768 / 768 | 2 304 / 2 176 | 27 432 / 27 540 | 27 348 / 27 620 |
| 4 096 + 1 024 y con k | 768 / 768 | 2 560 / 2 304 | 27 256 / 27 584 | 27 444 / 27 704 |
| 10 000 homónimos | 896 / 896 | 3 456 / 3 456 | 28 080 / 28 612 | 28 144 / 28 436 |
| 0 + 24 000 únicos con k | 1 792 / 1 792 | 8 896 / 8 892 | 39 876 / 40 536 | 39 924 / 40 256 |
| 1 + 32 768 únicos | 1 792 / 1 792 | 6 312 / 6 312 | 38 904 / 39 912 | 38 856 / 39 920 |
| Largo, únicos con k | 1 536 / 1 536 | 4 668 / 4 668 | 36 248 / 36 692 | 36 276 / 36 544 |
| Login estático | 768 / 768 | 768 / 768 | 26 696 / 26 944 | 26 600 / 27 092 |
| Login interactivo | 768 / 768 | 768 / 768 | 26 484 / 26 972 | 26 660 / 26 896 |
| Registro | 768 / 768 | 768 / 768 | 26 604 / 26 936 | 26 556 / 27 032 |
| Panel | 768 / 768 | 768 / 768 | 26 680 / 26 936 | 26 712 / 26 868 |
| Flexbox | 1 664 / 1 664 | 5 360 / 5 360 | 37 492 / 38 256 | 37 592 / 38 372 |

En la repetición, el pico compilado bajó en 18 entradas, fue igual en 19 y subió en dos bajo el nombre largo (+4 KiB con nombres únicos y +24 KiB con `y` y un hijo). En directo, con la CLI y el intérprete incluidos, subió en las 39 entradas, con mediana de +308 KiB. El control de preparación directa ya aumentó una mediana de 332 KiB. Estos máximos corresponden a procesos distintos y no se pueden restar para aislar la memoria del DOM.

### Comparación de las nueve etapas

Pasaron las 19 pruebas anteriores y `dom.html.TestOpenIndex`, el formato de 48 archivos, la comprobación de ambos paquetes, el bloqueo, los originales de AetherUI, los nueve ejemplos en ambos modos y los cuatro rechazos de propiedad y privacidad. Las semillas, recuentos y [ocho huellas SHA-256](#mediciones-y-huellas) de entrada, referencia y ambas salidas coincidieron con los de la etapa 9 de la base. En cada serie se rechazaron 61 cambios de filas, 40 copias inválidas de coincidencias y 80 de declaraciones.

| Serie | Casos HTML | Filas HTML por modo | Total por modo | Diferencias |
| --- | ---: | ---: | ---: | ---: |
| Habitual | 2 522 | 13 092 | 172 505 | 0 |
| Ampliada | 5 532 | 42 468 | 770 333 | 0 |

Los tiempos de los consumidores completos incluyen su E/S. En la serie habitual fueron 17,836 s y 40 508 KiB en directo, 0,169 s y 8 320 KiB en compilado. En la ampliada fueron 179,913 s y 101 536 KiB en directo, 1,788 s y 54 448 KiB en compilado. Coincidieron con otros controles.

La evidencia de C se conservó por separado en `indice-html-c-evidencia.zip`, SHA-256 `1e60c527ad7b71b01ae19a660369bb7f5b53433d119c39cd785030915be95f6b`. Incluye el manifiesto, los cambios respecto a `898934b`, los programas de reproducción, las muestras, los resúmenes por orden, los contadores y los registros. Se verificaron sus huellas y la reconstrucción de los 97 archivos en una carpeta nueva.

### Validación independiente de D

**PASS** sobre el manifiesto de 97 archivos `03162f4eeb6bbdc94b092c7092d1dccd82d9922e6acab30bc38394bc4338ab67`, antes de añadir este dictamen, con el paquete `a11c193d158a16ce41a4e21ad435422f8ae47f8b6abf64fc78c051425b623ecb`. D verificó el bloqueo, el formato de 48 archivos, los costes, la confianza y las 20 pruebas. Repitió `bash scripts/check.sh --both`. Coincidieron las ocho huellas de la etapa 9, las 172 505 y 770 333 filas por modo y los recuentos HTML. Se detectaron las 61 alteraciones y las 40 y 80 copias inválidas en cada serie. Pasaron los nueve ejemplos y cuatro rechazos externos. El consumidor ampliado empleó 171,988 s y 101 600 KiB en ejecución directa, 1,604 s y 54 644 KiB en compilada.

D confirmó los 49 perfiles de contadores por revisión, la simulación de [#10](https://github.com/Hackerprod/Nexo/issues/10) y la detección de once mutaciones. Una prueba propia con 173 claves de igual hash vació dos veces 512 celdas. Otras 202 operaciones, con semilla `412062026`, dieron 26 817 filas idénticas a AetherUI en ambas revisiones y modos. También se comprobaron 32 768 niveles y 1 024 grupos de homónimos, incluso con pila nativa de 512 KiB. No hubo reservas en 547 105 llamadas a `Current`, 539 963 a `Locate`, 85 488 a `LocateValue`, 484 430 a `Close` y 23 548 a `Key.Hash`.

En la repetición de D mejoraron las 34 cargas en ambos órdenes. La candidata ganó 670 de 684 parejas compiladas sin limitación de CPU, incluidas 24 parejas adicionales del panel. Con 4 096 antepasados y 1 024 pares simples, las medianas e intervalos intercuartílicos fueron 7,975 [7,032–9,632] y 1,092 [0,927–1,331] ms por análisis. La mediana del cambio por pareja fue −86,2 %, con −85,7 % y −87,4 % por orden. Con hijo fue −85,6 %. En la cadena sin hermanos el cambio fue −19,9 % con fuente construida y −9,1 % con archivo.

D obtuvo dos series de picos residentes sobre 39 cargas. Repitió las parejas afectadas por limitación de CPU. En ambas la mediana de la diferencia compilada fue 0 KiB y tres cargas subieron 4 KiB. En directo la mediana aumentó 368 y 352 KiB. La preparación sin análisis aumentó 300 y 384 KiB. Esas diferencias corresponden al proceso completo.

La coordinación repitió por separado la serie ampliada con GCC y ASan + UBSan, incluida la comprobación de fugas, y una ejecución nativa con pila de 512 KiB. Las dos dieron la huella publicada de la serie ampliada. Otro consumidor contrastó 106 199 entradas, con 1 275 001 filas por modo, en ejecución directa, compilada y con los mismos detectores. En 347 páginas y 2 428 entradas de texto literal, el orden, el identificador y los bytes de 6 550 elementos `style` coincidieron con `dom_style_source` de AetherUI.

En una copia de prueba con hash fijo 65 535, los 1 384 documentos de la traza de cierres conservaron 106 509 filas al analizar y otras tantas al reemplazar, tanto en ejecución directa como compilada. Con el hash de producción y 4 096 antepasados, la instrumentación independiente del C generado contó 1, 4, 5, 9 y 3 lecturas adicionales de celdas por repetición para pares simples, pares con hijo, cierre de antepasado, dos nombres alternos y homónimos anidados. Se midieron 0, 1, 2, 256, 512 y 1 024 repeticiones. La tabla permaneció en 8 192 celdas. Esta mejora local no resuelve [#10 en Nexo](https://github.com/Hackerprod/Nexo/issues/10).

Se volvieron a comprobar los originales y la revisión de Nexo. Las incidencias [#23](https://github.com/Hackerprod/Nexo/issues/23) y [#24](https://github.com/Hackerprod/Nexo/issues/24), confirmadas durante la preparación del registro de propiedades, afectan a listas constantes. Este índice utiliza listas mutables de enteros.

## Etapa 9 · Lectura de declaraciones CSS y estilos en línea

### Ejecución de C

[Plan aprobado por B](docs/etapas/09-declaraciones-plan.md), SHA-256 `ac52fb5496c7a0cc8757a0744ef5beaefd74f0362fc95573c058bca2db8bcbe0`. Base de Nexo.UI `557ba5244810e1afa57436ab02707f06a8b999de`. El manifiesto de los 96 archivos de la copia probada, antes de actualizar este registro, dio `1405c60b0eb402018ea359e3ba4b32b102c6bedfda11f6cdc44a394a54701930`. En el bloqueo del consumidor solo cambió la huella SHA-256 del paquete `ui`, ahora `4ab69b18199bda517ebad514c9ec25d5989da047a0bd10199e4ebe61a7b2ada8`.

Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, igual a `nexo.rev` y a `origin/main` tras actualizar el clon independiente. AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Linux 6.18.64 x86-64, AMD EPYC 9V74, glibc 2.41, GCC y G++ 14.2.0, Python 3.12.14. Comandos desde la raíz de Nexo.UI.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
command -v nexo
nexo version
cat nexo.rev
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
sha256sum docs/etapas/09-declaraciones-plan.md
(cd tests && nexo lock && nexo lock --check)
git diff -- tests/nexo.lock
nexo fmt . --check
nexo check --costs
nexo check --trust
git ls-files -co --exclude-standard -z | sort -z | xargs -0 sha256sum | sha256sum
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --both
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

### Cobertura y comparación

Pasaron el formato de los 48 archivos Nexo, la comprobación de ambos paquetes, el bloqueo y las 19 pruebas internas. Las siete nuevas cubren la búsqueda acotada del NUL, UTF-8, escapes, colas de token, componentes exteriores, fases de `var()`, enmascarado y publicación atómica. Los [controles del consumidor](tests/declarationchecks.n) comprobaron la vida de los resultados tras cambiar o destruir la fuente y el documento, la identidad de nodos ajenos o antiguos, el atributo vacío o ausente, elementos separados, lecturas sin mutación, límites inline e índices de byte inválidos.

El [catálogo](scripts/declaration_cases.py) se genera una vez por serie. El [adaptador](tests/declaration_reference.cpp) y el [consumidor](tests/declarationcases.n) reciben los mismos intervalos, incluidos NUL internos. El [comparador](scripts/compare.py) comprueba el esquema y coteja cada canal por flujo. Se excluyen las cabeceras de sección.

| Etapa | Habitual, run | Habitual, build | Ampliada, run | Ampliada, build |
| --- | ---: | ---: | ---: | ---: |
| 1 · Geometría y cajas | 8 390 | 8 390 | 8 390 | 8 390 |
| 2 · Flex | 4 369 | 4 369 | 89 795 | 89 795 |
| 3 · Longitudes | 3 415 | 3 415 | 21 415 | 21 415 |
| 4 · Colores | 7 360 | 7 360 | 34 351 | 34 351 |
| 5 · DOM | 4 585 | 4 585 | 13 674 | 13 674 |
| 6 · HTML | 13 092 | 13 092 | 42 468 | 42 468 |
| 7 · Selectores | 88 784 | 88 784 | 264 430 | 264 430 |
| 8 · Coincidencias | 10 368 | 10 368 | 30 068 | 30 068 |
| 9 · Declaraciones | 32 142 | 32 142 | 265 742 | 265 742 |
| Total | 172 505 | 172 505 | 770 333 | 770 333 |

Cero diferencias por modo. En las etapas 2 a 8 se mantuvieron las semillas `72134`, `39173`, `48197`, `5052026`, `6062026`, `0x5E1EC707` y `827031`. Las 2 248 consultas de coincidencia habituales pasaron a 5 448 en la ampliada, incluidas las 3 200 aleatorias.

Los 3 942 casos habituales de declaraciones incluyen los 41 fragmentos léxicos por separado y sus 1 681 parejas, los 128 bytes ASCII en ocho posiciones, Unicode, escapes, comentarios, nombres ordinarios y personalizados, prioridades, recuperación y atributos de DOM y HTML. Los 11 cuerpos de RegistrationView conservaron sus blancos y sus 45 declaraciones tanto por separado como tras buscar anfitriones con los 11 preámbulos y el HTML original. Nueve consultas dieron un anfitrión. Las otras dos, `.submit-button` y `.submit-button.highlighted`, dieron cero con la clase sin interpolar.

La ampliada reunió 8 972 casos. La semilla `927031` añadió 5 000 fuentes distintas de hasta 256 bytes. En 2 566 se publicaron elementos sin errores léxicos ni segmentos mal formados. Hubo 2 407 con errores y en 890 se comprobó la publicación de un elemento tras un segmento mal formado. Las 30 cargas adicionales cubrieron los dos lados de los límites de 16 MiB y 65 536 segmentos, NUL temprano y en el límite, concurrencia de ambos errores, segmentos vacíos y mal formados, 20 000 bloques, 10 000 llamadas anidadas de `var()`, 10 000 identificadores y 10 000 comas exteriores, nombres, comentarios y URL de 200 000 bytes y una secuencia de 45 000 escapes. Las recetas de límites verificaron cada elemento internamente antes de comparar los recuentos.

En cada serie se rechazaron las 61 alteraciones de filas, las [40 copias inválidas de coincidencias](scripts/match_negative.py) y las [80 de declaraciones](scripts/declaration_negative.py). Las últimas incluyen daños individuales de cada modo y errores idénticos en los tres canales, como posiciones dentro de UTF-8, recuentos imposibles, desorden y pérdida del salto final. El [consumidor aislado](scripts/examples.py) comprobó los nueve ejemplos por separado y los ejecutó juntos en los dos modos sin AetherUI. La nueva salida fue `2 color var(--Ink) true true true`. Se conservaron los rechazos `NX-E0201` y tres `NX-E1308`.

En una comprobación temporal del transporte, cada modo aceptó un control válido y rechazó diez variantes defectuosas. Incluían una sección ausente, desconocida o vacía, una operación desconocida, un identificador repetido, UTF-8 inválido, hexadecimal ilegible, un índice dentro de un escalar, un índice negativo y una línea sobrante.

### Originales y enlaces verificados

El [puente](tests/declaration_bridge.cpp) incluyó `style_source_compiler.cpp` una vez para llamar a sus cinco auxiliares internos. Su objeto se compartió con las etapas 7 y 9. El [registro privado sellado](tests/declaration_compiler.cpp) contrastó `compile_declarations`, `style_source_compile_inline` y `style_source_compile` mediante cuerpos equilibrados. Se verificaron el orden, los descartes de nombres desconocidos, la prioridad, el vector de contenido de hoja, los dos nombres de backdrop, la alternativa original de propiedades personalizadas, el recorte específico de `str_trim`, una propiedad individual diferida y la aceptación y rechazo de abreviadas pendientes. Fallar por bytes o segmentos dejó intactos los centinelas, el presupuesto y el contador de reglas.

Se compilaron los originales con C++20, aserciones activas, `-pthread -ffunction-sections -fdata-sections` y `-Wl,--gc-sections`. La referencia de declaraciones se ejecutó en la localidad C. Cada nombre de la última columna corresponde a un objeto `.o`.

| Ejecutable o fuente | Resultado | Objetos enlazados |
| --- | --- | --- |
| `test_important_tokens.cpp` | 456 comprobaciones | `css_variable_tokens` |
| `test_pending_declaration_syntax.cpp` | 50 válidos, 41 inválidos, profundidad, fin y presupuesto | `css_variable_tokens` |
| `test_shorthand_compiler.cpp` y `declaration_compiler.cpp` | 125 comprobaciones del original y contraste del registro | `style_source_compiler`, `selector_parser`, `rule_index`, `media_condition`, `css_variable_tokens`, `css_length`, `linear_gradient`, `color_rgba`, `aether_abi` |
| `test_background_layers.cpp` | Salida 0, sin resumen numérico | `background_layers`, `linear_gradient`, `color_rgba`, `css_variable_tokens`, `css_length`, `aether_abi` |
| `test_css_variable_boundaries.cpp` y [`declaration_strings.cpp`](tests/declaration_strings.cpp) | 57 991 comprobaciones y cuatro funciones de cadenas | `css_variable_tokens`, `variable_resolver`, `frozen_runtime_metadata`, `frozen_c_string` |
| `declaration_reference.cpp` | Referencia de ambas series | `style_source_compiler`, `css_variable_tokens`, `selector_parser`, `selector_matcher`, `aether_abi`, `document_node`, `element_node`, `node`, `html_parser` |

Los cinco originales nuevos se ejecutaron completos. De `test_css_variable_strings.cpp` se ejecutaron únicamente `string_decoder`, `identifier_decoder`, `lexical` y `string_hex_spans`. El símbolo `FrozenCString::view()` del resolutor requirió `frozen_c_string.o`. Los casos de `test_css_component_consumers.cpp`, `test_custom_property_case.cpp`, `test_important.cpp` y `test_stylesheet_eof_compiler.cpp` sirvieron para preparar entradas dirigidas. La sustitución de variables, las gramáticas de propiedades y el cálculo de estilos siguen fuera de la biblioteca.

En pruebas adicionales con copias temporales instrumentadas, los bytes y el orden de 455 entradas de prioridad y 91 de sintaxis pendiente coincidieron con el catálogo. El único caso de prioridad fuera de UTF-8 comienza por `FF` y se ejecutó en el original. También se comprobó la presencia de las 80 fuentes representables distintas entre 88 capturadas en las cuatro funciones de cadenas y de 70 entradas entre las 73 pruebas de URL de `test_background_layers.cpp:23–75`. Las restantes contienen UTF-8 inválido.

Otra serie temporal combinó las 512 variantes de mayúsculas y minúsculas de `important` con escapes de seis cifras y CRLF por letra. Se compararon la palabra de 81 bytes y la que añadía una letra, los valores de propiedades personalizadas con este marcador, escapes en los límites de escalares y consultas en fronteras UTF-8 dentro de tokens. Los 2 706 casos dieron 10 674 filas idénticas por modo, con SHA-256 `da43ebf2876b846664707df36cccc3b68d89de2e6e6c99f4735fd0a9fe364141` para cada salida con su cabecera.

### Costes, confianza y carencias

En [el lector de bloques](declaration/block.n), una pasada identifica los comentarios y otra separa los segmentos. Se prepara un búfer de enmascarado solo al encontrar un comentario, conservando cada LF y el número de bytes. Las pasadas de nombre, prioridad, detección y validación trabajan sobre intervalos disjuntos entre declaraciones. Cada apertura añade como máximo un marco por pasada y cada cierre lo retira una vez. Los nombres y los escapes se leen por índices de byte. El reconocimiento de la palabra `important` limita la decodificación a 81 bytes, el máximo de nueve escapes con sus terminadores CRLF. Los intervalos de los resultados conservan su almacenamiento aunque se suelte el dueño original.

Para N bytes efectivos, D de profundidad, K elementos y Z bytes de resultados, el trabajo amortizado es `O(N + K + Z)` y el espacio con los resultados es `O(N + D + K + Z)`. La búsqueda de `style` añade `O(log(A + 1))` para A atributos. Ningún recorrido ni liberación depende de una pila de llamadas proporcional a la entrada. No se garantiza recuperación si se agota la memoria.

`nexo check --costs` verificó que `TokenAt` y `HasVariable` no reservan. Las pilas crecen con `Push` solo al abrir bloques, con raíz implícita en `ValidPending`. El enmascarado puede reservar al convertir a bytes y a texto. Los decodificadores pueden ampliar su búfer y materializar una cadena. Los resultados pueden reservar al cortar textos y ampliar listas de declaraciones, componentes o partes. Se transfieren las listas con `move` y se reciben los bloques por `view`. `nexo check --trust` no encontró módulos de confianza ni bibliotecas de C. Enumeró 17 operaciones de memoria de la biblioteca estándar al comprobar el paquete completo.

En la revisión probada se reprodujeron las siguientes carencias de Nexo. Las tres primeras se abordan en el [auxiliar UTF-8](https://github.com/Hackerprod/Nexo.UI/blob/898934b3ed0f185598029cdfc09435a71caf9509/declaration/textual.n) sobre `String` válido.

- [#7](https://github.com/Hackerprod/Nexo/issues/7). `Bytes.PushScalar` dio `NX-E1402`. `Emit` añade directamente entre uno y cuatro bytes por escalar válido.
- [#8](https://github.com/Hackerprod/Nexo/issues/8). `String.ScalarAt` dio `NX-E1402`. `Scalar` usa `ByteAt` en una frontera comprobada y avanza por los bytes de continuación.
- [#9](https://github.com/Hackerprod/Nexo/issues/9). `Bytes.Append` con una porción de `String` dio `NX-E0102` al exigir `Slice<U8>`. `Identifier` usa `ByteAt` y `Push` para los tramos literales cuando un escape exige decodificación. Las entradas sin escapes pueden compartir el texto original.
- [#13](https://github.com/Hackerprod/Nexo/issues/13). `SliceBytes` copia el intervalo en `run`. Se evita cortar la fuente completa antes de buscar un NUL.
- [#16](https://github.com/Hackerprod/Nexo/issues/16). `String.IndexOf` no permite acotar el fin de la búsqueda. Para fuentes mayores que el límite se buscan bytes por tramos completos de UTF-8.

Se mantienen los antecedentes [#3](https://github.com/Hackerprod/Nexo/issues/3), [#4](https://github.com/Hackerprod/Nexo/issues/4), [#5](https://github.com/Hackerprod/Nexo/issues/5) y [#6](https://github.com/Hackerprod/Nexo/issues/6).

### Mediciones y huellas

Un consumidor aislado de `nexo build` repitió 32 768 veces el par `--Ink:x/**/y; COLOR:var(--Ink) !important;`, para un total de 1 376 256 bytes y 65 536 declaraciones. Tras un calentamiento, se cronometraron 21 llamadas a `Parse` con `std.time.Ticks`. La creación de la fuente y la verificación posterior de todos los elementos quedaron fuera de esos intervalos. La mediana fue 126,759 ms, el mínimo 67,896 ms y el máximo 170,826 ms. El proceso completo duró 2,770 s y alcanzó 12 372 KiB de memoria residente.

Las mediciones del consumidor agregado incluyen ejecución y E/S. Excluyen la compilación, la generación de catálogos y la comparación. Se usaron el reloj monotónico y el máximo residente del proceso hijo en Linux. Hubo otras tareas en paralelo. No se imponen umbrales de tiempo.

| Serie | Modo | Segundos | Pico residente en KiB |
| --- | --- | ---: | ---: |
| Habitual | run | 20,216 | 40 140 |
| Habitual | build | 0,187 | 8 320 |
| Ampliada | run | 163,624 | 100 744 |
| Ampliada | build | 1,541 | 54 484 |

Las huellas abarcan los archivos completos de cada serie, incluidas sus cabeceras. Las primeras etapas admiten representaciones textuales distintas de valores numéricos equivalentes. Cada fila de la etapa 9 se exige idéntica byte por byte.

| Serie | Canal | SHA-256 |
| --- | --- | --- |
| Habitual | `input` | `8d57825bd83c7db7d108be0086159afa30c546df3071b15fb9880f26e56260b5` |
| Habitual | `expected` | `1c7a94f1d1c89c4f3285022f7399fa9917bc6eecaa5e3db3a84324e2310193d1` |
| Habitual | `run` | `0d564232b2f22066e6431705ce57f861a01e912877d8b2b2a5174efda9f13c83` |
| Habitual | `build` | `0d564232b2f22066e6431705ce57f861a01e912877d8b2b2a5174efda9f13c83` |
| Ampliada | `input` | `6e410cdef1d1eeb5a25c32738b93949018d3843c47dba0f03ebafedcfb378bd8` |
| Ampliada | `expected` | `481419dfaca6cede6664e1092f4a8079aa97a8f97e0aa9a4f675bb1d8e181920` |
| Ampliada | `run` | `c44765abd33e84ccc2cdf303fbacd4eceb2c3e279f3af78a81876a0079596f1f` |
| Ampliada | `build` | `c44765abd33e84ccc2cdf303fbacd4eceb2c3e279f3af78a81876a0079596f1f` |

Ambos árboles originales quedaron sin cambios.

### Corrección tras la revisión de D

D emitió `FAIL` sobre el manifiesto `c05fc283475b8ff4bbbf8ab860db80fbd720ea2a62d3163ea3dc382023d2b4fa`, paquete `a789cfb7ae8ca5f8725d2ba3498a1b06d068257f641727c1604989f0a0cbbe33`. Encontró una copia proporcional a la cola descartada y tres corrupciones de esquema que pasaban si se repetían en todos los canales. Los recuentos, huellas y mediciones anteriores corresponden a la repetición completa tras corregirlos.

En [`EffectiveBytes`](declaration/block.n), `IndexOf` busca el primer NUL directamente si el texto cabe en el límite. Para textos mayores se examinan tramos disjuntos que empiezan en 16 bytes y duplican su anchura hasta 64 KiB. Cada extremo se retrasa como máximo tres bytes para respetar UTF-8. La suma de las longitudes examinadas es lineal en el prefijo efectivo, incluso si `SliceBytes` copia cada tramo. Se comprueba el byte del límite por separado. Si la cola descartada supera al prefijo, `Append` sobre texto vacío permite conservar solo el prefijo al liberar la fuente en la revisión probada. `nexo check --costs` muestra tres posibles reservas en `Effective` contando la de los tramos, el corte del prefijo y su copia condicional.

`TestEffectiveBytes` cubre los cortes, el primer NUL, su ausencia antes del límite y un escalar que atraviesa los 16 MiB. Una copia aislada de las funciones de búsqueda superó otras 38 112 consultas por modo, con ocho patrones de texto, terminaciones de distintas anchuras y desplazamientos entre −8 y 14 alrededor de los bordes. Se aceptaron exactamente 16 777 216 bytes con y sin NUL a continuación. Se rechazaron un byte más, los tres cortes interiores de un escalar de cuatro bytes y 48 MiB sin NUL. Con 11 mediciones tras un calentamiento, la mediana de la búsqueda y extracción con el NUL justo en el límite fue de 6,368 ms en `run` y 0,304 ms en `build`.

Para `x:1`, un byte cero y colas de 0, 256, 65 536, 1 048 576, 16 777 216 y 33 554 432 bytes, se tomaron 21 mediciones de ocho llamadas a `Parse` tras calentar otro grupo. La fuente se construyó fuera del intervalo. En `run`, las medianas por llamada con las dos mayores colas bajaron de 1 187 319 y 1 467 680 ns a 72 281 y 76 742 ns. En `build` dieron 373 y 378 ns tras el cambio.

En otra ejecución con `MALLOC_MMAP_THRESHOLD_=65536 strace -f -e trace=mmap,mremap,munmap,write`, dos escrituras delimitaron ocho lecturas por tamaño tras construir la fuente. Para las colas de 1, 16 y 32 MiB había ocho llamadas a `mmap` anónimas privadas de lectura y escritura en cada grupo de `run`. Reservaban 1 052 672 bytes por llamada para 1 MiB y 16 781 312 para las otras dos. Tras la corrección hubo cero en ambos modos. Esta observación no mide las reservas pequeñas del montón. La validación habitual funciona sin `strace`.

El [comparador](scripts/compare.py) exige el extremo completo de los prefijos numéricos publicados y comprueba los pares admitidos de `Kind` y `Serialization` para tokens y componentes. También verifica si los intervalos omitidos pueden alojar los segmentos declarados. Los [controles de copias](scripts/declaration_negative.py) pasaron de 68 a 80. Se incluyen `12px` con `NumericEnd = 1`, decimales y exponentes truncados, `Other` con `Whitespace` o `Ident` y cambios del índice de segmento incompatibles con los separadores presentes.

En una comprobación temporal se observaron 24 pares de tipo y categoría en la referencia ampliada. Los otros 176 se probaron sobre una fila de secuencia, una de componente y una de consulta aislada. Se rechazaron los 528 cambios simultáneos de los tres canales. Con signos, enteros, fracciones, exponentes y unidades, incluidos comienzos y finales multibyte, se admitieron los 480 extremos numéricos exactos y se rechazaron los otros 4 328.

### Validación independiente de D

**PASS** en la segunda revisión del manifiesto de 96 archivos `8f4ba7f27337b24ebc2c9137edd1bb0f69b03a30426378e925c0965f5e04bab4`, antes de añadir este dictamen. El paquete probado es `4ab69b18199bda517ebad514c9ec25d5989da047a0bd10199e4ebe61a7b2ada8`. La repetición independiente de `bash scripts/check.sh --both` terminó sin diferencias en 172 505 y 770 333 filas por modo. Coincidieron las ocho huellas con las de C. Pasaron las 19 pruebas internas, los originales previstos, nueve ejemplos, cuatro rechazos de propiedad y privacidad y, por serie, 61 alteraciones de filas y 40 y 80 copias inválidas de las etapas 8 y 9.

D repitió la validación de la etapa completa. Los casos de NUL con tres bytes efectivos y 16 MiB de cola pasaron de 42 568 KiB sin análisis y 58 932 KiB con análisis a 42 472 y 42 612 KiB, respectivamente, en ejecución directa. El comparador rechazó los fallos que motivaron la primera devolución, 98 563 sustituciones de extremos numéricos y 176 combinaciones incompatibles de categorías.

Las dos baterías adicionales de D, con semillas `721114` y `927114`, aportaron 6 549 y 18 032 casos con 126 411 y 59 046 filas idénticas por modo. Otras siete entradas cubrieron hasta 100 000 funciones `var()` y 299 997 aperturas mixtas. Las comprobaciones adicionales de fronteras, NUL y UTF-8 sumaron 520 en ejecución directa y 540 en el ejecutable. El adaptador C++ con los originales y el C emitido por Nexo pasaron por separado 451 228 filas de declaraciones con sanitizadores sin avisos. D reprodujo las carencias [#7](https://github.com/Hackerprod/Nexo/issues/7), [#8](https://github.com/Hackerprod/Nexo/issues/8), [#9](https://github.com/Hackerprod/Nexo/issues/9), [#13](https://github.com/Hackerprod/Nexo/issues/13), [#16](https://github.com/Hackerprod/Nexo/issues/16) y [#17](https://github.com/Hackerprod/Nexo/issues/17).

Un consumidor externo comparó 1 497 433 filas por modo con el motor original. Las 105 181 entradas incluían combinaciones de tokens, 44 233 casos aleatorios con semilla `897277`, fragmentos reales, búsquedas por desplazamiento, intervalos de bloques y 449 textos HTML. Coincidieron la ejecución directa, el ejecutable y el ejecutable con GCC, AddressSanitizer, detección de fugas y UndefinedBehaviorSanitizer. En el formulario de registro se tomaron explícitamente dos reglas y se alternó la clase del botón. Coincidieron las medidas 440 × 44 y los bits del color en los tres estados. Este ensayo no implementa la cascada general.

El consumidor de la serie ampliada reprodujo las 770 333 filas y la huella de salida de la tabla con esos sanitizadores y, por separado, con una pila nativa de 512 KiB verificada en el hilo de entrada. Otras pruebas con esa pila y en ejecución directa cubrieron 200 000 funciones `var()` anidadas, 200 000 escapes en nombres y URL, el límite de bytes con escalares multibyte y 65 536 segmentos. Al preparar la prueba de pila, una ruta errónea de un adaptador de GCC produjo una atribución incorrecta de la causa en la CLI de Nexo, registrada en [#17](https://github.com/Hackerprod/Nexo/issues/17). La prueba se repitió con la ruta corregida.

Comprobé por separado la retención de memoria en el ejecutable. Cada una de doce entradas distintas contenía tres declaraciones, dos con valores de más de 23 bytes, un NUL y 16 MiB de sufijo. Conservé los doce bloques y verifiqué nombres, valores y el total de 2 282 bytes efectivos tras liberar las entradas. La mediana del máximo residente de tres procesos por configuración, medida con `wait4`, bajó de 213 720 KiB en `a789cfb7` a 33 664 KiB en `4ab69b18`. Un único bloque alcanzó 33 408 y 33 544 KiB, respectivamente. El control reproduce las diferencias de almacenamiento de [#13](https://github.com/Hackerprod/Nexo/issues/13).

Por último, comparé la versión de desarrollo `f8703404`, con un marco inicial, y la candidata `4ab69b18`, con la raíz implícita. Al contar llamadas internas mediante `NX_COUNT` en una copia del C generado, el bloque de 45 declaraciones formado con los once cuerpos de `RegistrationView.view.css` pasó de 50 a 5 reservas. Para `ValidPending("1px")` se pasó de una a cero. El contador incluye las reservas internas de Nexo, incluso las que aprovechan memoria ya solicitada al sistema. En 28 parejas alternadas de 6 600 lecturas, la mediana de CPU fue de 213 y 204 ms, respectivamente. Otro bloque de siete propiedades pasó de 247 a 265 ms en 54 000 lecturas. Los tiempos varían con la carga y el orden de ejecución. La mejora reproducible es la reducción de reservas.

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
