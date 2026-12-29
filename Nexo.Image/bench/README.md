# Banco de Nexo.Image 0.1.0

Los motores en [Nexo](nexo/), [Rust](rust/) y [Go](go/) son consumidores separados. El núcleo de imagen no los enlaza. La [propuesta, §6](../docs/propuesta.md) fija qué hace cada operación y cómo se seleccionan y comparan las rutas. Ejecución reproducible en Linux x86-64.

El [complemento de CPU y memoria por fases](fases/README.md) observa el lote entre señales y la memoria residente con los respaldos vivos en seis trabajos del perfil completo.

## Compilar y contrastar todos los bytes

Usa el mismo entorno Python 3.12.14 de [las pruebas funcionales](../tests/README.md), Nexo 0.9.0 revisión 4badaa41, GCC 14.2.0, Go 1.27.5 y Rust 1.99.1. Desde `Nexo.Image/` y una carpeta temporal de tu elección, con los programas en PATH, ejecuta lo siguiente.

```sh
work=$(mktemp -d)
export CARGO_TARGET_DIR="$work/target"
python -B bench/build.py "$work/bin"
python -B bench/correct.py "$work/bin" "$work/matriz"
```

Se puede añadir `--offline` a `build.py` tras descargar la versión fijada por Cargo con `cargo fetch --manifest-path bench/rust/Cargo.toml --locked`. La compilación usa `nexo build --no-hot`, `cargo build --release --locked` con `image 0.25.10` sin características opcionales y `go build` con CGO deshabilitado. El lanzador Linux de las medidas usa GCC. Se guardan huellas de los ejecutables y sus fuentes en `bin/build.json`. La comprobación de Nexo incluye contratos, confianza, formato, pruebas, JSON público y bloqueo local del consumidor. El archivo C emitido en el directorio temporal sirve para inspeccionar el código compilado.

[spec.py](spec.py) regenera los identificadores y sus huellas, comprueba la inclusión de perfiles y el número de procesos y verifica las reglas de redondeo. [reference.py](reference.py) ejecuta un ciclo de cada identificador sobre arreglos NumPy con offset y paso. En los traslados usa una copia explícita. Su suma coincide con otro cálculo por punto. Los ejecutables aplican un calentamiento, restauran los píxeles y ejecutan **dos ciclos completos**. Las lecturas cambian de posición inicial en cada ciclo. Los cambios del segundo ciclo dejan la misma imagen final que el primero. En particular, en el traslado de ida y vuelta solo cambian la esquina con el marcador y las franjas exteriores que la vuelta no sobrescribe.

La pasada de corrección compara cada respaldo final con el generado en Python, incluidos huecos y extremos. La prueba procesa 1.296 identificadores, tres motores por identificador y 72 controles adicionales de copia directa RGBA. El verificador también requiere que Rust produzca los bytes de 320 recortes mediante `FlatSamples` y que Go entregue los 160 correspondientes a Gray y NRGBA con `SubImage`. Conserva hasta dos archivos temporales de un solo caso. Una divergencia guarda la orden y el diagnóstico en `failure.txt`. Tras inspeccionarla, la misma orden reanuda desde la primera fila pendiente si coinciden los ejecutables y las fuentes.

`matriz/correction.csv` guarda una fila por ruta con suma esperada y observada, longitudes y capacidades, además de SHA-256 de los dos respaldos comprobados. El proceso de medición no escribe estos respaldos. Cada motor usa un comprobador en memoria que recorre todos los bytes con una fila de 16.384 bytes y una tabla de 17.408. La tabla periódica permite obtener el primer píxel de la fila y desde la fase `213 × y mod 256`, dado que `17 × 213 mod 256 = 37`. Se aplican las modificaciones esperadas a esa fila. La comprobación ocurre fuera del intervalo interno y forma parte del coste de proceso.

