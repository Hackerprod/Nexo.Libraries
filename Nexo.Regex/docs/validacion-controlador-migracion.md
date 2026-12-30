# Revisión independiente del controlador de Nexo.Regex

**FAIL preliminar de D sobre `f44f98eeef68d656b2064f97ad7eafd0b1615e86`.** Queda pendiente aplicar el plazo de 90 s a la recepción de la línea completa y comprobar los topes internos de 90 y 300 s en el controlador y en la reconstrucción. No he iniciado la confirmación de rendimiento. Los ensayos de esta revisión son funcionales y sintéticos. El dictamen final sobre el producto queda pendiente.

El alcance lo fijan el [plan](propuesta-migracion.md), su [validación](validacion-propuesta-migracion.md), el [apéndice por bloques](propuesta-confirmacion-migracion.md), los [criterios de B](validacion-propuesta-confirmacion-migracion.md) y el [protocolo operativo](../bench/migration/BLOQUES.md). Conservé el [piloto de C](migracion-comparacion.md) en `7b45e655c8c08d5bc87573703f0b44e6fac97e21`, los históricos y los programas de producto. Los [controles de D](evidencia-migracion/validacion-controlador/f44f98e/) están separados, con sus [huellas](evidencia-migracion/validacion-controlador/f44f98e/huellas.sha256).

## Fallos que impiden abrir la primera ventana

### Una respuesta incompleta bloquea el controlador

El [reproductor](evidencia-migracion/validacion-controlador/f44f98e/plazo.py) pasa por `block_run.segment` y el adaptador real de [block_run.py](../bench/migration/block_run.py). Sustituye únicamente la orden del programa por dos trabajadores Python. Cada uno emite `READY`. El primero que recibe una petición escribe `140000000 1` sin salto de línea, vacía el búfer y espera otra orden.

