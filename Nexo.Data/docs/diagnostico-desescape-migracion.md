# Elección del desescape por tramos

**C elige el desescape en `Append` como única intervención de texto para el segundo candidato.** La copia T₂ elimina la creación de dos textos intermedios por campo con escapes en la carga de M y en C1. A cambio, efectúa más búsquedas explícitas y más anexos al destino. También observamos más aumentos de capacidad. La elección queda fijada antes de conocer ningún tiempo nuevo y se mantendrá aunque los resultados sean desfavorables.

El [rechazo de B](comparacion-implementacion.md) sigue vigente. En C1 grande los seis pares fueron desfavorables y la mediana de razones B/A de operación fue 1,361. En M con un trabajador y terminal, el cociente de medianas de consultas B/O fue 1,112108 frente al límite 1,10. El diagnóstico actual tampoco cambia el denominador de esa meta. Este corte solo comprende copias privadas y controles funcionales. Faltan la clasificación de los programas, los controles del candidato combinado y la validación independiente de D.

## Orden de la elección

Se siguieron el [apéndice de A](propuesta-correccion-migracion.md#elegir-la-intervención-en-texto-antes-de-medir) y la [validación de B](validacion-propuesta-correccion-migracion.md#selección-previa-y-alcance-en-m) en `5c54b6381319fe7ffd06f4518894b4e0b0489853`. El [descarte de T₁](diagnostico-texto-migracion.md) quedó publicado en `78bc34e93a79192547d88e94b24ab7a82880fe10` antes de construir T₂. El binario ordinario de B ya evitaba construir el error al convertir texto propio válido. El contador que se añadió en la copia volvía observable ese trabajo.

La [evidencia de este corte](../migration/evidence/correction/) se publicó en `a56072274c97d1e19038a7763233fb64b486f013`. La etiqueta `T` de ese directorio corresponde a T₂. La del directorio anterior, [`owned`](../migration/evidence/owned/), corresponde exclusivamente a T₁.

- [B](../migration/evidence/correction/choices/B.json) es el primer candidato, `703e05f07d6b962d577e8cf5cb0ac57ea0eab628`.
- [T₂](../migration/evidence/correction/choices/T.json) cambia en B una sola rama de [`engine/csv.n`](../engine/csv.n) y renueva los bloqueos de ambos consumidores. El registro incluye el parche, sus huellas y las órdenes. En la integración generada cambia solo el bloqueo del adaptador. En los tres casos se rechazaron por separado los bloqueos de A y de B y se obtuvo el mismo resultado al renovarlos.
- Las copias usan [Nexo `07ac8865`](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0), SHA-256 `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d`, GCC 14.2.0 y la aplicación de transacciones de [`4badaa41`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones/otra.n). Se conservan la API y los 23.007 bytes de su documentación, los símbolos de confianza y los costes declarados. Pasaron las 21 pruebas y el ejemplo de documentación.

## Por qué desaparecen los dos resultados intermedios

La [sustitución exacta](../migration/repair_slices.n.in) actúa después de validar y seleccionar la fila, solo en texto válido retenido con `span.escapes`. En ese punto el lector ha excluido las comillas exteriores y comprobado los pares interiores. B pide a `Span.Text` el intervalo por `SliceBytes` y después el texto con los pares sustituidos por `Replace`. Finalmente copia el resultado en la columna.

T₂ busca el siguiente byte 34 desde la posición actual hasta el final exclusivo. Si aparece en `q`, anexa el tramo hasta `q + 1` exclusivo, conserva la primera comilla y avanza a `q + 2`. Anexa la cola una sola vez, incluso cuando está vacía. Cada búsqueda prosigue después del par anterior. Los recorridos son lineales y los cortes en ASCII conservan los escalares UTF-8. Si el intervalo tenía `n` bytes y `k` pares, se conservan `n − k` bytes. Quedan intactos `Mark`, el único `EndText` por campo de texto, los desplazamientos de nulos y las demás llamadas a `Span.Text`.

### Comprobación en los ejecutables ordinarios

El [inspector](../migration/repair_slice_route.py) conserva el C de las funciones, las instrucciones de `Decode` y `Span.Text` y la correspondencia con el ensamblador. Para cada programa se cotejaron las secciones de la reconstrucción de GCC y las de la copia con etiquetas con el ELF ordinario de `nexo build --no-hot`. Las direcciones son virtuales, antes de aplicar la base de carga. En ambas aplicaciones GCC integra `Append` dentro de `Decode`.

| Aplicación y pruebas | B | T₂ |
|---|---|---|
| M integrado, [B](../migration/evidence/correction/routes/B-M.json) y [T₂](../migration/evidence/correction/routes/T-M.json) | El bit de escape se prueba en `0x21058` o `0x21757`. Con escapes, el bloque correspondiente llega a `Span.Text` en `0x21073` o `0x2186b`. | Prueba en `0x216be`. Carga del byte `0x22` en `0x2172d`, llamada a `memchr` en `0x21758` y retorno al bucle en `0x2190e` tras avanzar dos posiciones. |
| C, [B](../migration/evidence/correction/routes/B-C.json) y [T₂](../migration/evidence/correction/routes/T-C.json) | Prueba del bit en `0x3b263` o `0x3c433`. Llamada a `Span.Text` en `0x3b27e` o `0x3c57d`. | Prueba en `0x3e240`. Carga de `0x22` en `0x3e2c5`, llamada a `memchr` en `0x3e2df` y retorno al bucle en `0x3e49d`. |

En B los dos sitios corresponden a bloques alternativos. Solo se recorre uno por campo con escapes. La comparación del byte de desplazamiento `0x19` lleva directamente a la llamada en el brazo con escapes. Dentro de `Span.Text` se identifican la extracción inicial y los sitios de `nx_text_slice` y `nx_text_append` de la sustitución. En T₂ desaparecen ambas llamadas de `Append` a `Span.Text`. Siguen presentes cuatro sitios en `Decode` para cabecera, conversión y filtros. El bucle usa el límite del campo, la copia de cada tramo y una salida común para la cola. Un tercer sitio de copia atiende al texto sin escapes.

Las instrucciones acreditan el cambio en el programa ordinario. Los recuentos siguientes proceden de [copias instrumentadas](../migration/repair_slice_counts.py) y precisan qué condiciones se cumplieron con estos datos. Una materialización de texto puede caber en la representación corta. Las cifras de bytes describen contenidos y no permiten deducir asignaciones del montículo, RSS ni tiempo.

## Controles de datos y costes observados

El [lector independiente de CSV](../migration/repair_slice_files.py) comprobó los 64 archivos CSV de cada uno de los cinco conjuntos sintéticos de solo lectura. Verificó huellas, orden de filas, posiciones de los textos con escapes, pares y bytes según los valores decodificados. Cada comercio afectado contiene dos pares. El [generador](../bench/fixtures.py) los introduce en los múltiplos de 17 y solo los índices impares van al CSV de M.

| Conjunto y registro por archivo | Campos con escapes | Pares | Bytes interiores antes del desescape | Bytes de esos campos en destino | Bytes totales de texto del CSV |
|---|---:|---:|---:|---:|---:|
| [M de 6.400](../migration/evidence/correction/csv-inputs/mixed-6400.json) | 188 | 376 | 4.070 | 3.694 | 730.431 |
| [M de 6.400.000](../migration/evidence/correction/csv-inputs/mixed-6400000.json) | 188.235 | 376.470 | 4.090.141 | 3.713.671 | 730.675.346 |
| [CSV de 6.400](../migration/evidence/correction/csv-inputs/csv-6400.json) | 377 | 754 | 8.162 | 7.408 | 129.670 |
| [CSV de 640.000](../migration/evidence/correction/csv-inputs/csv-640000.json) | 37.648 | 75.296 | 818.002 | 742.706 | 13.014.301 |
| [CSV de 6.400.000](../migration/evidence/correction/csv-inputs/csv-6400000.json) | 376.471 | 752.942 | 8.180.305 | 7.427.363 | 130.150.701 |

Las copias de un trabajador se contrastaron con las entradas de 6.400 y 6.400.000 filas. En las cuatro condiciones B sirvió de control positivo. En el sitio de `Append`, cada campo con escapes produjo una llamada a cada una de `Span.Text`, `SliceBytes` y `Replace`. En T₂ los tres contadores fueron cero y se observó una búsqueda por par en estos comercios, que terminan en comilla. Un campo general con cola no vacía también puede requerir la búsqueda sin coincidencia al final. Los anexos a la columna pasaron de uno a tres por comercio afectado.

| Condición, B → T₂ | Anexos totales | Anexos al desescapar | Aumentos de capacidad totales | Aumentos al desescapar |
|---|---:|---:|---:|---:|
| M de 6.400, [B](../migration/evidence/correction/counts/B-M-6400-1.json) y [T₂](../migration/evidence/correction/counts/T-M-6400-1.json) | 9.600 → 9.976 | 188 → 564 | 1.340 → 1.344 | 40 → 49 |
| M de 6.400.000, [B](../migration/evidence/correction/counts/B-M-6400000-1.json) y [T₂](../migration/evidence/correction/counts/T-M-6400000-1.json) | 9.600.000 → 9.976.470 | 188.235 → 564.705 | 18.953 → 18.958 | 691 → 733 |
| C1 de 6.400, [B](../migration/evidence/correction/counts/B-C1-6400-1.json) y [T₂](../migration/evidence/correction/counts/T-C1-6400-1.json) | 19.200 → 19.954 | 377 → 1.131 | 1.529 → 1.533 | 51 → 63 |
| C1 de 6.400.000, [B](../migration/evidence/correction/counts/B-C1-6400000-1.json) y [T₂](../migration/evidence/correction/counts/T-C1-6400000-1.json) | 19.200.000 → 19.952.942 | 376.471 → 1.129.413 | 35.961 → 35.968 | 1.305 → 1.354 |

Los aumentos al desescapar son un subconjunto de los totales. Adelantar una ampliación puede evitar otra durante un anexo posterior. **En grande se observaron cinco ampliaciones adicionales en M y siete en C1.** Queda por comprobar el coste conjunto bajo las cuotas originales.

En [C2](../migration/evidence/correction/counts/T-C2-6400-1.json) y [C2 de archivo único](../migration/evidence/correction/counts/T-C2one-6400-1.json) de 6.400 filas se omitieron 49 comercios afectados en las columnas proyectadas y otros 328 pertenecían a filas descartadas. En [C3](../migration/evidence/correction/counts/T-C3-6400-1.json) y [C4](../migration/evidence/correction/counts/T-C4-6400-1.json) se omitieron los 377. Coincidieron los contadores de B y T₂ y las salidas. La rama de desescape no se ejecutó en estas cuatro pruebas. Se comprobará por condición qué otro código alcanzable pudo cambiar al integrar funciones.

### Carga, consultas y errores

- En M grande la mitad de los 6.400.000 registros procede de CSV. Ambas variantes registraron 22.400.000 lecturas enteras, 9.600.000 conversiones propias correctas y 448 bloques en `KeepBlock`. Se cotejaron las 128 partes en ambas escalas, las huellas de valores y textos, los desplazamientos, la unión, el mapa primario y el orden y contenido de los índices de cuenta y día. Coincidieron las capacidades del almacén y los índices y la respuesta completa con el oráculo.
- Después de `ready`, los contadores solo registraron las 1.200 ejecuciones de `Query` y cero llamadas a los sitios de Data. Las nuevas instrucciones afectan a la carga. Quedan por separar los perfiles en el primer LF y comprobar los dos canales, la concurrencia, los llamantes de `Query` y la emisión. Una diferencia en el tiempo de respuesta podría depender del estado de memoria, de la generación de código o de las esperas.
- [B](../migration/evidence/correction/text/B.json) y [T₂](../migration/evidence/correction/text/T.json) superaron por separado 6.668 casos compilados y 268 interpretados de texto. Incluyen comillas contiguas, UTF-8, nulos, cuotas, coordenadas, cortes del registro, proyección, descarte y propiedad tras sobrescribir el origen y destruir el bloque. Las pruebas internas de [B](../migration/evidence/correction/counts/B-own-0-1.json) y [T₂](../migration/evidence/correction/counts/T-own-0-1.json) verificaron un texto válido, un nulo, cinco accesos rechazados y un intervalo con UTF-8 incorrecto. Solo se convirtieron dos vistas y se conservó el error público completo.

## Clasificación pendiente antes de medir

Se aplicará la [regla de identidad por condición](validacion-propuesta-correccion-migracion.md#identidad-orden-y-reintentos) al código alcanzable de cada binario ordinario, resolviendo saltos y referencias. Cambios de ruta, dirección, identificador ELF, bloqueo, código muerto o ramas de error por sí solos conservan la identidad. En caso de duda prevalece la anterior.

1. Reconstruir A intacta, L con la traducción de errores sobre A, R con `Failure` y `Report` sobre B y F con ese mismo cambio y el desescape elegido. Comprobar tanto sus diferencias como las siete sustituciones que debe conservar F respecto de A.
2. En C1, examinar ambas escalas formales y las interacciones entre la propagación de errores y la ruta de texto. Para C2–C4 documentar también las rutas sin intervención directa y sus controles. En M verificar A=L, B=R y T₂=F, y confirmar que F difiere efectivamente de A y de B. Si falta una pareja nueva F/B en C1 grande o una aplicación nueva en M, detenerse.
3. Publicar las clases y el orden de cada condición, sus ejecutables, sus verificaciones y los enlaces a los contrastes históricos. Unificar las identidades en su primera posición y utilizar el binario final si la clase incluye F. Conservar los resultados ya cerrados. Someter los controles, errores y límites a comprobación independiente antes de aceptar la migración.

## Auditoría y reconstrucción

En CPU 2 y 3, la preparación comenzó el 30 de diciembre de 2026 a las 11:52:17 UTC y terminó a las 11:59:32 UTC. El espacio contabilizado con las entradas activas pasó de 3.094.313.664 a 3.233.386.641 bytes. Había 6.374.432.768 y 6.237.229.056 bytes libres, respectivamente. Estas fechas delimitan la preparación. No se usó el ZIP privado ni se cronometraron aplicaciones, pilotos o calibraciones.

Desde `Nexo.Data`, con el [entorno del banco](banco-migracion.md#entorno-y-datos), el [verificador de archivo](../migration/repair_slice_review.py) permite comprobar el corte sin compilar ni ejecutar las cargas.

```sh
python3 -B migration/repair_slice_review.py --check migration/evidence/correction
```

Para reconstruirlo en directorios privados vacíos con los cinco conjuntos verificados de solo lectura, las órdenes agrupadas son las siguientes. La comprobación local usa los ELF de la propia reconstrucción.

```sh
export NEXO_DATA_CORRECTION=5c54b6381319fe7ffd06f4518894b4e0b0489853
python3 -B migration/repair_slices.py B T
python3 -B migration/repair_slice_code.py code B T
python3 -B migration/repair_slice_code.py text B T
python3 -B migration/repair_slice_files.py csv-6400 mixed-6400 csv-640000 csv-6400000 mixed-6400000
python3 -B migration/repair_slice_counts.py B T --cases own M C1 C2 C2one C3 C4
python3 -B migration/repair_slice_counts.py B T --cases M C1 --rows 6400000
python3 -B migration/repair_slice_route.py --local
python3 -B migration/repair_slice_review.py --local
```
