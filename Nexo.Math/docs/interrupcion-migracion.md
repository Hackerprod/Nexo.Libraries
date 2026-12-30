# Nexo.Math 0.1.0 · primera serie interrumpida

**Informe provisional de C, 30 de diciembre de 2026.** La comparación funcional de las mismas fuentes pasó en ambos compiladores. El ensayo de rendimiento se detuvo en la puerta de crecimiento del octavo caso. Ninguno de los 36 casos tiene una serie de tiempos aceptada. Este corte conserva el fallo y los controles previos. La decisión sobre la migración sigue pendiente.

| Requisito del [diseño validado](validacion-propuesta-migracion.md) | Estado | Evidencia |
|---|---|---|
| Identidad de fuentes, bloqueos, compatibilidad, API y costes | Verificado | [Inventario](../pruebas/resultados/migracion/inventario.json) y [contraste de compiladores](../pruebas/resultados/migracion/comparación.json) |
| Reproducción histórica, corpus, controles adicionales y QR | Verificado | [Registros de X](../pruebas/resultados/migracion/base/verificación/órdenes.jsonl) y [registros de Y](../pruebas/resultados/migracion/destino/verificación/órdenes.jsonl) |
| Memoria fuera del reloj, asignaciones, pila y copias | Verificado | [X](../pruebas/resultados/migracion/base/memoria/memoria.json) e [Y](../pruebas/resultados/migracion/destino/memoria/memoria.json) |
| Códigos de salida, entradas, ejecutables y sumas de las 846 invocaciones realizadas | Verificado | [Muestras](../pruebas/resultados/interrupcion-migracion/registros/muestras.csv) |
| Dos intentos de cada uno de los siete primeros casos | Inconcluso | [Dispersión y recursos](../pruebas/resultados/interrupcion-migracion/análisis.json) |
| Crecimiento de MM 128 con salida reutilizada en Y | Fallido | [Salida del controlador](../pruebas/resultados/interrupcion-migracion/diagnostico/salida.txt) |
| Tiempos de los otros 28 casos, contingencias y confirmaciones | Sin ejecutar | [Plan inicial](../pruebas/resultados/migracion/series/compilador/plan.json) |
| Comparación de picos residentes en series aceptadas | Inconcluso | Se conservan los datos por hijo. |
| Ensayos de sustituciones y producto final | Sin ejecutar | Pendientes del cierre y publicación de la comparación inicial. |

## Por qué se detuvo

El [banco](banco-migracion.md) se publicó en `3ac7537a116d929ac55fd82b6638d75e4e65d4ed`. El plan SHA-256 `f3eca033899f59e1117797520f2148484e892b69eaf8ae90d7dc4cd96aabc6fa` fijó X en b87b8031 e Y en 07ac8865, con CPU inicial 3 y contingencias 2, 1, 4 y 0. La ventana se abrió sin otras compilaciones ni cronometrajes del equipo. La primera lectura fue a las 05:04:06 UTC y la última invocación comenzó a las 05:08:37 UTC. Se ejecutó la orden siguiente con el directorio externo preparado.

```sh
python -B pruebas/migracion/migrar.py "$OUT" medir --serie compilador \
    --huella f3eca033899f59e1117797520f2148484e892b69eaf8ae90d7dc4cd96aabc6fa
```

La calibración del octavo caso fijó 176 productos de 128 × 128 por proceso. El [controlador](../pruebas/migracion/cronometro.py) exige un primer cociente entre 1,5 y 2,7 al duplicar el trabajo. Fuera de ese rango completa tres pares y exige mediana entre 1,35 y 2,8. Los dos extremos necesitaron los tres pares. Estas invocaciones de control preceden a los bloques estadísticos.