El [lector heredado](../bench/runner.py#L126-L133) espera hasta 90 s con `select`. Al recibir el primer fragmento entra en `readline()` sin otro límite. La lectura seguía pendiente cuando intervino a los 94 s el vigilante externo de la prueba. En el [registro](evidencia-migracion/validacion-controlador/f44f98e/plazo.json) el fallo de calibración aparece como `Watchdog`. Se cerraron los dos procesos, el cursor quedó en cero y se conservó un fracaso. El fragmento recibido no aparece en la traza. Sin esa intervención externa, el controlador podría esperar indefinidamente.

**Corrección requerida.** En el adaptador de confirmación, mantener un plazo monotónico único hasta completar cada línea, incluida la de preparación. Los fragmentos sucesivos no reinician el plazo. Evitar también una lectura indefinida de diagnósticos al terminar inesperadamente la salida. Al vencer, cerrar el grupo de procesos, conservar las respuestas obtenidas, identificar la fase y el fragmento pendiente y registrar el agotamiento sin adelantar el cursor. El cambio debe respetar las huellas del banco histórico y del piloto.

### Duraciones internas incompatibles con el plazo

En el [simulador de D](evidencia-migracion/validacion-controlador/f44f98e/simulador.py) inyecté una respuesta con 90 000 000 001 ns internos en calibración, calentamiento, medida y operación de RSS, por separado. Para LangArena inyecté 300 000 000 001 ns internos y recalculé sus tasas. Los relojes simulados cubrieron el tiempo declarado en cada caso. [Las cinco series se aceptaron](evidencia-migracion/validacion-controlador/f44f98e/simulador.json). También [alteré solo las trazas](evidencia-migracion/validacion-controlador/f44f98e/techos.py) de cinco series válidas en memoria, manteniendo coherentes calibración, controles, orden y relojes, para probar el verificador con independencia del adaptador. [Replay aceptó las cinco](evidencia-migracion/validacion-controlador/f44f98e/techos.json).

El lanzador real de LangArena ya usa `communicate(timeout=300)` y el de almacenamiento `timeout=90`. Este segundo hallazgo afecta a la validación de las **duraciones internas declaradas**. No hubo un programa real de LangArena de más de 300 s. En las muestras del piloto, incluidos los descartes, el mayor lote interno fue de 1 135 367 055 ns y el máximo interno de LangArena fue de 25 845 548 423 ns.

**Corrección requerida.** Exigir al [controlador](../bench/migration/block_run.py) y al [verificador](../bench/migration/block_trace.py) que rechacen un tiempo interno superior al tope aplicable. Mantener separados los controles de archivos y contenido posteriores al reloj. Probar cada fase, el tope y un nanosegundo más, el agotamiento sobre una línea incompleta y la recuperación con traza íntegra. Volver a verificar el corte corregido y las huellas del instrumental antes de autorizar cualquier medición.

## Reconstrucción del piloto y del calendario

El [programa independiente](evidencia-migracion/validacion-controlador/f44f98e/piloto.py) usa la biblioteca estándar de Python, sin importar el analizador de C. Comprobé los 88 archivos del piloto, los tres del manifiesto adicional y las fuentes originales. Reconstruí desde los registros 150 series del piloto y 68 perfiles de memoria. Conté 985 lotes de calibración, 950 calentamientos y 4 750 lotes útiles. Los 111 intentos cortos descartados conservan 672 calentamientos y 744 lotes de medida. Verifiqué también los 80 procesos de LangArena y los 2 720 de RSS independiente, los diez controles de sujeto y las referencias nativas.

Coincidieron los 360 juegos de cocientes, sus fracciones exactas, medianas y desviaciones absolutas medianas, puestos de signos, empates y desgloses por turno. Recalculé los signos de los 1 392 escenarios comparando cuadrados de razones con el producto de las dos centrales. La tolerancia se reserva al modelo centrado. Para el dimensionamiento calculé la distribución marginal de signos estrictos en los dos modelos de planificación y los primeros tamaños que alcanzan el 80 % y el 82 %. En LangArena mantuve el tamaño común de tiempo y RSS.

Para cada partición agrupable, multipliqué los polinomios de los cinco inicios circulares por bloque en una base entera sin acarreo. Coincidieron las 622 comprobaciones de fase, incluidas las 344 de objetivos seleccionados y 154 de nulo. La [reconstrucción](evidencia-migracion/validacion-controlador/f44f98e/piloto.json) dio potencia mínima 0,822656, extremo inferior mínimo de Wilson 0,813494 y nulo bilateral máximo 0,048978. El calendario de 136 líneas tiene SHA‑256 `81a2983a28e287b1ebea4a3d2c70a183940c36eaf3deecc476dd90c6239313cd`. Los [controles publicados por C, ejecutados de nuevo en D](evidencia-migracion/validacion-controlador/f44f98e/controles.txt), reprodujeron el manifiesto y rechazaron las once alteraciones de V2.

| Clase | Series | Parejas previstas |
|---|---:|---:|
| Operaciones y primitivas | 136 | 20 716 |
| LangArena con RSS | 4 | 316 |
| RSS independiente | 136 | 4 298 |
| Almacenamiento | 68 | 1 034 |
| Total | 344 | 26 364 |

En operaciones y primitivas hay 59 series de capacidad uno, nueve de dos y 68 de cuatro. Suman 11 365 pares de procesos de medida y 22 730 parejas de calentamiento. Los catorce tiempos indeterminados del piloto conservan su alcance diagnóstico.

### Pausas, fallos y dependencia

- Completé las 344 series en los 26 tramos **con trabajadores simulados**, incluidos 34 298 arranques lógicos y la derivación de 348 comparaciones. En una segunda prueba, el archivo `STOP` apareció durante una serie. La reanudación preservó los turnos y controles de la ejecución continua. Las inyecciones de 99 999 999 ns en ambos calentamientos y al final dieron 18 reinicios completos entre las dos fases y las tres capacidades. Se admitieron exactamente 100 000 000 ns. Quedaron registrados ocho fracasos, incluidos los nueve intentos cortos consecutivos. Se rechazaron 24 pérdidas de evidencia de fallo y 31 alteraciones adicionales de registros y controles.
- En una copia aislada, [comprobé](evidencia-migracion/validacion-controlador/f44f98e/identidad.py) el bloqueo exclusivo, dos lecturas completas del entorno y el rechazo de 27 diferencias de identidad contra una lectura conservada. Alteré también una fila del archivo de controles. [Las 28 diferencias quedaron registradas](evidencia-migracion/validacion-controlador/f44f98e/identidad.json) y el directorio quedó bloqueado para la reanudación. No se abrió una serie real. La preparación formal deberá conservar la máscara del piloto y usar la CPU 3 con autorización.
- Contrasté el [análisis por procesos](evidencia-migracion/validacion-controlador/f44f98e/diagnostico.py) con otro cálculo de medianas, percentiles 410 y 15 975, signos, posiciones y cinco autocorrelaciones. Usé 16 384 réplicas con semilla 20261231 para cada uno de los doce casos. Los [seis con dependencia inducida](evidencia-migracion/validacion-controlador/f44f98e/diagnostico.json) activaron el diagnóstico de retardo y los otros seis no. Comprobé los umbrales 1 y 1,05 con perturbaciones de 10⁻²², la varianza cero y los empates.
- Si todas las parejas de cada bloque compartieran un signo equiprobable, el error bilateral superaría el 5 % en las 77 series agrupadas. En el recorrido sintético, con cocientes constantes, el diagnóstico incompleto generó 77 suplementos. La lista real solo se puede derivar después de sellar D. Estos controles no demuestran independencia entre observaciones reales.

## Producto, precisión y almacenamiento

En [mis extracciones](evidencia-migracion/validacion-controlador/f44f98e/funcional.json) de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`, árbol `062e14463a1a2f614f000d8031d3a6fb7f1a790c`, comprobé los 81 archivos por variante con ambos compiladores. Solo cambia `Optimize` en `engine.n` para la general. Los 107 insumos suman 162 706 154 bytes. Las huellas de b87b8031 y 07ac8865 coinciden con [las del corte](migracion-comparacion.md). La verificación histórica desde la extracción original conservó las 12 y 36 series de LangArena, 197 controles, 1 024 series de operaciones, 394 filas de visitas y 56 series de primitivas.

- Las cuatro combinaciones pasaron las 21 pruebas. Ambos compiladores superaron formato, cinco ejemplos, consumidor interpretado y compilado, lock y seis negativos de privacidad, efectos, versión y huella. Coincidieron los contratos de la API y las 98 entradas de costes. Los ocho símbolos de confianza se mantienen. Aparte de posiciones cambian la firma privada de `text_find_byte` y las explicaciones de `text_slice` y `text_append`.
- Coincidieron las seis huellas de lotes, los 12 525 casos con 2 085 rechazos, 114 regresiones, diez controles de dialecto, cuatro límites externos y 42 432 parejas de prefijos. Pasaron 272 140 parejas complementarias por variante y compilador, 1 306 501 fronteras, 653 205 posiciones interiores, todos los escalares válidos, los doce límites y los 50 umbrales de trabajo por ruta.
- Mi [oráculo adicional](evidencia-migracion/validacion-controlador/f44f98e/oraculo.py) convierte posiciones de Python a bytes UTF‑8, implementa la supresión de vacíos contiguos y conserva el contexto completo. Adapta el final absoluto y `\B` en vacío al contrato de Nexo. Comparé en las cuatro combinaciones 15 912 casos de 39 patrones, incluidas [capturas y sustituciones](evidencia-migracion/validacion-controlador/f44f98e/oraculo.json) y [61 386 inicios válidos](evidencia-migracion/validacion-controlador/f44f98e/oraculo-posiciones.json). No hubo discrepancias.
- Las 197 operaciones por ruta y LangArena funcional pasaron. Por compilador, las 394 filas de visitas coinciden con las históricas, incluidas 53 495 486 búsquedas sin reservas interiores y 22 agotamientos exactos. Pasaron los 44 controles lineales y los dos agotamientos cuadráticos en 100 000 unidades y posición 681. Se mantienen los 264 y 17 695 840 bytes de espacio lógico. En cada combinación se detectaron 1, 513 y 25 reservas inyectadas. El [adaptador](evidencia-migracion/validacion-controlador/f44f98e/disposicion.json) también rechazó cinco cambios de campos, tres entre campos del mismo tipo, y dos alteraciones internas del reloj.
- Las 68 filas de peticiones, picos y capacidad retenida por compilador dieron SHA‑256 `c403c264bac079269ab243d1d9feabcc59dafd55a1942c5b788a671c00c84752`. Diez nombres de 24 bytes conservan 20 972 140 bytes de capacidad con padres independientes. Las devoluciones de texto sin cambio retienen 20 971 520. Las expansiones de 64 MiB conservaron contenido y picos de peticiones. Las comparaciones de RSS pendientes requieren procesos nuevos.

### Una diferencia en las huellas de ejecutables

Solo `new/bin/index` difiere en los índices de binarios y almacenamiento frente a C. La fuente `index.n` coincide. La orden original usa una ruta absoluta. El ELF de D la guarda en `.rodata`, comportamiento relacionado con [Nexo #64](https://github.com/Hackerprod/Nexo/issues/64) y con [la opción documentada en 07ac8865](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md#L40-L42).

En [dos compilaciones de D](evidencia-migracion/validacion-controlador/f44f98e/primitivas.json) con rutas de igual longitud, `.text` coincide y el ELF completo coincide al excluir únicamente la ruta y `.note.gnu.build-id`. En [otras dos rutas de distinta longitud](evidencia-migracion/validacion-controlador/f44f98e/rutas.json), `--map-path CARPETA=verificacion` dio en ambos casos el mismo ELF, SHA‑256 `87664aaade56f7b1b05a6d4bef3fee1e80376ffe0433de540d74851f5f6c8d04`. Pasaron los 24 controles de bucle, `IndexOfByte` y `memchr` y los doce de las dos compilaciones con ruta sustituida. La opción se aplicó solo al diagnóstico. Se conservan los binarios y opciones originales de campaña. La explicación es compatible con la diferencia observada frente a C. No se cotejó byte por byte el ELF privado de C.

## Reproducción sin medir

Desde la raíz del paquete, con Python 3.12.14, NumPy 2.3.5, GCC y G++ 14.2.0, GNU readelf 2.44, RE2 11.0.0 y PCRE2 10.46 con JIT. Preparar `W` y ambas extracciones según [el banco](../bench/migration/README.md#preparación), incluida la opción `--history`, y ejecutar [los complementos y almacenamiento](../bench/migration/CONTROLES.md#reproducción-funcional). Conservar las aserciones habilitadas. Las órdenes siguientes solo necesitan los archivos locales de esa preparación.

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
T=bench/migration
C=docs/evidencia-migracion/compiladores
P=docs/evidencia-migracion/controlador-confirmacion
D=docs/evidencia-migracion/validacion-controlador/f44f98e
(cd "$D" && sha256sum --check huellas.sha256)
python3 -B "$T/power.py"
python3 -B "$T/check_design.py" --simulate
python3 -B "$T/check_blocks.py" --calendar "$C" "$P"
python3 -B "$T/block_plan.py" "$C" "$P"
python3 -B "$D/piloto.py"
python3 -B "$D/funcional.py" "$W"
python3 -B "$D/disposicion.py" "$W"
python3 -B "$D/oraculo.py" "$W"
python3 -B "$D/oraculo.py" "$W" --offsets
python3 -B "$D/primitivas.py" "$W"
python3 -B "$D/rutas.py" "$W"
python3 -B "$D/diagnostico.py"
python3 -B "$D/identidad.py" "$W"
```

Ejecutar estas tres órdenes **por separado**. Sobre el corte revisado, cada una publica el resultado en JSON y termina con código 1 por los fallos descritos. La primera necesita unos 94 s. La segunda recorre el calendario completo con relojes y procesos simulados. La tercera aísla el verificador.

```sh
python3 -B "$D/plazo.py"
python3 -B "$D/simulador.py" "$W/data" --all
python3 -B "$D/techos.py" "$W/data"
```

No identifiqué una carencia nueva del lenguaje. La recepción y la verificación de plazos corresponden al instrumental Python de confirmación. Se requiere otra revisión de D sobre el SHA corregido antes de reservar la primera ventana.

## Revalidación de D tras la corrección de plazos

**PASS preliminar del controlador y del verificador de trazas en `f467172dcfa817e6ab6cdc25b5288e360a6b8333`.** Los dos defectos del primer dictamen quedaron corregidos. El instrumento permite iniciar la primera ventana cuando se autorice. Al emitir este dictamen, el registro de confirmación tiene cero ventanas, cero intentos y cero series medidas. La migración sigue pendiente de la réplica completa, los controles posteriores y la revisión final. El FAIL anterior se conserva íntegro y corresponde a `f44f98e`.

### Recepción, plazos y recuperación

Repetí los tres reproductores del FAIL con el código corregido. [El lote de calibración sin terminar](evidencia-migracion/validacion-controlador/f467172/plazo.json) produjo `TimeoutError` a los 90,19 s de pared, incluida la apertura y el cierre. Quedó guardado `140000000 1`, sin intervención del vigilante de 94 s. El cursor siguió en cero, con un fallo y ningún trabajador abierto. En el [ensayo de preparación de C repetido en D](evidencia-migracion/validacion-controlador/f467172/controles.json), los tres fragmentos de `READY` dejaron `READ` al vencer el plazo. La espera total fue de 90,06 s. El cierre prematuro de la salida con el diagnóstico aún abierto dio `EOFError` en 0,036 s.

- En [mi prueba de frontera](evidencia-migracion/validacion-controlador/f467172/frontera.py) el envío consume siete segundos simulados. Introduje un aviso de lectura sin datos y tres fragmentos. Las [esperas permitidas](evidencia-migracion/validacion-controlador/f467172/frontera.json) bajaron a 83, 72, 55 y 26 s. El último byte se admitió a 89 999 999 999 y 90 000 000 000 ns. Un nanosegundo más produjo rechazo.
- En [una misma serie de prueba](evidencia-migracion/validacion-controlador/f467172/recepcion.py) con procesos Python provoqué un calentamiento de 99 999 999 ns. Tras descartar el intento, el lado corto pasó de una repetición a dos. En la siguiente ronda útil el primer lado terminó. El segundo envió tres fragmentos a intervalos de 32 s. El controlador agotó el plazo de esa línea a los 90,026 s, conservó `100000000 2 7 9` y la respuesta del otro lado. El registro distingue calibración, intento corto y fallo.
- Añadí sobre el mismo cursor una preparación incorrecta del segundo proceso, un fin de salida a mitad de respuesta con el diagnóstico abierto, un byte inválido y dos respuestas en una misma lectura. Los [cinco fallos](evidencia-migracion/validacion-controlador/f467172/recepcion.json) permanecieron intactos hasta el final. Solo tras recalibrar y completar las 20 parejas de calentamiento y diez útiles avanzó el cursor a uno. El registro rechazó la eliminación conjunta de los cinco archivos de error y su índice. La reconstrucción rechazó tres alteraciones de las repeticiones y el tiempo de recepción.
- Los topes internos de 90 s para calibración, calentamiento, medida y RSS y de 300 s para LangArena admiten el valor exacto. [La ejecución simulada](evidencia-migracion/validacion-controlador/f467172/simulador.json) y [la alteración directa de trazas válidas](evidencia-migracion/validacion-controlador/f467172/techos.json) dieron cero excesos admitidos en las cinco etapas, con relojes exteriores suficientes para el tiempo declarado.

### Orden y estado inicial de la réplica

El [manifiesto actualizado](evidencia-migracion/controlador-confirmacion-plazos/manifest.json) cambia únicamente las huellas de `block_run.py`, `block_trace.py`, `check_blocks.py` y `check_deadlines.py` respecto del inicial. El calendario y las fases son idénticos byte por byte. [La reconstrucción independiente](evidencia-migracion/validacion-controlador/f467172/piloto.json) reproduce los resultados del primer dictamen. Se mantienen el piloto, las extracciones, los controles de producto y los diagnósticos de dependencia ya verificados. Repetí el recorrido simulado de 344 series y 26 tramos, con 34 298 procesos lógicos. Se conservaron la equivalencia entre pausa y continuidad, los ocho fracasos, los 18 reinicios completos y el rechazo de 24 pérdidas y 31 alteraciones. La [prueba aislada de identidad](evidencia-migracion/validacion-controlador/f467172/identidad.json) volvió a detectar y registrar las 28 diferencias sin iniciar series.

Preparé una sola vez el directorio privado de confirmación con las extracciones propias de D. El [control de procedencia](evidencia-migracion/validacion-controlador/f467172/preparacion.py) volvió a leer el entorno, controles, entradas, ejecutables, manifiesto y cadena vacía. La [identidad inicial](evidencia-migracion/validacion-controlador/f467172/preparacion.json) conserva la máscara de CPU 0–4 y la CPU 3 para las mediciones. Se mantiene la única diferencia conocida frente a C en `new/bin/index`, explicada arriba. Dentro de D todas las huellas coinciden con la preparación. El índice del plan tiene SHA‑256 `206742fe72c16f70c285204b0589618f2a25be01f30f0df2a80943d870e5b50a`.

El tramo 0 contiene únicamente `nexo/arena.log` con 210 parejas y RSS de sus 420 procesos. Su coste previsto es 2 493,05 s. Una ventana de 45 a 50 minutos permitiría incluir las verificaciones del tramo. Si se prolonga, la pausa se hará al terminar la serie completa conforme al [protocolo de pausas](../bench/migration/BLOQUES.md#integridad-y-pausa).

### Reproducción de esta revisión

Usar el entorno anterior, una preparación funcional propia en `W` y el [índice de huellas de D](evidencia-migracion/validacion-controlador/f467172/huellas.sha256). [El lanzador](evidencia-migracion/validacion-controlador/f467172/repetir.py) cambia solo la ruta del manifiesto usada por los controles originales. Las tres esperas con trabajadores Python duran alrededor de 90 s cada una. En una reproducción nueva, ejecutar `prepare` una sola vez, con la máscara disponible del piloto y un destino inexistente. Las órdenes terminan antes de la primera ventana.

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
T=bench/migration
C=docs/evidencia-migracion/compiladores
P=docs/evidencia-migracion/controlador-confirmacion-plazos
V=docs/evidencia-migracion/validacion-controlador
F="$V/f467172"
(cd "$V/f44f98e" && sha256sum --check huellas.sha256)
(cd "$F" && sha256sum --check huellas.sha256)
python3 -B "$V/f44f98e/plazo.py"
python3 -B "$F/repetir.py" techos "$W/data"
python3 -B "$F/repetir.py" simulador "$W/data" --all
python3 -B "$F/repetir.py" piloto
python3 -B "$F/repetir.py" identidad "$W"
python3 -B "$F/frontera.py"
python3 -B "$F/recepcion.py"
python3 -B "$T/check_deadlines.py"
python3 -B "$T/check_deadlines.py" --ready
python3 -B "$T/check_blocks.py" --calendar "$C" "$P"
test ! -e "$W/confirmation"
python3 -B "$T/blockctl.py" prepare "$C" "$P" "$W" "$W/confirmation"
python3 -B "$T/blockctl.py" status "$W/confirmation"
python3 -B "$F/preparacion.py" "$W"
```
