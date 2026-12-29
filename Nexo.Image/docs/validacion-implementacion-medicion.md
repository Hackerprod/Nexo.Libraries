# Nexo.Image 0.1.0 · verificación independiente de CPU y memoria por fases

**PASS de D sobre `9c0cbf214829c2d25bfdee320db54aee146e2fbc`, 29 de diciembre de 2026. Sin bloqueantes para integrar la etapa 1.** El [complemento](../bench/fases/README.md) separa la preparación del lote y permite observar la memoria con los respaldos vivos. En tres contrastes se reproduce un menor aumento de memoria anónima de Nexo frente a Go. Los otros quince contrastes de memoria y los nueve de CPU son inconcluyentes. Se mantienen el [dictamen del producto y del banco original](validacion-implementacion.md) y sus umbrales.

## Qué se reprodujo

Apliqué la [propuesta](propuesta-medicion.md) y la [revisión de B](validacion-propuesta-medicion.md). Dentro de cada bloque resté al valor de Nexo el de la otra biblioteca L. Exigí controles válidos y al menos cinco de seis diferencias del mismo signo fuera del margen en cada combinación de ejecución y escala. Las columnas muestran medianas de las diferencias por bloque en KiB. El signo negativo indica que el aumento de memoria anónima del proceso Nexo fue menor que el de Go en ese tramo.

| Trabajo y tramo | C · n | C · 2n | D · n | D · 2n | Pares por debajo de −128 KiB |
|---|---:|---:|---:|---:|---:|
| Subvista Gray, lote F−S | −4.686 | −4.608 | −4.732 | −4.848 | 6 de 6 en cada combinación |
| Primer uso RGBA 4K, calentamiento W−P | −32.932 | −32.942 | −32.922 | −32.934 | 6 de 6 en cada combinación |
| Primer uso RGBA 4K, lote F−S | −64.964 | −65.062 | −64.934 | −65.062 | 6 de 6 en cada combinación |

Las demás diferencias de memoria quedaron dentro de sus márgenes en las cuatro combinaciones. Por ejemplo, los 72 KiB de W−P de la subvista Go superan sus 64 KiB individuales. Al comparar con Nexo, −72 está dentro de ±128 KiB. En la copia, el margen frente a Go fue de 128 KiB salvo en C con 2n, donde la deriva de 72 KiB lo elevó a 136. Los ceros y los signos brutos se conservan.

**CPU.** La desviación absoluta mediana (MAD) superó el 5 % de la mediana en 31 de los 36 grupos de C y en 34 de los 36 de D. En las dos ejecuciones, cada contraste y escala tuvo al menos una ruta incierta. En subvista frente a Rust, las 24 diferencias brutas fueron positivas. En copia frente a Go, las medianas de C fueron −131.874,59 y +27.010,59 ns por operación con n y 2n. Las de D fueron +221.072,59 y −8.215,15, con cinco y tres signos positivos de seis, respectivamente. La dispersión impide clasificar las bibliotecas incluso cuando coinciden todos los signos.

## Serie independiente

Extraje Image y UI de Git y compilé en carpetas nuevas. El entorno fue Linux 6.18.64 x86-64, AMD EPYC 9V74, glibc 2.41, páginas de 4.096 bytes, cinco CPU disponibles, cuota de cuatro y 16 GiB. Usé Nexo 0.9.0 en `4badaa41d921902731fe644de9a8f8d27aefe680`, GCC 14.2.0, Go 1.27.5 sin CGO, Rust y Cargo 1.99.1, image 0.25.10 sin opciones por defecto, Python 3.12.14 y NumPy 2.3.5. Comprobé los siete paquetes descargados contra `Cargo.lock`. La compilación se hizo sin red con las [opciones originales](../bench/build.py).

De las 22 fuentes del manifiesto solo difieren los tres puntos de entrada de las copias instrumentadas. Revisé sus cambios, las importaciones y las barreras en `One` y `one`. Permanecen intactos la biblioteca, los modelos, los bucles y las dependencias. El compilador, el código C emitido, el ejecutable de Nexo y el lanzador tienen las mismas huellas que en la serie de C. Los binarios de Rust y Go se cotejaron con sus propias huellas. El lanzador del banco original queda fuera del intervalo de esta serie.

