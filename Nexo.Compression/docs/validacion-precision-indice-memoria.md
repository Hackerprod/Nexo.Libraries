# Nexo.Compression 0.2.0 · Validación de la identificación del índice en memoria

**B · PASS de la [precisión de A](precision-indice-memoria.md) en `f6caf565f9b71c5e50fcc802ef4cc5aebeb9fe15` · 30 de diciembre de 2026.** La propuesta permite distinguir el índice de la salida y revisar una captura ya completa. **No se autoriza repetir 447. C sigue detenido** hasta publicar los dos lectores, comprobar el prefijo original en público y en privado, pasar los controles de alteración y recibir confirmación del coordinador. Si todo concuerda, el siguiente lanzamiento será el **índice 448, intento 1**. La revisión se limita al diagnóstico suplementario de memoria.

La huella SHA-256 de la propuesta es `4462ab310bc825b53a4f6003b5f640cb308c2a3333689697b4bcef5d1cd479da`. Es el único cambio sobre `8709d7fc573be3fb8faebe7e3061ec373080c7d7`. Entre la referencia de A, `15d5fbd`, y ese padre se publicó el [FAIL de D en la comparación inicial](validacion-comparacion-migracion.md). Permanecen los cuatro excesos de C y el de D en esa comparación, las 18 subidas pendientes de D, el [resultado de construcción de K](correccion-constructores.md) y el [FAIL de C sobre el producto](bloqueos-archivos.md) con 50 pares en 21 claves. Ningún reloj, máximo, perfil, alerta ni decisión de rendimiento se vuelve a abrir con esta revisión.

## Reproducción de B

Usé CPython 3.12.14 con aserciones, sobre una copia privada de `Nexo.Compression` con acceso de lectura al historial. Estas órdenes, desde la copia de ese paquete, devolvieron 0. No se lanzó ningún hijo de la sonda.

```sh
d=bench/fileio-stop
q=bench/fileio/results-c
p="$q/preparation"
(cd "$d/partial-c" && sha256sum --check --quiet SHA256SUMS)
python3 -B "$d/verify_stop.py"
python3 -B "$d/scope.py"
python3 -B bench/fileio/resident_io.py "$p" "$p/probes/report/pilots/101231" --owner C
python3 -B bench/fileio-continuation/test_completion.py "$q" --method 90115bfb90528729baa91073d8341ed115c8d841
```

- El [manifiesto de 39 archivos](../bench/fileio-stop/partial-c/SHA256SUMS) y el [diario comprimido](../bench/fileio-stop/partial-c/journal/events.jsonl.gz) coinciden con los dos SHA-256 del §1. Se reprodujeron los rechazos históricos del [primer corte](../bench/fileio-recovery/README.md), la matriz incompleta y el fallo de la línea 284 en la lectura de 447. El [retorno original de la recogida](../bench/fileio-stop/partial-c/collect-1.rc) sigue siendo 1.
- El [piloto 101231](../bench/fileio/results-c/preparation/probes/report/pilots/101231/pages.tsv) pasó con su manifiesto y sus 16 hijos, 16 filas de salida, 13 de devolución de pila, tres de índice y siete de mapa grande. Reproduje 43 rechazos de alteraciones públicas. Los dos controles adicionales de canales hasta los [45 de C](../bench/fileio-stop/partial-c/negative-1.txt) requieren los originales privados.
- Trabajé con las proyecciones públicas, los [extractos del C](../bench/fileio-stop/lines.json) y las [comprobaciones publicadas de C](../bench/fileio-stop/checks-c). No leí los canales, directorios retenidos, binarios o cuerpos C privados de C. El propietario debe cotejarlos antes de continuar, incluidas ambas órdenes de parada y alcance con `--work`, las huellas de los cuatro trabajadores, la excepción y las entradas. Nunca reconstruir los canales individuales que no se conservaron en 113.

## Identidad y continuidad

En una sonda independiente reconstruí la secuencia desde la selección, alternando el orden de variantes según la paridad de pasada más posición de clave. Comparé los grupos con el diario y recorrí los 970 sucesos. Para cada línea recalculé SHA-256 del objeto con `event` y `previous`, empezando por enlace nulo. Para cada registro apliqué la misma serialización JSON que [`encode`](../bench/fileio-continuation/attempt_proof.py), con claves ordenadas, separadores compactos, sin valores no finitos y conservando los tipos.

