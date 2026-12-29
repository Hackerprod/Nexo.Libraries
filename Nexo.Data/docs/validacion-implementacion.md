# Nexo.Data · validación independiente de la implementación

## Revalidación de los pasos 1 a 3

**PASS en `8def01c754405102f02c3ac6359217620d585de6` · 29 de diciembre de 2026.** Se cierra el fallo de atribución de errores y se puede iniciar el paso 4. Las mediciones de 640.000 y 6.400.000 filas y sus criterios de memoria y velocidad quedan pendientes.

La implementación del paquete y el adaptador M permanecen intactos. Cambiaron el consumidor del banco, las pruebas de errores paralelos, el inventario de fuentes y el verificador. Repetí los controles en una nueva extracción de `git archive`, con directorios de trabajo y resultados externos y Nexo 0.9.0 en `4badaa41`. El dictamen inicial se conserva más abajo.

| Requisito | Estado | Evidencia de esta revisión |
|---|---|---|
| 1 · Paquete, API, dependencias y oráculos | PASS | Las 18 pruebas, el ejemplo documentado, el formato y la comprobación de los dos archivos de dependencias pasaron. `--trust` no informó módulos de confianza ni bibliotecas C del paquete o de los consumidores. Coinciden el listado de costes, los controles iniciales y las salidas del ejemplo interpretado y compilado. |
| 2 · Lectura, escritura, tipos, fragmentación, propiedad y cuotas | PASS | Volvieron a coincidir los 2.073 casos compilados y los 2.069 cortos interpretados, así como los 85.939 casos léxicos y los 36.350 de conversión adicionales. Pasaron archivo, tubería, memoria y cierre anticipado. |
| 3 · Grupos, orden, montículo y capacidad | PASS | Se reprodujeron las pruebas de fronteras y las 298 salidas de 50 bloques en intérprete y binario. Se mantuvieron los 99.328 bytes después de sellar, los cuatro bytes finales de texto del montículo y todos los contadores de las cinco pruebas de campos. |
| 3 · Entrega de errores entre archivos | PASS | En 240 ejecuciones de la reproducción original hubo cero diagnósticos desplazados y cero pérdidas de ruta. Pasaron las 256 comprobaciones de regresión nuevas y otras 282 ejecuciones independientes. |
| 3 · Consumidores, adaptador M y pilotos | PASS | En 48 ejecuciones de C y 16 de M, incluidos los calentamientos, se cumplieron los controles con los cinco motores en C y con ambos ejecutables a uno y cuatro hilos en M. Se verificaron los 414.815 bytes de M con sus 1.200 respuestas y la señal de disponibilidad antes de abrir la FIFO. |
| 4 · Mediciones largas | Pendiente | Los pilotos se limitan a 6.400 filas por perfil. |

### Cierre del fallo de C2