En [la ejecución funcional de C](results/correction/manifest.json) coincidieron los 1.296 trabajos y sus 3.960 rutas, sin diferencias de suma ni bytes. El [registro de corrección](results/correction/correction.csv) tiene SHA-256 `3079b18dc16b334c9e2e109c1e6c53811a6cd240e0ba1e7eff45b030b6890ff2`. Cada motor se ejecutó en un proceso nuevo, con dos ciclos y un calentamiento previo. Se fijó `GOMAXPROCS=1`. Las salidas en disco sirven únicamente para esta comprobación funcional.

## Acumuladores y primer uso

Los tres ejecutables suman en enteros de 64 bits con signo. Cada lote empieza en cero. Para los trabajos puntuales y la transferencia, incluso sumando cuatro canales de 255 en cada uno de los 1.024 puntos de cada ciclo se tiene `16.384 × 1.024 × 4 × 255 < 2³⁵`. Los trabajos masivos que solo suman píxeles observan a lo sumo dos por operación y dos operaciones por ciclo.

El primer uso (`j=13`) crea un dueño por operación, lee el valor inicial de **cada byte**, lo suma y lo sustituye por `1+k`. Después suma también el último píxel. Rust lo hace sobre `out.as_mut()`, Go sobre `z.data` y Nexo sobre cada fila de `EditRows`. El banco de Nexo rechaza lotes de más de 16.384 ciclos. La imagen mayor ocupa `3.840 × 2.160 × 4 = 33.177.600` bytes. Incluso si todos los bytes iniciales fueran 255, el máximo de las sumas parciales sería `16.384 × (2 × 33.177.600 × 255 + 4 × (1 + 2)) = 277.226.717.380.608 < 2⁴⁸`. Por ello `WrappingAdd` en el sumador interno de Nexo conserva incluso los errores de inicialización. La suma correcta por ciclo es `3 × b` para los tres motores. Se comprueban además los bytes finales, todos a 2.

## Ejecutar los perfiles y las aplicaciones

