# Continuación de la observación de memoria

El [criterio de A](../../docs/precision-recuperacion-memoria.md) y el [PASS de B](../../docs/validacion-precision-recuperacion-memoria.md) autorizan un nuevo intento completo cuando queda demostrada la falta de una o varias instantáneas. La evidencia parcial sigue rechazada. Este procedimiento se aplica solo a la [sonda suplementaria](../fileio/resident_io.py). Sigue vigente el [FAIL de C](../../docs/bloqueos-archivos.md) por 50 pares de rendimiento. Ningún código de este directorio abre el reloj de la campaña ni cambia sus controles, datos o censos.

## Orígenes independientes

C parte del [corte interrumpido](../fileio-recovery/README.md) `d245b68bafe26686ba888e932618b44c91d0065b`. La serie principal de C se publicó en `dc67178913aa3ad962fd4f3988de6bd37b0e4f96`. La [comprobación inicial](baseline_completion.py) coteja los archivos del corte parcial con los objetos de Git en una copia temporal. Ejecuta allí las órdenes originales de comprobación de las dos listas de huellas y el lector original. El lector debe rechazar la observación del primer intento de 191, el reintento con la antigua regla de una sola fase ausente y la matriz parcial. Los nueve grupos comprimidos y las once entradas del último grupo suman 191 observaciones aceptadas. Las 113 iniciales coinciden con el primer registro. Se conservan los dos códigos 1 de los observadores, ambos informes y los tres incidentes.

| Índice de C | Primer intento | Continuidad |
|---|---|---|
| 113 | Faltó `release`. Los canales individuales del primero no se guardaron. | Conservar el segundo intento completo. |
| 117 | Faltó `exit`. Exigir también el lector histórico de una sola ausencia. | Conservar el segundo intento completo. |
| 191 | Faltaron `exit` y `release`. El único mapa disponible es de `large`. | Empezar por el intento 2. Quedan como máximo tres intentos de este índice. |

Se conservan **194 intentos consumidos**. Para C quedan 1413 índices del 191 al 1603 en CPU lógica 4. Los grupos 000 a 008 se copian byte a byte. Se preservan los registros 180–190 al principio del 009, que solo se cierra al completar 191–199. D comienza por el intento 1 de su índice 0 con sus propios materiales, ejecutables, afinidad, observaciones e incidentes. La ejecución de D no incorpora el prefijo de C.

En 191 se conservan las identidades del lanzador 533509, el hijo 533510 y el hilo 533511. Los 105 sondeos de `large` no cuentan liberaciones. Se exige el primer `munmap` de 50.331.648 bytes de ese hilo, su `madvise` de 268.414.976 bytes con éxito y retardo, la salida del hijo con 0 y el retorno del mismo PID al padre con 1044 KiB. La entrada, respuesta `1 1051 1048576 2166136261 2 0 0 0` y huella de salida se cotejan con la selección. La ausencia de `output.part` del intento interrumpido se acredita por la comprobación previa al sellado en el [complemento conservado](../fileio-recovery/resume_fileio.py). No se reconstruye el directorio efímero. Los seis canales privados de 117 y 191 se cotejan por contenido y por la proyección publicada. Las fechas de modificación de los dos directorios privados no se usan como evidencia.

## Reglas por intento

La secuencia original comprende 40 vacíos en total y dos vueltas de operación y preparación para 94 claves del trabajador con cuatro variantes y tres del ejemplo con cinco variantes. Se exigen 1604 éxitos completos. Antes de la primera captura se contrastan manifiestos, instrumentos del banco, preparación, fuentes extraídas, materiales, entorno, opciones y binarios. Antes de cada lanzamiento se comprueban la afinidad, los ejecutables, la entrada y el directorio limpio.

El [colector](continue_memory.py) llama al mismo `acquire` con las mismas órdenes y los mismos retardos de entrada de strace. Son 100 ms en `exit_group`, 120 ms en `madvise` para Nexo y 110 ms en `munmap` para sus operaciones. El colector lee `reply`, `error`, el proceso y los contadores de sondeo al evento local `PY_RETURN` de esa función en CPython 3.12, una vez terminada la comunicación. En una excepción los obtiene del marco de la función. Así se guardan las respuestas y errores que vio el recolector, junto con la traza original. Se comprueban la salida normal, el máximo de espera, el objetivo −1 o una única operación, la huella del archivo o su ausencia y la inexistencia de `output.part`. Los intervalos internos y el resto de los campos de uso de CPU quedan solo en el directorio privado. La copia pública guarda las huellas, el resultado funcional, el indicador de trabajo y la traza normalizada.

Para aceptar una observación hace falta que `acquire` devuelva el registro completo del mismo hijo y que `examine` lo valide. Se conserva el primer éxito íntegro. Un rechazo del examinador tras ese retorno detiene el proceso. Para volver a intentar una captura, la [prueba de cada ausencia](attempt_proof.py) exige lo siguiente.

