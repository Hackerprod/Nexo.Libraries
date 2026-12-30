# Nexo.Math 0.1.0 · reanudación de la comparación de compiladores

**Apéndice de A para revisión de B, 30 de diciembre de 2026.** Se propone continuar únicamente la primera comparación de [la migración](propuesta-migracion.md), con el [dictamen de B](validacion-propuesta-migracion.md) y el [banco publicado](banco-migracion.md). El corte `e66ce620690933de26cf6b4b7f13a56986e20192` acredita la [interrupción](interrupcion-migracion.md). Hay **0 de 36 casos seleccionados**. Este documento no añade mediciones.

## Punto de partida inmutable

Desde `Nexo.Math/`, verificar el expediente antes de abrir una ventana y al publicar cada tramo.

```sh
sha256sum -c pruebas/resultados/interrupcion-migracion/corte-banco.sha256
PYTHONPATH=pruebas python -B -c 'import interrupcion; print(interrupcion.verificar())'
```

Exigir `interrumpido`, 0 aceptados, **846 filas y 29 eventos**. El [lector](../pruebas/interrupcion.py) debe reproducir incluso la excepción. Conservar por separado, byte a byte, el [inventario](../pruebas/resultados/migracion/inventario.json), el [corte del banco](../pruebas/resultados/interrupcion-migracion/corte-banco.sha256) de `3ac7537a116d929ac55fd82b6638d75e4e65d4ed`, la salida, las condiciones, los diagnósticos y estos tres originales.

| Archivo | SHA-256 |
|---|---|
| [Plan](../pruebas/resultados/migracion/series/compilador/plan.json) | `f3eca033899f59e1117797520f2148484e892b69eaf8ae90d7dc4cd96aabc6fa` |
| [Muestras](../pruebas/resultados/interrupcion-migracion/registros/muestras.csv) | `8bfc9481c27a40f77055e6870553f05782bb1433c34fd0717b7188fd82949dfd` |
| [Condiciones](../pruebas/resultados/interrupcion-migracion/registros/condiciones.jsonl) | `388e5827cdd6cb8a0704aa79c370f3dbef3babb6ed6c368100367c00ea4b97fd` |

| Caso según el orden de `pares` | Lo que se conserva de la etapa 0 en CPU 3 | Próxima oportunidad |
|---|---|---|
| 1–7, `V3-dot` a `MM-32x32x32-nueva` | 828 filas, 14 intentos completos. Las 672 observaciones de serie duraron al menos 100 ms. Dos excesos de MAD por caso | Etapa 1, CPU 2 |
| 8, `MM-128x128x128-reuso` | 18 filas, último inicio sin fin. Falló el crecimiento de Y. Ni un bloque de serie | Agotar esta condición como fallida. Solo tras comprobar el trabajo, etapa 1, CPU 2 |
| 9–36, `MM-128x128x128-nueva` a `Axpy` | Sin ejecutar | Completar **primero** la etapa 0 en orden, CPU 3 |

No insertar un cierre retrospectivo ni volver a invocar `medir --serie compilador` desde cero. Conservar X en b87b8031 e Y en 07ac8865 sobre los 253 archivos de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. Cubrir 20 casos principales, QR de órdenes 16, 48 y 96 en las tres variantes, dos Bareiss, Suma, LogSumExp, Determinante, Pares y, aparte, Axpy de destino base frente a v3. Reutilizar por huella los controles de 4badaa41, contratos, consumidores, oráculos, memoria instrumentada, componentes con cero repeticiones y comparadores Eigen y nalgebra ya acreditados. Ninguna campaña histórica se reabre.

## Qué hacer ante un crecimiento fallido

En Y, con 176 y 352 repeticiones, los cocientes archivados fueron 1,2274, 1,8605 y 1,1404. **La mediana 1,2274039579938505 sigue fuera de rango.** Al dividir las sumas `usuario + sistema` de cada pareja de las seis últimas filas se obtienen 1,2203, 1,8568 y 1,3104. Por ejemplo, el primero es `417618 / (340266 + 1950)`. También varía el consumo de CPU del hijo entero. Las sumas por bits coinciden. Estas observaciones no identifican la causa.

