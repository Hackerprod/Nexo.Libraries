# Primer diagnóstico de texto en M

**C descarta aplazar `Problem` en `Batch.Text`.** En el ejecutable ordinario de B, GCC ya sitúa la construcción del error en la rama de conversión fallida. La copia T₁ pasa los controles, pero falta el trabajo que la intervención pretendía eliminar en las lecturas válidas. Se mantiene el [rechazo de B](comparacion-implementacion.md). Este diagnóstico deja intacto el producto. No hubo pilotos de rendimiento, calibraciones ni mediciones de la implementación.

Rigen el [orden de selección de A](propuesta-correccion-migracion.md#elegir-la-intervención-en-texto-antes-de-medir) y el [dictamen de B](validacion-propuesta-correccion-migracion.md#selección-previa-y-alcance-en-m). Aquí B es el [primer candidato](../migration/evidence/owned/choices/B.json), `703e05f07d6b962d577e8cf5cb0ac57ea0eab628`. T₁ designa exclusivamente la [copia con la función privada `OwnedText`](../migration/evidence/owned/choices/T.json), rotulada `T` dentro de `evidence/owned`. La diferencia incluye `data.n` y las dos renovaciones de bloqueo. Para la integración generada solo cambia `adapter/nexo.lock`. Para cada consumidor y para el adaptador se rechazaron por separado los bloqueos de A y de B. Ambos puntos de partida convergieron al regenerarlos. Coinciden el contrato público, los 23.007 bytes de documentación, las 21 pruebas y el ejemplo de documentación. Los registros incluyen órdenes, confianza por símbolo y costes por función.

## Identidad y alcance

Se usaron Nexo [07ac8865](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0) con SHA-256 `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d`, GCC 14.2.0 y el adaptador de [`otra.n` de 4badaa41](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones/otra.n). Se cotejaron las fuentes, los dos ELF ordinarios generados por `nexo build --no-hot`, el C emitido y el informe de integración. [B](../migration/evidence/owned/native/B-M.json) y [T₁](../migration/evidence/owned/native/T-M.json) tienen sendas reconstrucciones auxiliares con el mismo código y datos de solo lectura que el binario examinado. Para asociar referencias de GCC a direcciones se añadieron etiquetas locales a otra copia del ensamblador. Se cotejaron las secciones vinculadas, incluidas las reubicaciones, para [B](../migration/evidence/owned/addresses/B-M.json) y [T₁](../migration/evidence/owned/addresses/T-M.json). Los números de línea vienen de comentarios de GCC y ayudan a interpretar los operandos. Una línea de C puede originar varias instrucciones o ninguna.

El [cotejo con el B histórico](../migration/evidence/owned/alias-B.json) cubrió 438 símbolos del desensamblado. Cambiaron nueve rutas absolutas en los datos. Ocho direcciones reubicadas de la tabla de archivos se desplazaron entre 8 y 56 bytes. En el código solo variaron 43 desplazamientos relativos a RIP. Todos apuntan 64 bytes más adelante y conservan el valor leído de 2, 8 o 16 bytes. Reponer únicamente esos desplazamientos en memoria recupera `.text` byte por byte. Se conservan también las diferencias de identificador ELF y ubicación de las tablas de desenrollado. Sigue siendo B. No se vuelve a medir la pareja anterior.

### Qué ocurre al leer texto válido

El [registro de instrucciones y caminos](../migration/evidence/owned/problem.json) incluye los tres sitios de llamada por programa, el cuerpo desensamblado, las referencias al C emitido y las direcciones recorridas bajo cada condición. Las direcciones son virtuales, antes de aplicar la base de carga del PIE. Se reconstruyen a partir del flujo y de las precondiciones verificadas en las copias. No son un conteo dinámico de instrucciones en el ejecutable normal.

| Sitio | B | T₁ |
|---|---|---|
| [`KeepBlock`](../bench/adapter.n.in) para canal, comercio y nota | `0x2d7d0`, `0x2d7f8`, `0x2d820`, con columnas 7, 8 y 9 en `r8d` | `0x27302`, `0x27503`, `0x276f2`, columnas en `ecx` |
| Comprobaciones | Parte de `Batch.Text` se integró en el llamador. La parte restante empieza en `0x2c200` y valida el acceso a los desplazamientos y la vista. | Desde `0x16730` se comprueban también fila, columna, tipo y presencia. La vista válida sigue por `0x16860`. |
| Conversión | `0x2c289` llama a `Slice_U8_ToText`. Se lee la etiqueta de `[rsp+0xb0]`. | La llamada está en `0x168d2` y la etiqueta en `[rbp-0xe0]`. |
| Éxito, etiqueta 0 | `test al,al` y `je` en `0x2c2ba` llevan a `0x2c4a8`. | `test dl,dl` y `jne` en `0x168e7` continúan sin saltar por `0x168ed`. |
| Error de conversión, etiqueta 1 | Dos inmediatos de ocho bytes en `0x2c2d9` y `0x2c2e3` forman `Texto inválido.`. Código 12 en `0x2c36a`. | Seis registros se ponen a cero desde `0x169f1`, se carga el texto en `0x16a0a` y `0x16a14` y el código 12 en `0x16a1e`. |

En el C de B, `Problem` se llama antes de `OrErr`, que descarta el argumento en éxito. En el binario normal, las dos cargas y dos escrituras vectoriales entre `0x2c296` y `0x2c2b0` trasladan los 32 bytes de `nx_t_Result_318`, el resultado de `ToText`. En el destino del salto válido se leen los dos primeros campos del texto de esa copia y el tercero de la ubicación anterior. Se devuelve `Ok(Some(String))` con dos etiquetas y tres palabras, seguido de un salto al epílogo en `0x2c493`. No hay otra llamada en el recorrido de esa parte de la función. El camino evita la formación y destrucción del error.

T₁ omite esa transferencia previa, pero en la salida comparte código con la rama de fallo. La ruta válida escribe el resultado completo con nueve escrituras de 16 bytes y otra de ocho, incluidos bytes de la unión que la variante activa no utiliza. La forma de la función y el reparto entre llamador y llamado también cambian. Ni esta diferencia estática ni el tamaño de la pila cuantifican una mejora o una pérdida. Tampoco aíslan un defecto del lenguaje.

## Controles fuera de las series

| Observación en las copias con contadores, un trabajador | [B](../migration/evidence/owned/counts/B-M-6400000-1.json) | [T₁](../migration/evidence/owned/counts/T-M-6400000-1.json) |
|---|---:|---:|
| Registros de CSV y JSONL respectivamente | 3.200.000 y 3.200.000 | 3.200.000 y 3.200.000 |
| Accesos enteros y conversiones propias correctas en CSV | 22.400.000 y 9.600.000 | 22.400.000 y 9.600.000 |
| Construcciones de `Problem` registradas en el acceso propio válido | 9.600.000 | 0 |
| Materializaciones de `Span.Text` en campos retenidos con escapes y pares de comillas | 188.235 y 376.470 | 188.235 y 376.470 |
| Llamadas de Data después de `ready` y ejecuciones de `Query` | 0 y 1.200 | 0 y 1.200 |

Añadir el contador vuelve observable la construcción indicada en el C. La discrepancia con el ejecutable ordinario de B impide atribuir esas 9.600.000 operaciones al producto. Los recuentos acreditan el alcance de la ruta y la sensibilidad del control.

Las dos escalas de M, 6.400 y 6.400.000, produjeron la misma secuencia en cada una de las 128 partes. Se compararon las huellas de los valores y textos antes de unir y al emitir `ready`, se verificaron desplazamientos y se cotejaron la unión, las entradas del mapa primario y el orden de los índices de cuenta y día. Coincidieron también las capacidades y los recuentos de aumento. En grande hay capacidad para 6.400.000 filas y 16.777.216 posiciones de tabla. La salida completa de 850.282 bytes coincide con el oráculo en ambos casos.

El control interno de [B](../migration/evidence/owned/counts/B-own-0-1.json) y [T₁](../migration/evidence/owned/counts/T-own-0-1.json) distingue un texto válido, un nulo, cinco accesos rechazados antes de convertir y una vista con UTF-8 incorrecto. Solo hay dos conversiones. Ambas variantes devuelven el error completo esperado con seis campos ausentes. Cada variante pasó además [6.668 casos compilados](../migration/evidence/owned/text/B.json) y [268 interpretados](../migration/evidence/owned/text/T.json), con cuotas, coordenadas, desescape, fragmentación, proyección, descarte y texto propio tras sobrescribir la entrada y destruir el bloque.

Se trabajó en CPU 2 y 3. Desde el comienzo de la primera extracción a las 11:40:45 UTC hasta el cotejo final a las 11:48 UTC del 30 de diciembre de 2026, el espacio contabilizado pasó de 3.094.313.664 a 3.181.250.964 bytes con las entradas activas. Había 5.818.974.208 y 6.562.660.352 bytes libres, respectivamente. Las fechas delimitan la preparación. Se emplearon datos sintéticos, sin acceso al ZIP privado.

## Auditoría y reconstrucción

Desde `Nexo.Data`, con el [entorno del banco](banco-migracion.md#entorno-y-datos), esta auditoría de archivo no compila ni lanza los programas.

```sh
python3 -B migration/repair_problem.py --check migration/evidence/owned
python3 -B migration/repair_alias.py --check migration/evidence/owned
```

Para reconstruir el diagnóstico en directorios privados vacíos y con los cinco conjuntos verificados de solo lectura, usar las órdenes siguientes. La última comprobación del alias necesita el `out` de la compilación original de B conservado por C. En una réplica independiente se comparan sus propias extracciones y rutas.

```sh
export NEXO_DATA_CORRECTION=5c54b6381319fe7ffd06f4518894b4e0b0489853
python3 -B migration/repair_sources.py B T
python3 -B migration/repair_elf.py B T --kind M
python3 -B migration/repair_map.py B T --kind M
python3 -B migration/repair_counts.py B T --cases own M
python3 -B migration/repair_counts.py B T --cases M --rows 6400000 --workers 1
python3 -B migration/repair_text.py B T
python3 -B migration/repair_problem.py --local
python3 -B migration/repair_alias.py --prior "$OUT_B"
```

La hipótesis queda cerrada por ausencia del mecanismo previsto. El apéndice permite estudiar después de este archivo únicamente el desescape en `Append` bajo sus condiciones de selección. No se ha ensayado esa alternativa en este corte.
