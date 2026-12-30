# Qué programas de Data se pueden comparar después de la corrección

**C identifica seis programas distintos en las 17 condiciones de CSV y tres clases en las ocho de M.** La copia F conserva las siete sustituciones elegidas, recupera en el banco la traducción tardía de errores de A y aplica el [desescape por tramos](diagnostico-desescape-migracion.md). Su código de éxito difiere del de A y del de B en ambas aplicaciones. Estos cambios permiten preparar los nuevos contrastes del [apéndice](propuesta-correccion-migracion.md) conforme al [dictamen de B](validacion-propuesta-correccion-migracion.md).

Este corte comprende copias privadas y comprobaciones funcionales. Falta fijar el producto, reconstruirlo desde su revisión y comparar las huellas y la ejecución con estas copias. La [clasificación](../migration/evidence/correction/classification.json) quedó publicada en `11e47c16c56b6467bb22f2288d46634be5387eeb`, antes de cualquier tiempo de las variantes nuevas.

## Procedencia y diferencias

Cada enlace lleva al registro de compilación con el parche exacto en `diff`, las órdenes, el compilador, las huellas de las fuentes, los archivos generados y los ejecutables normales. Se usó [Nexo `07ac8865`](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0), verificado por ruta, revisión y SHA-256, con GCC 14.2.0. Las tres aplicaciones compiladas por variante son `data-bench`, la integración de M y su control original. El origen de los archivos de transacciones para las seis variantes sigue siendo [`4badaa41`](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680).

| Copia | Procedencia y cambio | Traducción de fallos de CSV | Desescape de texto retenido |
|---|---|---|---|
| [A](../migration/evidence/correction/choices/A.json) | `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` | `Failure` y `Report` | `Span.Text` |
| [L](../migration/evidence/correction/choices/L.json) | A con [el parche del banco](../migration/studies/cli.diff) | Temprana | `Span.Text` |
| [B](../migration/evidence/correction/choices/B.json) | Primer candidato `703e05f07d6b962d577e8cf5cb0ac57ea0eab628` | Temprana | `Span.Text` |
| [R](../migration/evidence/correction/choices/R.json) | B con el banco de A más `merge`, `reserve` y `writer` | `Failure` y `Report` | `Span.Text` |
| [T](../migration/evidence/correction/choices/T.json) | B con la intervención T₂ | Temprana | Por tramos |
| [F](../migration/evidence/correction/choices/F.json) | R con la intervención T₂ | `Failure` y `Report` | Por tramos |

El [registro previo al producto](../migration/evidence/correction/selection.json), publicado en `f6761283b7adf261d5aa15f814407f6c2a17522c`, delimita los cuatro cambios de F frente a B. Son `bench/main.n`, `engine/csv.n`, `bench/nexo.lock` y `examples/consumer/nexo.lock`. La integración generada solo cambia `adapter/nexo.lock`. T y F rechazan los tres bloqueos anteriores de A y los tres de B por cambio de contenido y reproducen las mismas sumas al renovarlos desde cualquiera de las dos revisiones. La variante T₁ de `Batch.Text` [quedó descartada](diagnostico-texto-migracion.md) cuando el análisis del programa normal reveló que el optimizador ya evitaba construir el error en éxito.

Las seis variantes conservan los 23.007 bytes de la documentación de la API pública y las declaraciones de confianza. Pasaron las 21 pruebas y la prueba de documentación. La diferencia de costes que infiere Nexo al restaurar `Failure` es la misma en L → A, B → R y T → F. `Checked` e `Io` recuperan `no_alloc` y `no_io`. También recuperan `no_io` las funciones `NewWorker`, `Integer`, `Reduce`, `Worker.Add`, `Worker.Totals` y `Combine`. Reaparece `Report`. B → T y R → F conservan los costes inferidos. Ninguna inferencia cuantifica el coste real de integrar funciones o propagar un resultado.