1. Ante cualquier fallo detener el intento y la ejecución, registrar filas, salidas y excepción exactas, cerrar el tramo con error y auditarlo. Una salida inválida, error de proceso, cambio de identidad, de carga o afinidad, discrepancia de oráculo o pérdida de evidencia bloquea la continuación. Nunca capturar errores genéricos como ruido.
2. Solo estudiar el paso a la contingencia si el lector reconstruye exactamente `("crecimiento", lado, razones)` con los tres pares íntegros del lado afectado, orden y datos previos válidos y ninguna fila posterior. Exigir un diagnóstico de trabajo independiente de los relojes, asociado a los dos ejecutables, sus entradas y el número de repeticiones. Conservarlo junto al rechazo y someterlo a revisión antes de seguir.
3. Para este caso comprobar en el C y el desensamblado originales el bucle de [Products y Matrix](../benchmarks/nexo/main.n), la alternancia, la llamada o cuerpo integrado de [Gemm y RowsProduct](../dense.n) y el consumo entre lecturas. Con `op=6`, `alpha=1`, `beta=0` y columnas contiguas deben efectuarse 176 y 352 productos, 88 y 176 por banco. Son 369.098.752 y 738.197.504 multiplicaciones escalares y 2.883.584 y 5.767.168 componentes consumidas. Para 176 y 352 repeticiones, los controles de ambos lados deben ser `13894567573799829504` y `13899071173427200000` respectivamente.
4. Para verificar esos recuentos, usar fuera de la campaña copias instrumentadas del C de X e Y con contadores enteros de llamadas, bancos, actualizaciones y componentes realmente recorridas. Publicar parche, órdenes, huellas y salidas de una ejecución por lado y carga, sin aprovechar tiempos. Contrastar con el flujo del binario original y las respuestas exactas. La [sonda previa](../pruebas/resultados/migracion/destino/memoria/memoria.json) acredita cero reservas en ese intervalo, pero no cuenta productos. En otro caso fallido exigir la misma comprobación adaptada a su unidad, incluido el consumidor. Un contador del bucle exterior por sí solo es insuficiente.

Si falta trabajo, falla el control o subsiste duda sobre la ejecución, **parar**. Si el único fallo comprobado es temporal, conservarlo como tal y autorizar por acta el siguiente tramo. Se pierde esa condición completa, incluidos los pares de X. El caso vuelve a pasar todas las puertas en la próxima CPU prevista. Repetir el diagnóstico ante un nuevo rechazo, reutilizando únicamente comprobaciones idénticas por huella y carga. Sin otra condición válida, queda inconcluso.

## Secuencia, coste y pausas

Mantener el orden de inserción, primero etapa y luego caso. En la etapa 1 tratar los ocho pendientes conocidos y los que queden del resto. En adelante recorrer solo los pendientes. Usar el primer intento admisible por caso, sin elegir por rapidez, cociente, núcleo o presión. Conservar incluso una selección desfavorable. Si aparece un defecto de integridad, invalidar el dictamen y bloquear el cierre.

| Etapa principal | CPU | Factor | Objetivos inicial y por dispersión, ms | 12 bloques, s por intento | 24 bloques, s por intento |
|---|---:|---:|---:|---:|---:|
| 0 | 3 | 1 | 190 / 320 | 10,26 / 17,28 | 19,38 / 32,64 |
| 1 | 2 | 3,5 | 665 / 1.120 | 35,91 / 60,48 | 67,83 / 114,24 |
| 2 | 1 | 7 | 1.330 / 2.240 | 71,82 / 120,96 | 135,66 / 228,48 |
| 3 | 4 | 14 | 2.660 / 4.480 | 143,64 / 241,92 | 271,32 / 456,96 |
| 4 | 0 | 28 | 5.320 / 8.960 | 287,28 / 483,84 | 542,64 / 913,92 |

Previsión para reservar CPU, sin usar cocientes de rendimiento. Si ambos lados duran aproximadamente el objetivo `t` y superan el primer crecimiento, el coste de `b` bloques es `(4b + 6)t`. Añadir `6t` por lado que necesite otros dos pares de crecimiento, más calentamientos, piloto, arranque, diferencias entre lados, controles, registros y pausas. Las columnas dan por separado el intento inicial y el segundo nominal. Sumar ambos si se repite. Los 28 inicios restantes de etapa 0 y ocho de etapa 1 sumarían unos 9,6 minutos en el escenario de un solo intento válido por caso. En etapa 4, dos intentos principales costarían unos 12,9 minutos **por pendiente**. Son estimaciones, nunca límites para cortar una serie. La CPU indicada corresponde a la principal. Cada confirmación tiene su propio orden publicado.

