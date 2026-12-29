# Nexo.Data · validación independiente de la propuesta

**PASS de la propuesta `54d39245d397f2f958873264d56ffab8f2889693` · 29 de diciembre de 2026.** Los cuatro bloqueantes de la primera revisión quedan cerrados. El diseño puede pasar a implementación. La aprobación cubre el contrato y el protocolo de pruebas. Quedan por demostrar con la biblioteca terminada la exactitud, los límites de recursos y el rendimiento. Las cargas C y M siguen siendo sintéticas.

## Revalidación de los cambios

Contrasté los cambios de [la propuesta](propuesta.md) con la primera revisión, el compilador `4badaa41` y las sondas independientes. Los datos y oráculos grandes no cambiaron.

| Bloqueante | Evidencia de cierre |
|---|---|
| **B1 · Tiempos de M** | El plan separa los totales de `medir.py` de las fases por pseudoterminal crudo. Repetí la prueba abriendo la FIFO para escritura solo después de recibir el LF de `ready`. A uno y cuatro hilos, el control intacto produjo los 76 bytes exactos del caso mínimo. En ambas ejecuciones completas recibí 62 bytes de disponibilidad, 1.200 respuestas, 850.282 bytes en total y estado cero. La comparación por trozos con el oráculo y la huella completa coincidieron. |
| **B2 · RSS y coste** | Con un lanzador `python3 -I -S` independiente y captura de hasta 64 KiB, los controles `/bin/true` anteriores y posteriores dieron 10.368 y 11.264 KiB a un hilo, 11.264 y 11.648 KiB a cuatro. Las tres sondas con `medir.py` dieron 0,012 GiB. Se cumplen los márgenes de 24 MiB y 4 MiB. El plan obliga a invalidar las series contaminadas, separar los máximos y contar temporales además de revisar `--costs`. La sonda de anexos creció 17, 18, 19 y 20 veces, por debajo de 72, 76, 80 y 84. La frecuencia real de las asignaciones del lector se probará en la implementación. |
| **B3 · Oráculo CSV** | La referencia parte de celdas tipadas con nulidad y decisión de citar. Python actúa sobre el subconjunto compartido. Verifiqué en CPython 3.12.14 que el límite elevado admite 131.073 letras y que la comparación por cifras significativas resuelve los 4.301 ceros, los extremos I64 con ceros iniciales y los dos vecinos fuera de rango. Las pruebas dirigidas distinguen línea vacía, texto vacío, token citado, BOM y colisiones después de formatear. Las mutaciones exigen clasificación independiente previa. |
| **B4 · Retención** | El clasificador agrupa valores activos en columnas propias y libera cada entrada. El montículo sustituye el almacenamiento de los candidatos. Simulé en una sonda de listas Nexo la anexión de 4.096 valores unitarios desde listas con reserva de 8.192. Cada vector de I64 acabó con capacidad 4.096, cada mapa de bits con 512 bytes y los ordinales con 4.096 posiciones I64. Para dos columnas son 99.328 bytes frente al máximo de 545.280. La cota se cumplió en cada paso. Al sustituir cuatro textos de 256 KiB por textos de un byte, la capacidad total bajó a cuatro bytes frente a la cota de 264. |

También quedan explícitos el estado posterior a un error mutante, la segunda llamada a `Seal`, el ancho del esquema de grupos, la suma de metadatos, las conversiones comprobadas en M y la lectura independiente de cada caso C. Los bloques de escritura de C3 suman 781 entregas de 65.536 bytes y un resto de 16.384. Los ensayos anteriores se conservan a continuación para reproducir los hallazgos y las huellas de referencia.

## Dictamen inicial y antecedentes

**FAIL en `cc8a26391419621c31b425ae9efc566b1439bf4d` · 29 de diciembre de 2026.** El diseño cubre lectura CSV nativa por fragmentos, bloques propios, filtros, agrupación y orden global o parcial. Ejecuté las dos cargas sintéticas completas. Los cuatro comparadores y los oráculos permiten exigir resultados exactos. Quedan cuatro bloqueantes en el protocolo de validación y la memoria retenida. Aún no existe una implementación de Data en esta revisión.

## Cambios necesarios para aprobar

### B1. Separar de verdad la carga de las consultas en M