| Extremo | Intento de crecimiento | 176 productos, ms | 352 productos, ms | Cociente |
|---|---:|---:|---:|---:|
| X | 1 | 147,457 | 452,366 | 3,068 |
| X | 2 | 271,140 | 651,775 | 2,404 |
| X | 3 | 236,729 | 414,443 | 1,751 |
| Y | 1 | 337,166 | 413,839 | 1,227 |
| Y | 2 | 168,595 | 313,665 | 1,860 |
| Y | 3 | 268,537 | 306,227 | 1,140 |

La mediana de Y fue 1,2274039579938505. El controlador terminó con código 1 antes de la primera observación de serie de ese caso. Los tres procesos de 176 productos de Y dieron la misma suma de control, y los tres de 352 también coincidieron entre ellos. El tiempo del trabajo menor varió por un factor próximo a dos. La puerta falló aunque todas las entradas, repeticiones y salidas fueron correctas. Los datos disponibles no permiten asignar una causa única al fallo.

## Qué se descartó antes

Cada intento completo incluye dos calentamientos por lado, calibración común, control de crecimiento y doce bloques de cuatro procesos. Ninguna de las 672 observaciones de serie bajó de 100 ms. Los catorce intentos superaron el 5 % de MAD relativa en al menos un extremo. En los siete casos se recalibró antes del segundo intento con objetivo de al menos 320 ms. Las columnas dan las MAD relativas en porcentaje, siempre X e Y por separado.

| Caso | X inicial | Y inicial | X segundo | Y segundo | RSS mediano en KiB, X e Y en ambos intentos |
|---|---:|---:|---:|---:|---|
| V3 producto escalar | 14,29 | 13,14 | 7,21 | 9,59 | 13.184 y 13.192 |
| V3 producto vectorial | 8,07 | 6,78 | 4,70 | 5,81 | 13.184 y 13.192 |
| M4 matriz por matriz | 6,46 | 11,11 | 11,02 | 10,26 | 9.088 y 9.096 |
| M4 matriz por vector | 9,78 | 8,54 | 4,96 | 8,46 | 6.016 y 6.024 |
| MV | 9,69 | 9,00 | 6,17 | 4,90 | 3.840 y 3.848 |
| MM de 32 con reuso | 6,33 | 8,24 | 6,40 | 8,57 | 768 y 776 |
| MM de 32 con salida nueva | 6,84 | 8,77 | 8,57 | 9,25 | 896 y 776 |

Cada mediana de RSS se calculó por separado sobre las 24 ejecuciones de serie del lado correspondiente. Coincidió entre los dos intentos de cada lado. Los cocientes de tiempo que imprimió el programa quedan archivados como parte del diagnóstico. La dispersión impide utilizarlos para defender una mejora, ausencia de regresión o equivalencia.

## Carga y memoria de los procesos

Los [29 eventos](../pruebas/resultados/interrupcion-migracion/registros/condiciones.jsonl) contienen 14 pares de inicio y fin y un último inicio. En los intentos completos transcurrieron 267,209 s. Los intervalos internos de Nexo sumaron 256,137 s. Los 11,073 s restantes incluyen arranque, preparación, lectura, control y registro, entre otros costes externos al reloj. El núcleo no registró ticks de inactividad ni espera de E/S en estos intervalos. Según `/proc/stat`, 7.283 de 26.709 ticks, el 27,27 %, fueron tiempo sustraído a la CPU virtual por el hipervisor. La proporción por intento fue del 22,21 % al 31,85 %. El límite del grupo fue de 400.000 µs por 100.000 µs. No aumentaron `nr_throttled` ni `throttled_usec`. El entorno no expone PSI del grupo ni global.

Como diagnóstico adicional se tomaron dos lecturas del conjunto de CPU, [la primera](../pruebas/resultados/interrupcion-migracion/diagnostico/cpu-todos-primera.txt) a las 05:05:52 y [la última](../pruebas/resultados/interrupcion-migracion/diagnostico/cpu-todos-fin-1.txt) a las 05:08:47 UTC. Este intervalo empieza con la campaña ya en curso y acaba después de la interrupción. Se suman los incrementos de los primeros ocho contadores, sin duplicar el tiempo de huéspedes.

