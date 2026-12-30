# Nexo.Data 0.1.0 · validación independiente de la propuesta de migración

**PASS de B sobre `15fa34aba3bb95503dd049a93b96f3e5b25dfe6d` · 30 de diciembre de 2026.** La [propuesta](propuesta-migracion.md) es viable. Autoriza a preparar y ejecutar la comparación de compiladores sobre las mismas fuentes. Para cambiar el producto, C debe publicar primero esa evidencia y esperar la confirmación del corte. La aprobación de la migración dependerá de las medidas y de la revisión independiente de D. No se aprueba ningún cambio de API, de versión ni de cuotas.

Encontré dos diferencias observables aun sin adaptar Data. El destino rechaza una tabla de dependencias mal formada y comunica un fallo de cierre que la versión antigua silenciaba. Además, distingue los códigos de dos llamadas a `cli.Exit`. Los tres controles se deben interpretar según la revisión y conservar en el informe del primer corte.

## Identidad y compatibilidad

El único cambio desde `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` es el documento de A. Verifiqué que el árbol `Nexo.Data` de esa base y el de `167beb8cd01726566340a6b202b130eadd5a0d49` son `cb92ce787561a6ccf45d95bda7c4d96c670fcbd1`. Trabajé con dos extracciones de la base y directorios privados de ejecución. Usé CPython 3.12.14, Linux x86-64 y entornos limpios independientes. Comprobé la ruta resuelta por el shell y Python, el SHA-256 del ejecutable y la revisión limpia del compilador. Ambos se anuncian como 0.9.0. En destino, `nexo version --json` confirmó la revisión y `dirty=false`.

| Revisión de Nexo | SHA-256 del compilador probado |
|---|---|
| [4badaa41d921902731fe644de9a8f8d27aefe680](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680/compilador) | `42b99e4ad49159a7bf0f28cb6f775b11408a05d7eed3b063744931e225f43ea0` |
| [07ac8865adada732f82f264d90a5fce9d33709a0](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0/compilador) | `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` |

### Qué se ejecutó