En [`medir.py`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones/medir.py#L11-L16) el reloj de carga se detiene al recibir la primera línea por tubería. [El ejecutable](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_std.h#L673-L678) vacía `console.Println` inmediatamente al escribir en terminal. Con tubería puede acumular [hasta 65.536 bytes](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_core.h#L293-L324). Así, el contador «listo» puede incluir trabajo de consultas y distorsionar ambos objetivos del §7.

Reproducción con `otra.n` intacto compilado con `nexo build --no-hot`. Preparar 64 JSONL vacíos, 64 CSV con la cabecera de M y una consulta `{"qid":1,"op":"get","id":1}` con LF. Ejecutar desde el directorio de prueba y repetir con cuatro hilos.

```sh
strace -f -y -e trace=openat,read,write,close -o trace \
  ./otra batch --data tiny --queries q-mini.jsonl --threads 1 | cat
grep -E 'q-mini|write\(1' trace
```

Con uno y cuatro hilos el cierre de las consultas precedió al primer `write(1)`. Con uno, la señal y la respuesta salieron juntas en 76 bytes. Repetí sustituyendo las consultas por una FIFO abierta en lectura y escritura por el padre y reteniendo la consulta hasta comprobar si se veía la señal. Con tubería faltó en ambos casos. Con `os.openpty()` y `tty.setraw(slave)` llegó antes en ambos. El perfil grande en terminal crudo devolvió los mismos 850.282 bytes a uno y cuatro hilos.

**Cierre.** Mantener `medir.py` intacto como referencia de tiempo total y memoria. Medir las fases del control y del adaptador bajo el mismo protocolo complementario. Una opción probada es conectar solo stdout al pseudoterminal crudo, leer continuamente, registrar con reloj monótono la primera línea completa y el final, verificar el estado y comparar todos los bytes. Documentar que se vacía cada línea y medir ambas variantes así. Otra opción es instrumentar por igual dos copias derivadas, manteniendo además el control intacto. Incorporar la prueba de la FIFO con plazo acotado y cierre seguro. Si falla la señal, invalidar los tiempos por fase.

### B2. Aislar el medidor de RSS y comprobar el coste dinámico

En este Linux, `os.wait4` sobre un hijo recién ejecutado puede reflejar memoria del lanzador antes de `exec`. El [núcleo conserva el máximo previo](https://github.com/torvalds/linux/blob/master/fs/exec.c#L933) y [lo expresa en KiB](https://github.com/torvalds/linux/blob/master/kernel/sys.c#L1921-L1926). Con CPython 3.12.14, el siguiente control devolvió 12.240 y 309.328 KiB. El mismo ejecutable vacío pasaría y después incumpliría el tope de 256 MiB.

```python
import os, subprocess

def peak():
    child = subprocess.Popen(["/bin/true"])
    _, status, usage = os.wait4(child.pid, 0)
    child.returncode = os.waitstatus_to_exitcode(status)
    assert child.returncode == 0
    print(usage.ru_maxrss)

peak()
kept = bytearray(290 * 1024**2)
peak()
```

**Cierre.** Ejecutar los oráculos, el generador y cada comparador en procesos separados del lanzador ligero. Mantenerlo libre de tablas, importaciones pesadas y salidas completas, usar comparación por trozos y registrar su control vacío al inicio y al final. Repetir la muestra si el control compromete el margen. Conservar máximos absolutos y comprobar los límites por ejecución, sin restar picos.

Para el ensayo de campos largos, [`--costs`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md#L1079-L1135) identifica sitios potenciales de asignación. En una sonda con `edit bytes.Append(input[0..<1])` dentro de un bucle indicó «puede ampliar una lista, puede repetirse». Al contar cambios de `Capacity()` en el binario obtuve 17, 18, 19 y 20 para 64, 128, 256 y 512 KiB. Combinar inspección estática con contadores del lector para bytes examinados, copias, temporales y ampliaciones del almacenamiento. Un cambio de capacidad tampoco detecta otros temporales. Evitar exigir capacidades idénticas entre intérprete y binario.

### B3. Definir el oráculo del dialecto para entradas válidas

La comparación del §7 para los 1.000 válidos necesita conservar la información léxica que [`csv.reader`](https://docs.python.org/3.12/library/csv.html) descarta. Probé en CPython 3.12.14 con `csv.reader(io.StringIO(s, newline=""), strict=True)`.

| Entrada o prueba | Resultado observado | Resultado requerido por Data |
|---|---|---|
| LF solo, una columna de texto, sin cabecera | Un registro con cero campos | Un campo vacío, o nulo si el token es vacío |
| `null` y `"null"` en sendos registros | El mismo texto en ambos | Con ese token, nulo y texto |
| BOM más `x` | Conserva U+FEFF | Retirar una marca inicial o devolver `UnexpectedBom` |
| 131.073 letras ASCII | `csv.Error` por el [límite inicial](https://github.com/python/cpython/blob/v3.12.14/Modules/_csv.c#L1787) | Campo válido con las cuotas normales |
| 4.301 ceros en un entero | `int` da `ValueError` en esta configuración | Cero en I64 |

**Cierre.** Generar primero celdas tipadas, nulidad y decisiones de comillas. Conservar esa verdad de referencia y codificar después. Usar Python CSV para el subconjunto común y ajustar el límite de campo en el proceso de prueba. Para enteros largos comprobar gramática y rango por longitud significativa antes de llamar a `int`. Añadir casos de escritura con token igual al valor normalizado de un entero o booleano, `Some("")` en una sola columna y un BOM literal entrecomillado. En las mutaciones comprobar si se conserva la validez. Python tolera, entre otros, `x"y` y CR libre incluso en modo estricto.

### B4. Acotar la capacidad retenida al ordenar muchos bloques pequeños

Los §§5 y 7 limitan bytes lógicos y evitan repetir esquemas. Conservar los bloques enteros también puede fijar capacidad sin usar. Lo comprobé con una sonda Nexo independiente. Creé 4.096 estructuras de dos `List<I64>`, cada lista con `Reserve(8192)` seguido de un solo `Push`, y transferí cada estructura con `move` a una lista. La suma de ambas capacidades por bloque multiplicada por ocho dio **536.870.912 bytes** para **270.336 bytes lógicos** según §5. El RSS fue 33.792 KiB, pues muchas páginas no se tocaron. La capacidad y el RSS miden cosas distintas. Este caso puede aparecer con un archivo de una fila por lector o una selección muy dispersa.

**Cierre.** Establecer cómo compactar o reagrupar los bloques escasos antes de retenerlos y evitar reservar el objetivo completo de filas por cada columna de cada bloque pequeño. Comprobar con un ensayo de miles de bloques unitarios que la capacidad viva depende de los valores y de un remanente acotado. Comparar contra el mismo conjunto en bloques densos, registrar capacidades y RSS, verificar los mismos ordinales y probar que al sustituir candidatos del montículo se liberan los textos descartados. Mantener las cuotas lógicas y los topes de RSS ya propuestos.

## Resultados de las comprobaciones

Entorno Linux con cuota de cuatro CPU y 16 GiB, CPython 3.12.14 y Nexo 0.9.0 en `4badaa41d921902731fe644de9a8f8d27aefe680`. Son pruebas de corrección y viabilidad. No deduzco rendimiento de Data ni tiempos comparables a partir de ellas.

### C · 6.400.000 filas CSV

Generé los 64 archivos exactamente con la secuencia y serialización de §6. En las huellas de entrada concatené los archivos de cada formato por nombre creciente, conservando las cabeceras. Releí C con Python CSV estricto, sumas enteras, longitudes UTF-8, diccionario y SQLite en disco con `ORDER BY amount DESC, id ASC`. Comparé todos los bytes con Polars 2.2.0, PyArrow 27.0.0, DuckDB 2.0.1 y pandas 2.2.3. Los cuatro coincidieron, incluida la permutación completa de identificadores y sus primeros 100. En estas sondas de corrección pude compartir una lectura entre casos. Las mediciones deben volver a abrir y recorrer los archivos en cada caso.

| Entrada o salida | Bytes | SHA-256 |
|---|---:|---|
| C, entrada | 439.020.125 | `49990c472b7091e3747d84f47bf6aa47aa017b7fac472cd368ba65abe8d3edf1` |
| C1 | 126 | `aaf9bfbacf942671bb0224e7a0405189ca28a7a268a301dfa3eaf6862c11e31e` |
| C2 | 781.934 | `ea6d5769f02108bf45bcc4aaceefd9c8673029eb4b8621f4f0b171ef27255b43` |
| C3 | 51.200.000 | `0e14b442e88c937bdce46dc068f316d481505958c68bdfedec89f146ebb59422` |
| C4 | 800 | `50982dba1902a913f5623cff67c49fe91d27ef32b61784ad53877088c416176a` |

C1 suma 20.480.003.200.000 identificadores. C2 selecciona 781.511 filas y produce 20.000 grupos. El primero es `14451,61,61,3719586454,7952460,98646969`. C3 y C4 comienzan por `5097921,636487,2486374,4907648`. Al adaptar DuckDB 2.0.1, `con.sql(...).fetchone()` dio `AttributeError` en una relación. Funcionó `fetchall()[0]` para la fila agregada.

### M · 6.400.000 transacciones mixtas

Comprobé que [los tres archivos de referencia](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones) coinciden entre las dos revisiones y el SHA-256 de `otra.n` es el indicado. El ZIP no aparece en los objetos disponibles. M suma 2.067.410.663 bytes y reproduce la estructura de archivos, tres índices y volumen de consultas del [ensayo histórico](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/medidas/velocidad.md#L180-L222) con datos y consultas propios. El control mide la integración de la mitad CSV. C ejercita la biblioteca en toda la entrada.

Generé las consultas compactas en orden `qid,op` seguido de `id`, de `account,start,end,limit` o de `region,start,end,status,min_amount,k`, con LF final. Para el oráculo releí los archivos mediante `csv.reader` y `json.loads`, recuperé los campos solicitados, apliqué los intervalos semiabiertos y recalculé totales, extremos, detalles y productos en Python. Comprobé las 1.200 respuestas en orden, además de `ready` y el estado de salida. En las 400 búsquedas hubo 200 filas CSV, 160 JSONL y 40 ausencias. De las 400 consultas de cuenta, 203 no devolvieron filas. El control intacto a uno y cuatro hilos coincidió con el oráculo, tanto por tubería como por terminal crudo.

| Entrada o salida | Bytes | SHA-256 |
|---|---:|---|
| M, 64 CSV | 885.892.301 | `1860214ab4fa9569c11f007b0c8485ef6eddd1f16250911f14b83b66e9fc8fe2` |
| M, 64 JSONL | 1.181.518.362 | `2db61e9e7c987ccbc0b3c37b6c83401e7ce145e4adb0635b0e94c2c5839495e9` |
| Consultas | 95.588 | `faaf8e383a01984366f3e0623ac24536faa7a2398b27bc4c23e0f80675bd7254` |
| Salida completa | 850.282 | `4b7c2a8e71f85ab036913400ef68fa6489dbc4c3a4f8f9fd165782f31891ef51` |
| Respuestas sin `ready` | 850.220 | `8934e28967ef9a4facf344fa06fb0743e6830c59263a47c8c9f606dccd411c31` |

## API, fuentes y observaciones para implementar

- Las sondas de `run` y `build --no-hot` admiten `Result<Option<Slice<U8>>, I64> from(self)` y distinguen `-9101` de `-9102` al leer enteros. Con `text.General(x,17)`, `parse.F64` y `math.Bits` recuperé el mínimo subnormal, máximo finito, cero negativo y un subdesbordamiento negativo a cero. Al usar `edit` y `move`, probar también un consumidor externo que conserve el bloque al destruir el lector.
- La [RFC 4180](https://www.rfc-editor.org/rfc/rfc4180.txt), [`csv-core`](https://docs.rs/csv-core/latest/csv_core/struct.Reader.html) y [Go](https://pkg.go.dev/encoding/csv) respaldan documentar las extensiones, la validación estricta y el tratamiento propio de CRLF. [Arrow](https://arrow.apache.org/docs/python/csv.html) confirma el lector incremental de un hilo con tipos fijados tras el primer bloque. [Polars](https://github.com/pola-rs/polars/blob/main/py-polars/src/polars/io/csv/functions.py#L610-L613) adelanta filtros y proyección. [DuckDB](https://github.com/duckdb/duckdb/blob/main/src/include/duckdb/common/vector_size.hpp#L16) usa por defecto vectores de 2.048 posiciones. [pandas](https://pandas.pydata.org/pandas-docs/version/2.2.3/reference/api/pandas.read_csv.html) separa `low_memory` de la iteración en fragmentos. Las referencias se contrastaron en línea, usando el código de Polars y DuckDB cuando sus sitios de documentación devolvieron HTTP 403.
- Conviene precisar si `MaxColumns` rige el esquema de salida de grupos, por ejemplo con una columna de entrada y cinco agregados globales, y cómo se clasifica un exceso de nombres o literales. Probar `Sorter.Next` antes de sellar y el segundo `Seal`, el error persistente, límites simultáneos y la ampliación de bytes al escapar comillas. Confirmar que las sumas y las conversiones a U32 se comprueban antes de reservar y que se comprueban también los desplazamientos del adaptador M.
- Las mejoras de Nexo registradas durante la revisión son [#59](https://github.com/Hackerprod/Nexo/issues/59), [#60](https://github.com/Hackerprod/Nexo/issues/60) y [#61](https://github.com/Hackerprod/Nexo/issues/61). `nexo check --costs` da NX-E0412 al exigir `no_alloc` a la validación de UTF-8 con `ToText()`. `fs.OpenWrite` da NX-E0101. Una escritura inicial y quince anexos de 64 KiB generan 16 llamadas de cada tipo a `newfstatat`, `openat`, `write` y `close`. En la medición de C3 contabilizar este coste. La falta de vaciado explícito se puede resolver en el banco mediante B1. Ninguna de estas mejoras requiere cambiar el compilador para entregar Data.