| CPU | Ticks totales | Ticks de robo | Robo | Inactividad |
|---|---:|---:|---:|---:|
| 0 | 17.663 | 186 | 1,05 % | 98,16 % |
| 1 | 17.723 | 298 | 1,68 % | 98,04 % |
| 2 | 17.641 | 125 | 0,71 % | 99,01 % |
| 3 | 17.547 | 4.692 | 26,74 % | 5,62 % |
| 4 | 17.620 | 117 | 0,66 % | 99,08 % |

Solo el núcleo 3 ejecutaba el banco. Las otras cuatro lecturas describen núcleos casi inactivos y no predicen su comportamiento bajo carga. El último intento carece de evento de cierre porque se produjo la excepción de crecimiento. Por ello los contadores de los 14 intentos completos no permiten calcular el robo durante sus seis últimos procesos.

En los 846 hijos hubo 260,030 s de CPU de usuario y 4,253 s de sistema según `wait4`. Son tiempos del proceso entero que incluyen preparación y conversión. El contador virtualizado de tiempo sustraído y esos tiempos de CPU tienen bases distintas. Restarlos del intervalo de cálculo no daría el tiempo de espera. Se observaron 4.869 cambios involuntarios de contexto y ninguna falta mayor de página. El pico residente por hijo en KiB estuvo entre 768 y 13.192, con mediana 6.016. Los 18 procesos del caso interrumpido registraron entre 1.920 y 1.928 KiB. El registro incluye también faltas menores y cambios voluntarios.

## Cómo verificar la interrupción sin medir

En la raíz de `Nexo.Math/`, la [lectura del corte](../pruebas/interrupcion.py) comprueba el inventario, las huellas, las órdenes y la misma secuencia de selecciones y descartes. Reconstruye por bits la suma de cada hijo, exige la misma excepción de crecimiento al final y coteja el diagnóstico. No inicia compiladores ni ejecutables del banco.

```sh
sha256sum -c pruebas/resultados/interrupcion-migracion/corte-banco.sha256
PYTHONPATH=pruebas python -B -c 'import interrupcion; print(interrupcion.verificar())'
```

La lectura debe devolver `interrumpido`, cero aceptados, 846 filas y 29 eventos. Las huellas SHA-256 de las muestras y las condiciones son, respectivamente, `8bfc9481c27a40f77055e6870553f05782bb1433c34fd0717b7188fd82949dfd` y `388e5827cdd6cb8a0704aa79c370f3dbef3babb6ed6c368100367c00ea4b97fd`. En la salida de error publicada se sustituyó la ruta local del repositorio por la ruta relativa. Los datos brutos están intactos.

Los [16 lanzadores](../pruebas/resultados/interrupcion-migracion/diagnostico/destinos.json) pasaron D6 en la copia de preparación. Además se probaron [cinco destinos prohibidos](../pruebas/resultados/interrupcion-migracion/diagnostico/guardas-v3.json) con comprobación de contenido y fechas antes y después. El lector de este corte es un módulo de solo lectura.

## Identidades

La pregunta de este primer corte es qué ocurre al recompilar exactamente la misma distribución. Se conserva [el diseño validado](validacion-propuesta-migracion.md) y se detalla [cómo reproducir el banco](banco-migracion.md). Las [fuentes originales](../pruebas/resultados/migracion/fuentes.json) corresponden a `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`, árbol `e90cee1804e935b4b62db79ace0d64a5e8b6e1d4`. Las tres extracciones compilaron sin adaptaciones. La variante preexistente de QR se generó por separado en cada copia auxiliar. Los archivos de las tres extracciones se cotejaron por SHA-256 al principio y al final de cada etapa.