**Aplicar sin cambios [intento](../pruebas/migracion/cronometro.py).** Fijar afinidad a una CPU y un hilo en cada biblioteca, dentro de una ventana reservada sin compilaciones ni otros cronometrajes. Dos calentamientos X,Y con dos repeticiones por hijo. Con `base` igual a los dos costes por repetición del segundo calentamiento en ns, usar `par(int(20e6 / min(base)))` para el piloto común. Con los costes por repetición del piloto fijar `n = par(int(meta / min(costes)) + 1)`. La función `par` redondea hacia arriba al par siguiente si hace falta y exige al menos dos. En X y luego en Y medir `n` antes de `2n`. Si `1,5 ≤ t(2n)/t(n) ≤ 2,7` en el primer par, basta ese par. Fuera, completar exactamente tres y exigir mediana de 1,35 a 2,8 inclusive. Solo entonces iniciar los bloques completos XYYX, YXXY, alternos desde el primero.

Mantener `std.time.Ticks`, límites de cálculo, reservas, consumo y liberaciones. Cada hijo debe tener identidad, orden, lote por repeticiones, control exacto de [esperado](../pruebas/migracion/banco.py), estado cero, ns y RSS positivos y recursos válidos. Conservar también fallos, calentamientos y controles. Aplicar en orden, con tiempos en ns y máximo cinco intentos por caso y etapa, las reglas siguientes.

- Si el mínimo de serie `m` es inferior a 100 ms, recalibrar y repetir todo con `max(1,25 × meta, 135000000 × meta / m)`. Se conserva el contador de dispersión.
- Si alguna MAD relativa a su mediana supera el 5 %, investigar. La primera vez repetir todo con `max(320000000 × factor, 1,25 × meta)`. La segunda deja el caso inconcluso en esa etapa.
- Si supera todos los controles, fijar la selección. Al cambiar de etapa reiniciar objetivo y contador solo para pendientes. Nunca rescatar filas, acumular bloques de varias series ni reiniciar el contador por una pausa.

### Programar ventanas sin seleccionar resultados

El [análisis](../pruebas/resultados/interrupcion-migracion/análisis.json) suma 7.283 de 26.709 ticks sustraídos, 27,27 %, en los 14 intentos completos de CPU 3. Los otros núcleos estaban casi ociosos. No se conoce la fracción del intento truncado. La afinidad limita dónde ejecutar, sin reservar el procesador físico.

- Guardar antes y después de cada intento UTC, reloj monotónico, CPU efectiva, afinidad, carga, cola, `schedstat` del controlador, `/proc/stat` por CPU, `cpu.max`, `cpu.stat` y PSI con su origen o ausencia. En los nuevos errores guardar también la lectura final con motivo explícito. Calcular por CPU `Δsteal / suma(Δuser,…,Δsteal)` con los primeros ocho campos del mismo intervalo. Si faltan datos opcionales, retrocede un contador o el denominador es nulo, publicar la limitación sin imputar ceros. Si falta un registro exigido, detener.
- Propuesta de planificación que se fijará antes de medir. Tras dos intentos completos consecutivos de una misma ventana con al menos 20 % de `steal` cada uno, o al aumentar `nr_throttled`, sellar el intento y dejar 60 s sin actividad del banco. Registrar causa, inicio y fin. Reiniciar la cuenta de intentos bajo presión tras la pausa. Una sola pausa de este tipo por etapa y ventana. Si vuelve a dispararse, cerrar la ventana y reservar otra con menos contención. No usar tiempos, signos, MAD ni comparaciones entre núcleos para decidir pausas. Conservar los resultados válidos incluso si disparan un aviso.
- Cerrar y auditar al acabar cada etapa y antes de cada cambio de núcleo. Al agotarse la reserva, parar entre intentos, preservando la siguiente clave, objetivo y contador. Reanudar con otra reserva en esa misma clave. Tras dos ventanas seguidas cerradas por presión persistente, publicar el balance inconcluso y requerir condiciones más estables compatibles con el plan antes de continuar. No saltar etapas, declarar agotadas condiciones sin ejecutar ni trasladar datos a otro entorno.