- Regeneré en Python el orden de bloques con las semillas `8500 + ronda` y el orden de escalas y motores con `8400 + j`. Coinciden las 252 filas ASCII con LF, 5.238 bytes y SHA-256 `82d7c1d64bec05fda4383edba9656ebc3f1622286867b1d7a37735d5c12ba087`. En los 84 bloques los hijos fueron consecutivos. Se conservaron los 36 descartes de las rondas 0 y 1. Cada trabajo y escala recorrió las seis permutaciones una vez en las rondas 2 a 13.
- Ejecuté una sola serie, con el coordinador en CPU 0, cada hijo en CPU 2 y `GOMAXPROCS`, `OMP_NUM_THREADS` y `RAYON_NUM_THREADS` a 1. Dejé la recolección normal. En A observé dos hilos en Nexo, uno en Rust y tres o cuatro en Go. La carga media de un minuto osciló entre 0,57 y 0,79. El contador de períodos con limitación de CPU del grupo no aumentó. No estaba expuesto el regulador de frecuencia.
- Los 252 procesos terminaron con estado cero en **40,913 s**, máximo de 0,741 s por hijo frente a los límites de 180 y 10 s. Comprobé las 1.764 señales A, B, P, W, E, S, F, los acuses, las 3.024 lecturas de CPU y las 1.512 instantáneas. Las 216 muestras medidas incluyen 180 L y 36 controles C y suman 37.754.532 operaciones por motor. En Go son controles el traslado GrayAlpha y la expansión RGB con bucle manual y la transferencia sin exclusividad.
- Construí los respaldos de forma independiente con filas de bytes. Calculé colores y marcadores por coordenadas, tomé una instantánea del rectángulo antes de cada traslado, escribí los 1.024 marcadores de transferencia en orden y añadí los prefijos, huecos y sufijos al final. Las sumas por ciclo, en el orden de la tabla, fueron 17.408, 180, 867, 592, 12 y 391.680. Ambos respaldos coincidieron byte a byte con [el modelo NumPy](../bench/reference.py). En la ronda 0 el ejecutor cotejó con ese modelo los 18 pares de volcados, **181.148.286 bytes** en total. Las huellas de cada respaldo coincidieron con mi cálculo y la [matriz de corrección](../bench/results/correction/correction.csv). Verifiqué en todos los registros los argumentos, sumas, longitudes y capacidades. Los tres motores recorren los respaldos y sus centinelas después de F.

### Medianas de D y dispersión

Cada celda da n / 2n. Los valores de n en ciclos para los trabajos 0, 6, 9, 11, 13 y 14 son 1.024, 16, 128, 16, 1 y 1.024. La CPU es la del lote bruto en ms. La MAD relativa se expresa en porcentaje. Las tres últimas columnas muestran cambios de memoria anónima en KiB durante la preparación, el primer ciclo y el lote caliente.

| Trabajo | Motor | CPU S→F | MAD, % | P−B | W−P | F−S |
|---|---|---:|---:|---:|---:|---:|
| 0 · Subvista | Nexo L | 9,310 / 24,776 | 14,0 / 28,1 | 56 / 56 | 0 / 0 | 0 / 0 |
| 0 · Subvista | Rust L | 5,925 / 11,615 | 16,8 / 18,3 | 32 / 36 | 0 / 0 | 0 / 0 |
| 0 · Subvista | Go L | 78,807 / 180,418 | 4,6 / 8,5 | 40 / 40 | 72 / 72 | 4.732 / 4.848 |
| 6 · Traslado | Nexo L | 5,463 / 16,647 | 13,2 / 26,8 | 4.104 / 4.104 | 0 / 0 | 0 / 0 |
| 6 · Traslado | Rust L | 166,186 / 387,049 | 10,9 / 15,9 | 4.084 / 4.088 | 0 / 0 | 0 / 0 |
| 6 · Traslado | Go C | 3,666 / 12,002 | 7,1 / 32,2 | 4.168 / 4.344 | 88 / 0 | 0 / 2 |
| 9 · Expansión | Nexo L | 10,900 / 24,824 | 7,2 / 17,0 | 280 / 280 | 0 / 0 | 0 / 0 |
| 9 · Expansión | Rust L | 42,605 / 91,819 | 6,6 / 17,2 | 260 / 260 | 0 / 0 | 0 / 0 |
| 9 · Expansión | Go C | 205,341 / 468,021 | 3,1 / 15,9 | 276 / 276 | 0 / 0 | 8 / 8 |
| 11 · Copia | Nexo L | 22,097 / 48,153 | 14,6 / 12,8 | 16.260 / 16.260 | 0 / 0 | 0 / 0 |
| 11 · Copia | Rust L | 272,302 / 553,843 | 12,4 / 15,0 | 16.242 / 16.242 | 0 / 0 | 0 / 0 |
| 11 · Copia | Go L | 20,724 / 49,887 | 21,7 / 38,6 | 16.572 / 16.576 | 0 / 0 | 42 / 24 |
| 13 · Primer uso | Nexo L | 20,816 / 45,635 | 18,8 / 19,5 | 4 / 4 | 32.400 / 32.400 | 0 / 0 |
| 13 · Primer uso | Rust L | 31,146 / 65,526 | 15,1 / 13,9 | 28 / 30 | 32.400 / 32.400 | 0 / 0 |
| 13 · Primer uso | Go L | 131,261 / 213,927 | 15,6 / 5,9 | 4 / 4 | 65.322 / 65.334 | 64.934 / 65.062 |
| 14 · Transferencia | Nexo L | 20,031 / 58,926 | 26,2 / 25,2 | 6.124 / 6.124 | 0 / 0 | 0 / 0 |
| 14 · Transferencia | Rust L | 48,831 / 114,618 | 13,0 / 11,5 | 6.106 / 6.104 | 0 / 0 | 0 / 0 |
| 14 · Transferencia | Go C | 44,318 / 86,160 | 14,2 / 15,1 | 6.274 / 6.254 | 92 / 112 | 8 / 12 |