En cada extracción seguí las [órdenes del apartado 5](propuesta-migracion.md#5-pruebas-exigidas-y-conservación-del-histórico) para comprobar formato, tipos, documentación, costes, confianza y locks, ejecutar las pruebas de Nexo, el [ejemplo](../examples/consumer/main.n) y [sus fuentes](../tests/sources.py), y compilar el [banco](../bench/main.n). En la raíz pasaron los 13 archivos de formato, las 21 pruebas y el ejemplo documentado. Coincidieron nombres y resultados de las pruebas. El informe del consumidor en memoria ocupó 80 bytes, con SHA-256 `d4e3cbfb3dca6b348aa3375b8722249d8016a7d844db93033cf6eb390e0c79bb`. Pasaron también la entrada por archivo y tubería, lectura corta tras 65.536 bytes, EOF sin LF y errores de apertura, lectura y sintaxis.

- La [interfaz pública](../data.n) mantiene 11 estructuras, 34 campos públicos, 4 enumeraciones, 49 variantes, 6 funciones libres y 17 métodos. Los JSON de `doc` y `check --costs` coincidieron byte por byte por proyecto. En la raíz confirmé respectivamente `f6f051aafcc0d85db6ed5fa23b63f35763b476bdd6ad959e2dc5cc556e19ad25` y `4c4226229561a4b33797238c1f49acf368b4e5635d3f2d563020ea38dfcb53c3`.
- Revisé las firmas y los miembros, incluido `Batch.TextBytes` con `from(self)`. El documento público solo señala la presencia de campos privados. La frontera se contrasta además con las declaraciones y con el consumidor externo. Para el candidato se debe comparar la estructura de la API, los valores de `DefaultOptions` y `DefaultLimits` y las promesas públicas aunque cambien las posiciones o los costes internos.

| Proyecto | Funciones de costes en ambas versiones | Primitivas de confianza, base → destino | Diferencias de efectos |
|---|---:|---:|---|
| Paquete | 124 | 17 → 17 | Ninguna |
| Ejemplo | 7 | 32 → 33 | `std.console.RawWrite` añade `block` |
| Banco C | 20 | 50 → 51 | `std.task.RawNext` y `RawSettle` añaden `block` |
| Adaptador M generado | 75 | 57 → 57 | Los tres cambios anteriores |

El nuevo símbolo del ejemplo y del banco es `std.fs.RawFinish`, con `alloc`, `io` y `block`. Cambian las explicaciones de `Cut` y `RawExit` donde se usan. Todos los módulos de confianza examinados pertenecen a `std`, sin enlaces externos declarados. Comparar solo recuentos ocultaría los cambios de efectos. La [guía de destino](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md#L1169-L1186) y el [cambio de E/S](https://github.com/Hackerprod/Nexo/commit/6460d5a) concuerdan con esta distinción. La envoltura de `console.WriteBytes` con `no_block` fue rechazada en destino con NX-E0413.

### Controles negativos y CLI

Creé un consumidor hermano con dependencia local `data = { path = "../Nexo.Data", version = "0.1.0" }`. Primero comprobé que `nexo lock` y `nexo check --json` aceptaban el programa que imprime `data.DefaultLimits().MaxColumns`. Probé una infracción por copia o restaurando el archivo anterior.

| Cambio | Resultado observado |
|---|---|
| Llamar a `data.engine.Closed()` o leer `b.block.Rows` | NX-E1308 con ambos compiladores |
| Usar `b.Len()` después de `Drop(move b)` | NX-E0202 con ambos |
| Devolver `b.TextBytes(0,0)` desde `b: move data.Batch` | NX-E1318 con ambos |
| Pedir la versión 0.1.1 | NX-E1311 con ambos |
| Sustituir la huella del lock por 64 letras `a` | `lock --check` devuelve 1 con ambos |
| Sustituir `[[package]]` por `[package]`, también en una copia de `examples/consumer` | 0 en la base y 1 con NX-E0002 en destino, conforme a [#74](https://github.com/Hackerprod/Nexo/issues/74) |

En el banco compilado, la ausencia de argumentos devolvió estado 1 y `-9301`. Usar `x` como número de trabajadores devolvió 1 y `-9101`. El caso desconocido `bad` con un trabajador y C4 con cuatro devolvieron 2. En todos los rechazos stdout quedó vacío. No cambiar la posición de los argumentos, el valor predeterminado de 8.192 filas ni las claves `ns`, `capacity`, `workers` y `batch_rows` del resultado correcto.

## Sondas independientes de exactitud y errores

### CSV y precisión

Usé el mismo consumidor externo con `nexo run --no-hot` y `nexo build --no-hot -o exe`. Para las tres entradas siguientes elegí sin cabecera `a: Int` y `b: Text`, ambas obligatorias, proyección de `a` y filtro `a > 10`. Al prefijo hexadecimal `31 2c 22 7a 0a 78 22 0d 0a` añadí por turno cada sufijo. Para cada corte entre cero y el tamaño completo reinicié el lector, pasé las dos partes y llamé a `Finish` si aún no había error.

| Sufijo hexadecimal | Cortes | Código | Byte |
|---|---:|---|---:|
| `30 2c 22 c3 22 0a` | 16 | `InvalidUtf8` | 11 |
| `78 2c f0 90` | 14 | `InvalidUtf8` | 11 |
| `30 2c 22 c3 22 78 0a` | 17 | `TrailingText` | 14 |

Las cuatro ejecuciones coincidieron en los 47 cortes. Comparé el error completo, con detalle `Registro CSV inválido.`, línea 3, registro 2, columna 2, nombre `b` y límite ausente. El primer caso protege una columna omitida de una fila que se descartaría. En el segundo, el escalar incompleto al final prevalece sobre el entero inválido de la columna anterior. En el tercero manda la sintaxis. Se debe trasladar `NotUtf8.At` al **inicio original del campo**, incluida la comilla, tal como exige [el contrato](propuesta.md#5-ejecución-errores-y-límites).

Para F64 envié byte a byte la cabecera `x` con CRLF y los diez valores siguientes separados por LF, sin terminador final. Tras devolver el bloque destruí el lector y sobrescribí la entrada con ceros. Comparé `math.Bits` antes y después de `EncodeCsv` y una nueva lectura, y contra esta referencia independiente.

```python
import struct

values = "-0 -1e-999 5e-324 2.225073858507201e-308 2.2250738585072014e-308 1.7976931348623157e308 9007199254740993 1.0000000000000002 0.1 -0.3"
for value in values.split():
    print(int.from_bytes(struct.pack(">d", float(value)), "big"))
```

Los diez patrones coincidieron en las cuatro ejecuciones. Ambos primeros valores dieron `0x8000000000000000`. El entero `9007199254740993` como **real** se redondea a 2⁵³. Su lectura como I64 debe seguir siendo exacta. La vía rápida de [CSV](../engine/csv.n) llega a 10¹⁸−1 con 18 cifras. La alternativa de texto debe conservar gramática, fin exacto y distinción entre error de forma y de rango en el resto.

A continuación guardé `cli.Exit(17,"a")` y `cli.Exit(23,"b")` y consulté ambos con `cli.Status`. El intérprete y el ejecutable dieron 23 y 23 en la base, 17 y 23 en destino, conforme a [#63](https://github.com/Hackerprod/Nexo/issues/63). La prueba no reemplaza la carrera entre tareas. La ventana de cuatro mantiene pocos errores vivos frente al límite de 256 mensajes, pero aún hay que conservar la ruta, el código de E/S y el primer archivo por ordinal.

### Escritura y concurrencia

Construí 64 CSV con [la cabecera del banco](../tests/parallel_errors.py). Con las cabeceras solas, C2 con uno y cuatro trabajadores, C3 y C4 truncaron una salida preexistente a cero bytes. Para probar el orden usé filas `id,1,0,0,producto,importe,1,pos,x,"y\nz"`, sustituyendo `\n` por LF real. Distribuí las ternas `(id,producto,importe)` entre los archivos 002, 009 y 063.

| Archivo | Ternas en orden |
|---|---|
| 002 | `(3,1,6)`, `(4,2,-2)` |
| 009 | `(2,2,6)`, `(1,1,7)` |
| 063 | `(5,2,6)` |

Con bloques de dos filas, C2 serial y paralelo dieron `1,2,2,13,6,7` y `2,2,2,12,6,6`, con LF por fila. C3 y C4 dieron los 40 bytes de `struct.pack("<5q",1,2,3,5,4)`. En ambos compiladores la capacidad observada del búfer fue 65.536 para los archivos con solo cabecera. Sigue siendo necesario medirla en cada carga.

Para el error de cierre repetí C3 con la misma entrada y el ejecutable intacto. La orden siguiente presupone que `DIR` apunta al directorio anterior y que la salida es privada.

```sh
printf x > "$PWD/out"
strace -f -qq -yy -e trace=openat,write,close -e inject=close:error=EIO:when=1 \
  -P "$PWD/out" -o cierre.log ./data-bench C3 "$DIR" "$PWD/out" 1
```

En ambos registros hubo una apertura, una escritura de 40 bytes y un cierre con EIO inyectado. Con 4badaa41 hubo estado 0 y una fila de éxito. Con 07ac8865 hubo estado 1, ruta y código `-9299` en stderr y stdout vacío. Es la corrección de [#81](https://github.com/Hackerprod/Nexo/issues/81) en `fs.WriteBytes`. Al evaluar `Writer` se deben separar este cambio y el ahorro de aperturas. En C3 grande, 781 × 65.536 + 16.384 = 51.200.000 bytes. La traza de la alternativa debe verificar la apertura única, el resto final, el cierre y los fallos sin incluir la traza en los tiempos.

En otra prueba usé un directorio con espacios y tilde, eliminé el archivo 003 y sustituí las filas del 002 por los siguientes bytes de Python.

```python
rows = b'1,1,0,0,1,1,1,pos,x,"bad\nrow"\n2,1,0,0,2,5,0,pos,x,"\xed\xa0\x80"\n'
```

Con bloques de una fila y uno o cuatro trabajadores, el primer fallo fue del 002 en ambos compiladores. Obtuve `InvalidUtf8` en byte 115, línea 4, registro 3, columna 10, `note`. El estado fue 2 y la salida anterior permaneció intacta. Esto cubre la entrega de un bloque antes de fallar y la prioridad frente a una ausencia posterior. Mantener también las [256 comprobaciones del banco](../tests/parallel_errors.py) y las dos series de errores de [D](validacion-implementacion.md).

En destino ensayé por separado la [sonda de texto y E/S de A](propuesta-migracion.md#4-sondas-de-diseño-ya-realizadas) con los bytes `23 ef bb bf 00 c3 a9 f0 90 80 80 ed a0 80`. La vista `[1..<11]` fue válida, `[1..<10]` dio `NotUtf8(6,true)` y `[1..<14]` dio `NotUtf8(10,false)`. La envoltura de validación cumplió `no_alloc`. El compilador antiguo rechazó `text.NotUtf8` con NX-E0101. Con `OpenWrite`, dos escrituras de 4 y 6 bytes y `Finish`, seguidas de `console.WriteBytes` y `Flush`, obtuve en intérprete y binario los diez bytes exactos en ambos destinos. Cada inyección de EIO en la segunda escritura o en el cierre dio `-9299`, con 4 o 10 bytes en disco respectivamente, un solo cierre y stdout vacío. `/dev/full` dio `-9207` y una tubería sin lector dio `-9002`. Todos esos fallos devolvieron 1.

## Viabilidad del banco y conservación de las pruebas

- Ejecuté los dos verificadores de resultados, los 48 rechazos y los dos perfiles con `--check` en una extracción de la base, con acceso a la historia Git según la [secuencia propuesta](propuesta-migracion.md#5-pruebas-exigidas-y-conservación-del-histórico). Recalculé en la copia el [resumen histórico](../bench/results/summary.json) mediante `python3 -B bench/verify_results.py --write`. Coincidió byte a byte, SHA-256 `27399039048239e68b479f2071b49065ffe262785ab72ddc53b351f71a4a7bb4`. Conté en las 15 series grandes 211 muestras y 55 calentamientos.
- Revisé en solo lectura los cinco conjuntos sintéticos, 448 archivos de particiones en total. Recalculé bytes y SHA-256 por archivo y concatenación lexicográfica. Comprobé cantidades de filas descontando en estos CSV la cabecera y los LF interiores de `segunda línea`, según [el generador](../bench/fixtures.py). También contrasté los manifiestos, los tres archivos únicos, las consultas, las salidas conservadas, C2 recortado y el prefijo de C3. Coincidieron con las [evidencias](../bench/results/) y las huellas fijadas. Se conservan 439.020.125 bytes de entrada para C grande y 439.016.030 en su archivo único. M grande conserva 885.892.301 bytes CSV y 1.181.518.362 JSONL. Esta identificación de los datos se complementará con la relectura tipada, oráculos independientes y comparación íntegra de las nuevas salidas.
- Confirmé las cinco versiones de [dependencias del banco](../bench/requirements.txt). El entorno ofrecía afinidad 0–4, cuota de cuatro CPU y 16 GiB. Para las medidas, fijar una o cuatro CPU conforme a [la configuración histórica](../bench/run.py). Usar solo archivos de salida privados. `run.py` fija la revisión del informe a la de los datos de referencia y puede regenerar los insumos. El lanzador de migración ha de identificar cada compilador por separado.
- En las dos extracciones ejecuté `python3 -B bench/adapt.py --nexo-ref "$REF_4BADAA41"` con el compilador correspondiente. Pasaron `TestDataOffsets`, el lock y la construcción de los dos programas por compilador. El control, el medidor, el adaptador de 53.226 bytes y el parche de 4.440 coincidieron con las huellas del [apartado 6](propuesta-migracion.md#6-nueva-comparación-pareada). Con igual disposición relativa los manifiestos y locks también coincidieron. En la comparación formal se generará una vez y se usará la misma fuente a ambos lados.
- Reproduje con un pseudoterminal crudo y una FIFO privada [el protocolo mínimo](propuesta.md#medida-de-las-fases-de-m) con diez segundos de plazo. Las ocho combinaciones de compilador, control o integración y uno o cuatro trabajadores emitieron `ready` antes de abrir el escritor, sin errores. Los 76 bytes tuvieron SHA-256 `bf7f8f575b4088329930ab51e8fe1442c5a53a7c7ecae909dcbf6fdaf4348754`. En M grande se exigirán por separado los 850.282 bytes por terminal y por tubería de control y la fila original de `medir.py` en sus muestras. El prefijo de la huella de respuestas omite la primera línea.

## Criterios para aceptar o descartar alternativas

1. **Lectura y propiedad.** [`CheckUtf8`](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/text.n#L15-L45) comprueba un registro cerrado sin construir un texto. No sustituye el autómata de fragmentos, el desescape, el árbitro numérico ni la propiedad de los datos de salida. En [la instrumentación](../tests/resources.py) se distingue el volumen validado de las materializaciones y de cada segunda pasada. Al cambiar el punto de validación, demostrar que la sonda todavía detecta una conversión de control. Mantener el ensayo de vistas de un byte, la nota descartada, los máximos de ampliaciones y los 64 temporales.
2. **Agrupación y orden.** [`Reducer`](../engine/groups.n) valida grupos y bytes antes de insertar. Una primera clave nula consume el índice cero y la primera clave entera posterior no activa la reserva. Probar ese orden y el inverso. La agregación de subtotales sin desbordamiento solo se justifica por el dominio del banco. Mantener el rechazo intermedio de la suma general. El esquema dinámico no cabe directamente en una fila fija de `Table`. El [ordenador](../engine/sort.n) conserva la ruta por fila cuando una cuota puede decidir el primer error. Verificar en el binario los topes de 545.280 bytes para los 4.096 pares y de 264 para el texto del montículo tras ocho filas. Los temporales de ordenación cuentan en RSS. Ninguna variante de mapa permite prometer recuperación general de memoria física, véase [#84](https://github.com/Hackerprod/Nexo/issues/84).
3. **Comparabilidad.** La primera matriz formal tiene 11 pares de configuraciones de C y 8 de M. Con un calentamiento y seis observaciones por lado son 266 procesos de Nexo antes de controles, pilotos y ensayos auxiliares. En la segunda fase se puede rotar el control original `O` entre base `A` y candidato `B` en M con `OAB, BOA, ABO, OBA, AOB, BAO`. Cada posición de `O` ocurre dos veces y los pares alternan su orden. D empieza en sentido opuesto. Pueden reutilizarse las huellas externas verificadas en los términos de la propuesta. Para las metas de tiempo de C2 y C3 se necesita la calibración contemporánea con Polars, DuckDB y Arrow.
4. **Interpretación.** Para seis pares independientes con mediana común y sin deriva, la cobertura del intervalo de extremos es al menos `1−2·(1/2)⁶ = 96,875 %`. Si la probabilidad de mejora por par es 0,8, seis mejoras seguidas tienen probabilidad `0,8⁶ ≈ 26,2 %`. La sensibilidad es baja. Separar AB de BA y C de D, informar los efectos inconclusos y conservar los resultados desfavorables. Calcular las metas por cociente de medianas y los efectos pareados por mediana de razones. Los calentamientos sí cuentan para cuotas y máximos de crecimiento. Cuando el arranque domine, omitir el cociente de RSS y conservar los límites absolutos y los controles de 24, 4 y 2 MiB.

**Alcance.** Validé el diseño con comprobaciones estáticas, compilaciones y sondas funcionales. No reinicié campañas concluidas ni medí aquí el rendimiento o RSS de una migración. Siguen pendientes para C y D las matrices completas, sus pruebas negativas y sus réplicas, con los criterios de [la propuesta](propuesta-migracion.md) y del [contrato original](propuesta.md#7-pruebas-y-condiciones-de-aceptación). El ZIP privado sigue ausente. Ninguna conclusión se refiere a él.