## De los datos a las instrucciones de cada condición

La [tabla de cobertura](../migration/evidence/correction/coverage.json) reúne 114 ejecuciones en copias con contadores. Son seis variantes para cada una de las 17 condiciones de CSV y tres por dos escalas y dos números de trabajadores en M. En M el recuento de la carga se comparte entre canales tras cotejar el programa. El transporte se prueba por separado. La [inspección del ejecutable ordinario](../migration/repair_reach.py) vincula cada llamada directa con la dirección de su destino, coteja el C y la reconstrucción etiquetada con las secciones originales y guarda bloques de instrucciones. La [clasificación](../migration/repair_classes.py) contrasta rutas de éxito en esos programas sin contadores.

### CSV

`Main` entra en el camino serial o reparte los archivos de C2. En ambos, `Worker.Read` recorre cada búfer no vacío con `Feed` y llama a `Worker.Add` después de consumir bytes y al terminar, aun cuando el bloque final sea nulo. El lector recorre `Cursor.Scan` y `Decode` incluso para la cabecera. En cada condición se comprobaron lecturas, registros válidos, conversiones y la salida completa. Las [aristas de F](../migration/evidence/correction/reach/F-C.json) muestran la integración del lector en `Worker.Read` y las llamadas restantes a las funciones anteriores. Cada función vigilada tiene un destino ordinario único. Se revisaron posibles integraciones en otros sitios mediante la información de líneas del C.

La tabla da el número de instrucciones en el bloque inicial y en el bloque contiguo que sigue al control válido de pila. Se llega al segundo cuando `cmp` y `jb` descartan la ruta de error por falta de pila. El cotejo efectivo compara **la secuencia de operaciones** hasta la transferencia de control inclusive. Descarta operandos y por tanto registros, desplazamientos, direcciones y tamaños reservados. Excluye `nop` y `endbr64`. Se cita un enlace por cada ejecutable.

| Copia | `Main` | `Worker.Add` | `Cursor.Scan` | `Decode` |
|---|---:|---:|---:|---:|
| [A](../migration/evidence/correction/reach/A-C.json) | 15/6 | 12/11 | 13/5 | 16/5 |
| [L](../migration/evidence/correction/reach/L-C.json) | 10/6 | 12/10 | 13/5 | 16/5 |
| [B](../migration/evidence/correction/reach/B-C.json) | 10/6 | 13/10 | 13/5 | 16/5 |
| [R](../migration/evidence/correction/reach/R-C.json) | 15/6 | 13/10 | 10/5 | 16/5 |
| [T](../migration/evidence/correction/reach/T-C.json) | 10/6 | 12/10 | 13/5 | 16/6 |
| [F](../migration/evidence/correction/reach/F-C.json) | 15/6 | 13/10 | 10/5 | 16/6 |