En la copia de Nexo con n, la preparación B→P consumió 8,289 ms de CPU. Para 32 operaciones, S→F dio 22,097 ms de CPU y el intervalo interno dio 22,060 ms de tiempo transcurrido. Las seis medianas P−B de la copia difirieron menos del 2,26 % de los 16.599.626 bytes preparados, dentro del 10 %. En D todas las lecturas de `Swap` y los cambios S−E medidos dieron cero. El margen individual fue de 64 KiB en los 36 grupos.

**Anomalías de escala.** Las razones de medianas brutas 2n/n de D estuvieron entre 1,630 y 3,274. En traslado salieron de la banda de 1,25 a 3 las de Nexo (3,047) y Go C (3,274). Se marcaron ambas escalas en ambas rutas. Revisé el C emitido y los binarios con `objdump` y `go tool objdump`. En Nexo la especialización GrayAlpha llama a `Run` para un ciclo de calentamiento y para el lote. En `Borrowed` el contador exterior recorre los ciclos y el interior dos pasos con `CopyWithin` y lectura posterior. En Go comprobé las dos llamadas a `main.job.run`, ambos contadores y las llamadas a `set`, `copy` y `get`. En Rust comprobé dos llamadas a `image_check::dispatch` y las cuatro especializaciones. Los tres motores dieron sumas de 2.880 y 5.760 para los lotes de 16 y 32 ciclos. La inspección confirma la presencia del trabajo. No determina la causa de la variación. Se conservaron las muestras originales.

## Instrumentos y límites del sistema