- La excepción procede de la aserción de presencia de la primera fase obligatoria ausente de `acquire`. Se comprueban marco, línea, código, tipo y detalle. Todos requieren `exit`, trabajador y ejemplo Nexo requieren también `release`, incluso en la preparación del trabajador. Las operaciones Fast requieren además `index`. La fase `large` es opcional y por sí sola nunca origina un reintento. Se aplica además `check_missed` si falta una sola fase.
- Se conservan las identidades observadas de ambos programas, huellas, parentesco, argumentos y estados. Una pérdida de `exit` de un vacío o control sin mapas solo es recuperable cuando constan las dos identidades y todas las demás pruebas.
- Se recomponen las llamadas intercaladas, se comprueban la espera única y su máximo positivo y se examina cada captura disponible con `summarize`. Se exige `validate_failure` por cada ausencia. Se identifica el hilo de Nexo por la traza del árbol, las instantáneas disponibles y la pila del hijo. La devolución se realiza con `MADV_DONTNEED` sobre más de 250 MiB, antes de salir y con éxito retardado. El mapa de índice de 528.384 bytes se coteja por dirección y tamaño desde la adquisición hasta la devolución retardada. Los rangos ampliados del resultado deben ser distintos.
- Un fallo de otra clase, ambigüedad, identidad perdida, agotamiento de espera o cuarto intento incompleto detienen la recuperación. Un inicio sin resultado verificable consume el ordinal y no habilita la continuación. No se elige por RSS, signo o páginas. La regla tampoco supone que los fallos de observación sean aleatorios.

## Registro verificable

La carpeta `continuation` se exige nueva bajo el trabajo privado del revisor. No se debe borrar, reiniciar ni sustituir ante una interrupción. Se conservan tres directorios separados.

| Directorio | Contenido |
|---|---|
| `matrix` | Configuración, 80 grupos de 20 hijos y uno de cuatro, tabla de fases e inventario original. |
| `journal` | Sucesos de la recuperación con sus huellas y manifiesto propio. |
| `private` | Canales de cada nuevo intento. Conservar localmente y excluir de la publicación. |

En `events.jsonl.gz` cada línea es un miembro gzip completo. Su sello es SHA-256 del JSON canónico de los campos `previous` y `event`, con claves ordenadas y sin espacios. El primer enlace vale `null`. La cabecera identifica el método publicado, propietario, configuración, preparación, secuencia y antecedentes. Cada suceso `archive` enlaza mediante su contenido un resultado previo o el manifiesto de su incidente. La frontera da el índice, ordinal y huellas del grupo abierto. Los 194 antecedentes de C son referencias al registro original. No se les atribuyen lanzamientos nuevos.

1. Antes de lanzar al hijo se escribe y sincroniza `start` con índice, ordinal, clave, rama, modo, entrada y huellas del grupo abierto.
2. Se preservan los canales originales. Se sincroniza `result` con la lectura, capturas, respuesta, huellas, comprobaciones de archivo y detalles de la excepción si la hubo. El primer control del colector se mantiene intacto.
3. `accept` añade el registro al prefijo o `retry` conserva el prefijo y enumera todas las ausencias demostradas. Los registros del grupo abierto quedan así recuperables antes de cerrar el grupo. Ante un fallo se conservan los datos disponibles, se intenta anotar `stop` y se termina. Con o sin constancia del final, se requiere revisión antes de cualquier paso adicional.
4. Tras generar y releer los 81 grupos, `pages.tsv` y el manifiesto mediante `resident_io.verify`, se cierra el registro enlazando el manifiesto de la matriz. El [lector independiente](verify_completion.py) no importa el colector. Reconstruye los estados desde el origen, verifica la cadena, la prueba por intento y los límites por índice, y compara cada bloque de la matriz con el primer éxito íntegro correspondiente. Sin canales privados se comprueban los sellos y la proyección pública. El cotejo completo local requiere los canales privados del mismo revisor.

## Órdenes

Desde `Nexo.Compression`, con CPython 3.12 sin optimización, el historial completo y el entorno [del banco](../fileio/README.md). Usar la carpeta de trabajo original del revisor en `work`. La variable `method` contiene el SHA completo de la publicación de estos seis archivos. El control de C necesita `memory-private` bajo ese trabajo para los canales previos de los dos incidentes que los conservan.

```sh
d=bench/fileio-continuation
owner=C
cpu=4
python3 -B "$d/test_completion.py" "$work/evidence" --private "$work/memory-private" --method "$method"
taskset -c "$cpu" python3 -B "$d/continue_memory.py" "$work" --owner "$owner" --cpu "$cpu" --method "$method"
```

Las [pruebas de alteración](test_completion.py) trabajan sobre copias de la evidencia de C. Regeneran las cadenas y las sumas tras cada cambio. Los envoltorios sintéticos de éxitos antiguos sirven exclusivamente para probar el lector. No invocan `acquire`. También verifican la lectura al retorno mediante una función de prueba. Para los controles previos a la publicación se pueden omitir los dos argumentos `--method "$method"` de estas dos órdenes. La primera también admite la copia pública de C como primer argumento y sin `--private`. D usa solo la segunda para comprobar su origen, desde su trabajo y con su afinidad. Los negativos de C se revisan por separado.

Con el método y los controles previos confirmados, únicamente en el turno de observación autorizado para cada revisor, lanzar una vez.

```sh
taskset -c "$cpu" python3 -B "$d/continue_memory.py" "$work" --owner "$owner" --cpu "$cpu" --method "$method" --collect
```

Antes de publicar una matriz cerrada verificar en local los canales y el registro completo. Conservar los estados directos y registros de salida de cada orden. Si el colector se interrumpe, conservar todo el directorio y no repetir la orden.

```sh
out="$work/continuation"
python3 -B "$d/verify_completion.py" "$work/evidence" "$out/matrix" "$out/journal" --owner "$owner" --method "$method" --private "$work"
```

Para releer una entrega pública, usar como argumentos el informe primario, la matriz y el registro del mismo propietario y omitir `--private "$work"`. Las diferencias entre los máximos de espera y las instantáneas no autorizan corregir los datos originales.