| Papel | Revisión de Nexo | SHA-256 de la CLI |
|---|---|---|
| X | `b87b8031c08f1e1afec119aa438cf64d5ae7d989` | `87f8b50026e370da41108a7a4265f82686685b05f261f0960e5e201db4515d68` |
| Control del cero firmado | `4badaa41d921902731fe644de9a8f8d27aefe680` | `42b99e4ad49159a7bf0f28cb6f775b11408a05d7eed3b063744931e225f43ea0` |
| Y | `07ac8865adada732f82f264d90a5fce9d33709a0` | `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` |

Los cuatro consumidores de la versión 0.1.0 usaron `sha256:51c2a34a14fdf1a2ab7d5ab6f315a06da846a6b5f6cba676580aa810c348666b`. Los registros del banco antiguo mantienen su constante de revisión solicitada, b87b8031 incluso en Y. El registro externo enlaza por huella cada entorno con la CLI realmente utilizada. El [inventario de la comparación](../pruebas/resultados/migracion/inventario.json) contiene tanto las rutas completas de la entrega como las referencias a la copia conservada de cada archivo repetido.

## Compatibilidad y costes

**Verificado en las tres revisiones.** Pasaron los cinco controles de bloqueo, formato, 40 pruebas de la biblioteca, cinco ejemplos del manual y los conjuntos recursivos de 54 pruebas y diez ejemplos documentales. Ambas listas recursivas incluyen los subconjuntos anteriores. Las [salidas de la base](../pruebas/resultados/migracion/base/compatibilidad/compatibilidad.json) identifican cada prueba. Los cuatro controles negativos dieron, respectivamente, NX-E1308 al construir un tipo con campos privados, NX-E1105 al solapar préstamos, NX-E1318 al dejar escapar una vista y NX-E0412 al infringir una restricción de reserva. Se cotejaron también los mensajes, ubicaciones y sugerencias previstos.

La [API pública](../pruebas/resultados/migracion/base/compatibilidad/api.json), la [vista del alias](../pruebas/resultados/migracion/base/compatibilidad/alias.json) y [los costes de raíz](../pruebas/resultados/migracion/base/compatibilidad/raíz-costes.json) fueron idénticos byte a byte. Hay 87 funciones y métodos con las tres garantías de efectos. Los mismos 70 mantienen `no_alloc` y las 17 excepciones nominales siguen siendo las autorizadas. Los [111 contratos explícitos](../pruebas/resultados/migracion/base/compatibilidad/sin-reserva.json) del conjunto, incluidos los privados y operadores, conservan certeza verificada, máximo cero y ausencia de reservas. Son 105 nombres distintos. Las nueve sobrecargas de los tres `Mat*.Mul` se comparan por declaración, segundo argumento y tipo de salida.