En cada tramo X→Y resté la salida de X a la llegada de Y. El [reloj del PID](../bench/fases/run.py) incluye los hilos del hijo. El tramo S→F incluye los adaptadores, marcadores, consumo de los resultados, gestión de memoria y sincronización. Se conserva el tiempo interno original y se informa E→S sin descontarlo. El [reloj de Nexo](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_std.h#L654-L657) es monotónico. La lectura externa de CPU cubre la carencia descrita en [Nexo#71](https://github.com/Hackerprod/Nexo/issues/71).

- Usé como testigo otro proceso en C. Una espera de 53,544 ms exteriores costó 0,602 ms de CPU externa. Al ocupar otro hilo, el reloj de proceso leído desde fuera avanzó 50,408 ms, el de proceso interno 50,722 ms y el del hilo principal 0,655 ms. La resolución nominal fue 1 ns. Tras recoger al hijo, solicitar el reloj dio `ESRCH`. En cinco instantáneas cotejé `Rss`, `Anonymous` y `Swap` con la suma por región de `smaps`. Al tocar y liberar un mapa anónimo privado de 32 MiB, el cambio fue +32.768 y −32.768 KiB.
- En ronda 0 comprobé la espera de 20 ms antes de acusar E. El mínimo exterior de E→S fue 20,227 ms y el máximo de CPU relativo al exterior fue 8,13 %, inferior al 25 %. En las rondas medidas, el vacío tuvo mediana de 20,296 µs y su máximo relativo al lote fue 4,03 %. Los lotes consumieron entre 2,578 y 659,253 ms de CPU. Ninguno fue nulo. El vacío y la resolución quedaron por debajo del 5 % en cada muestra.
- El tiempo exterior de S→F abarcó el intervalo interno de los 504 hijos de C y D. En D también abarcó la CPU de cada lote. Confirmé en C el exceso de 129.263 ns de CPU sobre el tiempo exterior del índice 182, control Go de traslado. En las consultas individuales de D hubo tres avances de CPU mayores que el tiempo exterior de la misma consulta, en E del índice 7, F del 36 y S del 71. En D, entre las dos lecturas de S o F, el mayor avance respecto a la CPU del lote medido fue del 2,23 % en rutas L y del 3,63 % en controles C. Ese avance queda fuera de S→F. La resolución declarada del reloj no garantiza precisión a esa escala.
- Revisé que en W aún se conserva la salida del calentamiento, que antes de E se restablecen los respaldos y que en F siguen disponibles para el cotejo. En primer uso 4K con n, las medianas de RSS en P, W, S y F fueron 980, 33.384, 33.384 y 33.384 KiB en Nexo. En Go fueron 2.140, 67.464, 67.464 y 132.398 KiB. Las instantáneas incluyen pilas, asignador y memoria retenida. Pueden omitir reservas transitorias como la del testigo si solo se miran los extremos. F−S igual a cero no prueba `no_alloc`. Los [picos del proceso](../bench/resultados.md) y la [verificación de reservas](validacion-implementacion.md#reservas-préstamos-y-espacio-auxiliar) mantienen su alcance propio.

## Regeneración y pruebas de rechazo

Partí de los cuatro originales de cada serie, en carpetas nuevas. El [verificador](../bench/fases/verify.py) regeneró idénticos los cuatro CSV derivados, `totals.json` y `SHA256SUMS` de cada una. También comprobé el archivo de sumas publicado. Por separado, sin importar el planificador ni el análisis del banco, reconstruí los datos desde los JSONL. Usé fracciones exactas. Para seis valores ordenados desde uno, calculé Q1 como `(3x₂ + x₃)/4`, la mediana como `(x₃ + x₄)/2` y Q3 como `(x₄ + 3x₅)/4`. Calculé la MAD sobre las distancias a la mediana y formé los pares dentro de cada ronda antes de resumir.

Coincidieron **37.800 campos por serie** en 252 muestras, 1.260 filas estadísticas, 36 grupos y 54 filas de pares. Verifiqué además ambos totales, los 27 contrastes conjuntos y las 228 cifras de las columnas dobles de las [tablas de C](../bench/fases/README.md) al redondeo publicado. Los registros de señales de C y D difieren en cada una de las 252 posiciones.

- Pasaron las ocho pruebas de instrumentos y las diez de análisis. Aparte, para `11,3,0,1,0`, fuera de la muestra, envié `NO` por separado en cada una de las siete barreras de cada motor. Los 21 intentos fallaron antes de escribir archivos, con estado 101 en Nexo y Rust y 2 en Go. Con los siete acuses correctos los tres dieron suma 1.184 en dos ciclos y volcados exactos de 4.205 y 4.333 bytes. No adelanté entrada. En esta revisión [la lectura de Nexo vacía la salida](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/rt/nx_std.h#L753-L756) al pedir datos, relevante para [Nexo#61](https://github.com/Hackerprod/Nexo/issues/61).
- Con dos registros previos simulé cinco fallos en el tercer intento. Probé la ausencia de reloj, un fallo de lectura de `smaps_rollup`, una señal distinta, dos señales juntas y un volcado de longitud correcta con bytes incorrectos. Se conservaron los dos registros, el intento parcial y el diagnóstico de serie incompleta. Se rechazó reutilizar cada directorio.
- Otros **230 ensayos de rechazo** pasaron en copias o en memoria. Fueron 166 cambios de campo, cuatro de secuencia, ocho de estado, 19 de entorno, cinco de ejecutables o C emitido, 20 de archivos de resultados, tres alteraciones de JSONL incluso actualizando la huella y cinco duplicaciones completas o parciales.
- Con `Random(8407)` contrasté 9.216 decisiones en las fronteras de la MAD, vacío, resolución, espera, escala, preparación, margen y signo. Probé las 20.736 combinaciones de cuatro grupos con cuatro, cinco o seis pares fuera de ±128, cada signo y control válido o inválido. Los demás pares se situaron en el borde opuesto. Solo 16 combinaciones reprodujeron cada signo. En copias de D verifiqué la propagación de `Swap` positivo en un descarte a ambas escalas de la ruta, un control de copia fallido a las seis rutas de ese motor y escala, una deriva de −88 KiB al margen combinado de 152 y CPU nula a sus avisos.

**Alcance de la revisión automática.** La huella publicada protege la serie de C frente a cambios locales. En una serie externa regenerada a partir de originales modificados, el comprobador de entorno admite una versión de NumPy distinta si no está vacía y no acredita por sí solo el modelo, los límites del equipo ni la procedencia del compilador. En pruebas aisladas la validación de registros también admitió un salto de UTC hacia el futuro y un avance de CPU de 100 s en F si se mantenía el orden de los contadores. Verifiqué manualmente estos extremos en las dos series reales. La diferencia entre avances de UTC y del reloj monotónico desde el inicio hasta cada lanzamiento fue inferior a 0,5 ms. La CPU acumulada hasta F nunca excedió la duración total del hijo. Estas limitaciones aconsejan revisar el entorno y los relojes al incorporar otra captura.

## Reproducción e integración

Desde la raíz del repositorio, en Bash con el [entorno de ejecución](../bench/fases/ejecucion.md) y `NEXO_REF` apuntando al repositorio de Nexo en la revisión indicada, usé estas órdenes. Los controles auxiliares de D se ejecutaron por separado en archivos temporales. Las huellas identifican esta ejecución. La duración y los valores de una nueva ejecución pueden variar.

```sh
set -eo pipefail
sha=9c0cbf214829c2d25bfdee320db54aee146e2fbc
d=$(mktemp -d)
mkdir "$d/src"
git archive "$sha" Nexo.Image Nexo.UI | tar -C "$d/src" -xf -
cd "$d/src/Nexo.Image"
export CARGO_HOME="$d/cargo" CARGO_TARGET_DIR="$d/target"
export GOCACHE="$d/go-build" GOPATH="$d/gopath"
unset GOGC GOMEMLIMIT
cargo fetch --locked --manifest-path bench/rust/Cargo.toml
python -B bench/fases/design.py > "$d/plan.csv"
sha256sum "$d/plan.csv"
python -B bench/fases/instrument.py "$d/bin" "$NEXO_REF"
python -B bench/fases/test_instruments.py
python -B bench/fases/test_instruments.py "$d/bin" 2 0
python -B bench/fases/run.py "$d/bin" "$d/serie" --cpu 2 --coordinador 0
python -B bench/fases/test_analysis.py
python -B bench/fases/verify.py
python -B bench/fases/verify.py "$d/serie" --generar --bin "$d/bin"
python -B bench/fases/verify.py "$d/serie"
python -B bench/fases/verify.py --comparar "$d/serie" > "$d/contrastes.csv"
(cd bench/fases/results && sha256sum -c SHA256SUMS)
(cd "$d/serie" && sha256sum -c SHA256SUMS)
gzip -dc "$d/serie/records.jsonl.gz" | sha256sum
sha256sum "$d/serie/SHA256SUMS" "$d/contrastes.csv"
```

| Evidencia de D | SHA-256 |
|---|---|
| JSONL sin comprimir | `0ede990081afec4b4d209219ccf201d0da942afe23c81a780a2e622688b2eb58` |
| `serie/SHA256SUMS` | `097da2114fc859059ab5c76d894d234cf332dbb54f12d889a3cc251d6693976f` |
| `contrastes.csv`, C seguida de D | `60ba0e6cbeb9268194052386fbe672b466e57cc688afffee8c7c1208d421efcd` |

Comparé las extracciones limpias con `be45649578b96fcedae3594b1aa44a4e2fce4b0f`. Solo cambian `bench/fases/`, su enlace en `bench/README.md` y los informes `docs/validacion-implementacion.md` y `docs/validacion-propuesta-medicion.md`. El producto, las pruebas, UI, el banco principal y sus resultados son idénticos.

Pasaron `nexo check`, el formato de 32 archivos, las 36 pruebas, dos ejemplos documentales, los seis bloqueos y [la verificación funcional](../tests/verify.py), incluidos los ensayos de límites y espacio y los cuatro consumidores en intérprete y binario. El informe de costes conserva 70 cuerpos de producción con `never` y `verified`. Pasaron las nueve pruebas del protocolo original, las huellas de sus 34 archivos y [la auditoría](../bench/audit.py), incluidas aplicaciones y diagnósticos. Reutilicé copias de las capturas originales de D verificadas por sus huellas. La regeneración de los informes breve y completo con `bench/report.py --fuentes` reprodujo sus 23 archivos byte a byte. No fue necesario relanzar los 24.330 procesos del banco anterior.
