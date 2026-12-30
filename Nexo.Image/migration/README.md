# Comparación de Image 0.3.0 con dos revisiones de Nexo

Este instrumental aplica los apartados 1, 4–8 de la [propuesta](../docs/propuesta-migracion.md) y las precisiones del [dictamen técnico](../docs/validacion-propuesta-migracion.md). El primer contraste conserva los 613 archivos de Image, UI y Compression en `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d`. Compression permanece en 0.1.0. Los ensayos se escriben fuera del árbol exportado. Los bancos y dictámenes de 0.1, 0.2 y 0.3 se verifican en su revisión de publicación.

## Preparación de los dos lados

Usar Linux x86-64 con `/proc`, `smaps_rollup`, grupo de control v2, `prlimit`, `strace`, Bash, Python 3.12.14 sin `-O`, las [versiones de Python](../tests/requirements.txt), GCC 14.2.0, herramientas de GNU, Rust 1.99.1, Cargo y Go 1.27.5. Instalar en entornos de trabajo propios los módulos fijados por [almacenamiento](../bench/rust/Cargo.lock), [interoperabilidad en Rust](../codecs/bench/rust/Cargo.lock) y [Go](../codecs/tests/external/go/go.mod). La cabecera externa [qoi.h](https://github.com/phoboslab/qoi/blob/ffb2d2cb74a1de60819b21b939f7209aa53e91c1/qoi.h) y la [foto de prueba](../codecs/tests/io/README.md) se suministran por ruta. No se redistribuyen.

Desde `Nexo.Image`, definir un temporal nuevo `W`, las rutas absolutas `OLD_BIN` y `NEW_BIN` de los ejecutables y `OLD_REF` y `NEW_REF` de los repositorios limpios de Nexo. Los [SHA-256 de referencia](origin.py) identifican las construcciones de este contraste. Aunque ambas versiones se anuncien como 0.9.0, una construcción distinta necesita declarar su identidad y producir evidencia propia. Conservar el mismo entorno de Rust, Python y Go al cambiar de lado.

```bash
W=$(mktemp -d)
old=bc58b9b20bae1bdea09893579591d61b54f5f867
new=07ac8865adada732f82f264d90a5fce9d33709a0
left()  { NEXO_REF="$OLD_REF" PATH="$(dirname "$OLD_BIN"):$PATH" "$@" ; }
right() { NEXO_REF="$NEW_REF" PATH="$(dirname "$NEW_BIN"):$PATH" "$@" ; }
left  python -B migration/origin.py "$W/L" "$old"
right python -B migration/origin.py "$W/R" "$new"
```

[origin.py](origin.py) lee los objetos de Git, coteja las rutas con sus huellas antes y después y comprueba la herramienta y sus árboles de estándar y runtime. Conserva en cada temporal la ruta resuelta y la lista de construcciones. Al publicar se sustituyen las raíces locales. Preparar en cada lado `$W/L` y `$W/R` una copia privada de las cachés en `cargo_home` y `gopath` con los bloqueos anteriores. El controlador activa esas carpetas, `tmpdir`, `cargo_target_dir`, `gocache` y `xdg_cache_home`, un trabajador por herramienta y Cargo sin red.

## Informes y ensayos funcionales

```bash
left  python -B migration/reports.py "$W/L" reports
right python -B migration/reports.py "$W/R" reports
python -B migration/diff.py "$W/L" "$W/R"
for side in L R; do
    run=left
    if [ "$side" = R ]; then run=right; fi
    "$run" python -B migration/probes.py "$W/$side" --target "$NEW_REF"
    for part in core gate cross corpus external io space publication; do
        "$run" python -B migration/suite.py "$W/$side" "$part" \
            --cpu "$CPU" --header "$QOI_H" --photo "$PHOTO"
    done
    "$run" python -B migration/reports.py "$W/$side" clients
done
left python -B migration/suite.py "$W/L" history
```

- [reports.py](reports.py) conserva las respuestas de los 17 proyectos. Comprueba las 15 resoluciones, vuelve a generar cada bloqueo dos veces en copia, rechaza una versión incorrecta y ejercita el consumidor del núcleo aislado. El cliente de interoperabilidad recibe un BMP de 3 × 2 y debe reproducir los 24 bytes RGBA.
- [diff.py](diff.py) comprueba las referencias históricas y contrasta los cambios por función, sin perder multiplicidad ni orden en las rutas de asignación. Sólo omite localización y texto de los diagnósticos. La opción `--output` sirve para proponer una referencia a revisión. En una réplica se coteja con la ya publicada.
- [suite.py](suite.py) conserva el rechazo del verificador original cuando éste exige la revisión anterior. El puente de verificación para 07ac8865 mantiene las firmas, las cuotas y los oráculos de contenido. Comprueba los símbolos y costes concretos de la nueva estándar. [probes.py](probes.py) toma los mismos programas oficiales de 07ac8865 en ambos lados, además de probar campos con orden de bytes explícito, márgenes de error y promesas de efectos.
- [transport.py](transport.py) comprueba los contratos observables de archivo, FIFO y consola. La simulación de cierre se filtra por archivo. El segundo cierre del temporal puede pertenecer a un lector abierto más tarde. El control de cinco descriptores usa un BMP de altura negativa compatible con QOI. Se verifica el resultado y la conservación del destino anterior. `strace` queda fuera de los límites del hijo.

- [rename.py](rename.py) conserva por separado el fallo de [Nexo #88](https://github.com/Hackerprod/Nexo/issues/88) en el programa mínimo y en el ejemplo completo. Tras la fase `io`, la fase `publication` comprueba que el diagnóstico sale con estado 1 en las dos revisiones históricas. No sustituye al control de `fs.Size` ni al de error de la llamada `rename`. Su salida incluye los bytes de archivos desechables antes y después. El fallo de la biblioteca estándar queda abierto en este contraste.

## Preparar el banco

```bash
for side in L R; do
    run=left
    if [ "$side" = R ]; then run=right; fi
    "$run" python -B migration/instrument.py "$W/$side" --header "$QOI_H"
    "$run" python -B migration/controls.py "$W/$side"
done
```

[instrument.py](instrument.py) emplea el mismo cambio de fuente en ambas copias. El protocolo de formatos ya tiene lectura de CPU y vaciado de consola. En almacenamiento y transformación se comprueba `console.Flush()` entre la señal y la lectura de GO. Las llamadas a `CpuTicks` rodean las dos lecturas de `Ticks`, sin sacar preparación ni trabajo de su fase. Se inspeccionan las funciones de lote en el C emitido y se conservan las huellas de los binarios, del C y del desensamblado.

[controls.py](controls.py) contrasta los bytes con los [modelos de almacenamiento](../bench/reference.py), [transformación](../bench/transform/model.py) y [formatos](../codecs/bench/inputs.py). Comprueba dimensiones, capacidades, centinelas, suma, las cuatro etapas de h, la inversión alterna de i y los bits F32 de t. En transformaciones con tolerancia externa conserva la predicción y los errores por canal. Siempre se exige igualdad entre los dos lados Nexo. Esta ejecución no forma parte de la serie.

| Identificador | Trabajo y unidad |
|---|---|
| A0…A5 | Subvista, copia solapada, expansión RGB, copia de dos superficies, primer uso y transferencia del [banco por fases](../bench/fases/design.py). |
| A6, A7, A8 | Expansión gris compacta, expansión YA con huecos y relleno RGBA. |
| T + letra | [Catorce transformaciones](../bench/transform/design.py). Una llamada por ciclo. |
| F + letra | [Doce rutas BMP y QOI](../codecs/bench/README.md). Una imagen por ciclo. |

En A0 y A5 un ciclo incluye 1.024 operaciones. Los demás trabajos de almacenamiento hacen dos. Las tasas usan el área y los bytes activos de [spec.py](../bench/spec.py), por lo que una operación de transferencia de propiedad no se presenta como copia de un ráster. En Tt los bytes se refieren al resultado F32. En los formatos se informa del ráster y del archivo por separado.

## Contraste funcional y lectura del código generado

[codepaths.py](codepaths.py) extrae del C y del desensamblado las llamadas, las lecturas de tablas y el inventario de instrucciones de las funciones inspeccionadas. Se ejecuta como parte de [functional.py](functional.py). Para reunir la evidencia propia se necesitan ambos lados ya construidos, los ensayos anteriores y el banco preparado. Para verificar una entrega existente sólo hace falta la segunda orden, con la ruta del archivo a comprobar. `QOI_H` y `PHOTO` deben estar exportadas al reunir la evidencia.

```bash
python -B migration/functional.py "$W/functional.json.gz" --save "$W/L" "$W/R"
python -B migration/functional.py migration/evidence/compiler.json.gz
```

El informe comprimido es un objeto JSON con las claves `L` y `R`. Cada lado contiene el manifiesto, herramientas, construcciones, fuentes identificadas, sondas, trazas, registros e informes completos. Los datos de cada entrega son propios, incluidos tiempos de comprobación, identificadores de proceso y temporales. Se cotejan los resultados deterministas y las clases de error especificadas.

## Calendario y medición

Solicitar una ventana de CPU sin compilaciones ni otros bancos para los pilotos y otra para la serie. Fijar `CPU` para los hijos, otra CPU permitida `SUP` para el supervisor y el SHA completo publicado de los instrumentos en `BANK`. Usar la misma afinidad disponible y el mismo equipo en ambos pasos. Cada ejecutor conserva sus propias carpetas. Las órdenes siguientes corresponden a C.

```bash
python -B migration/bank.py "$W/L" "$W/R" "$W/run/pilot" \
    --contrast compiler --owner C --commit "$BANK" --cpu "$CPU" --coordinator "$SUP"
python -B migration/audit.py "$W/run" --pilot --publish "$W/pilots"
python -B migration/audit.py "$W/pilots" --pilot
```

Se publica el calendario de los pilotos en `migration/results/compiler/calendar.json` antes de la serie. Después fijar en `CAL` el SHA completo de esa publicación. [jobs.py](jobs.py) deriva los 35 lotes a partir del menor tiempo exterior positivo del par, conserva la paridad de Ti y reconstruye las 910 parejas en el orden aprobado. Una vez conocidas las longitudes se repite el control de contenido de n y 2n en ambos lados.

```bash
plan=migration/results/compiler/calendar.json
left  python -B migration/controls.py "$W/L" --calendar "$plan"
right python -B migration/controls.py "$W/R" --calendar "$plan"
python -B migration/bank.py "$W/L" "$W/R" "$W/run/series" \
    --contrast compiler --owner C --commit "$BANK" --cpu "$CPU" --coordinator "$SUP" \
    --calendar "$plan" --published "$CAL"
python -B migration/audit.py "$W/run" --publish "$W/results"
python -B migration/audit.py "$W/results"
```

D usa `--owner D` también en las auditorías individuales y aporta a `audit.py --publish` el `--calendar` de C. D ejecuta y guarda sus propios pilotos y reproduce n de C. En caso de fallo se conserva el intento en `status.json` y sólo `--resume` puede continuar en la primera posición pendiente con idénticos instrumentos, datos, binarios y entorno. No se repite la campaña por ruido.

El [supervisor](bank.py) usa un descriptor privado para el PID real y `wait4` en el lanzador. Vigila el plazo total de 10 s en A y 20 s en T y F. Guarda señales, acuses y relojes absolutos, afinidad, cambios de contexto, uso de CPU, limitación y presión de memoria. Si el sistema no expone PSI, conserva la ausencia y los contadores de reclamación y eventos del grupo de control. En E de la ronda cero retiene el acuse al menos 20 ms. No resta el tramo vacío al lote.

## Lectura independiente

[audit.py](audit.py) coteja el inventario de entrega y las huellas, reconstruye cada identificador y valida cada hijo con [sample.py](sample.py). Recalcula [el análisis](analysis.py) desde los registros brutos y lo compara con el archivo comprimido. Comprueba los controles negativos y conserva como inciertas las observaciones legítimas de duración nula, deriva o control de páginas fallido.

En cada diferencia el signo positivo indica mayor coste a la derecha. Los cocientes se calculan derecha sobre izquierda. Se conservan las medianas por orden, mitad y escala, los cuartiles inclusivos y la MAD absoluta y relativa. Cuando el denominador vale cero el cociente queda sin definir. Para doce pares se añade el intervalo entre la tercera y la décima diferencia ordenadas. Su cobertura binomial del 96,14 % presupone independencia y continuidad.

Para atribuir un efecto se requieren cinco de seis signos concordantes en cada mitad, escala y ejecutor, controles válidos y ningún cambio de signo entre los órdenes. La decisión de RAM suma los márgenes de los dos lados. La [propuesta](../docs/propuesta-migracion.md#decisión) explica los controles de ruido, los umbrales de investigación y la potencia limitada del criterio. Un signo cero identifica evidencia insuficiente.

## Comprobación de las cifras publicadas

Desde `Nexo.Image` se pueden reconstruir las [tablas del primer paso](../docs/comparacion-migracion.md) con el calendario y las muestras, sin ejecutar de nuevo los hijos.

```bash
python -B migration/tablas.py migration/results/compiler docs/comparacion-migracion.md --why
```

La comprobación señala cada activación de los criterios de investigación. El contenido entre los dos marcadores del documento debe coincidir con el texto deducido de los resultados brutos. Para preparar tablas nuevas se usa `--insert` en el documento de la nueva entrega. Los resultados históricos se conservan con sus cifras originales.
## Diagnóstico de vectorización sin cronometraje

El [mínimo de expansión](expansion.n.txt) corresponde a [Nexo #89](https://github.com/Hackerprod/Nexo/issues/89). [vector.py](vector.py) compila el mínimo con las mismas opciones del banco, sin opciones de CPU adicionales. Verifica los anchos 129 y 257 y sus márgenes. Para leer las decisiones de GCC recompila el C emitido en `diag` con `-fopt-info-vec-all`. El desensamblado analizado procede del ejecutable original del banco y del mínimo, con dos cargas `movdqu` de 16 bytes y cuatro escrituras `movups` para cada grupo de 16 píxeles de gris con alfa. La salida [vector.json.gz](vector.json.gz) incluye las instrucciones de ese bucle y el resumen de GCC por función.

Después de la preparación de ambas copias del banco, fuera de la ventana de tiempos y con `diag` todavía ausente en cada temporal, se puede reproducir la captura. La opción `--verify` coteja todos los registros con los publicados. Si la herramienta o la arquitectura son distintas, guardar el diagnóstico propio sin atribuirle esta identidad.

```bash
left  python -B migration/vector.py "$W/L" --prepare --verify
right python -B migration/vector.py "$W/R" --prepare --verify
```

Para inspeccionar el mínimo por separado, en otro temporal y con una de las revisiones de Nexo activada, usar las órdenes siguientes desde `Nexo.Image`.

```bash
dir=$(mktemp -d)
cp migration/expansion.n.txt "$dir/expansion.n"
(
    cd "$dir"
    nexo version --json
    nexo check expansion.n --json
    nexo run --no-hot expansion.n test
    nexo build --no-hot --stack 8 --map-path "$PWD=project" expansion.n -o app
    nexo build --no-hot --stack 8 --map-path "$PWD=project" --emit-c expansion.n -o app.c
    ./app test
    ./app
    objdump -d app > app.s
)
```