- En las 36 ejecuciones del [control de signo](validacion-propuesta.md) se conservaron el dato inicial y las normas. La última palabra sin argumento fue 0. Con `abs` fue 9223372036854775808 en X y 0 en las dos revisiones posteriores, en intérprete y en ambas compilaciones. El cambio corresponde a [Nexo#38](https://github.com/Hackerprod/Nexo/issues/38).
- Alterar una fuente, la versión, la ruta o la huella produjo el rechazo esperado. La tabla con forma equivocada y la clave adicional solo se rechazaron en Y. Los archivos permanecieron intactos en los seis controles de cada revisión. Es la diferencia prevista por [Nexo#74](https://github.com/Hackerprod/Nexo/issues/74).
- Los informes de confianza posteriores incorporan `std.math.Unsign` con símbolo `float_unsign`. En Y se retira de la lista de propiedades inferidas `no_block` en una función de ejemplos, 19 del corpus y nueve del banco que alcanzan impresiones, en línea con [Nexo#79](https://github.com/Hackerprod/Nexo/issues/79). Todas las promesas explícitas se mantuvieron. El [contraste](../pruebas/resultados/migracion/comparación.json) da los nombres exactos.

## Exactitud de las operaciones

El corpus principal comprende 1.887 casos y el ampliado 21.361. Las tres modalidades coincidieron en sus respectivos subconjuntos de 774 y 1.942 casos en ambos extremos. Las pruebas se ejecutaron de nuevo en cada copia. La [batería adicional](../pruebas/resultados/migracion/base/controles/controles.json) produjo informes idénticos en X e Y. Incluye los ejemplos directos de D1 a D5, 741 semisumas, 120 productos IEEE, 10.500 giros, 1.152 determinantes de frontera, 3.000 normas y 1.050 ajustes subnormales. También se comprobaron 1.902 casos de colas, 576 adversos, 1.719 de familias adicionales, 4.684 proyecciones y 3.726 direcciones. Son baterías con objetivos distintos y puede haber solapamiento.

En los 17 casos de sensibilidad se rechazaron las ocho alteraciones de diagnóstico y cifras. Comprendían un error de determinante reemplazado por cero, rango modificado, pivotes duplicados o intercambiados, NaN, dos corrupciones de la última diagonal y alteración del error tipado del ajuste.

**Verificado en los dos extremos.** La [reproducción histórica](../pruebas/resultados/migracion/base/resultados/reproducción.json) conservó las 60 huellas de X. Se auditaron los 4.460 registros principales y 672 controles en el árbol de `100e8116`. En QR se comprobaron 180 registros, 135 elegidos, 81 auxiliares y los tres perfiles históricos. No se repitieron las campañas de las tres bibliotecas. Las [76 huellas de X](../pruebas/resultados/migracion/base/verificación/verificación.json) y las [de Y](../pruebas/resultados/migracion/destino/verificación/verificación.json) dejan 57 archivos idénticos. Las 19 diferencias se circunscriben a ejecutables de Nexo, C generado y metadatos de compilación que los identifican.

Los programas funcionales de Eigen y nalgebra participaron en los 20 casos y en QR. Los [componentes principales](../pruebas/resultados/migracion/base/resultados/banco/validación.json), los [de QR](../pruebas/resultados/migracion/base/resultados/qr/validación.json) y los [controles sin vectorizar](../pruebas/resultados/migracion/base/verificación/variantes.json) tienen los mismos informes en cada compilador. Cada implementación se compara con su propio resultado y con las cotas del oráculo, sin exigir idéntico orden de reducción a las tres bibliotecas.

- Pasaron las [18.471 regresiones de QR](../pruebas/resultados/migracion/base/resultados/qr/regresiones.json) con selector normal y `Ampliada`. En las dos extracciones la variante modifica el mismo retorno del selector y los cuatro bloqueos de su copia desechable. También pasaron los [126 bloques](../pruebas/resultados/migracion/base/resultados/qr/bloques.json) por programa, con depuración y controles de pivote, rango, ajuste y solución.
- En el [banco auxiliar](../pruebas/resultados/migracion/base/banco/banco.json), los cuatro empates tardíos de órdenes 16 y 32 tuvieron condición inferior a 4,10 y error por componente máximo de 2,56 × 10⁻¹⁵. Las dos matrices de frontera dieron las palabras esperadas 1 y 4503599627370527 para el determinante. En las filas de IA, el error absoluto máximo de la suma frente a NumPy fue cero y el de LogSumExp frente a SciPy fue 1,14 × 10⁻¹³.

## Memoria y rutas de QR fuera del reloj

**Verificado.** Las sondas de [X](../pruebas/resultados/migracion/base/memoria/memoria.json) e [Y](../pruebas/resultados/migracion/destino/memoria/memoria.json) coinciden en todas las reservas y recuentos de llamadas. Cada intervalo contiene dos repeticiones sobre los dos bancos. Las operaciones de reserva incluyen ampliaciones instrumentadas por el runtime. El conteo excluye las reservas previas a la primera lectura del reloj.

| Ruta | Reservas en dos repeticiones | Comprobación adicional |
|---|---:|---|
| V3, M4, MV, MM con reuso, IA, suma, LogSumExp, pares | 0 | Las filas de los consumidores auxiliares se prestan mediante `Slice<F64>`. |
| MM con matriz nueva | 2 | Una salida nueva por llamada en cada tamaño. |
| LU-1, LU-16 y SPD-1 | 6, 32 y 4 | En LU-16 hubo 32 llamadas a `Solve` con salida propietaria. |
| Determinante de frontera | 8 | Dos factorizaciones y dos llamadas a `AtBoundary`. |
| QR ordinario y sus variantes | 16 | No se invocó `Review`, en ninguno de los tres órdenes. |
| Bareiss 16 y 32 | 3.546 y 16.383 | Dos llamadas a `Review` y 1.120 o 9.920 a `Divide`. |

La tabla triangular tenía 136 o 528 enteros en 256 o 1.024 posiciones de 32 bytes para órdenes 16 y 32. Antes de su destrucción conservaba capacidad para 882 y 933 palabras de 8 bytes en los dos bancos de orden 16, y para 3.044 y 3.212 en orden 32. Sumadas lista y palabras, son 15.248 y 15.656 bytes o 57.120 y 58.464 bytes en ambos compiladores. Esta cifra depende de los datos y excluye temporales ya liberados.

La sonda de páginas anónimas muestra, de antes a después del cálculo, incrementos de 8, 128 y 508 KiB con salida nueva de MM de órdenes 32, 128 y 256 tanto en X como en Y. En LU-1 de 128 son 136 KiB y en LU-16 son 0 KiB en los dos. En QR de órdenes 16, 48 y 96 fueron 44, 56 y 108 KiB en X frente a 40, 52 y 104 KiB en Y. En los desempates 16 y 32 fueron 320 y 772 KiB en X frente a 308 y 760 KiB en Y. Son dos lecturas puntuales de cada proceso de diagnóstico. El máximo residente de todo el proceso se mide por separado con `wait4`.

### Copias y pila

Las catorce recompilaciones con `-fstack-usage` conservaron la sección `.text` del programa que representan. Tanto `Empty` en el control mínimo como `Zero` en QR pasaron de dos temporales a una asignación directa por campo. El programa mínimo produjo 5018156471 en cada compilador.

| Función y variante | `rep movs` y `rep stos` en X | Ídem en Y | Trama de GCC en X e Y, bytes |
|---|---|---|---|
| Bucle de `pair` original | 5 y 2 | 3 y 2 | 11.936 y 8.592 |
| `Apply`, QR habitual y sin vectorizar | 8 y 2 | 12 y 6 | 25.440 y 18.736 |
| `Apply`, QR ampliada | 18 y 6 | 12 y 6 | 22.112 y 18.752 |
| `Difference`, acumulador de 210 palabras | 1 y 2 | 1 y 2 | 3.392 y 3.392 |

En el bucle mínimo y en `Apply` habitual los inmediatos de `sub rsp` fueron 11.880 y 25.384 en X, 8.536 y 18.680 en Y. La diferencia entre esos inmediatos y la columna de tramas incluye otros usos de pila. Estas cifras son locales a cada función. Su suma no da el máximo de una ejecución.

Los sitios estáticos de copia en un símbolo dependen también de la integración de funciones por GCC. Los recuentos dinámicos sí permiten distinguir la ruta. En QR de orden 96, `Transform` se invocó 9.120 veces en las dos variantes y en los dos compiladores. La ruta habitual llegó a `Apply` 192 veces y a `Difference` 9.667. Al retirar el selector aumentaron a 9.312 y 608.380. Estos recuentos explican por qué conviene estudiar por separado la vía ampliada. Ninguno de los tiempos usa el binario instrumentado.
