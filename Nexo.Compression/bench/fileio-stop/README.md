# Por qué se detuvo la sonda al comprimir L

**C · Interrupción en 447, intento 1, CPU 4.** La [lectura de la operación](partial-c/447.json) está completa, pero [el examinador](../fileio/resident_io.py#L278-L307) la rechaza. La [regla de recuperación](../../docs/precision-recuperacion-memoria.md) y el [dictamen de B](../../docs/validacion-precision-recuperacion-memoria.md) obligan a parar en este caso. No se repitió el hijo. Siguen pendientes el diagnóstico de memoria y la validación independiente. Se mantiene el [FAIL de rendimiento en 50 pares](../../docs/bloqueos-archivos.md).

## Estado verificable

La [continuación](../fileio-continuation/README.md) de `90115bfb90528729baa91073d8341ed115c8d841` partió de los [194 intentos anteriores](../fileio-recovery/README.md) con sus 191 éxitos. El segundo intento de 191 fue completo. En el primer intento de 281, lectura gzip multimembro de L en el ejemplo O, faltó `exit`. El método comprobó su elegibilidad, preservó el incidente y obtuvo un éxito en el segundo intento. En 447 falló una aserción posterior a la adquisición.

| Situación | Cantidad |
|---|---:|
| Éxitos conservados, índices 0 a 446 | 447 |
| Intentos con alguna instantánea ausente, índices 113, 117, 191 y 281 | 4 |
| Registro completo rechazado en el examen, índice 447 | 1 |
| Intentos consumidos | 452 |
| Índices aún sin lanzar, 448 a 1603 | 1156 |

El [corte parcial](partial-c/SHA256SUMS) se fijó en `f149404b2ac797388590a1ab3f5cd32d000f11d9`. Su huella de inventario es `22cb433fb4840727ddaed3481f49d4abf12c10b09a83d7dd3c19517090bbfd5c`.

- La [configuración](partial-c/matrix/setup.json) y 22 grupos de 20 conservan los índices 0 a 439. Los nueve grupos anteriores al 180 son copias exactas del primer corte. El grupo 009 conserva su prefijo de once registros.
- El [registro encadenado](partial-c/journal/events.jsonl.gz), SHA-256 `372b4bf014a8803268ad34b97a5375b6ad3d4402ebd801ea07e50c9de1281a0d`, conserva 258 inicios y resultados nuevos, 256 aceptaciones, un reintento y una parada. Los siete éxitos de 440 a 446 del grupo 022 abierto se reconstruyen de los sucesos `result` y `accept`. Las siete huellas coinciden con el prefijo de `start` y `stop` de 447. No se ha fabricado un grupo final ni una tabla de fases para una matriz incompleta.
- [447.json](partial-c/447.json) transcribe los tres últimos sucesos. [447.trace](partial-c/447.trace) conserva su traza sin uso interno de CPU. Las copias son cotejables con el registro. El [recolector](partial-c/collect-1.txt) terminó con [código 1](partial-c/collect-1.rc). En la traza de Python se sustituyó la ruta local por `$package`.
- La preparación privada conserva los canales de cada intento nuevo. La parada preserva además el directorio de 447 con entrada y traza y la excepción. Se cotejaron todos los sellos incluidos en los sucesos, los canales y las proyecciones. Los canales previos de 117 y 191 también se comprobaron por contenido. No existen canales individuales de 113.

## La colisión de tamaños

La clave es `memoria.c.raw.L.-.nexo.1`, primera pasada, trabajador O, operación. La [selección original](../fileio/results-c/selection.json) y el registro coinciden. El trazador 619269 observa al lanzador 619272 y al hijo 619277. El hilo de trabajo es 619286. La respuesta `1 1081344 329048 1647421835 0 0 0 50` indica una operación, 1.081.344 bytes de entrada, 329.048 de salida, la huella acumulada, cero aperturas y copias de prefijo y el primer byte 50. El objetivo de una operación no produce archivo en esta modalidad. Los estados de salida fueron correctos y el error estándar quedó vacío.

Los argumentos, PID, parentesco y SHA-256 del ejecutable y del lanzador están en [la identidad registrada](partial-c/447.json). El trabajador tiene SHA-256 `a506a11a8feb443ee5325853bea5981a2c4bf6e0706dcbd048ffdb03e7030dc9` y su C emitido `e66ffffdc8968ad5d57ce8cf7defbdfc21c39de986f727949c1e5ee5a0d4f4c7`, según [la preparación O](../fileio/results-c/preparation/O/report/B/binaries.json).

| Orden de adquisición | Dirección inicial | Mapa inicial, bytes | Evolución y devolución observadas |
|---|---|---:|---|
| Entrada | `0x7ef08cc16000` | 1085440 | Devuelta al final de las cuatro |
| Tokens | `0x7f009cf29000` | 135168 | Devuelta tras el índice |
| Índice | `0x7ef08cb95000` | 528384 | Devuelto primero, en la misma dirección |
| Resultado | `0x7ef08cb74000` | 135168 | Pasa a 266240 en `0x7ef08cb33000`, después a 528384 en `0x7ef08cab2000`. Se devuelve tras los tokens |

La [traza](partial-c/447.trace) muestra dos `mremap` con `MREMAP_MAYMOVE` en la última cadena. Ninguno de sus rangos se solapa con el índice, los tokens o la entrada. Los cuatro `munmap` indican retardo y retorno 0. La captura `index` leyó en el hilo 619286 la llamada 11 en `0x7ef08cb95000` con longitud `0x81000`. Es la primera de las dos devoluciones de 528.384 bytes. La dirección de la segunda es distinta. Una comprobación por tamaño, por número de apariciones o solo por orden sería insuficiente.

El final del mapa del índice coincide con el comienzo del de entrada. En la instantánea se ve una única región anónima marcada de 1576 KiB residentes, compatible con esos 516 + 1060 KiB. Coexiste otra región anónima de 516 KiB, con 324 residentes y sin la marca del índice. La sonda guarda medidas y la marca de contención por región. No conserva todos los extremos de cada región. Las direcciones proceden de la llamada observada y de la traza. `large`, `release` y `exit` superan el resumen original. En `index`, `VmHWM` era 3096 KiB. En `release` y `exit` era 2972 KiB, igual al máximo devuelto por `wait4`. La discrepancia permanece registrada sin sustituir un valor por otro ni atribuirle un mecanismo interno.

## Qué crece

[Run y Own](../nexo/main.n#L161-L203) llaman a [Encode](../../compression.n) con salida propia. Se crea el estado de Fast y un destino auxiliar de 8192 bytes. La lista de resultado empieza vacía y recibe cada porción mediante `Append`. En [las líneas del C generado](lines.json) de O, `f95_Encode` conserva el codificador en `l9`, el auxiliar en `l10` y el resultado en `l11`. La línea 10696 añade a `l11`. Antes de soltar el codificador se mueve el resultado al valor devuelto. `Run` lo usa en el cálculo de la huella y lo libera después. El cuerpo de `List_U8_Append` llama a `nx_array_room` si falta capacidad. Se solicita el máximo de la longitud necesaria y el doble de la capacidad anterior. La ruta de reasignación alcanza `realloc`.

En estos mapas la secuencia 135168, 266240 y 528384 corresponde a capacidades de 128, 256 y 512 KiB con una página adicional. La segunda ampliación es necesaria para alojar los 329.048 bytes de L en esa secuencia. El bloque Fast usa por separado 32.768 U32 para tokens y 65.536 I64 para el índice. Las direcciones, el orden de vida, los tamaños, las líneas emitidas y los [controles de capacidad](../../docs/correccion-constructores.md) sustentan la atribución a la lista de resultado. La traza no proporciona una pila de llamadas ni nombres de objetos. No se observa una ampliación de la reserva del índice ni se acredita un defecto de Nexo.

## Alcance que deben evaluar A y B

El [censo derivado de las 97 claves](scope.tsv) cruza modalidad, operación, tamaños de salida, huellas, exigencia de `index` y pertenencia a las diez claves históricas. Los 131.072 bytes de la columna `own_above_131072` describen la capacidad inicial de la cadena observada de mapas grandes. No son una tolerancia de memoria ni una regla para aceptar llamadas.

- De las 28 claves que exigen índice, 12 de archivo, cuatro de flujo y cuatro de RAM entregan por porciones. No acumulan el resultado mediante `Own`. Las ocho restantes son cuatro de memoria y cuatro de mensajes. En estas ocho solo L, 329.048 bytes, y R, 1.048.736 bytes, superan 131.072. P produce 11.897, Z produce 6708 y los mensajes, como máximo 9250.
- R conserva el [control original de cuatro ampliaciones](../fileio/resident_io.py#L278-L307) en [su piloto](../fileio/results-c/preparation/probes/report/pilots/101231). L presenta dos y coincide en tamaño final con el índice. Ninguna de las dos claves pertenece a las diez históricas. Las diez mantienen sin excepción su exigencia de ausencia de `mremap`.
- Sin `index`, las cuatro operaciones de memoria con Store y las cuatro lecturas dinámicas grandes también producen una lista propia por encima de ese tamaño. Ya hay ampliaciones en las cuatro variantes de Store para L del prefijo aceptado. El examinador original de esas operaciones no pasa por `verify_index`. No se debe inferir la presencia de una llamada concreta solo por el tamaño total.

El problema pendiente es cómo revisar la evidencia íntegra de 447 sin repetirla ni alterar su rechazo histórico. Se debe distinguir el índice vivo de una ampliación de resultado incluso si coincide el tamaño del último mapa. Un falso emparejamiento también es posible si se pierde la instantánea del primer `munmap` y se observa la segunda devolución de ese tamaño. La comprobación de [ausencias del complemento](../fileio-continuation/attempt_proof.py) exige actualmente una única devolución de 528.384 bytes. La regla de presencia y la de ausencia requieren revisión conjunta. Este corte no autoriza excepciones, sustituciones de fase, un cambio de lector ni la continuación.

## Reproducir sin ejecutar la sonda

Desde el paquete con CPython 3.12 sin optimización y el historial completo, ejecutar las órdenes siguientes.

```sh
d=bench/fileio-stop
(cd "$d/partial-c" && sha256sum --check --quiet SHA256SUMS)
python3 -B "$d/verify_stop.py"
python3 -B "$d/scope.py"
```

El [lector de la parada](verify_stop.py) reconstruye el prefijo, comprueba cada aceptación y exige el rechazo del índice 447 por la línea original de `verify_index`. También exige el rechazo de la matriz incompleta. El [lector de alcance](scope.py) coteja la selección, el piloto de R y las identidades de código. Con el trabajo privado de C, añadir `--work "$work"` a ambas órdenes para cotejar además todos los canales y las líneas extraídas del C completo. El segundo lector permite regenerar los dos derivados con `--write` solo en una copia que carezca de `scope.tsv` y `lines.json`. Los [estados directos](checks-c) distinguen las verificaciones públicas y privadas. Un retorno 0 de estos controles reproduce la parada, sin aprobar la captura ni la entrega.