| Punto de control | Resultado de B |
|---|---|
| Origen y frontera | 194 intentos, 191 éxitos. Grupo 009 abierto con 11 registros. |
| Continuación | 258 inicios y 258 resultados, 256 aceptaciones, un reintento y una parada. |
| Corte | 452 intentos, 447 registros aceptados, cuatro interrupciones y una captura completa rechazada. |
| Huella encadenada de `result` de 447 | `3322754a135ea9b96f2aa75a8eb40b6434bdcb1779a98b9974ac36822dba70c9` |
| Huella de `stop` | `b3ec92f43bda63187e5dd4f18585bd27b6e4f9e014b645164ee85ae9814d7283` |
| Huella canónica de `result.data.record` | `7205742970addf407b45dc6183d55a5d6b31fbbd137a0e2bb820e589db884e2a` |

Conservar los primeros intentos de 113 sin `release`, 117 sin `exit`, 191 sin `exit` ni `release` y 281 sin `exit`, con sus segundos intentos completos. En 113 se preservan la traza, la excepción y el prefijo disponibles. Comprobé las identidades, fases, espera y correspondencia de pila aplicables a los 448 registros completos, los tres intentos parciales con instantáneas conservadas y los 16 del piloto. También apliqué [`calls`](../bench/fileio-continuation/attempt_proof.py) a esos registros. Solo 447 tropieza con el supuesto de una devolución única por tamaño en `verify_map`. Esa prueba aislada termina en `ValueError` en `sole`. La [parada registrada](../bench/fileio-stop/partial-c/collect-1.txt) ocurrió antes, en la aserción del nombre R en `verify_index`. No confundir ambos diagnósticos.

Los siete sellos de 440–446 coinciden con el prefijo de inicio y parada de 447. Exigir `setup.json` y los grupos 000–021 idénticos byte a byte. Solo tras la doble comprobación cabe añadir en un diario nuevo la revisión explícita que enlace el resultado, rechazo, código y sellos anteriores. Mantener 447 como octavo registro íntegro de 022 sin alterar ningún suceso antiguo. Así se tendrían 448 registros con los mismos 452 intentos. La siguiente entrada es `[0, "memoria.c.raw.L.-.nexo.1", "K", "idle"]`. Cerrar 022 al llegar a 459. Restan 1156 índices hasta 1603 inclusive.

## Qué identifica la captura

En [447](../bench/fileio-stop/partial-c/447.json) coinciden trazador 619269, lanzador 619272, trabajador O 619277 e hilo 619286. La respuesta fue `1 1081344 329048 1647421835 0 0 0 50`. Exigir también el objetivo 1, entrada y argumentos, sellos del lanzador y trabajador, error estándar vacío, ausencia de salidas y un solo retorno satisfactorio de espera con el PID correcto. La operación en memoria entrega recuentos y huella acumulada. El SHA-256 de los bytes de referencia procede del oráculo, sin un archivo de salida de este hijo para compararlo.

Reconstruí por separado las llamadas de la [traza](../bench/fileio-stop/partial-c/447.trace), uniendo fragmentos por tarea, conservando posiciones de entrada y retorno. Separé el lanzador del espacio del hijo y su hilo. Para los mapas del hijo usé intervalos semiabiertos, suma acotada y redondeo a página. Seguí altas, sustituciones, bajas y movimientos contra los mapas vivos, incluida la pila. El extremo de una región puede coincidir con el inicio de otra. Una llamada intercalada que deje incierto el orden, una modificación de protección o una devolución parcial que toque un intervalo protegido impiden acreditar su vida.

| Hito | L de 447 | R de control en V, hilo 371829 |
|---|---|---|
| Entrada | `0x7ef08cc16000`, 1.085.440 B | `0x7efbb26b2000`, 1.052.672 B |
| Tokens, 135.168 B | `0x7f009cf29000` | `0x7f0bc29bd000` |
| Índice, 528.384 B | `0x7ef08cb95000` | `0x7efbb2631000` |
| Salida, 135.168 B | `0x7ef08cb74000` | `0x7efbb2610000` |
| 266.240 y 528.384 B | `0x7ef08cb33000`, `0x7ef08cab2000` | `0x7efbb25cf000`, `0x7efbb254e000` |
| 1.052.672 y 2.101.248 B | Sin esos pasos | `0x7efbb244d000`, `0x7efbb224c000` |

