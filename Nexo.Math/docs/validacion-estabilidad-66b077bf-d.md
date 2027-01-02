# Dictamen D sobre la migración de Nexo.Math a 66b077bf

**D-FAIL · 2 de enero de 2027.** El piloto C3 incumplió la condición previa de estabilidad en **12 de 12 grupos**. Los 12 lotes confirmaron la calibración de 500 ms y las 600 muestras útiles superaron 100 ms. Aun así, 29 de las 32 combinaciones de grupo y participante excedieron el límite de MAD/mediana del 5 %. La migración queda bloqueada para el corte C `57e39644368df666b63b86563c3f97c0ffc486cc` con esta configuración. Gravedad **bloqueante para integración**. [Reconstrucción D](../pruebas/medicion-66b077bf/revision-estabilidad-D/reconstruccion.json)

| Identidad | Valor verificado |
|---|---|
| Nexo objetivo de producción | `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`, Linux x86-64, backend propio, `--no-hot`. SHA-256 del compilador `7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7` |
| Nexo base | `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, GCC, `--no-hot --cc gcc`. SHA-256 del compilador `87f8b50026e370da41108a7a4265f82686685b05f261f0960e5e201db4515d68` |
| Fuentes y banco de Math | Base `abfc86cf20937765b556d5c750f87aaba596b0fd`, árbol original `e90cee1804e935b4b62db79ace0d64a5e8b6e1d4`. Fuentes, manifiesto de producto y banco iguales en el corte C |
| Instrumento del piloto | Corte congelado `8fdde58b6f75f4ded635c68c7150b9aeea3ee265`, SHA-256 `be0af88ca794d9b0f11587861d823d6b2a5087e70daa580e0482e160528de041` |
| Configuración y medidor | SHA-256 de configuración `1701a9e4b5769c0a8098f17c5bcbd6ba3daf71409bceff0841fd45651fbeb035`. SHA-256 de `wait4` `a9145918e9535879aec4b64313b4c2bed1a4f0892d213e3217d25a9552c05986` |
| Criterios de aprobación | B principal `fdbd997074bb9e63909435b5d02877dfc1ae1690` y B de estabilidad `aae21ebc8985249dee569828bf4acb09c52035b7` sobre A3 `a56c2044da09da105fc7184dcbf0a5005f00c90f` |

Cotejé las huellas de los dos compiladores, los ocho ELF de banco, las 23 entradas, el medidor y la configuración original. También cotejé las sumas precalculadas y las huellas de las salidas sin reloj contra el preflight publicado. Los ELF de 66 carecen de tabla de secciones y los de b87 la conservan, de acuerdo con el registro de compilación. D ejecutó la auditoría y sus propias sondas sintéticas en CPU 2. El expediente central del compilador mantiene su alcance y P05 no se repitió. [B principal](validacion-propuesta-66b077bf.md) · [B de estabilidad](validacion-propuesta-estabilidad-66b077bf.md#tercera-revisión--b-pass) · [Expediente único del compilador](https://github.com/Hackerprod/Nexo.Libraries/blob/d63459e2bfce07ba56805c4d38772a7a5183b06c/Nexo.Compression/docs/compilador-66b077bf/informe.md)

## Reconstrucción del piloto

- **Datos y controles.** Leí las 731 filas crudas en su orden original, recuperé stdout y stderr desde base64, cotejé texto y SHA-256 y volví a interpretar los campos. Los 731 retornos fueron cero. Recalculé las 731 palabras de control sumando en binary64, en orden de alternancia, las dos sumas fijadas por caso y participante, y convirtiendo el acumulador a bits. Coincidieron los 731 controles. Los originales y sus copias públicas coincidieron byte por byte.
- **Orden, lotes y duración.** Los 64 calentamientos y 67 invocaciones de calibración se distribuyeron en 12 y 25 bloques, respectivamente. Reconstruí el lote inicial con el mínimo de duración entera por repetición y los 13 ajustes con división entera redondeada al siguiente par. Cuatro grupos calibraron al primer intento, tres al segundo y cinco al tercero. El menor mínimo aceptado fue **503.811.305 ns**. Las 15 rondas útiles de cada grupo conservaron el lote aceptado, con alternancia XYYX/YXXY para compiladores y las tres rotaciones completas para cada comparador. Las 120 parejas compilador quedaron identificadas por ronda, sentido y referencias de fila. La muestra útil más corta fue **372.184.970 ns** en MM-32/nalgebra, por encima de 100 ms.
- **Dispersión.** Calculé mediana y MAD con aritmética racional. La condición equivale a `20 × MAD ≤ mediana`. Los datos incluyen todos los puntos y los estratos de orden y posición. El criterio se incumplió en 10/12 grupos donde participó b87, 11/12 donde participó 66 y 4/4 para cada comparador. La MAD relativa más alta fue **16,957677 %** en b87 para MM-128, familia compiladores.

| Caso | Familia | Útiles | Lote aceptado | MAD b87 | MAD 66 | MAD del comparador |
|---|---|---:|---:|---:|---:|---:|
| MM-32 nueva | Compiladores | 60 | 30.322 | 11,45 % | 9,45 % | |
| MM-32 nueva | Eigen | 45 | 73.050 | 8,45 % | 9,10 % | 8,71 % |
| MM-32 nueva | nalgebra | 45 | 98.820 | 7,96 % | 13,56 % | 7,30 % |
| MM-128 nueva | Compiladores | 60 | 736 | 16,96 % | 14,39 % | |
| MM-128 nueva | Eigen | 45 | 1.496 | 7,76 % | 4,16 % | 8,33 % |
| MM-128 nueva | nalgebra | 45 | 2.332 | 7,35 % | 6,55 % | 14,98 % |
| MM-256 nueva | Compiladores | 60 | 92 | 12,57 % | 12,72 % | |
| MM-256 nueva | Eigen | 45 | 134 | 10,41 % | 6,65 % | 11,02 % |
| MM-256 nueva | nalgebra | 45 | 366 | 4,29 % | 7,81 % | 12,04 % |
| QR-48 | Compiladores | 60 | 278 | 11,97 % | 13,42 % | |
| QR-48 | Eigen | 45 | 8.872 | 5,85 % | 5,29 % | 11,10 % |
| QR-48 | nalgebra | 45 | 6.870 | 4,68 % | 6,30 % | 13,34 % |

Había **434 snapshots** ordenados y emparejados para los 217 bloques, incluidos los 180 útiles. Todos indican CPU 2, afinidad `[2]` y cuota `400000 100000`. Cada par temporal abarcó al menos la suma de los tiempos declarados por sus invocaciones. La supervisión registró inicio, fin y retorno cero en **35 min 22,256 s** de pared. Cotejé el comando efectivo y la evidencia privada de supervisión. Su estado acredita que el proceso terminó, mientras que la decisión de aptitud depende de las muestras. La preparación declaró `LC_ALL=C`, `NEXO_CACHE=no`, OMP, MKL y OpenBLAS limitados a un hilo y `NEXO_PROPIO` y `NEXO_UNIT` sin definir. El envoltorio carece de un volcado que permita verificar retrospectivamente esas variables. Los snapshots describen los límites observados de cada bloque. El ancla inicial y el chequeo final del lanzador no aparecen como snapshots separados, y el registro no observa cambios transitorios dentro de un bloque.

Entre el primer y el último snapshot, CPU 2 acumuló 75.671 ticks de steal sobre 212.433 (**35,62 %**). En los bloques útiles fueron 69.222 sobre 194.425 (**35,60 %**). Los contadores de throttling de cgroup permanecieron constantes. PSI, gobernador y frecuencia figuraban como no disponibles. RSS y tiempos de CPU de `wait4` quedaron registrados por proceso. Estas observaciones describen el entorno y no identifican la causa de la dispersión, ni permiten corregir los tiempos o atribuir una diferencia de duración a Nexo. [Filas y snapshots de C](../pruebas/medicion-66b077bf/estabilidad-C3/piloto-C3-01-evidencia/) · [Datos derivados de D](../pruebas/medicion-66b077bf/revision-estabilidad-D/reconstruccion.json)

## Hallazgos del instrumento

Las sondas de D verificaron los bordes de 500 ms, 100 ms y MAD del 5 %, el redondeo par, el límite común de repeticiones, el agotamiento de cuatro intentos completos y la parada por cambio de cuota. Con dos procesos sintéticos bajo el `wait4` fijado, la salida ordinaria 143 y la terminación SIGTERM produjeron ambas retorno 143. El lanzador conserva y rechaza el código ambiguo sin decidir qué clase de terminación se produjo. Las diez sondas terminaron en modo normal y con `python -O`. [Sondas y registros](../pruebas/medicion-66b077bf/revision-estabilidad-D/)

| Hallazgo sintético separado | Resultado y gravedad |
|---|---|
| Validación temporal incompleta | Un piloto sintético con observaciones de 500 ms dentro de bloques que el reloj de contexto declara de 1 ns recibe `PASS piloto`. **Alta para una futura autorización.** Se debe cotejar la coherencia entre duración de las invocaciones y sus bloques antes de aceptar el resultado. Los 217 bloques reales pasan ese cotejo independiente. |
| Cobertura en el resumen de grupo | `summarize_stability` devuelve `estable` para un grupo Eigen con 45 filas de la misma ronda e intentos vacíos. **Media.** La ruta normal construye su propio calendario. Un resumen que se use como criterio de cierre debe comprobar explícitamente rondas, posiciones y calibración. Los crudos reales contienen el calendario completo. |
| Captura al abortar por salida inválida | La salida truncada detiene el piloto y conserva la fila y el fallo. Queda solo el snapshot de apertura de la calibración abortada, aunque el lanzador sigue disponible para capturar su cierre. **Media, afecta trazabilidad de fallos.** Registrar un cierre marcado como abortado cuando el control regresa al lanzador. Los bloques reales cerraron y no hubo salida truncada. |
| Redondeo de MAD en valores extremos | Con 15 duraciones en cada extremo alrededor de `10^16 ns` y MAD exacta de `500.000.000.000.001 ns`, la función de C acepta el 5 % por redondeo. **Baja en este entorno.** Hacer la comparación con aritmética exacta. El recálculo exacto no cambió el dictamen de ningún grupo real. |

Cualquier futura autorización debe verificar el estado de aptitud de forma explícita en la supervisión. Una terminación ordinaria con código cero es compatible con un piloto fallido. El caso real demuestra ese comportamiento del lanzador y no depende de una simulación.

## Evidencias con objetivos distintos

| Expediente | Resultado comprobado y alcance |
|---|---|
| C1, comparación primaria | 69/69 grupos, 3.450 útiles, 68 grupos fuera de MAD y 123 muestras cortas en 20 grupos. Completa en cobertura, inconclusa para rendimiento. |
| C2, repetición primaria | 68/69 grupos completos, 3.405 útiles, 67 grupos fuera de MAD y 104 muestras cortas en 17 grupos. QR-96/nalgebra se interrumpe en calibración y carece de útiles y cierre. El corte motiva el piloto según A3. Su evidencia no permite inferir la causa de la interrupción. |
| 66 propio frente al mismo 66 con GCC | 23/23 series diagnósticas, 1.518 invocaciones y 1.380 útiles. Las 23 quedan fuera de MAD, con 80 cortas en seis casos. El diseño aísla la elección del generador dentro del mismo compilador. La dispersión impide concluir una diferencia temporal. |
| Diagnósticos sin reloj de los generadores | Las huellas del índice de repetición cero coinciden con el preflight en 23 pares. Los perfiles de repetición uno conservan controles iguales y documentan diferencias de conteo de instrucciones. En M4-MM, los archivos Callgrind dan 89.455.190 instrucciones para 66 propio y 35.327.461 para 66 GCC. En el mínimo Mat4 con N=256 se reproducen 431.196/212.909 en el operador y 605.020/213.677 en el bucle explícito, con dos perfiles iguales y los mismos bits de salida por variante. Los conteos describen el proceso completo dentro de Callgrind. El caso de instrucciones de Mat4 está registrado en la [incidencia #99](https://github.com/Hackerprod/Nexo/issues/99). |

La evidencia funcional de C sobre las fuentes intactas permanece en su expediente. Incluye controles de precisión, distribución, contratos y la diferencia documentada de `std.math.Abs(-0.0)` entre versiones. No repetí el corpus funcional ni medí los bancos durante esta revisión de estabilidad. Ninguna de las campañas cerradas ni los diagnósticos completa las verificaciones formales C y D. [Expediente funcional C](../pruebas/migracion-66b077bf/README.md) · [Reconstrucción de campañas y diagnósticos](../pruebas/medicion-66b077bf/revision-estabilidad-D/reconstruccion.json)

## Requisitos pendientes para aprobar

1. Obtener una condición previa válida bajo un protocolo y una configuración autorizados, con los 12 grupos completos que cumplan simultáneamente calibración, duración y MAD. Este D-FAIL permanece vinculado a la configuración observada. Cualquier nueva propuesta de entorno o instrumento requiere fijar identidades y evaluación prospectiva antes de usarla para decidir.
2. Después de un piloto apto, reservar una ventana suficiente y ejecutar la campaña C completa de los 69 grupos, con los resultados funcionales, contratos, coste y RSS exigidos para el mismo SHA y configuración.
3. Completar la réplica D independiente con reserva, datos, calibración y registros propios, incluidos los controles funcionales y de memoria del B principal. Integrar únicamente con D-PASS del mismo corte. El piloto de 12 grupos cubre tres tamaños de multiplicación nueva y QR-48, mientras que una campaña formal cubre también las restantes operaciones y tamaños.