Como diagnóstico secundario publicar por lado y bloque `(usuario + sistema) / operaciones` en µs, su mediana, MAD y crecimiento por pareja, junto a fallos de página y cambios de contexto de `wait4`. Preservar los datos originales. Un reloj de CPU interno requeriría otra compilación e incluiría todos los hilos del proceso. Las instrucciones retiradas pueden aportar indicios en una ejecución aparte si la máquina virtual expone contadores fiables y sin multiplexación. Registrar disponibilidad y tiempos habilitado y activo. Ninguno de estos indicadores puede corregir `Ticks`, suplir la prueba de trabajo, aceptar un rechazo o sustentar por sí solo una mejora.

## Confirmación y decisión por caso

Distinguir tres obligaciones de [la propuesta](propuesta-migracion.md#nuevos-ensayos-de-tiempo-y-memoria) y [su validación](validacion-propuesta-migracion.md#evidencia-de-memoria-y-rendimiento).

1. La comparación principal de C exige los **36 casos de 12 bloques**, 24 pares por caso. Las contingencias recuperan exclusivamente pendientes. Una serie válida en contingencia ocupa el lugar de la principal de ese caso.
2. Para cada caso cuyo efecto respalde una decisión se exige **confirmación independiente en otra CPU, 24 bloques y 48 pares**. Publicar una fila por cada uno de los 36 casos con selección, CPU, motivo, confirmación exigida y resultado. Incluir toda mejora, perjuicio o ausencia de retraso que se invoque para decidir, también si la afirmación abarca todo el banco. Investigar además todo empeoramiento por pequeño que sea, diferencia de orden, cociente superior a 2, aumento de memoria, deriva o discrepancia C/D. Confirmar los efectos en cuestión antes de concluir. Un resultado meramente descriptivo no sustenta una decisión.
3. D reconstruye los extremos, audita C y aporta sus propias series de los 36 casos. Si se encomienda a D una confirmación antes de medir, su serie propia de 24 bloques en otra CPU con iguales identidades cumple también esa obligación. Consignar ambas funciones y una única selección de D. Una auditoría, 12 bloques en otra CPU o 24 en la misma no bastan como confirmación. Si C necesita decidir antes de D, C debe obtener su propia confirmación sin esperar a una eventual repetición. Conservar separados C y D y sus requisitos de aceptación.

Publicar de antemano el criterio anterior y antes de cada campaña adicional su lista derivada, responsable, SHA y orden. Agrupar por CPU de la principal, seguir el ciclo 3, 2, 1, 4, 0 empezando por la siguiente y excluir la ya elegida durante toda la confirmación. Por ejemplo, para CPU 3 usar `--serie confirmación-3 --casos NOMBRE ... --cpu 2 1 4 0` al preparar el [plan adicional de 24 bloques](../pruebas/migracion/migrar.py) en una copia externa. El [banco](../pruebas/migracion/parejas.py) aplica a esas cuatro CPU los primeros cuatro factores en orden. Si se agotan, falta otra CPU distinta para aplicar el quinto. Marcar la confirmación inconclusa, sin reciclar CPU ni cambiar el plan principal de cinco etapas. Conservar siempre la primera serie válida aunque contradiga la anterior.

Publicar por intento mediana, MAD absoluta y relativa, p90 lineal, ns por operación, cociente de medianas, GFLOP/s de MM, tiempos por lote y por solución de LU-16, ambos órdenes y mitades cronológicas. Conservar RSS mediano, p90 y máximo por lado en KiB y diferencias pareadas por bloque, separando los picos de las reservas y la pila ya verificadas. Investigar aumentos reproducibles con el testigo y los controles de memoria previstos.

La unidad estadística es la media geométrica de los dos cocientes Y/X de cada bloque. Informar la mediana y los estadísticos ordenados 3 y 10 de 12, o 7 y 18 de 24, con cobertura binomial por caso del 96,14 % y 97,73 % bajo independencia, continuidad y mediana común. Publicar empates, serie cronológica, deriva y dependencia entre bloques. Advertir de la selección tras reintentos y de la ausencia de garantía simultánea. Un intervalo que contiene 1 no demuestra igualdad. Para excluir una ralentización del 5 % exigir extremo superior **estrictamente inferior a 1,05** tanto en C como en D y en las confirmaciones que sustenten esa conclusión. Una regresión menor reproducible sigue requiriendo explicación y corrección.

Si falta resolución, documentar la incertidumbre y prefijar cualquier ampliación independiente antes de medir, sin reemplazar series válidas. Un pendiente agotado, efecto decisivo sin confirmar o incertidumbre relevante impide cerrar. Separar **verificado**, **fallido**, **inconcluso** y **sin ejecutar** por requisito. Informar incluso los resultados desfavorables. Mantener bloqueadas las sustituciones hasta publicar la comparación y obtener la confirmación del coordinador.

## Cómo reproducir y auditar cada tramo

Tras el dictamen de B, C preparará un controlador de continuación aparte. No modificar el banco congelado, su lector ni su expediente. Publicar antes de medir el código y su SHA, las órdenes exactas, el manifiesto con la ascendencia anterior, la secuencia de etapas, reglas de pausa y confirmación, y los diagnósticos de trabajo. La primera prueba del controlador consistirá en reconstruir el corte sin lanzar hijos.

1. En una copia externa protegida por [D6](validacion-implementacion.md), comprobar el árbol, las CLI, el catálogo y los archivos completos, incluidos programas, C emitido, `rss`, bloqueos y entradas. Si solo se conserva el expediente publicado, recuperar los artefactos de la preparación identificados por SHA antes de medir. Bloquear si no coinciden. Aplicar `revisar_plan(plan, directorio)` y las comprobaciones de entorno, versiones, ISA, afinidad disponible e hilos de `ejecutar`. Revalidar cada binario, intermediario y entrada antes de invocarlos.
2. Leer el historial y derivar la próxima clave única por autor, serie, etapa, CPU, caso e intento. Conservar `medir`, `intento`, `estadisticos` y todos los controles de `tomar`. Escribir en destino externo nuevo, sin enlaces ni sobrescritura y con un solo escritor. Registrar por hijo los campos completos del CSV y por intento un inicio y su fin o error. Sellar cada intento con huellas de archivos, plan, tramo precedente y decisión. Sincronizar datos y directorio antes de anunciar el cierre. Una pausa prevista tiene un cierre verificable y no consume un intento. Si queda una ejecución nueva sin cierre, conservar sus datos aparte y detener la cadena. El único inicio abierto autorizado es el evento 29 histórico. Si se pierde evidencia no reconstruirla por conjetura.
3. El lector, sin ejecutar el banco, debe reconstruir órdenes, calentamientos, piloto, repeticiones, controles, crecimiento, estadísticas, pausas, transición de pendientes y primera selección. Exigir coincidencia exacta con el resumen y la siguiente clave. Probar en copias una entrada, suma o ejecutable ajenos, un par perdido, un evento inventado, un crecimiento inválido tratado como éxito, una pausa dentro de un bloque, un salto de etapa, una selección tardía y una confirmación en la misma CPU. Cada alteración debe causar rechazo por su motivo. Probar también una parada normal entre intentos y exigir idéntica reconstrucción al continuar.
4. Publicar cada corte con huellas, órdenes, condiciones, rechazos, filas y eventos íntegros, diagnóstico y lista de pendientes. Salir sin éxito si falta una obligación. Auditar la cadena completa antes de declarar la comparación terminada.

## Referencias primarias consultadas en línea

- Linux documenta [los contadores de CPU](https://docs.kernel.org/filesystems/proc.html), [la cuota del grupo](https://docs.kernel.org/admin-guide/cgroup-v2.html), [PSI](https://docs.kernel.org/accounting/psi.html) y [la espera en cola](https://docs.kernel.org/scheduler/sched-stats.html). Evitar contar huéspedes dos veces. La espera del controlador no equivale a la del hijo y la ausencia de limitación local no descarta contención externa.
- Los manuales de [afinidad](https://man7.org/linux/man-pages/man2/sched_setaffinity.2.html), [wait4](https://man7.org/linux/man-pages/man2/wait4.2.html), [recursos](https://man7.org/linux/man-pages/man2/getrusage.2.html), [relojes](https://man7.org/linux/man-pages/man2/clock_gettime.2.html) y [eventos de rendimiento](https://man7.org/linux/man-pages/man2/perf_event_open.2.html) delimitan los contadores auxiliares. [fsync](https://man7.org/linux/man-pages/man2/fsync.2.html) explica por qué sincronizar también el directorio.
- [Google Benchmark](https://google.github.io/benchmark/reducing_variance.html) identifica fuentes de variación al compartir procesador. [NIST](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35c.htm) trata la autocorrelación y [SciPy](https://docs.scipy.org/doc/scipy-1.17.0/reference/generated/scipy.stats.binomtest.html) la prueba binomial. Conservar el orden temporal para evaluar los supuestos antes de interpretar los intervalos.