Usa el directorio `work` y los ejecutables que superaron la matriz anterior. La CPU 2 de esta ejecución puede sustituirse por otra que esté permitida. Para los servidores hacen falta cuatro CPU distintas. El generador requiere Python 3.12.14, con aserciones activadas. Las rutas de biblioteca tienen categoría L y los controles C, según [la tabla de equivalencia](../docs/propuesta.md#rutas-y-equivalencia).

```sh
python -B bench/test_protocol.py
python -B bench/apps.py "$work/bin" --preparar --cpu 2
python -B bench/measure.py breve "$work/bin" "$work/breve" --cpu 2 --manifiesto > "$work/plan-breve.json"
python -B bench/measure.py completo "$work/bin" "$work/completo" --cpu 2 --manifiesto > "$work/plan-completo.json"
python -B bench/measure.py breve "$work/bin" "$work/breve" --cpu 2
python -B bench/measure.py completo "$work/bin" "$work/completo" --cpu 2
python -B bench/apps.py "$work/bin" "$work/completo" --cpu 2 --servidores 0,1,2,3
python -B bench/report.py "$work/breve" --publicar-en "$work/informe-breve" --fuentes
python -B bench/report.py "$work/completo" --publicar-en "$work/informe-completo" --fuentes
```

`--manifiesto` emite el plan sin lanzar hijos. La ejecución normal lo regenera y guarda en su propio directorio. `--preparar` compila [las aplicaciones](apps/main.n), coteja el caso de prueba interpretado y compilado y comprueba el intercambio de señales con una ficha pequeña. La ejecución de las tres cargas se hace solo al terminar el perfil completo. `--publicar-en` crea un directorio local de datos y resúmenes. Para revisar el informe ya creado se ejecuta `python -B bench/report.py "$work/informe-completo" --fuentes`.

### Cómo se controla la ejecución

[measure.py](measure.py) usa un [lanzador mínimo](launch.c) en Linux. Por cada muestra el lanzador crea un hijo con `fork`, fija la afinidad, invoca el ejecutable con `execv` y recoge su estado, CPU de usuario y sistema y pico absoluto RSS mediante `wait4`. Así los mapas de memoria del generador quedan fuera de la medición. El proceso de Python solo coordina las muestras y calcula sumas de control mediante coordenadas. Cada motor trabaja en una CPU, con `GOMAXPROCS=1`. Se limitan los hilos auxiliares mediante `OMP_NUM_THREADS=1` y `RAYON_NUM_THREADS=1`. Los bucles de imagen son secuenciales. El lanzador termina un hijo que supera diez segundos.

| Perfil | Trabajos | Rutas y pilotos | Procesos por ronda | Por serie, 2 + 11 rondas | Máximo con pilotos y dos series | Presupuesto operativo |
|---|---:|---:|---:|---:|---:|---:|
| Breve | 15 | 48 | 147 | 1.911 | 3.870 | 180 s |
| Completo | 80 | 258 | 777 | 10.101 | 20.460 | 2.700 s |

[protocol.py](protocol.py) determina los lotes y verifica la secuencia completa. Los perfiles son independientes entre sí. En cada uno se ejecuta lo siguiente.

1. Un piloto por ruta hace lotes de 1, 4, 16, 64, 256, 1.024, 4.096 y 16.384 ciclos, restableciendo el estado para cada lote. Se detiene tras el primero que dure al menos 3 ms, al acumular 100 ms o en la última opción. El último intervalo positivo dividido por su recuento da `τ`, en ns por ciclo. Se conserva como fracción exacta. Una calibración sin intervalos positivos falla.
2. Los procesos de tiempo hacen `ceil(20.000.000/τ)` ciclos por ruta. Los del trabajo común hacen `floor(10.000.000/max(τ))` en **todas** las rutas del trabajo, incluyendo los controles directos. Ambos recuentos se acotan entre 1 y 16.384 y se mantienen incluso en la segunda serie.
3. En cada ronda se parte del orden de trabajos del manifiesto y de las rutas Nexo, Rust, Go, seguidas por sus controles de bytes cuando correspondan. Se añaden por ruta tiempo, trabajo común y páginas, y al final los tres vacíos. Se baraja la lista mediante `random.Random(7300 + 100 × serie + ronda)` empezando en cero. Los controles de páginas escriben y verifican los respaldos completos, incluidas las salidas lógicas. Los vacíos interpretan argumentos y ejecutan el protocolo mínimo con reloj.
4. Cada proceso de tiempo o trabajo común prepara los datos, ejecuta una vuelta de calentamiento fuera del reloj interno, comprueba su suma y restablece las entradas. Solo el bucle con marcadores y lecturas observables entra en el intervalo interno. Se verifican al final las sumas y todos los respaldos vivos. La CPU y el RSS del proceso sí incluyen las comprobaciones, preparaciones y el cierre. Los [experimentos previos](experimentos.md) detallan la revisión del código generado y la duplicación del trabajo.
5. Se guardan las dos primeras rondas como descartes y se analizan las once siguientes. El tiempo usa ns por operación en la pasada de tiempo. La CPU total y el RSS usan la pasada común o el control respectivo. Una mediana cero o una MAD relativa superior al 5 % en cualquier ruta o control obliga a repetir todo el perfil una vez, conservando los descartes y lotes fijados. Se publican ambas series.

Un corte por plazo o fallo de un hijo deja `status.json` y `history.jsonl` con el paso pendiente, las muestras previas y el diagnóstico. Investiga la causa y repite la misma orden de `measure.py` añadiendo `--reanudar`. El programa coteja identidad del equipo, afinidad, ejecutables, fuentes, planificación y filas existentes antes de completar las pendientes. Si encuentra una última línea incompleta, conserva el fragmento en `records.partial`. Cada reanudación queda registrada. Si cambia el entorno o una huella, empieza desde un directorio nuevo y recalibra todo el perfil. Las pruebas de [test_protocol.py](test_protocol.py) simulan interrupciones, datos truncados, adulteraciones y ambas posibilidades de repetición.

### Esquema de los resultados

| Archivo | Contenido verificable |
|---|---|
| `environment.json` | Plataforma, procesador, afinidad elegida y disponible, límites, versiones, configuración y huellas. El historial registra además la carga de la máquina al comienzo de rondas y otros hitos. |
| `manifest.json` | Selección y huella de identificadores, descripciones, suma por ciclo, rutas L y C, fases, exclusiones, número de procesos y huella del orden de cada ronda de ambas series posibles. |
| `lots.json` | Número congelado de ciclos por ruta en tiempo y trabajo común. |
| `records.jsonl.gz` | Una línea por hijo, incluso pilotos y descartes. Antes de archivar se escribe `records.jsonl` y se fija su SHA-256 en `status.json`. Cada elemento de `batches` contiene ciclos, ns internos, suma observada y longitud y capacidad de la fuente y el destino en bytes. En los pilotos se conservan todos los lotes y la línea agrega los ciclos e intervalos. |
| `noise0.json`, `noise1.json` | Métricas que excedieron la dispersión prevista o con mediana cero en cada serie ejecutada. |
| `summary.csv` | Una fila por ruta, fase y serie. Mediana, cuartiles inclusivos y MAD relativa en porcentaje, capacidades mínima y máxima, caudales y muestras cortas por alcanzar el tope de ciclos. |
| `comparisons.csv` | Por trabajo, serie y métrica, mediana común de Nexo, menor mediana de otra biblioteca comparable, respectivos máximos de los dos controles y advertencias. |
| `totals.json` | Recuento de procesos, repeticiones y excedencias. Incluye capacidades superiores a la longitud en la pasada común y cualquier diferencia de capacidades entre pasadas. |
| `applications.json` | Solo en completo. Huellas, calentamientos, afinidades, latencias, sumas, CPU y RSS individuales y percentiles por carga. |

El [revisor](report.py) recalcula lotes, calendario, número de series, acumulados y estadísticas a partir de las líneas completas. Exige que el informe regenerado coincida byte a byte. `--fuentes` comprueba además las huellas de las fuentes locales, incluidas las de los programas de ejecución. Las huellas de los ejecutables se cotejan antes de medir y reanudar. Algunas incorporan rutas absolutas de compilación y pueden variar en otra instalación.

Para las operaciones masivas se cuentan una vez los píxeles y bytes activos del destino. Se excluyen rellenos, marcadores y lecturas auxiliares. En `FillRect` y `CopyWithin` se cuentan solo las áreas escritas. En `New` se informan creaciones por segundo y el caudal físico se reserva al primer uso completo. `samples_capped_short` cuenta muestras de tiempo de menos de 20 ms al llegar a 16.384 ciclos. Los auxiliares de comprobación de píxeles se describen junto a la matriz de corrección. Los respaldos de cada trabajo son los de `src_bytes` y `dst_bytes`, con capacidad observada. En `Adopt` se reutiliza la misma lista y se contrasta su capacidad en cada vuelta.

`over_threshold` señala si la mediana bruta del proceso supera el doble de CPU o 1,25 veces el RSS de la mejor vía externa L. Se excluyen los controles C de la elección. Si el vacío o las páginas de un motor alcanzan la mitad de su mediana se marca `base`. Una comparación sin ruta L se marca `sin_L`. Se usa un criterio conservador ante la dispersión. Basta que alguna de las series tenga mediana cero o MAD relativa superior al 5 % en esa métrica o en alguno de sus controles para marcarla como incierta. En esos casos se dejan en blanco los cocientes. Se conservan las medidas originales sin restar picos ni atribuir al núcleo los costes de ejecución o de los adaptadores.

### Aplicaciones

En [apps.py](apps.py) se dan 60 segundos por carga. Los dos juegos hacen ocho calentamientos y 128 medidas por proceso. La ficha pide una región de 32 × 32 en un atlas RGBA de 4.096 × 4.096 y copia a un destino reutilizado. El cuadro copia RGBA de 1.920 × 1.080. Se observa el primer píxel. En servidor cada hijo tiene sus propios datos, hace ocho calentamientos y emite `READY`. Al recibir las cuatro señales, el lanzador envía `GO` a cada uno y registra el intervalo entre el primer y último envío. Se miden 64 solicitudes por proceso, desde la validación de RGB 257 × 129 hasta observar el último píxel de la expansión RGBA preasignada. Se incluyen 256 solicitudes en el p95 conjunto. El p95 usa el elemento de posición `ceil(0,95 × n)` desde 1 en orden ascendente. Los picos de los cuatro procesos se informan por separado.

Cada aplicación coteja la salida final por píxel. Python comprueba las observaciones por muestra, los recuentos y las estadísticas. No se mide red ni espera en una cola. Si se invoca de nuevo la orden con los mismos ejecutables y resultados existentes, se conserva cada carga ya completada.

## Verificación posterior de las mediciones

Los datos publicados proceden del ejecutor de `1464a40`, también presente en `d6be2d7`. La revisión posterior de los verificadores conserva las muestras, los CSV, los manifiestos y los programas de imagen. Para revisar los originales en una extracción sin `.git`, `report.py --fuentes` comprueba las huellas históricas exactas y exige las versiones locales revisadas de `protocol.py` y `apps.py`. Para registros nuevos exige coincidencia directa con las fuentes locales. No combina una versión histórica del ejecutor con otra de las aplicaciones. Las huellas de los programas medidos, del lanzador y de `measure.py` se conservan.

Si tienes el historial de Git, puedes comprobar opcionalmente la atribución de las herramientas originales desde `Nexo.Image/`.

```sh
for file in measure.py protocol.py apps.py; do
    git show "1464a40:Nexo.Image/bench/$file" | sha256sum
done
```

Las dos primeras huellas están en `runner` de [environment.json](results/completo/environment.json) y la tercera en `origin.script` de [applications.json](results/completo/applications.json). Los límites de la comprobación son los siguientes.

- Los valores enteros se comprueban como tales. El tiempo exterior de cada hijo debe abarcar todos sus intervalos internos. La decisión de repetir y la marca de incertidumbre usan una fracción exacta sobre enteros. En tiempo se cancela el número de operaciones, igual y positivo en las once muestras de cada ruta. Una MAD relativa de exactamente 5 % es válida. Los redondeos de los CSV solo afectan a la presentación.
- El historial debe contener los pilotos y el inicio de cada ronda en el orden y posición previstos. Cada reanudación parte de las filas ya guardadas. Se admite la repetición de los hitos en el punto de reinicio y un corte abrupto sin diagnóstico final. Al registrar un fallo, la identidad pendiente debe coincidir con la primera muestra recuperada. Las marcas UTC se cotejan con los intervalos teniendo en cuenta su precisión de un milisegundo. El reloj transcurrido se reinicia en cada intento.
- Las tres cargas deben estar ordenadas, respetar su plazo y contener las muestras individuales de cada proceso dentro de su duración. Se cotejan por separado los intervalos de cada servidor, pues se solapan. Se exigen CPU, RSS y lecturas válidas, igual afinidad en los dos juegos y cuatro CPU distintas en servidor. La función aislada `apps.verify` sin datos del equipo solo conoce el rango del lanzador y las relaciones entre afinidades. El verificador del informe sí recibe el entorno del ensayo y exige además pertenencia a las CPU disponibles y la afinidad elegida en los juegos.
- `python -B bench/test_protocol.py` ejecuta pruebas sintéticas de frontera, adulteración y corte con reanudación. `python -B bench/audit.py` contrasta los registros publicados y sus 34 huellas. Ninguna de esas dos órdenes repite el banco.