En B, `Worker.Add` guarda `rsi` en la pila antes de `movzx`. L omite ese guardado. En R, `Decode` prepara `Slice_U8_ToText` con `lea mov mov mov call`. En F usa `mov lea mov mov mov call`. Esta diferencia se ejecuta incluso al omitir el comercio. En C1 se suma el cambio de trabajo ya demostrado en [`Append`](diagnostico-desescape-migracion.md#comprobación-en-los-ejecutables-ordinarios). Las diferencias de instrucciones distinguen las seis copias en ejecución. Sigue abierta su repercusión en velocidad y memoria.

| Filas | Campos con escapes tratados en C1 | Omitidos por C2 | Descartados por C2 | Omitidos en C3 y en C4 |
|---|---:|---:|---:|---:|
| 6.400 | 377 | 49 | 328 | 377 |
| 640.000 | 37.648 | 4.622 | 33.026 | 37.648 |
| 6.400.000 | 376.471 | 45.850 | 330.621 | 376.471 |

C2 dio las mismas cantidades a uno y cuatro trabajadores, y también en archivo único a uno en las dos escalas con esa condición. La tabla distingue los campos de las filas seleccionadas que se omiten por proyección de los pertenecientes a filas rechazadas. En C2–C4 ninguna entrada llegó al nuevo bucle de desescape. No se atribuirá a la eliminación de textos intermedios un cambio de tiempo en esos casos.

### Proceso mixto M

El banco CSV no se enlaza en M. Los cotejos de [A con L](../migration/evidence/correction/equivalence/M-A-L.json), [B con R](../migration/evidence/correction/equivalence/M-B-R.json) y [T con F](../migration/evidence/correction/equivalence/M-T-F.json) muestran igualdad byte a byte de `.text`, `.data.rel.ro` y `.rela.dyn` dentro de cada pareja. Las únicas diferencias son el identificador GNU y nueve rutas de compilación en `.rodata`. El [inspector ELF](../migration/repair_alias.py) resuelve las referencias relativas al contador de instrucciones y las reubicaciones. Aquí no hizo falta ajustar ninguna.

- En la lectura válida de `DataCsv`, el segundo bloque de `Cursor.Scan` de [A](../migration/evidence/correction/reach/A-M.json) llega a `cmp rcx,r12` y `jle`. En [B](../migration/evidence/correction/reach/B-M.json) y [T](../migration/evidence/correction/reach/T-M.json) llega a `cmp r12,rcx` y `jge`. Se ejecutan instrucciones distintas que expresan la misma comparación. No se deduce un ahorro.
- Entre las clases B/R y T/F hay además trabajo eliminado en éxito. Para 6.400.000 filas se comprobaron 188.235 comercios con escapes. Se eliminan una extracción y una sustitución por comercio. Se ejecutan 376.470 búsquedas y se anexa el contenido en tres tramos por comercio. [Los contadores de T a cuatro trabajadores](../migration/evidence/correction/counts/T-M-6400000-4.json) conservan 730.675.346 bytes de texto del CSV. Al igual que a uno se observaron cinco aumentos adicionales de capacidad en la carga.
- En A, B y T los contadores de las 128 partes coinciden en filas, valores, textos, unión, orden, índices y capacidad al quedar preparado el conjunto. En la fase de respuesta solo se contaron 1.200 consultas dentro de los sitios vigilados. Tanto `Batch.Text` como el desescape se ejecutan durante la carga. Los [24 controles de transporte de 6.400 filas](../migration/evidence/correction/transport/) incluyen A, O, B y T, uno y cuatro trabajadores, tubería, pseudoterminal crudo y pseudoterminal con entrada por FIFO. En el último, el emisor solo abre la entrada tras recibir `ready` y su LF. En los tres se cotejaron los 1.201 registros completos.

El cambio en carga justifica comprobar de nuevo el proceso completo de F, con la meta de consultas intacta. Las copias no prueban un efecto directo sobre `Query`. Quedan los perfiles de cada fase, completar el transporte con entradas grandes y verificar los límites de espera antes de interpretar un resultado de rendimiento.

## Errores, límites y propiedad del texto

El [oráculo de texto](../migration/repair_text.py) verificó por copia 6.668 casos compilados y 268 interpretados, con comillas, límites, cortes, caracteres multibyte y nulos. Los [controles internos de F](../migration/evidence/correction/counts/F-own-0-1.json) incluyen un éxito, un nulo, cinco rechazos previos y un intervalo UTF-8 inválido. Solo se intentan dos conversiones. Los controles positivos de texto propio conservan el coste que puede inducir el propio contador. El diagnóstico de T₁ explica por qué esa observación aislada no identifica trabajo en el ELF normal.

Las copias de [A](../migration/evidence/correction/sites/A.json) y [F](../migration/evidence/correction/sites/F.json) contrastan selección y codificación con 8.192 textos de 6 y 196 bytes. En cada prueba el sitio observado pasa de 8.192 materializaciones a 8.192 vistas, con salida idéntica. Se contaron las búsquedas y comparaciones de nombres en 64, 65 y 1.024 columnas, incluyendo nombre e índice repetidos.

Los [controles de errores](../migration/repair_errors.py) comprueban 38 trazas de llamadas al sistema, además de 96 pruebas de tubería cerrada por copia. En el ejemplo de A y L se conservó SIGPIPE. B, R, T y F notificaron el error −9002 y estado 1. Al primer error de entrada se conservan la ruta con caracteres Unicode, el código y el informe anterior. Se comprobó lectura corta antes de EOF. En los ensayos con salida de éxito se guardaron en privado ambos canales íntegros. La [evidencia publicada](../migration/evidence/correction/errors/) comprueba la huella de la línea y la presencia de `ns` entero junto a `batch_rows`, `capacity` y `workers`. Esas trazas quedan fuera de toda comparación de velocidad.

En [R](../migration/evidence/correction/errors/R.json) y [F](../migration/evidence/correction/errors/F.json) se volvieron a comprobar por separado los 522 enfrentamientos de errores con uno y cuatro trabajadores. Ante `EIO` al escribir y `ENOSPC` en el cierre, se comunica −9299. Al intercambiarlos se comunica −9207. Fallar en la primera escritura deja el archivo a cero. Fallar en la segunda conserva exactamente 65.536 bytes. Si solo falla `Finish` se conservan los 65.560 bytes y se notifica el error de cierre.

## Qué se conserva y qué falta medir

Las copias de CSV de [A](../migration/evidence/correction/equivalence/C-prior-A-A.json) y [B](../migration/evidence/correction/equivalence/C-prior-B-B.json) son idénticas a las del primer intento. En M, [A](../migration/evidence/correction/equivalence/M-prior-A-A.json) y [B](../migration/evidence/correction/equivalence/M-prior-B-B.json) coinciden con sus ejecutables previos con las mismas salvedades de identificador y rutas. Se mantiene el [rechazo histórico](comparacion-implementacion.md). En [C1 grande](../migration/evidence/implementation/matrix/6400000-C1-1-data.1.json), la mediana de razones de operación B/A fue 1,361239. En [M por terminal a uno](../migration/evidence/implementation/matrix/6400000-tty-1-integrated.1.json), el cociente de medianas de consultas B/O fue 1,112108 y superó 1,10. La mediana de razones de esos mismos pares, 0,978135, es descriptiva. Tampoco se repite el [contraste de L con A en C2 a cuatro](../migration/evidence/studies/series/cli-C2-4.1.json).

La [pauta derivada](../migration/repair_schedule.py) prevé 504 procesos de implementación por equipo antes de contar sondas y recursos. Son 28 de A y L en C1, 56 de B, R, T y F en C1 y 56 de B y F en M. Siguen 84 en las diez condiciones piloto y 280 en las quince formales de A y F. En M se exige un mismo control O procedente de A para los 36 lanzamientos que le corresponden. Cada equipo empleará sus propios ejecutables. Ninguna muestra del diagnóstico se transfiere a la comparación decisiva.

Para comprobar los registros publicados desde `Nexo.Data`, use el [entorno documentado](banco-migracion.md#entorno-y-datos) y el historial Git completo.

```sh
python3 -B migration/repair_selection.py --check migration/evidence/correction
```

El [verificador](../migration/repair_selection.py) recompone diferencias, inferencias, cobertura, clasificación, órdenes y [fallos previos](../migration/repair_rejected.py). La opción `--local` exige además las extracciones privadas originales y reproduce el cotejo de los bloques y los alias de las copias.

**Antes de cronometrar** se deberán controlar también el producto publicado y sus consumidores, la equivalencia con estas copias, el entorno, los insumos, las herramientas, las interrupciones y las huellas exactas de los ejecutables finales. Las cuotas, controles y reglas de aceptación del apéndice siguen vigentes. La réplica y la auditoría de D están pendientes.