Cada tarea de [`bench/main.n`](../bench/main.n) devuelve `Failure.Data` o `Failure.Io` con la ruta y la causa por valor. `Parallel` espera y combina según el orden de archivo. Solo `Main` forma el diagnóstico mediante `Report` al volver de `task.Run`. Esta solución evita depender del último detalle global cuando llegan varias tareas. La [incidencia de Nexo #63](https://github.com/Hackerprod/Nexo/issues/63) se conserva como antecedente del lenguaje.

La reproducción del dictamen inicial devolvió `shard001.csv`, `InvalidValue` y byte 65 en las 100 ejecuciones de cada configuración. Las 20 ejecuciones de archivo ausente por configuración conservaron la ruta y `-9201`. [La nueva prueba](../tests/parallel_errors.py) añade errores tardíos después de 8.192 filas, dos archivos ausentes y una segunda lectura fallida mediante `strace`. Observé el primer `read` de 65.536 bytes, `EIO` inyectado en el segundo y cierre del descriptor, con `-9299` y la ruta esperada. Si el primer fragmento ya era inválido se cerró sin una segunda lectura.

En un ejercicio aparte usé rutas con espacio y Unicode y situé el primer error en 14 posiciones entre 0 y 63. Tras 10 u 8.201 filas con nota multilínea provoqué conversión inválida, comilla abierta al final, CR libre o UTF-8 inválido. Probé también archivo ausente y hasta tres errores posteriores. En cada caso ejecuté una vez con un trabajador y tres con cuatro. Comprobé estado, stderr completo, distinción entre línea física y registro lógico, stdout vacío y ausencia de archivo de salida. Las 280 ejecuciones y dos errores de escritura en una ruta inexistente pasaron.

### Verificación de evidencias y pilotos

Los 48 controles negativos de [`tests/verification.py`](../tests/verification.py) rechazaron la alteración prevista. En otras 13 ejecuciones a través de la interfaz de línea de órdenes, cada una sobre una copia distinta, el verificador rechazó las cinco anomalías del dictamen inicial y ocho casos de control. Estos cubrieron salida incorrecta, RSS de control alto, dependencia omitida, clave JSON repetida, pérdida de una ejecución paralela, ausencia de la evidencia de errores, serie de reserva vacía y mediana alterada.

En la copia limpia repetí ambas cargas de 6.400 filas. La interrupción de la sesión durante la preparación de M obligó a reiniciar ese piloto completo. Solo se consideró la ejecución final. Los manifiestos, oráculos, comprobaciones y huellas de las 23 fuentes y el compilador coincidieron con los publicados. Regeneré aparte los archivos y respuestas sin usar módulos del banco. Las huellas de las salidas coinciden con la tabla del dictamen inicial. Los tiempos de piloto sirven para verificar el procedimiento.

Para reproducir con una carpeta de resultados externa, seguir la [guía actual](pruebas.md) y ejecutar también `python3 tests/parallel_errors.py`. Hay cuatro resúmenes de pruebas. Después de las pruebas y los pilotos usé las órdenes siguientes.

```sh
mkdir -p "$NEXO_DATA_RESULTS"
for name in dialect resources reserve
do
    cp "$NEXO_DATA_WORK/$name/summary.json" "$NEXO_DATA_RESULTS/$name.json"
done
cp "$NEXO_DATA_WORK/errors/summary.json" "$NEXO_DATA_RESULTS/parallel-errors.json"
python3 bench/verify_results.py --pilot
python3 bench/verify_results.py --pilot --folder "$NEXO_DATA_RESULTS"
python3 tests/verification.py
```

## Dictamen inicial e historial en `3565797`

**FAIL en `3565797dd18b9e2c599082f16f61a3f53cf77bd3` · 29 de diciembre de 2026.** Los pasos 1 y 2 de la [propuesta, §7](propuesta.md#7-pruebas-y-condiciones-de-aceptación) pasan. En el paso 3 los resultados de agrupación, orden, selección parcial y del adaptador mixto coinciden con los oráculos. **C2 con cuatro tareas puede comunicar el error del archivo equivocado**. Corregir y repetir la prueba de errores antes de iniciar las mediciones largas. Las escalas de 640.000 y 6.400.000 filas, los objetivos de velocidad y los máximos de RSS a esas escalas corresponden al paso 4 y quedan pendientes.

### Bloqueante · El primer archivo con error en C2

El [contrato de errores](propuesta.md#5-ejecución-errores-y-límites) exige el primer archivo en orden de entrada. En [`bench/main.n`](../bench/main.n), `Parallel` espera las tareas en ese orden, pero `Checked` ya ha llamado a `cli.Exit` desde cada trabajador. La identidad de cada error se pierde. En 100 ejecuciones con una tarea, las 100 señalaron `shard001.csv`, `InvalidValue`, byte 65, línea 2, registro 2 y columna 1. Con cuatro, solo 48 devolvieron ese diagnóstico. Las otras 52 señalaron `shard002.csv`, `HeaderMismatch`, byte 0. En ambos casos el estado fue 2 y stdout quedó vacío. La proporción depende de la planificación.

Desde una copia limpia del paquete, con `NEXO_DATA_WORK` en un directorio temporal privado, se reproduce así.

```sh
mkdir -p "$NEXO_DATA_WORK"
nexo build --no-hot bench -o "$NEXO_DATA_WORK/c2"
python3 - <<'PY'
from collections import Counter
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

work = Path(os.environ["NEXO_DATA_WORK"]).resolve()
header = b"id,account,ts,region,product,amount,status,channel,merchant,note\n"
with TemporaryDirectory(dir=work) as scenario:
    root = Path(scenario)
    for i in range(64):
        (root / f"shard{i:03d}.csv").write_bytes(header)
    first = root / "shard001.csv"
    first.write_bytes(header + b"x1,1,0,0,1,1,1,pos,x,y\n")
    (root / "shard002.csv").write_bytes(b"bad\n")
    for missing in (False, True):
        if missing:
            first.unlink()
        for threads in (1, 4):
            seen = Counter()
            for _ in range(20 if missing else 100):
                cmd = [work / "c2", "C2", root, root / "out", str(threads)]
                p = subprocess.run(cmd, capture_output=True, timeout=10)
                assert not p.stdout and not (root / "out").exists()
                seen[p.returncode, p.stderr.decode().strip()] += 1
            print(missing, threads, seen)
PY
```

En la segunda variante, con `shard001.csv` ausente, las 20 ejecuciones de un hilo conservaron la ruta. Con cuatro hilos 10 de 20 perdieron la ruta, aunque se conservó `-9201`. Para cerrar el fallo, hacer que cada tarea devuelva el archivo y el error de Data o de E/S como datos propios. Elegir el primero en orden de archivo y formar el diagnóstico de proceso una sola vez, al volver de la región. Comprobar las dos variantes en serie y en paralelo, sin salida parcial. Repetir el piloto de C y actualizar las huellas de los consumidores que hayan cambiado.

#### Reproducción mínima en Nexo

Registrada como [Hackerprod/Nexo#63](https://github.com/Hackerprod/Nexo/issues/63). El siguiente programa `exit.n` reproduce el problema sin Data y sin concurrencia.

```text
use std.cli;
fn Main() -> Result<(), I64> {
    let first = cli.Exit(3, "first");
    let second = cli.Exit(4, "second");
    Print(cli.Status(first));
    Print(cli.Status(second));
    return Err(first);
}
```

Con `nexo run --no-hot exit.n` y `nexo build --no-hot exit.n -o x1 && ./x1` obtuve dos líneas con 4, `error: second` y estado 4. Según [`std.cli`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/cli.n#L59-L75) se esperarían 3 y 4, `error: first` y estado 3. [`nx_app_exit`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_std.h#L174-L180) usa el mismo código para ambos. Al recibir los resultados de tareas [se sustituye el último diagnóstico](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_task.h#L241-L245). El consumidor puede cumplir el contrato con la revisión fijada.

### Evidencia por requisito

Revisión estática de la API, los seis módulos privados, los consumidores, el generador, los contrastes y el lanzador. Ejecuté las pruebas en una extracción de `git archive` sin binarios ni cachés del paquete. Usé Linux, AMD EPYC 9V74, cuota de cuatro CPU y 16 GiB, CPython 3.12.14 y Nexo 0.9.0 en `4badaa41d921902731fe644de9a8f8d27aefe680`. Los temporales y las muestras propias estaban fuera de la extracción. Los pilotos son sintéticos.

| Paso y requisito | Estado | Comprobación |
|---|---|---|
| 1 · Paquete, dependencias y API | PASS | `data` 0.1.0, raíz `data.n`, motor privado. Los dos `nexo lock --check` pasaron. Se verificaron los contratos públicos, `TextBytes from(self)`, los tipos opcionales y la transferencia al clasificador. `--trust` declara 17 primitivas de la biblioteca estándar, ningún módulo de confianza ni librería C del paquete. |
| 1 · Controles anteriores a la implementación | PASS | `7ad0619` fijó `fixtures.py`, `oracle.py` y `baseline.json` antes del lector de `2d6203a`. Los tres siguen idénticos. `bench/baseline.py` y los oráculos propios coinciden. |
| 1 · Construcción y ejemplo | PASS | `nexo check`, `--costs`, `--trust`, formato de los 13 archivos, 18 pruebas y un ejemplo de documentación. El consumidor interpretado y el compilado produjeron los mismos bytes. Compilé también el banco con `--no-hot`. |
| 2 · Fuentes, progreso y propiedad | PASS | Misma salida desde memoria, tubería y archivo, incluida lectura corta positiva, nota multilínea y EOF sin LF. Archivo ausente, fallo inyectado y error de sintaxis sin informe parcial. Con `strace -f -yy -e openat,read,close` sobre 131.072 bytes y comilla libre en el byte 39 observé una lectura de 65.536 bytes y cierre inmediato. Se verificó el bloque después de destruir el lector y sobrescribir la entrada. |
| 2 · Sintaxis, valores y coordenadas | PASS | 73 dirigidos, 1.000 generados, 500 mutaciones válidas y 500 inválidas con semilla 6400000. Coincidieron los 2.073 casos compilados y los 2.069 cortos interpretados con sus referencias. Se probaron BOM, CRLF, UTF-8, comillas, campos vacíos, token citado, cabeceras, NUL, líneas físicas y errores en filas o columnas descartadas. |
| 2 · Escritura, filtros y proyección | PASS | Coinciden escritura y relectura, colisiones del token tras normalizar, expansión por comillas, F64 extremos y cero con signo. Se comprobaron las ocho operaciones sobre los cuatro tipos y equivalencia de lectura con filtro y `Select`. |
| 2 · Cuotas y estado | PASS | Configuración en 0, 1, máximo menos uno, máximo y exceso para los once límites. Se ejercitaron cuotas simultáneas, contadores de bloque aun con filas descartadas, metadatos UTF-8 y estados terminales. La prueba independiente alcanzó 1.024 columnas, el separador de la 1.025 y 64 y 65 condiciones. |
| 3 · Grupos y desbordamiento | PASS | Grupo global vacío, claves nulas, medidas ausentes, orden de aparición, ocho claves, 8.192 claves en 8.192 filas, colisiones de nombres y ancho mínimo de cinco agregados. Se rechazaron suma máxima más uno y mínima menos uno antes de compensación, también entre bloques. |
| 3 · Orden total y primeros k | PASS | Posiciones estables en la ruta entera y en la mezcla general, texto UTF-8 sin normalizar, ambos ceros, nulos en ambos sentidos y empates entre bloques. Prefijos de 0, 1, 7, 30, 100 y más que la longitud. Esquema incompatible incluso con k cero, `Next` prematuro, segundo `Seal`, error persistente y agotamiento repetido. |
| 3 · Memoria y costes | PASS | Se reprodujeron las capacidades y los contadores detallados abajo. Las cotas de las pruebas de fragmentación se cumplen por separado del RSS. |
| 3 · Consumidor y adaptador M | PASS | Se conservan `Keep`, carga JSONL, índices y consultas. El desvío CSV precede a `fs.ReadBytes`, verifica filas procesadas frente a hechos y vuelve antes de llegar al lector antiguo. `TestDataOffsets` cubre U16, U32 y sumas I64 sin archivos gigantes. Pasaron los extremos, ausencias, duplicados, dominio, nota excesiva y las cuatro comprobaciones de la FIFO. |
| 3 · Atribución de errores entre archivos de C2 | **FAIL** | Reproducción anterior. Afecta al consumidor paralelo del banco. En los archivos válidos coincidieron todas las respuestas de C2. |
| 4 · Escala larga | Pendiente | Medir después de resolver el bloqueante. Los pilotos solo permiten comprobar procedimiento y corrección a pequeña escala. |

#### Pruebas propias adicionales

- Con un analizador independiente en Python y el protocolo hexadecimal de [`tests/dialect.n`](../tests/dialect.n) enumeré las 55.987 cadenas de cero a seis bytes del alfabeto `61 2c 22 0a 0d 80`, una columna de texto sin cabecera. Añadí 29.952 entradas con una a tres columnas, límites pequeños, encabezados, marcas parciales, tokens, NUL y UTF-8. Comparé bytes de salida o primer código, desplazamiento, línea, registro, columna, nombre y cuota. El binario con `all` verificó además cada corte, fragmentos unitarios, vacíos y cortes pseudoaleatorios. Las 85.939 respuestas coincidieron.
- Probé otras 36.350 entradas de enteros, reales y booleanos. La referencia usó gramática ASCII completa, rango I64, F64 finito y escritura de 17 cifras. Incluí valores alrededor de ±2⁵³ y ±2⁶³, secuencias incompletas, ceros iniciales, NUL, Unicode y muestras de patrones binarios F64. No hubo discrepancias.
- Un consumidor externo procesó 257 filas de once columnas en 50 bloques, con `BatchRows=7` y `BatchBytes=259`. Sobrescribió cada prefijo consumido con `ff` antes de acceder a los resultados. Comparé 298 salidas de lectura, grupos, órdenes y filtros con listas tipadas y orden estable de Python. Coincidieron los 1.429.811 bytes en intérprete y binario. SHA-256 `8a29ec84d035a7aabe7bb0194692819563ef7cc228ed11873c7bd07245eab916`.
- Para `Text?` e `Int?` con token `NA` y filas `é,NA`, `NA,3`, `é,-8`, `NA,NA`, comprobé cuotas justo por debajo, en el límite y por encima. Los dos grupos por texto cuestan 212 bytes y las cuatro filas ordenadas 268, tanto con orden completo como con `take=4`. A igualdad de posición se devolvió la cuota de cantidad antes de la de bytes. Verifiqué los bits de validez para 7, 8 y 9 filas y el rechazo de infinito y NaN en los predicados.

#### Capacidad retenida y costes

La suma de capacidades del orden completo fue **66.560 bytes antes de sellar y 99.328 después** en los cuatro modos de 4.096 pares. Coincidieron el bloque denso, los unitarios con reserva para 8.192 enteros por vector, los de lector y la selección dispersa. Se respetaron las cotas tras cada `Add`, al sellar y en la comparación denso frente a unitarios. El límite final era 545.280 bytes. El montículo de cuatro candidatos pasó de un pico de 1.048.576 bytes de texto a cuatro desde el octavo elemento. En orden inverso el pico fue cuatro. Ambas salidas dieron 4.096, 4.095, 4.094 y 4.093 con el texto previsto. Los picos de RSS coincidieron con los controles de 9.088 KiB. El lanzamiento puede dominar esas cifras.

| Campo en KiB | Examinados | Residuo | Validación | Retenidos | Ampliaciones |
|---:|---:|---:|---:|---:|---:|
| 64 | 65.537 | 65.536 | 65.536 | 65.536 | 23 |
| 128 | 131.073 | 131.072 | 131.072 | 131.072 | 24 |
| 256 | 262.145 | 262.144 | 262.144 | 262.144 | 25 |
| 512 | 524.289 | 524.288 | 524.288 | 524.288 | 26 |
| 1.024 descartados tras `x,` | 1.048.579 | 1.048.578 | 1.048.578 | 1 | 28 |

Cada contador creció menos de 2,1 veces por duplicación. El listado de `nexo check --costs` dio SHA-256 `0408d045768ef5c703ffd5441de9ac751855972a54be027dffdfbc81362a1a61`. Revisé los cinco sitios de `Machine.Feed`. En la ruta ASCII de un byte sin BOM se anexa el residuo, al LF se agrega el rango y se valida el texto una vez. Se omiten la copia del prefijo BOM y la decodificación directa. El bloque nuevo supone ocho listas o copias según el recuento de la [sonda](../tests/resources.py), incluida la copia del esquema. Son nueve temporales con la conversión a texto, por debajo de 64. El recuento de listas procede de la estructura de `table.Empty` y de sus llamadas observadas. No mide las reservas internas del asignador. Las dos versiones contrastan los valores y el diagnóstico de comilla libre.

En la prueba de `Map.Reserve` para 256 claves, las medianas propias fueron 102.610 ns con reserva y 91.067,5 ns sin ella, en sentido opuesto a las del [ensayo publicado](../bench/results/reserve.json). Los valores y recuentos coincidieron. La dispersión impide concluir una mejora estable de tiempo en este ensayo corto.

### Pilotos y reproducibilidad

Ejecuté los comandos de la [guía](pruebas.md) con `NEXO_DATA_WORK` y `NEXO_DATA_RESULTS` en directorios separados. `bench/verify_results.py --pilot` validó las muestras publicadas. Para verificar una repetición propia, los tres scripts de pruebas escriben su resumen en el directorio de trabajo. Después de ejecutarlos, copié sus resúmenes y repetí los pilotos.

```sh
mkdir -p "$NEXO_DATA_RESULTS"
for name in dialect resources reserve
do
    cp "$NEXO_DATA_WORK/$name/summary.json" "$NEXO_DATA_RESULTS/$name.json"
done
python3 bench/run.py --profile csv --rows 6400
python3 bench/run.py --profile mixed --rows 6400 --nexo-ref "$NEXO_REF"
python3 bench/verify_results.py --pilot --folder "$NEXO_DATA_RESULTS"
```

Coincidieron con los publicados los manifiestos, oráculos, comprobaciones y huellas del código medido. En otra comprobación regeneré los 192 archivos de ambos perfiles y las consultas usando las fórmulas del §6, sin importar módulos del banco. Para C calculé los agregados con acumuladores y ordené los identificadores con orden estable. Para M recorrí las 6.400 filas por consulta, incluidos los intervalos semiabiertos y los desempates. Coincidieron las entradas y todos los bytes de salida.

| Piloto | Bytes | SHA-256 |
|---|---:|---|
| C1 | 90 | `fbdea51096a1b8967dfb8474c574aaeb33ac294c15da754651100263159eda96` |
| C2 | 28.093 | `00fb02150361b5bed5db56fa5f18bfebc924f9eaf7b8d7fcdaaac1a67b20f8a5` |
| C2 primeros 30 | 1.104 | `47821812ba269931b85ef69ac86975411f76c8bd44412b3ffa62b3ddc62d68a0` |
| C3 | 51.200 | `8dc8951fbf005d9072f82ce329f3f9f3eacb594b707d01fddefc155bcae58a7f` |
| C4 | 800 | `8d298b37f5ed2ddadfc29dee593efde5b91d3c9e6c11a0652c5730216aeb6ae1` |
| M con disponibilidad | 414.815 | `5722895c0ae16cef7d6d29323bddc1ae5657e85ef90b4381c4ff98db5de67e07` |

**C.** Data, Polars 2.2.0, DuckDB 2.0.1, Arrow 27.0.0 y pandas 2.2.3 coincidieron en C1–C4. Hubo 48 ejecuciones con calentamientos, incluidas C2 con cuatro trabajadores en los tres motores previstos y C2 de un solo archivo. Se seleccionaron 793 filas, con 777 grupos. C3 empezó por 3725, 3500, 4638 y 1374. También se comprobaron C2 con bloques de 2.048 filas y sus primeros 30 productos.

**M.** El SHA-256 de `otra.n` intacto fue `29a14acbb0d636b0318acf90d5220fc3160227ccc6f915c21857676f11f45040`. El parche generado cambia solo la lectura CSV. Se verificaron 3.200 filas por formato, 1.200 respuestas y 40 ausencias a uno y cuatro hilos, tanto con el control como con la integración. Las dos series sumaron 16 ejecuciones con calentamientos. La FIFO recibió los 76 bytes previstos en las cuatro combinaciones. Los controles del lanzador fueron 9.088 KiB y los de `medir.py` 0,012 GiB sin variación dentro de cada serie. Las incidencias [#59](https://github.com/Hackerprod/Nexo/issues/59), [#60](https://github.com/Hackerprod/Nexo/issues/60) y [#61](https://github.com/Hackerprod/Nexo/issues/61) siguen contempladas en las sondas de conversión, las aperturas por bloque de salida y el uso del pseudoterminal.

#### Alcance del verificador

En copias de prueba, [`verify_results.py`](../bench/verify_results.py) rechazó una longitud de salida alterada y un control de C de 25.000 KiB. Aceptó, cambiando un único dato en cada ocasión, `resources.fields=[]`, `resources.control_kib=[200000,200000]`, `resources.unit.rss_kib=0`, `dialect.compiled.count=0` o `environment.code={}` de C. Recomiendo exigir presencia, cardinalidad y rangos de estas evidencias al validar una entrega. En esta revisión se cotejaron las muestras reales con las ejecuciones independientes, que sí contienen los datos completos.
