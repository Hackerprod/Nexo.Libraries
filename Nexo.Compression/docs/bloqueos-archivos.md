# Bloqueos de la comparación de producto en Nexo.Compression 0.2.0

**C · FAIL en el banco `224152b1da6dc2f79bd90c04b5f13ecb79a2052d` · 30 de diciembre de 2026.** La [decisión original](../bench/fileio/results-c/decision.json) confirma 50 excesos temporales en 21 claves del trabajador. Cuatro de esos excesos bloquean K o V. Los otros 46 afectan a W, también si se le llama G. El ejemplo no tuvo excesos repetidos. Según [la regla de contingencia](precision-contingencia.md) y su [validación](validacion-precision-contingencia.md), estos resultados impiden conservar K, sustituir W por V o abrir la vía de VL y VG. Corresponde revisar el diseño. Está pendiente completar el diagnóstico adicional de memoria y la validación de D.

Los [datos de C](../bench/fileio/results-c/SHA256SUMS) se publicaron en `dc67178913aa3ad962fd4f3988de6bd37b0e4f96`. Se preservan las fuentes de prueba de `bb84fbd34aa827c11805eb8a36e197ee7a019db5`, las 50 huellas de los instrumentos y 128 de los [preparados](../bench/fileio/prepared-c.json), sin modificar los clientes activos. Se mantiene el FAIL de [mismas fuentes](comparacion-migracion.md) y el resultado separado de [construcción](correccion-constructores.md). Los cambios posteriores del compilador en [#87](https://github.com/Hackerprod/Nexo/commit/e7a1ce845e7b8fa4631602ec0acd871c06bf1571), [#88 y #90](https://github.com/Hackerprod/Nexo/commit/2ea19c52ff00a880e3b920b76f105ff5e56354b7) quedan fuera de la revisión ensayada `07ac8865adada732f82f264d90a5fce9d33709a0`.

## Cómo se llegó al rechazo

[Una CPU lógica, la 0](../bench/fileio/results-c/system.json), sin otra campaña simultánea. Los [cuatro eventos](../bench/fileio/results-c/events.jsonl) delimitan 7038 lotes de la serie inicial, de 10:17:08 a 10:57:40 UTC, y 6858 lotes de réplica, de 10:57:44 a 11:37:04 UTC. No hubo interrupciones de esas series. Se repitieron las 94 claves del trabajador, incluidas las escalas de 8 y 128 MiB, y la lectura dinámica zlib de P en el ejemplo. El trabajador aporta 6768 lotes en cada serie. El ejemplo aporta 270 y 90. El [banco y sus condiciones](../bench/fileio/README.md) exigen dos rondas de calentamiento y 16 útiles por serie, con al menos 250 ms en cada lote.

| Programa y par | Alertas de tiempo iniciales | En la réplica | Confirmadas |
|---|---:|---:|---:|
| Trabajador K/O | 6 | 2 | 1 |
| Trabajador V/O | 5 | 5 | 2 |
| Trabajador V/K | 6 | 5 | 1 |
| Trabajador W/O | 19 | 20 | 13 |
| Trabajador W/K | 17 | 22 | 15 |
| Trabajador W/V | 22 | 19 | 18 |
| Ejemplo V/O | 1 | 0 | 0 |
| Otros nueve pares del ejemplo | 0 | 0 | 0 |
| Total | 76 | 73 | 50 |

Se mantuvieron las 26 alertas aisladas de la serie inicial y las 23 nuevas de la réplica. El cuarto cociente fue mayor que 1 en ambas series para 33 pares, todos de W. Se conservaron [169 perfiles en 42 claves](../bench/fileio/results-c/profiles/index.json). Las primeras alarmas de memoria fueron 251 de operación y 264 de preparación entre ramas, junto a ocho de operación y ocho de preparación entre escalas. En la réplica aparecieron 236, 261, siete y once respectivamente. No hubo subida de mediana de `empty`. [Las diferencias entre ramas](../bench/fileio/results-c/memory.tsv) y [entre escalas](../bench/fileio/results-c/growth.tsv) mantienen por separado la diferencia de medianas y la mediana de diferencias.

## Dos claves de Fast impiden sustituir al escritor

En la tabla, P designa `memoria.c.raw.P.-.nexo.1` y L designa `archivos.c.zlib.L.-.nexo.1`. La comparación es la mediana de los 16 cocientes pareados de latencia por operación. Se muestran el cuarto y el decimotercero y las medianas por [orden y mitad](../bench/fileio-cost/layout-c/controls.tsv). En el orden se indica primero el resultado con el numerador antes y después el resultado con el denominador antes.

| Clave y par | Serie | Mediana | Del 4.º al 13.º | Por orden | Por mitad | Rondas > 1,10 |
|---|---|---:|---|---|---|---:|
| P K/O | Inicial | 1,163581 | 0,9110 a 1,3799 | 1,2769 / 1,0394 | 1,0646 / 1,2348 | 9 |
| P K/O | Réplica | 1,175219 | 0,8765 a 1,3337 | 1,0841 / 1,1882 | 1,1972 / 1,1499 | 10 |
| P V/O | Inicial | 1,110090 | 0,9981 a 1,4536 | 1,1698 / 1,0103 | 1,1021 / 1,1662 | 9 |
| P V/O | Réplica | 1,178100 | 0,9505 a 1,3140 | 1,1781 / 1,1860 | 1,1781 / 1,1929 | 11 |
| L V/O | Inicial | 1,232302 | 0,8505 a 1,4393 | 1,2986 / 1,1898 | 1,2998 / 1,1255 | 10 |
| L V/O | Réplica | 1,111299 | 0,8980 a 1,3630 | 1,2044 / 1,0513 | 1,1458 / 1,1113 | 8 |
| L V/K | Inicial | 1,135600 | 0,7938 a 1,3674 | 1,1356 / 1,1968 | 1,2872 / 0,8991 | 9 |
| L V/K | Réplica | 1,110296 | 0,9881 a 1,3168 | 1,1041 / 1,1294 | 1,1777 / 1,0351 | 8 |

En K/O el sentido que supera 1,10 cambia de una serie a la otra. En L V/K ambas medianas por orden exceden el límite en cada serie, mientras la segunda mitad de cada una queda por debajo. Los ocho intervalos contienen 1 y alcanzan 1,10. No prueban ventaja ni permiten excluir la pérdida. El criterio prospectivo se aplica a [las medianas exactas](../bench/fileio/results-c/ratios.tsv) incluso con esta incertidumbre, sin elegir un orden, una mitad o una serie. El límite de 1,10 queda superado dos veces por los cuatro pares.

### Qué difiere en los programas

- **O y K.** Las [26.815 instrucciones de la sección de código](../bench/fileio-cost/layout-c/identity.json) ocupan las mismas direcciones relativas en los dos ELF. Las 483 diferencias entre los 136.533 bytes pertenecen a [321 operandos de `movabs`](../bench/fileio-cost/layout-c/coordinates.tsv). Cada inmediato codifica una posición del archivo fuente que el C usa para un fallo o su punto de llamada. Coinciden archivo, columna y contenido de la línea. Cambia el número de línea al reorganizar las funciones del núcleo. Tras verificar cada inmediato y ponerlo a cero solo en dos copias en memoria, las secciones coinciden byte a byte. También son iguales `.rodata`, `.data` y `.eh_frame`. No se observa una instrucción adicional de trabajo, cambio de llamadas ni desplazamiento de bucle que explique el exceso K/O.
- **V frente a O.** El [código ordinario](../bench/fileio-cost/layout-c/routines.tsv) sí cambia de disposición. `Writer_Seal` empieza en 0x15670 en O y K, y en 0x14c40 en V, 2608 bytes antes. El desplazamiento módulo 64 cambia de 48 a 0. Hay 1981 y 1986 instrucciones respectivamente. Al excluir las que `objdump` identifica como `nop` se obtiene la misma secuencia de 1943 mnemónicos. Coincide también el recuento de llamadas directas por símbolo. `Encoder_Advance` pasa de 0x17e80 a 0x17480 con 1168 instrucciones en ambos. `Part_Encoder` pasa de 505 a 662 y `Run` de 2470 a 2649. En `Part_Encoder`, V llama directamente a `SaveBytes` donde O y K llaman a `Save.part.0`. El número de sitios de llamada de una función no indica cuántas veces se ejecutan. Los desplazamientos y la integración de funciones cambian más de un factor. No se ha aislado un efecto temporal de la alineación.
- **Trabajo observado.** En los [perfiles con `-pg`](../bench/fileio-cost/layout-c/instrumented.tsv), las cuatro ramas registran por operación 33 llamadas a `Writer_Seal` y tres a `Encoder_Advance` en P, 33 y 18 en L. `Writer_Seal` concentra casi todas las muestras en estos perfiles. Se trata de la emisión de bloques del códec. No es `fs.Writer.Write`. En L las [trazas de los archivos](../bench/fileio/results-c/preparation/V/report/B/io.json) mantienen 20 aperturas y 18 entregas positivas en O, K y V. V evita las 18 copias de prefijo, que sumaban 329.054 bytes. P usa memoria completa y no llama a esa adaptación de archivo. La atribución de símbolos en una compilación instrumentada no sustituye al control de aperturas reales ni al desensamblado del ejecutable ordinario.

No queda acreditada una regresión del lenguaje. Las observaciones adversas, incluidas las de un par cuya sección de código cambia solo en datos de posición, siguen bloqueando la entrega con la regla original.

## Diagnóstico de W independiente del reloj de decisión

En la lectura dinámica zlib de P, W/V dio 1,384989 y 1,601354 en las series ordinarias. Sus intervalos fueron 1,0684 a 1,6273 y 1,3095 a 1,9630. Tras cerrar los perfiles se ejecutó el [plan de contadores](../bench/fileio-cost/README.md) fijado durante la réplica. Se cotejaron cuatro trazas y 32 hijos en el sistema de archivos `overlayfs`. Las dos políticas de E/S se reprodujeron también en un ejecutable POSIX sin Nexo ni códec.

| Diferencia pareada W menos V, por operación | Trabajador | Control POSIX |
|---|---:|---:|
| Mediana de CPU de usuario | −97,076 µs | 0,000 µs |
| Mediana de CPU de sistema | +49,080 µs | +551,970 µs |
| Pares con incremento de CPU de sistema | 5 de 8 | 7 de 8 |
| Rango de incremento de cambios voluntarios de contexto | +0,941 a +0,973 | +0,940 a +0,980 |

Los [contadores de CPU](../bench/fileio-cost/results-c/cpu.tsv) y las [ocho diferencias por contexto](../bench/fileio-cost/results-c/pairs.tsv) muestran casi un cambio de contexto voluntario adicional en cada operación de W, también al reproducir únicamente la sucesión de E/S. El efecto observado puede aparecer sin Nexo. No se midió en qué llamada ni cuánto duró cada espera. Tampoco se identificó un mecanismo interno del almacenamiento. No se generaliza el resultado a otros sistemas de archivos ni se atribuye toda la diferencia temporal a esa señal. La reducción de aperturas de 19 a dos de este caso no permite compensar los 46 excesos repetidos de W.

## Reproducir el cotejo

Usar la [guía del banco](../bench/fileio/README.md) y la [del diagnóstico POSIX](../bench/fileio-cost/README.md). Desde el paquete, con las cuatro preparaciones del propietario bajo `work` y GNU Binutils 2.44, ejecutar el [lector de código](../bench/fileio-cost/layout.py) sobre la evidencia ya publicada.

```sh
d=bench/fileio-cost
python3 -B "$d/layout.py" "$work" bench/fileio/results-c "$d/layout-c" --owner C
(cd "$d/layout-c" && sha256sum --check --quiet SHA256SUMS)
(cd "$d/results-c" && sha256sum --check --quiet SHA256SUMS)
```

Para generar un cotejo propio usar una nueva carpeta de destino, el informe del mismo revisor y `--write`. Se requieren los ejecutables y el C ya identificados por el banco. No se recompila al comparar las instrucciones. Los [registros de ejecución](../bench/fileio-cost/execution-c/README.md) incluyen los estados de salida, la discrepancia de la sesión envolvente y el control independiente de las alteraciones.