La secuencia de `Own`, [`Encode`](../compression.n#L310-L327) y `Digest` distingue las listas vivas. En O, la línea 10696 del C añade al resultado `l11`, separado del estado `l9` y del auxiliar `l10`. Los incrementos corresponden a `4096 + (131072 × 2^j)`. En ambos casos se devuelven índice, tokens, salida final y entrada, por ese orden, con retardo y retorno 0. Las dos devoluciones de 528.384 B de L pertenecen a objetos distintos. La instantánea recoge el **primer** `munmap`, llamada 11 en la base del índice y longitud `0x81000`. En R el resultado sigue creciendo. Se mantienen las cuatro ampliaciones y el examen anterior completo. Las trazas por sí solas no nombran listas. Verificar por compilación el C íntegro, el orden de destrucción y las pruebas de direcciones y capacidad.

La región marcada en L es anónima `rw-p` con 1576 KiB residentes, compatible con el índice contiguo a la entrada. La región de 516 KiB con 324 residentes carece de marca. [La captura](../bench/diagnostico/pages.py#L34-L51) conserva contención y métricas. No guarda los extremos de cada mapa. No convertir esa agrupación en condición universal ni en tamaño del índice.

Recalculé las 20 columnas de [`summarize`](../bench/fileio/resident_io.py#L307-L351) de las 69 capturas de índice disponibles, 65 del prefijo incluido 447, una de 117 interrumpido y tres del piloto. Las 68 que admite el lector coinciden. Para 447 obtuve, en el orden de `FIELDS` y en KiB,

```text
2972 3096 3096 2356 740 0 0 3096 2356 740 16 16 2280 180 604 -124 0 0 0 0
```

Mantener el máximo de 2972, la diferencia de −124 en el índice y las fases `large`, `release` y `exit` que pasan el resumen original. En R el máximo fue 3588 frente a 3764 en el índice, diferencia de −176. Ninguna de estas diferencias autoriza corregir el dato, repetir ni afirmar su causa.

## Alteraciones que discriminan los controles

En copias temporales comprobé que el recorrido por direcciones rechaza cambiar el hilo, elegir la segunda devolución, invertir devoluciones, quitar un retardo, cambiar una bandera o un origen, solapar memoria viva, desbordar el extremo, proteger o devolver parcialmente el índice, añadir un `munmap` o marcar la región de salida. La contigüidad real pasó. Tres casos exigen especial cuidado.

1. Al retirar el primer `munmap` de 528.384 B de L y la fase `index`, [`validate_failure`](../bench/fileio-recovery/resume_fileio.py#L34-L53) aún devolvió 2972 por la llamada de la salida. Mi comprobación de la vida del índice lo rechazó. Si se conserva una captura de la segunda dirección el procedimiento se detiene definitivamente para ese intento, sin clasificarlo como pérdida.
2. En copias sintéticas de L, [`check_missed`](../bench/fileio-recovery/resume_fileio.py#L77-L101) pasa al retirar solo `index`. Al retirar solo `exit` o solo `release` cae en la línea 284. Conservar el rechazo y verificar también las comprobaciones posteriores que no alcanzó, incluidas las identidades. Si faltan varias fases, probar la llamada concreta por cada ausencia y examinar las presentes. Ninguna copia alterada representa una interrupción real.
3. Al trasladar solo `index.maps` de L al piloto R, `summarize` y `calls` pasaron y la diferencia entre RSS y mapas pasó a +668 KiB. Más aún, una mezcla entre dos capturas de V **conservó todas las filas del examen**. Por eso el segundo lector debe contrastar el objeto completo con la adquisición de origen.

### Negativo reproducible de mezcla entre hijos

Usar una copia del [grupo 002](../bench/fileio-stop/partial-c/matrix/batch-002.json.gz). Descomprimir el JSON y conservar el original fuera del árbol alterado. Los registros 45 y 51 corresponden a las posiciones 5 y 11 del grupo.

```python
from copy import deepcopy
from hashlib import sha256
import gzip
import json

def sello(x):
    return sha256(json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()

with gzip.open('bench/fileio-stop/partial-c/matrix/batch-002.json.gz') as origen:
    grupo = json.load(origen)
copia = deepcopy(grupo)
copia[11]["captures"]["index"]["maps"] = deepcopy(grupo[5]["captures"]["index"]["maps"])
assert sello(grupo[11]) == "222b67a10106ec45d5996b4d097107806097ed80d889469b6091068d9069c993"
assert sello(copia[11]) == "ff5d7e326386e1dc1f43efc28365cc71aba05ec22d0771862399357972ed43ee"
```

El registro del hijo 526793 mantiene su PID, hilo, llamada, dirección, traza y estado, pero recibe 32 mapas de 526704 en lugar de sus 33. Ambas regiones marcadas tienen 516 KiB residentes. En la copia pasaron `examine`, `calls` y la comprobación de direcciones, con las mismas cifras. Cambié también el sello de `archive` de 51, recalculé los enlaces de los 970 sucesos, recomprimí el grupo y el diario y rehice el manifiesto. La cadena resultó internamente válida. La discrepancia de mapas con el [grupo de origen](../bench/fileio-recovery/partial-c/batch-002.json.gz) y los sellos originales detectaron la sustitución. La copia intacta vuelve a coincidir. Exigir este negativo, con diagnóstico de registro y fase, además de las alteraciones de §§5–7. Una comparación de igualdad simple en Python tampoco basta para distinguir `false` de `0`.

## Condiciones del PASS

- **C, antes de 448.** Publicar y congelar el complemento y un segundo programa de lectura en rutas nuevas. El segundo reconstruirá las llamadas y vidas desde las líneas originales, las fases desde la selección y los registros desde los datos de origen. No importará el nuevo recolector ni su decisión. Para cada intento cotejar propietario, método, preparación, índice, ordinal y enlace anterior. Comparar el objeto íntegro con la fuente sellada independiente de la copia que se examina, incluidos tipos, orden de mapas, marcas, estado, llamada, TID y canales. Usar los originales de los primeros grupos, el diario fijado para la continuación y la transcripción terminal solo como cotejo adicional. Publicar resultados separados de los dos lectores, aplicar los controles públicos y privados y resolver cualquier discrepancia antes de solicitar la continuación.
- **Cada propietario, durante la recogida y al cerrar.** Sin modificar los instrumentos aprobados, conservar el `result` sincronizado antes de decidir sobre él, y sus sellos originales aparte de los derivados. Cada decisión debe corresponder al mismo hijo e intento. Si las comprobaciones de los dos lectores discrepan, detenerse y preservar ese ordinal. El lector independiente comprobará también el diario de origen frente a cada grupo, fila y copia resellada. Comparar el motivo de la decisión de cada intento, las ausencias acreditadas y cada columna recalculada. Conservar un punto de comparación que no se regenere desde la copia cuestionada. Sin él, una sustitución coherente de todas las fuentes no se puede descartar por las sumas del propio archivo. La traza privada por sí sola no contiene los mapas. No cerrar si falta procedencia.
- **Alcance por fase.** Confirmé las [97 claves](../bench/fileio-stop/scope.tsv), 28 Fast y las diez históricas. Solo las operaciones Fast requieren `index`. En las 26 distintas de L y R en memoria mantener [`classify`](../bench/diagnostico/pages.py#L53-L69) y cero ampliaciones incluso en intentos incompletos. En L y R exigir siempre su cadena, incluso si no aparece la captura. No extender la regla a las 69 restantes ni a controles. Conservar en particular las ampliaciones de Store de 439, 441, 443 y 445.
- **Interrupciones.** Rigen las exigencias de [identidad y recuperación](validacion-precision-recuperacion-memoria.md) y los tiempos de espera, opciones, afinidad, objetivo y secuencia originales. Para C siguen la CPU 4 y las pausas de entrada de 100 ms en `exit_group`, 120 ms en `madvise` y 110 ms en `munmap` donde correspondan. Exigir `exit` siempre y `release` también en trabajador y ejemplo Nexo. Solo admitir `large` opcional en las operaciones previstas. Solo la primera aserción de presencia aplicable en `acquire` puede abrir un reintento, con todas las ausencias verificadas. Falta de identidad, captura equivocada, excepción distinta, retorno completo rechazado o cuarto intento incompleto obligan a parar. Conservar el primer éxito sin combinar intentos ni seleccionar por magnitud.
- **D y cierre.** D verificará de forma independiente el corte de C y aplicará el mismo protocolo a sus propias observaciones, con preparación, piloto, canales, comprobaciones y decisiones propios. Mantener por revisor 1604 registros en 81 grupos para el banco original. Para [el producto con N](validacion-precision-correccion-producto.md) son 2436 en 122 grupos si se confirma el inventario sin nuevos alias. No trasladar observaciones, direcciones ni permisos entre series. Conservar la negativa del lector histórico sin escritura por matriz parcial y, al completarla, por la primera L en la línea 284. Generar y releer aparte tabla y manifiesto, comparando todas las filas compatibles y recalculando las restantes. Cualquier diferencia exige detener la revisión. Este PASS no sustituye la decisión final de D.
