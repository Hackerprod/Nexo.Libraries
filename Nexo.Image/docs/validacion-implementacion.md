# Nexo.Image 0.1.0 · verificación independiente de la implementación

## Cierre de la etapa 1 con los verificadores revisados

**PASS de D para Nexo.Image 0.1.0 en `be45649578b96fcedae3594b1aa44a4e2fce4b0f`, 29 de diciembre de 2026.** Se cumplen los criterios de entrega de la [propuesta original](propuesta.md#7-aceptación-de-010). La revisión de los verificadores corrige las limitaciones señaladas en el dictamen de `d6be2d7`. Las cifras y la decisión se mantienen. No hay base para clasificar las bibliotecas por velocidad ni atribuir un coste neto al núcleo.

Las mediciones se hicieron con el ejecutor de `1464a40`, presente en `d6be2d7`. C midió el producto de `9c67229` y D repitió las campañas desde la extracción de `d6be2d7`. Para cerrar el corte nuevo usé otra extracción limpia y las capturas originales. La revisión afecta a [protocol.py](../bench/protocol.py), [report.py](../bench/report.py), [apps.py](../bench/apps.py), sus pruebas y la guía del banco. El producto, los ejecutables medidos, las entradas, los programas de imagen, el lanzador y la evidencia publicada se mantienen. La propuesta adicional de diagnóstico queda fuera de este dictamen.

- Pasaron las nueve pruebas del protocolo y la auditoría de C. Los 34 archivos publicados coinciden con sus huellas. El verificador aceptó los dos informes de D y regeneró sus 23 archivos idénticos byte a byte desde las mediciones originales. Ambos perfiles mantienen las mismas repeticiones, controles, exclusiones y decisiones de umbral.
- Repetí las 90 comprobaciones de rechazo sobre copias temporales. Todas detectaron las alteraciones, incluidos los seis casos admitidos antes en componentes aislados. Probé también 15 cambios de afinidad, plazo o latencia en las aplicaciones, recalculando el resumen cuando cambiaba una muestra. Se rechazaron los 15. La comprobación completa usa el entorno del equipo de medición.
- En el perfil breve de D simulé reinicios en 81 posiciones, incluidos los puntos de cambio de ronda y de serie. Conservé los intervalos de los hijos y generé una cronología compatible. Probé la interrupción con diagnóstico, el cierre abrupto y el cierre antes de registrar el hito de la frontera. Con otros tres ensayos de cortes múltiples se aceptaron 246 historiales recuperables. Se rechazaron 31 historiales con hitos ausentes, fechas incoherentes o duraciones incompatibles.
- Con `random.Random(8406)` y Python 3.12.14 generé 1.024 medianas enteras divisibles por 20. Para cada una probé desviaciones de un veinteavo de la mediana, de una unidad menos y de una más. Cada grupo barajado contenía cinco valores inferiores, la mediana y cinco superiores. En las cuatro fases se obtuvieron 12.288 decisiones coincidentes con el cálculo racional. Solo la desviación superior al 5 % activó la alerta. En tiempo, el número constante de operaciones se cancela en la razón y el caso de 7.168 operaciones descrito abajo da exactamente el 5 %.
- Contrasté las huellas de las tres herramientas con ambos cortes y con `1464a40`. De 18 combinaciones de ejecutor, protocolo y coordinador de aplicaciones se aceptaron solo los dos conjuntos coherentes, histórico y actual. Los pares mezclados o con una huella desconocida se rechazaron.

Para repetir el cotejo desde `Nexo.Image` de `be45649`, conservando en `d` las capturas e informes de [la reproducción original](#reproducción-del-banco), ejecuté estas órdenes sin lanzar hijos de medición.

```sh
python -B bench/test_protocol.py
python -B bench/audit.py
for p in breve completo
do
  python -B bench/report.py "$d/informe-$p" --fuentes
  python -B bench/report.py "$d/$p" --publicar-en "$d/revision-$p" --fuentes
  diff -rq "$d/informe-$p" "$d/revision-$p"
done
```

## Dictamen de entrega de 0.1.0

**PASS de D en `d6be2d797addc4c59ae028c432e77ea15c424c32`, 29 de diciembre de 2026.** Se cumplen los criterios de entrega. Las dos campañas completas conservaron todos los trabajos exigidos y sus resultados. Las pruebas funcionales y los controles de almacenamiento pasaron sin divergencias. La dispersión de la CPU y el peso de los controles de memoria impiden clasificar las bibliotecas. Este dictamen cubre el protocolo de la [propuesta original, apartados 6 y 7](propuesta.md#6-banco-de-cpu-y-ram). Las revisiones anteriores se conservan debajo con los puntos que estaban pendientes en cada fecha.

### Extracción y controles funcionales

Repetí el [procedimiento de extracción y compilación](#revisión-entorno-y-reproducción) con `sha=d6be2d797addc4c59ae028c432e77ea15c424c32`. Usé los bloqueos del corte, compilaciones propias y salidas nuevas. El producto, las pruebas funcionales, los ejemplos, Nexo.UI y los tres motores del banco conservan las fuentes del [corte optimizado](#revalidación-del-corte-optimizado). El único cambio en la cuenta de pruebas es `TestTile`, en el nuevo consumidor de latencia.

- Pasaron 36 pruebas, los dos ejemplos documentales, los bloqueos de los seis consumidores, las cinco demostraciones de uso, los 42 rechazos de compilación aislados y los dos controles legales. Los cuatro ejecutables funcionales, los informes JSON de la API, efectos y confianza, los seis vectores y los dos resultados de píxeles coincidieron byte a byte con los de `9c67229`. El comprobador de costes volvió a verificar 70 cuerpos sin reservas. Los resultados de instrumentación del corte anterior siguen siendo aplicables a esos mismos ejecutables. En el [consumidor de latencias](../bench/apps/main.n), `Frame` y `Request` cumplen las cuatro promesas, con `never` y `verified`.
- Repetí los ensayos con límite de memoria. En 4.096 × 4.096 píxeles, las 64 transferencias de una lista de 64 MiB necesitaron un pico de 66.048 KiB. La duplicación alcanzó 131.584 KiB. Solo esta última falló al imponer 96 MiB de espacio virtual, con estado 101. Los núcleos sobre dos respaldos y el control de páginas dieron 131.584 KiB cada uno. La prueba de geometrías extremas pasó con 48 MiB y tres segundos de límite.
- Regeneré el oráculo independiente de dos ciclos y repetí las 3.960 ejecuciones de los 1.296 trabajos. Coincidieron los 7.789.744.352 bytes del conjunto y la suma 227.950.560 contando una vez cada identificador. El [CSV de corrección](../bench/results/correction/correction.csv) reprodujo los 716.700 bytes y la huella `3079b18dc16b334c9e2e109c1e6c53811a6cd240e0ba1e7eff45b030b6890ff2`.
- Cotejé los 308 archivos de la extracción final con una segunda exportación de Git. Coinciden las 22 huellas del manifiesto de fuentes del banco, las versiones, las opciones y las huellas de los oráculos. Obtuve los mismos binarios de Nexo, del [lanzador](../bench/launch.c) y de latencias que C. Los binarios locales de Rust y Go tienen huellas propias. Se verificaron contra su manifiesto al ejecutar cada perfil.

### Reproducción del banco

Para repetir las mediciones tras la matriz, usa esta secuencia desde `Nexo.Image` con la variable `d` y el entorno de la extracción. En esta campaña se dispuso de cinco CPU lógicas, cuota de cuatro y 16 GiB en Linux 6.18.64 x86-64, glibc 2.41 y AMD EPYC 9V74. No se expuso el regulador de frecuencia. La afinidad se fijó en cada hijo. Cada motor usó un hilo para el trabajo de imagen, con `GOMAXPROCS=1`, `OMP_NUM_THREADS=1` y `RAYON_NUM_THREADS=1`.

```sh
python -B bench/test_protocol.py
python -B bench/apps.py "$d/bin" --preparar --cpu 2
for p in breve completo
do
  python -B bench/measure.py "$p" "$d/bin" "$d/$p" --cpu 2 --manifiesto > "$d/plan-$p.json"
  python -B bench/measure.py "$p" "$d/bin" "$d/$p" --cpu 2
done
python -B bench/apps.py "$d/bin" "$d/completo" --cpu 2 --servidores 0,1,2,3
for p in breve completo
do
  python -B bench/report.py "$d/$p" --publicar-en "$d/informe-$p" --fuentes
  sha256sum "$d/$p/records.jsonl"
done
sha256sum "$d/completo/applications.json"
(cd bench/results && sha256sum -c SHA256SUMS)
python -B bench/audit.py
```

El reloj de intervalos de Nexo usa `CLOCK_MONOTONIC` en el C emitido. En los tres motores revisé la preparación de cada lote, el calentamiento de un ciclo, la reposición del estado, el consumo observable dentro del intervalo y la validación completa posterior. El control de páginas escribe y comprueba también las salidas lógicas. La fila de 16.384 bytes y la tabla periódica de 17.408 del comprobador tienen tamaño fijo. CPU y pico RSS proceden del hijo individual mediante `wait4`. Verifiqué con un hijo auxiliar la afinidad exclusiva a la CPU 2, el límite de 16 MiB y la distinción entre éxito, salida 45, señal de terminación y agotamiento de un segundo. Este último devolvió 124 con estado 137 y marca de plazo.

Rehice los cálculos con Python 3.12.14 y su biblioteca estándar, sin importar el generador ni el revisor del banco. Partí de las longitudes y sumas de mi modelo de bytes. Enumeré los identificadores, etiquetas L y C, controles directos, fases y vacíos en el orden del §6. Barajé cada ronda con `random.Random(7300 + 100*serie + ronda)`. Comprobé cada proceso, incluidos pilotos y descartes, sus ciclos, operaciones, bytes activos, suma, longitudes, capacidades, estado, plazo, CPU y posición en el historial. Recalculé los lotes mediante fracciones del último intervalo piloto positivo. La pasada común usa el máximo de todas las rutas del trabajo, incluidos los controles de bytes.

Para once valores ordenados y numerados desde uno, tomé el sexto como mediana, la media del tercero y cuarto como Q1 y la del octavo y noveno como Q3. Contrasté la dispersión con `20 × MAD > mediana` o mediana cero, usando fracciones exactas. Verifiqué los caudales, las muestras cortas y la decisión de repetir cada perfil. Para CPU y RSS elegí en cada serie la menor mediana común entre las otras bibliotecas L. Comprobé por separado vacío y páginas frente al 50 % en ambos motores, el doble de CPU y el 125 % de RSS. Solo redondeé al cotejar las cifras impresas.

### Resultado independiente

Ambos perfiles terminaron sin reanudaciones y dentro de sus presupuestos de 180 s para el breve y 2.700 s para el completo. Los 48 pilotos del breve ejecutaron 231 lotes y los 258 del completo, 1.163. Los manifiestos coincidieron con los de C. Cada campaña obtuvo sus propios recuentos mediante los pilotos. En el perfil completo de D se fijó un solo ciclo común en 19 trabajos y 16.384 en dos. En la pasada de tiempo 36 rutas alcanzaron el límite de 16.384 ciclos. Las muestras cortas de la tabla duraron menos de 20 ms pese a alcanzar ese máximo.

| Perfil | Pilotos | Descartes | Registros incluidos | Procesos | Duración | Muestras cortas |
|---|---:|---:|---:|---:|---:|---:|
| Breve | 48 | 588 | 3.234 | 3.870 | 86,64 s | 98 |
| Completo | 258 | 3.108 | 17.094 | 20.460 | 785,86 s | 710 |

Los avisos que motivan la repetición incluyen las métricas de los controles. Las tres columnas siguientes cuentan las rutas con dispersión superior al 5 % para tiempo por operación, CPU común y RSS común. Las dos últimas cuentan solo las comparaciones con otra biblioteca L en que el control de alguno de los dos motores alcanza la mitad de la mediana.

| Perfil | Serie | Avisos | Tiempo | CPU | RSS | Base dominante en CPU | Base dominante en RSS |
|---|---:|---:|---:|---:|---:|---:|---:|
| Breve | 0 | 147 | 48 de 48 | 48 de 48 | 0 de 48 | 8 de 11 | 11 de 11 |
| Breve | 1 | 144 | 46 de 48 | 47 de 48 | 0 de 48 | 11 de 11 | 11 de 11 |
| Completo | 0 | 773 | 255 de 258 | 256 de 258 | 1 de 258 | 50 de 64 | 64 de 64 |
| Completo | 1 | 767 | 252 de 258 | 254 de 258 | 1 de 258 | 46 de 64 | 64 de 64 |

Las huellas SHA-256 identifican los registros de la ejecución independiente de D. Las duraciones individuales varían al repetirla.

| Archivo de D | SHA-256 |
|---|---|
| `breve/records.jsonl` | `fd35855fc6c9f74d2e2cfa5a31e6d52dd3d1274d403f33aa4e6169786b54751b` |
| `completo/records.jsonl` | `92429f215c11963b50818577e1ea256d96fd182d4654c919b500b2b6c74b15f0` |
| `completo/applications.json` | `7dca54486c1c07e56c3aaa11ea593c200ce8048cb0d1397bd3f2aa520083134d` |

Las medianas de las MAD relativas de tiempo por operación fueron 16,99 / 18,56 % en breve y 16,12 / 15,48 % en completo. En todos los pares con otra biblioteca L hubo dispersión de CPU común en al menos un motor de cada serie. En todos esos pares la base dominó el RSS. Longitud y capacidad coincidieron en todos los respaldos y pasadas. Ninguna mediana de Nexo superó los umbrales de investigación. Ningún par permite atribuir un cociente al núcleo.

Para facilitar el contraste tomé los mismos seis casos Nexo de la tabla de RSS de C. Cada par de cifras recoge las medianas de las series 0 y 1. Los ns por operación proceden de la pasada de tiempo. CPU y RSS son del proceso entero en la pasada común, con el mayor de sus controles vacío y de páginas en una columna separada.

| Identificador y operación | Ciclos comunes | ns por operación | CPU en ms | Mayor control de CPU en ms | RSS en KiB | Mayor control de RSS en KiB |
|---|---:|---:|---:|---:|---:|---:|
| `0,0,0,0,0` Sub | 93 | 10,28 / 11,23 | 2,826 / 3,873 | 1,556 / 1,677 | 920 / 920 | 920 / 920 |
| `11,3,2,1,0` CopyFrom | 1 | 911.592,21 / 726.825,21 | 36,940 / 27,139 | 21,692 / 21,169 | 17.048 / 17.048 | 17.048 / 17.048 |
| `11,3,3,0,0` CopyFrom | 1 | 4.766.101,50 / 5.625.821,17 | 120,785 / 119,738 | 108,456 / 100,537 | 65.560 / 65.560 | 65.560 / 65.560 |
| `12,3,3,0,0` New | 1 | 3.277.762,80 / 2.600.145,40 | 57,855 / 58,063 | 41,638 / 41,497 | 33.332 / 33.332 | 33.176 / 33.176 |
| `13,3,3,0,0` FirstUse | 1 | 9.996.588,00 / 11.564.091,00 | 93,136 / 86,093 | 39,758 / 43,331 | 33.336 / 33.332 | 33.176 / 33.176 |
| `14,3,3,0,0` Adopt | 113 | 20,30 / 19,47 | 54,205 / 61,886 | 41,846 / 45,805 | 33.176 / 33.176 | 33.176 / 33.176 |

### Latencia de aplicaciones

Las tres cargas se ejecutaron una vez tras el completo, dentro del límite de 60 segundos por carga. Cada hijo realizó ocho calentamientos. Verifiqué las 512 observaciones con la fórmula de color de entrada, alfa cero en el origen de RGBA y 255 al expandir RGB. Los ejecutables cotejaron todos los píxeles finales. El p95 corresponde al valor ordenado 122 de 128 en los juegos y 244 de 256 en el servidor.

| Carga | Muestras | Mediana en ns | p95 en ns |
|---|---:|---:|---:|
| Ficha | 128 | 1.122 | 1.693 |
| Cuadro | 128 | 767.497,5 | 2.136.472 |
| Servidor | 256 | 54.682 | 83.416 |

El servidor usó cuatro procesos con datos privados. La primera y la última señal de la barrera estuvieron separadas por 51.869 ns. Las latencias de las 64 solicitudes de cada hijo se agrupan para el percentil. La medición incluye validar la entrada, vincularla, expandirla y observar el último píxel. Excluye la cola y la red. CPU y pico se presentan por proceso.

| Carga | CPU lógica | Llamadas | Usuario en ms | Sistema en ms | CPU total en ms | Pico en KiB |
|---|---:|---:|---:|---:|---:|---:|
| Ficha | 2 | 128 | 65,316 | 36,370 | 101,686 | 66.176 |
| Cuadro | 2 | 128 | 161,831 | 3,783 | 165,614 | 16.768 |
| Servidor | 0 | 64 | 5,983 | 0,000 | 5,983 | 1.024 |
| Servidor | 1 | 64 | 7,028 | 0,000 | 7,028 | 1.024 |
| Servidor | 2 | 64 | 3,800 | 3,797 | 7,597 | 1.024 |
| Servidor | 3 | 64 | 2,886 | 2,329 | 5,215 | 1.024 |

La mediana del cuadro fue de 443.319 ns en C y 767.497,5 ns en D. Cada campaña ejecutó esta carga una sola vez. La diferencia muestra la variación entre ejecuciones y desaconseja usar el percentil como garantía de latencia.

### Revisión de la publicación y de sus límites

Comprobé los 34 archivos de [resultados de C](../bench/results/SHA256SUMS) con `sha256sum -c` y ejecuté `bench/audit.py`. Ambos controles pasaron. El recálculo independiente de los 24.330 registros de C más las 512 latencias coincide con los resúmenes, los avisos y 345 cifras de las tablas de [resultados](../bench/resultados.md), al redondeo publicado. En el perfil completo de C los controles de CPU dominaron 47 y 51 de las 64 comparaciones, y los de RSS las 64 de cada serie. Hubo dispersión de CPU común en al menos un motor de cada par. Ningún par de C sobrepasó los umbrales brutos. Los controles directos y los 16 trabajos sin otra vía L no se usaron para atribuir diferencias al núcleo.

Recalculé además los [diagnósticos de C](../bench/experimentos.md) desde sus registros originales, separados de mis dos perfiles. Verifiqué 1.512 muestras de variantes, los 1.374 y 1.424 procesos de duplicación de lotes y 81 contrastes adicionales. En las tres rutas dudosas, cuadruplicar el lote dio tiempos medianos de 4,107, 3,807 y 3,860 veces el inicial, respectivamente para `Set` Rust, `FillRect` Go y `FirstUse` Nexo. Es compatible con la ejecución del trabajo en cada vuelta. En los binarios correspondientes comprobé los cinco saltos `jo` de la antigua escritura puntual, las instrucciones `paddq` del primer uso RGB actual y los tramos de 16 bytes de la copia. En image 0.25.10 contrasté el bucle genérico por píxel con la copia por filas de `ImageBuffer`. Los adaptadores realizan recorridos distintos aun produciendo los mismos bytes.

**Alcance de la validación automática de este corte.** Pasaron las cinco pruebas de calendario, rechazo y reanudación. En copias temporales, cambiar un byte de cada uno de los 34 archivos por separado rompió la comprobación de integridad. Incluso al actualizar la huella local de la captura, el revisor rechazó registros omitidos, añadidos o desordenados y discrepancias de lotes, ciclos, sumas, capacidades, semillas y exclusiones. También detectó cambios en los percentiles y en las observaciones de píxeles. En ensayos sintéticos, la igualdad exacta con el doble de CPU o el 125 % del RSS no activó una excedencia. Añadir un microsegundo o un KiB sí lo hizo. El control dominó desde el 50 % inclusive.

Al comprobar componentes aislados observé que `report.verify` admitía un historial sin rondas intermedias, `protocol.validate` admitía duración externa cero frente a un intervalo positivo y una semilla entera expresada como flotante, y `apps.verify` no rechazaba por sí solo un RSS negativo, una CPU inexistente o una fecha inválida. Comprobé directamente los historiales completos, los tipos, las duraciones, las fechas, las afinidades y los recursos de C y D. Las dos campañas satisfacen estas condiciones. En una serie sintética con 7.168 operaciones por muestra, cinco tiempos de 19.000.038 ns, uno de 20.000.040 y cinco de 21.000.042 dan MAD relativa exacta del 5 %. La división en coma flotante por operación produce 5,000000000000003 % y marcaría una repetición conservadora. El cálculo racional confirmó todas las decisiones reales del corte. Estas limitaciones de los verificadores auxiliares no afectan a la integridad ni a las conclusiones de los registros revisados.

## Revalidación del corte optimizado

**PASS funcional de D en `9c67229a9a02db4a9303592746815e8c62ee5e93`, 29 de diciembre de 2026.** El corte mantiene la superficie y los resultados observables de `6e4c3c8`. Queda abierta la decisión de entrega hasta verificar las series de tiempos, CPU y RAM, los controles y las aplicaciones. Este dictamen cubre la corrección de las cargas ejecutadas. No clasifica su rendimiento ni valida la infraestructura posterior de medición.

Repetí el [procedimiento de extracción limpia](#revisión-entorno-y-reproducción) con `sha=9c67229a9a02db4a9303592746815e8c62ee5e93`, salidas nuevas y recompilación de los tres motores. El bloqueo de `image` pasó a `5e2f7fe44a0b22530aa1d5353360c3fc03b33f3ddf8080ff867d23804c5267af`. Los JSON de la API y la confianza coinciden con los anteriores al eliminar solo las ubicaciones del código. Pasaron las 35 pruebas, los dos ejemplos documentales, las cinco aplicaciones de ejemplo, los cinco bloqueos de consumidores, los 42 rechazos aislados y los dos controles legales.

### Exactitud de la aritmética derivada

Sea `M = 2^63 − 1`, `b` el número de canales, `r = w × b`, `s` el paso, `o` el origen y `z = (h−1) × s + r`. Revisé los dos lugares donde se construye una región y todos los usos de [las operaciones derivadas](../geometry.n#L87). La comprobación inicial de [Validate](../geometry.n#L35) conserva el orden de errores del §4.

1. El constructor garantiza `1 ≤ r ≤ s`, `1 ≤ h`, `(h−1) × s ≤ M−r` y `0 ≤ o ≤ M−z`. Así caben la resta, cada producto, la suma parcial del intervalo y [el final exclusivo](../image.n#L205). La división previa garantiza también que `r × h` cabe.
2. Al llamar a `At`, las coordenadas proceden de `Contains`, de `Sub` o de los bucles acotados por la altura. Para puntos válidos, `y × s ≤ z−r` y `x × b ≤ r−b`. La dirección inicial no pasa de `o+z−b` y la del último canal no pasa de `M−1`. Una fila única usa `y = 0` aun si el paso es M.
3. Para una hija de tamaño `u,v` con esquina `x,y`, las comprobaciones por resta dan `x+u ≤ w` e `y+v ≤ h`. Su final matemático es `o + (y+v−1) × s + (x+u) × b ≤ o+z`. La propiedad se conserva al anidar recortes. El C emitido efectúa los pasos `Wrapping` mediante enteros sin signo y vuelve a I64. Las cotas garantizan que ningún resultado necesita dar la vuelta.

**Contraste independiente.** A los 4.282 casos publicados, 16.384 de la semilla 8401 y 14.641 rectángulos añadí **8.192 descripciones con final exactamente M**. Usé enteros Python, `random.Random(8405)` y 2.048 casos por formato. Incluí ejes extremos, anchos y alturas cercanos a `M / r` o `M / (b × h)`, el paso compacto, el máximo y pasos intermedios. Fijé el origen en `M−z`. Probé dos recortes consecutivos hasta el borde inferior derecho y un tercero de 1 × 1 en el último píxel. Exigí origen `M−b` y final M en este último. Incrementar el origen en uno dio `SizeOverflow` y reducir el tope de intervalo en uno dio `ByteLimit`. Un respaldo vacío conservó la precedencia de `BufferTooShort`.

En 4.596 casos los tres sumandos del origen compuesto fueron positivos, en 956 el paso fue M y en 512 los bytes activos alcanzaron M. SHA-256 del CSV de entrada y predicciones `1478ecb4fe74831757a514deeef999485d625612e7d0db15f0ce3d5b9beb53bd`. Ambos cortes pasaron bajo 48 MiB de espacio virtual y 8 s en procesos independientes. En una copia temporal del C emitido añadí cálculos en `__int128` a los retornos de `RowBytes`, `Span`, `At` y `End`. Se validaron 313.440 resultados, incluidos 25.984 de `At`, comprobando antes las invariantes y la pertenencia de cada punto. Repetí 64 geometrías extremas en el intérprete.

### Escritura, propiedad y secuencias

[Buffer.Set](../image.n#L381) comprueba el punto antes de empaquetar y escribir. El dueño compacto nace con longitud exacta en `New`, `Adopt`, `ToBuffer` o `ToRgba8`. Ningún método editable cambia esa longitud o expone la lista para redimensionarla. `IntoBytes` consume el dueño. Los campos privados impiden reemplazar el respaldo desde el consumidor. [Layout.Set](../image.n#L233) mantiene la comprobación de longitud de cada préstamo externo.

- Probé los cuatro orígenes del dueño, partiendo de cada formato, con anchos `1,2,7,31` y altos `1,2,5`. En cada eje de tamaño `n` recorrí en orden `I64.Min,−1,0,1,n−1,n,n+1,M−1,M` conservando repeticiones. Recorrí primero las filas y dentro de cada fila las columnas. El caso de índice `i` desde cero intenta escribir el prefijo de `[i+1,91,173,0]` en un dueño inicialmente a cero. Comparé el respaldo entero tras **1.408 escrituras válidas y 14.144 rechazos**. El modelo Python, ambos ejecutables y el intérprete del corte nuevo coincidieron en 1.222.128 bytes con SHA-256 `fd146de48a00e1d9378e3745f7e44140830112d3596b7245acbb90f5fd92943e`. Se preservó además la capacidad tras solicitar 8.193 sitios adicionales antes de adoptar.
- Los 320 recortes, las 42.000 copias, las leyes de los píxeles y el consumidor D de cinco tipos con semilla 8404 conservaron sus salidas. Repetí los controles de préstamos y punteros del dictamen previo. El ejercicio con los dos respaldos fijos y cuatro áreas activas mantuvo todas las sumas y capacidades.
- [El lector de secuencias](../tests/properties/sequence.n) comprueba x antes de indexar una fila, valida el selector e informa la cantidad de operaciones. Las semillas 731, 8402 y 8403 dieron 10.000 operaciones cada una sin atribuir una semilla fija a los archivos externos. En registros unitarios de operación 7 crucé los cuatro formatos, x en `−16,−1,0,6,7,239` e y en `−16,0,4,5,239`. De 120 registros, 16 permitieron leer y 104 dieron `OutOfBounds`, todos sin tocar el respaldo. Repetí 16 registros en el intérprete. Los selectores `0`, `5`, `01` y `gray` fallaron con el diagnóstico previsto en ambas vías.

El comprobador de costes verificó la ausencia de reservas en los mismos 70 cuerpos. Con el contador del runtime observé **cero reservas** en 8.852.463 llamadas del núcleo en propiedades y almacenamiento, 876.985 en el consumidor D y 39.871 con respaldos fijos. Las tres funciones que crean una salida hicieron una reserva por éxito, 75.262 en conjunto, y ninguna en 2.580 rechazos. Pasaron los sanitizadores de direcciones y comportamiento indefinido en las tres series de operaciones y en ambos corpus geométricos.

### Primer uso de memoria y corrección del banco

Revisé [la cota de ciclos de Nexo](../bench/nexo/main.n#L31), [la suma de Nexo](../bench/nexo/work.n#L216) y [el acumulador con signo de Rust](../bench/rust/src/work.rs#L272). En `j=13` cada uno de los dos pasos por ciclo suma cada byte inicial y lo sustituye por 1 o 2. La lectura del último píxel añade en total `3 × b` por ciclo. Todos los sumandos son no negativos. Aun si cada byte inicial fuera 255, el máximo del lote es `16384 × (2 × 3840 × 2160 × 4 × 255 + 12) = 277226717380608 < 2^48`. La suma interna con `WrappingAdd` no pierde un error de inicialización. En las operaciones puntuales el máximo es `16384 × 1024 × 4 × 255 = 17112760320`.

- El planificador limita los lotes a 16.384 en los tres motores. Probé además el rechazo directo de Nexo de `I64.Min`, `−1`, `16385` y `I64.Max` en `correccion 13 3 3 0 1 0 N 12`. Los cuatro dieron `SizeOverflow` y estado 1 antes de producir archivos. Cero ciclos es válido para el control de páginas. El límite explícito de la entrada por línea de órdenes corresponde a Nexo.
- En ambos cortes ejecuté Nexo, Rust y Go con `correccion 13 f t 0 a 0 N S`, donde `S = 3 × (f+1)`. Usé todas las combinaciones de formato, tamaño y fondo para `N = 1,3` y las de 32 × 32 para `N = 16384`. En **624 procesos** coincidieron la suma `N × S`, la entrada vacía, la longitud y capacidad del destino y todos sus bytes, a 2. El CSV ASCII de D, una fila por `N,f,t,a,ciclos,suma,longitud,capacidad` con LF y sin cabecera, dio SHA-256 `af97f582c2bda81aaac81e97f99f5206e83a53400cdad9dd42a4b3f944c808ee`.
- Como control de sensibilidad, únicamente en copias temporales de diagnóstico del C emitido y del motor Rust, llené de 255 la salida recién creada antes de la lectura. En cada formato usé 32 × 32 con 16.384 ciclos y 3.840 × 2.160 con uno. Ambos motores detectaron el desacuerdo con la suma nominal y aceptaron la predicción `N × (2 × w × h × b × 255 + 3 × b)`. El RGBA grande dio 16.920.576.012 y la salida final conservó los bytes a 2. Estas variantes quedaron fuera de la matriz.

**Matriz completa de corrección.** El modelo independiente de dos ciclos reprodujo los 7.789.744.352 bytes del conjunto y la suma 227.950.560. Las 3.960 ejecuciones de 1.296 trabajos con los motores normales produjeron el mismo CSV de 716.700 bytes que el corte anterior y el [registro publicado](../bench/results/correction/correction.csv), SHA-256 `3079b18dc16b334c9e2e109c1e6c53811a6cd240e0ba1e7eff45b030b6890ff2`. No hubo cambios de etiqueta, capacidad ni resultado. Versiones, opciones, huellas de fuentes y oráculos coinciden con el manifiesto de C. Los binarios de Nexo y el lanzador también coinciden. Como en la revisión anterior, las compilaciones privadas de Rust y Go tienen sus propias huellas.

## Histórico del dictamen de 6e4c3c8

Las siguientes cuentas, referencias al lector anterior y medidas de control corresponden al primer corte verificado. Para reproducir la revisión optimizada se sustituye la asignación de `sha` en las órdenes por la revisión indicada al principio de este informe.

**PASS funcional de D en `6e4c3c89a7b255add95d40ba4ee97c4149b677a0`, 29 de diciembre de 2026.** En una extracción limpia de Image y UI coincidieron las salidas de los tres motores en 1.296 trabajos y 3.960 ejecuciones. Los controles adicionales de memoria, datos y préstamos tampoco revelaron divergencias. El dictamen se refiere al contrato de la [propuesta aprobada](propuesta.md), §§3–7, con [PASS de B](validacion-propuesta.md).

**Queda pendiente el dictamen de rendimiento y de entrega.** Aquí se comprueban la corrección del banco, el coste de almacenamiento y las promesas de las firmas. Faltan las series definitivas de tiempos, CPU y RSS, sus controles, las latencias de aplicaciones y el análisis de dispersión y umbrales. Esta revisión no establece una clasificación de velocidad. Si cambian los bucles habrá que repetir las pruebas afectadas.

## Revisión, entorno y reproducción

La propuesta conserva la huella SHA-256 `1c0162df7c3a9304c14aff1725f966943f4eac8d7726c6ce6d4548dce4948cbf`. En el primer corte, `424c0207`, detecté que faltaba invocar `Buffer<P>.Height()` en las pruebas. C añadió las aserciones de ancho y alto en [views.n](../tests/properties/views.n). Es la única diferencia del corte que se dictamina. Repetí la extracción, la compilación y la matriz completas. Los dos CSV nuevos coinciden entre sí.

Linux x86-64, [Nexo 0.9.0](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680/compilador) en `4badaa41d921902731fe644de9a8f8d27aefe680`, GCC 14.2.0, Rust y Cargo 1.99.1, image 0.25.10 sin características opcionales, Go 1.27.5 con CGO desactivado y Python 3.12.14. Los oráculos usan NumPy 2.3.5, Pillow 13.0.0, pyvips 3.2.0 y libvips 8.18.8. Usé carpetas privadas de compilación y salidas nuevas. La ejecución funcional quedó en las CPU 0, 1, 3 y 4, con `GOMAXPROCS=1` en la matriz y un hilo de libvips.

Para repetir las pruebas publicadas desde la raíz del repositorio, con los compiladores anteriores en `PATH` y Python 3.12.14 con [las dependencias fijadas](../tests/requirements.txt), se puede ejecutar el siguiente bloque en Bash.

```sh
set -eo pipefail
sha=6e4c3c89a7b255add95d40ba4ee97c4149b677a0
d=$(mktemp -d)
git archive "$sha" -- Nexo.Image Nexo.UI | tar -C "$d" -xf -
export CARGO_HOME="$d/cargo" CARGO_TARGET_DIR="$d/target"
export GOCACHE="$d/go-build" GOPATH="$d/gopath"
export VIPS_CONCURRENCY=1 OPENBLAS_NUM_THREADS=1 GOMAXPROCS=1
cd "$d/Nexo.Image"
nexo check
nexo check --costs
nexo check --trust
nexo test
nexo test --doc
nexo fmt . --check
nexo doc --json > "$d/api.json"
python -B tests/verify.py "$d/pruebas"
cargo fetch --locked --manifest-path bench/rust/Cargo.toml
python -B bench/build.py "$d/bin" --offline
python -B bench/correct.py "$d/bin" "$d/matriz"
sha256sum "$d/matriz/correction.csv"
cmp "$d/matriz/correction.csv" bench/results/correction/correction.csv
```

El contraste con resultados publicados se hizo después de calcular los datos. Los [vectores de C](../tests/vectors.py) se regeneraron y sus seis huellas coinciden con [verify.py](../tests/verify.py). D realizó además los cálculos independientes descritos a continuación. Sus programas auxiliares se ejecutaron en directorios temporales.

## Superficie, efectos y consumidores

- Pasaron `check`, `check --costs`, `check --trust`, `doc --json`, el formato de los 31 archivos, **35 de 35 pruebas** y **2 de 2 ejemplos documentales**. Las pruebas incluyen 16 rechazos compilados por diagnóstico. Comprobé los bloqueos en [consumer](../examples/consumer/), [uses](../examples/uses/), [storage](../tests/storage/), [properties](../tests/properties/) y [bench/nexo](../bench/nexo/). El bloqueo identifica `image 0.1.0` con SHA-256 `e0e519e0f0d0700bc336323c9cb5bf574fa6b719e94f4ff29a90923f4a95dc3c`.
- El JSON y el ejercicio dinámico cubren las seis funciones del paquete, los 17 métodos públicos de `Layout`, los nueve de `View`, los once de `Buffer` y las tres firmas de `Pixel8`. Revisé modos `view`, `edit` y `move`, valores predeterminados, campos, privacidad, efectos y préstamos. `Bind` depende de los bytes y puede sobrevivir al descriptor local. `AsView`, `Sub` de vista, `Row` y `Contiguous` mantienen prestado el origen.
- El [paquete](../nexo.toml) no declara dependencias. Los módulos de producción son [image.n](../image.n), [geometry.n](../geometry.n) y [rows.n](../rows.n). El informe de confianza del paquete contiene solo `std.prelude` con `list_room`, `list_append` y `mem_capacity`. Este último aparece por la prueba de transferencia. Los seis informes de paquete y consumidores contienen únicamente módulos estándar y ninguna biblioteca enlazada por el usuario. UI pertenece a `examples/uses`. El lanzador C, los motores externos y Python pertenecen al banco y las pruebas.
- Contrasté `nexo run --no-hot` con el ejecutable de `nexo build --no-hot`. Los cuatro consumidores funcionales dieron la misma salida. El ejemplo de columna imprimió `[81, 9, 2, 83, 10, 4, 85]`. El motor del banco sin argumentos coincidió en dos ciclos, suma 1.184, origen de longitud y capacidad 4.205 y destino vacío. Se excluye solo el tiempo de ese contraste.
- [Los cinco ejemplos](../examples/uses/main.n) verificaron los cuatro canales de `(253,128,17,0)` divididos por 255 en F32, la ficha y sus vecinas antes del solapamiento, dos peticiones con el mismo destino y un rechazo intermedio a siete bytes, la selección independiente de 12 bytes y su restauración, y la salida CHW escalada con máscara entera `[0,7,11,255]`.
- Aislé de nuevo los 16 programas de [compile_fail](../tests/compile_fail/) en un consumidor y añadí 26 rechazos. En total obtuve 16 `NX-E1105` por préstamos y alias, cinco `NX-E1308` por privacidad, cuatro `NX-E0102` por tipos, cuatro `NX-E1318` por escape, tres `NX-E0202` por uso tras movimiento, uno `NX-E0105` al editar una fila de lectura, uno `NX-E1320` al retenerla y cuatro de cada uno de `NX-E0412` y `NX-E0415` por reserva y E/S. Incluí la misma lista como entrada y destino en una llamada de copia o expansión, préstamo duplicado, préstamo mediante corte y extracción del dueño con una fila viva. Para cada método de `Pixel8` probé una lista y una impresión por separado. Dos controles legales compilaron al cerrar los préstamos en orden inverso o conservar solo `Info()`.

## Datos, límites y operaciones

| Prueba | Resultado comprobado |
|---|---|
| Dos leyes de `Pixel8` | 256 grises, 65.536 parejas gris/alfa, 216 RGB y 1.296 RGBA. Los 67.304 valores y sus 201.912 prefijos preservaron canales, incluidos los ocultos por alfa cero. Se reescribió el mismo punto y se probaron los dos destinos de expansión. `Sample` conservó los 256 grises. `Mark` respetó los dos booleanos y perdió exactamente 254 prefijos. |
| Regiones del §5 | 320 combinaciones con respaldo mínimo, un byte menos y sufijo. Listas, arreglos y cortes, todas las coordenadas, filas, continuidad, recortes anidados, copia compacta y escritura con otros pasos y orígenes. NumPy compartió memoria y rechazó los 320 cortos. Pillow, libvips y Rust reprodujeron las 320 salidas y Go las 160 aplicables. |
| Traslados | 42.000 respaldos completos frente a instantáneas, 12.768 intersecciones, 5.600 identidades. Anchos 1–5, altos 1–4, cuatro formatos, pasos compacto y con tres bytes extra, prefijo 3 y sufijo 5. El recorrido cubre bordes y los ocho sentidos. |
| Límites | 4.282 geometrías y 14.641 rectángulos con plazo de 3 s, pila de 8 MiB y `RLIMIT_AS` de 48 MiB. Estado 0 y pico de 2.308 KiB. El modelo de D volvió a evaluar cada fila con enteros Python. En el padre de 5 × 4 hubo 150 rectángulos válidos, 6.897 dimensiones inválidas y 7.594 fuera de rango. |
| Secuencias del §7 | 10.000 operaciones, semilla 731. Los cuatro archivos regenerados y la comparación de los estados sucesivos pasaron. El modelo incluyó resultados, llamadas y bytes exteriores. No apareció un contraejemplo que reducir. |

Recalculé los recortes directamente por índices absolutos y canal con la fórmula del §5, fijé el alfa de la esquina y generé RGBA por separado. Comparé byte a byte las dos salidas de Nexo y los volcados independientes de `rust recortes` y `go recortes`.

| Salida | Bytes | SHA-256 |
|---|---:|---|
| Activos de Nexo y Rust | 21.560 | `43e78a11d9c727e5d7caba0250deb032441dcc4aad22afb548bc8b7c95486a42` |
| RGBA de Nexo | 34.496 | `44b2e33c5ccf4d33db06fd9a66984ce9ff66b824d34cd54f83488a52fec270ec` |
| Gris y RGBA de Go | 10.780 | `9f6a3722d6c4d4d2993664bf02d398f679626bc81669a99506224b35e0d0d74c` |

### Comprobaciones independientes de D

1. **Geometría.** Con `random.Random(8401)` generé 2.048 entradas por combinación de disposición compacta o explícita y número de canales. Alterné tamaños próximos a los cocientes de `M = 2^63−1`, paso y origen cerca del último byte representable, extremos de I64, ejes y vecinos de los topes. Probé topes de fábrica, todos a M, mezclas de fronteras y presupuestos en torno al consumo exacto. Tras comprobar los signos, el ancho de fila y el paso, el modelo calculó directamente el final con enteros sin límite. Con paso suficiente, el final domina los productos previos. El lector de [limits.n](../tests/properties/limits.n) aceptó las 16.384 predicciones bajo los mismos topes de proceso. Hubo 5.673 geometrías válidas y 2.474, 622, 147, 1.327, 2.442, 1.209, 1.088, 687 y 715 errores, en el orden del enum desde `InvalidLimits` hasta `ByteLimit`. SHA-256 del CSV ASCII con LF `95c072eacecbf35b465d71cb444be66f16b07aab0029237db445fe483f994d39`.
2. **Estado.** Con `random.Random(8402)` y `random.Random(8403)` produje dos series nuevas de 2.500 registros por formato en el [formato binario de pruebas](../tests/README.md). Varié el respaldo inicial completo, incluidos sus márgenes. El modelo usa un arreglo plano mutable y toma una instantánea antes de trasladar. El lector de [sequence.n](../tests/properties/sequence.n) imprimió su etiqueta fija «semilla 731» también al recibir entradas nuevas. Identifiqué las series por sus archivos. Los conteos en orden éxito, dimensiones inválidas, fuera de rango y tamaño incompatible fueron `7558/311/1564/567` y `7644/301/1486/569`. SHA-256 de concatenar los cuatro archivos en orden de canales `3dbaa3c956639a9ecd38cb9be4fb30a1c362e5b4d3d2cdcb5fde0843abf71d1f` y `b5ea3f6fa5fd09988e1a373b16b1a34629610e4ae3f49b40aa99ee739ceb6ffb`.
3. **Consumidor separado.** Un paquete dependiente de `image` llamó a toda la superficie con los cuatro tipos y un quinto tipo externo gris/alfa que almacena primero alfa y después el complemento del gris. Probé geometría local que sale de ámbito, vistas anidadas, destinos separados, lectura y reescritura, `CopyWithin` en ambos sentidos, edición con índice local, copia a un dueño, capacidad adicional con `Reserve(7777)` y transferencia. La preparación de llamadas inválidas comprueba el resultado, el número de cierres y los dos respaldos antes de la siguiente escritura admitida. De 1.280 casos, 258 tenían una sola fila de entrada y paso M. Hubo 536 destinos de expansión de una fila con paso M. Los 26.786 píxeles seleccionados, todos los estados registrados y sus márgenes coincidieron con Python, tanto en intérprete como en binario y en la ejecución instrumentada.

Para reproducir los datos del quinto tipo y los otros cuatro, este es el generador de entradas del consumidor de D. Los primeros 15 bytes de cada registro contienen el tipo, la geometría y los dos colores. El resto es el respaldo mínimo. En el recorte se quita un píxel de cada lado de los ejes mayores que dos. La expansión de destino empieza en `dest+1` y añade `extra+1` bytes de relleno, la copia empieza en `dest` y añade `extra`.

```python
from random import Random
from hashlib import sha256

rng = Random(8404)
data = bytearray()
for _ in range(256):
    for tag, b in enumerate((1, 2, 3, 4, 2), 1):
        w = rng.choice([1, 2, 3, 4, 8, 17, 23])
        h = rng.choice([1, 2, 3, 5, 11])
        off, pad = rng.randrange(12), rng.choice([0, 1, 2, 9, 22])
        dest, extra = rng.randrange(17), rng.choice([0, 1, 3, 8, 15])
        colors = rng.randbytes(8)
        raw = bytearray(rng.randbytes(off + w*h*b + pad*(h-1)))
        if b in (2, 4):
            raw[off + (w*b + pad)*(h > 2) + b*(w > 2) + b - 1] = 0
        data.extend(bytes([tag, w, h, off, pad, dest, extra]) + colors + raw)
print(len(data), sha256(data).hexdigest())
```

Entrada de 158.737 bytes, SHA-256 `e986cffa5e0edbe5c32b040c9dfb4a76ae8d2d48d3b3225caa7a2311dcac2bcc`. La salida concatenó por caso las copias compacta y expandida, los dos destinos externos tras rechazar y tras copiar o expandir, el destino editado, el dueño inicial, relleno y tras la transferencia, y la entrada original. Los 1.252.387 bytes dieron `f45ea560bd93738f6e45c4ea7409e12f28c205689f2e133abc06c002e0108c2d`.

### Revisión de los accesos y del rechazo

- [Validate](../geometry.n#L35) comprueba signos antes de dividir. Las pruebas contra `M / b`, `M / height` y `(M − row) / stride` preceden a sus productos. La resta contra `M − span` precede al final. El tamaño incluye los huecos internos y excluye el prefijo y el relleno posterior. Un paso M de una fila nunca se suma tras la última iteración. Los casos de desbordamiento de fila, píxeles, bytes, extensión y final dieron `SizeOverflow`.
- [Sub](../geometry.n#L104) valida tamaños positivos y esquina antes de las restas. Dentro de un padre admitido, el último byte activo de la hija queda antes del final del padre. Su nuevo origen es absoluto. La fila gris de ancho 32.769 conservó su admisión. Materializarla de nuevo con los límites predeterminados devolvió `WidthLimit`.
- [Layout](../image.n#L223) y [ExpandInto](../image.n#L333) vuelven a exigir longitud antes de validar la operación y de escribir. [Buffer](../image.n#L358) delega tras delimitar la región. `CopyWithin` valida primero el origen y después el destino. El traslado devuelve inmediatamente la identidad. Si baja, recorre desde abajo. Si se mueve a la derecha en la misma fila, recorre los bytes hacia atrás. Las filas no se solapan entre sí porque el paso admite la fila completa.
- [Los bucles](../rows.n) usan los canales y las longitudes admitidas. Solo agrupan filas continuas y exponen al cierre el corte activo. El píxel externo recibe cuatro bytes locales, con ceros en el sobrante. Se verificaron las 13 variantes de error. Los rechazos comprobables dejaron los destinos intactos y los cierres sin invocar. `Adopt` consume la lista también por error. Un fallo que provoque el consumidor en su propio cierre o en un método de píxel queda fuera de esta garantía.

## Reservas, préstamos y espacio auxiliar

De los 78 cuerpos que muestra `check --costs`, cuatro son pruebas. De los 74 restantes, **70 figuran con `never` y `verified`**, 66 con las cuatro promesas y cuatro auxiliares privados sin anotación. Los otros cuatro son `New`, `View<P>.ToBuffer`, `View<P>.ToRgba8` y el auxiliar `rows.Compact`. Tienen las tres promesas restantes, con posibilidad de reserva. La declaración del trait exige los cuatro efectos en cada método. Comprobé también las instancias de los consumidores por el límite conocido del resumen de genéricos [Nexo#73](https://github.com/Hackerprod/Nexo/issues/73).

**Comprobación durante la ejecución.** A partir de `nexo build --no-hot --emit-c` generé copias temporales para instrumentar las entradas y salidas de los métodos del paquete, incluidos los auxiliares y las especializaciones. Compilé con `gcc -std=gnu11 -O2 -DNX_AUDIT` y las bibliotecas `-lm -lpthread -ldl`. Guardé el contador `nx_allocs` al entrar y exigí antes de cada retorno una diferencia de cero, salvo una en `Compact` y una por retorno exitoso de las tres operaciones que crean dueño. Cada rechazo de estas últimas exige cero. Las cuentas incluyen llamadas anidadas y excluyen a los ayudantes del consumidor. La reserva de `Compact` también forma parte de la de su llamante.

| Programa y entradas | Llamadas a cuerpos del paquete sin reserva | Reservas en esas llamadas | Salidas nuevas con una reserva | Salidas rechazadas sin reserva |
|---|---:|---:|---:|---:|
| Propiedades `all`, `limits` y almacenamiento `transfer` y `kernels` para los tres lados | 8.883.765 | 0 | 71.422 | 20 |
| Consumidor D, semilla 8404 | 885.945 | 0 | 3.840 | 2.560 |
| Dos respaldos fijos, cuatro áreas activas | 39.871 | 0 | 0 | 0 |

En las salidas válidas contrasté también punteros y longitudes de `Bind`, `AsView` y `View.Sub` con el respaldo original. En `Row` y `Contiguous` exigí la dirección de inicio esperada y la longitud activa. En `Adopt` e `IntoBytes` se conservaron puntero, longitud y capacidad. Las materializaciones devolvieron almacenamiento distinto. El C generado mueve y limpia el valor previo. Las mediciones anteriores cuentan solicitudes del runtime, incluidas las pequeñas. Las promesas estáticas y la revisión de los bucles complementan esta prueba sobre entradas finitas.

Recompilé además el C de `tests/properties` sin la instrumentación anterior con `gcc -std=gnu11 -O1 -fno-omit-frame-pointer -fno-pie -no-pie -fsanitize=address,undefined -fno-sanitize-recover=all` y las mismas bibliotecas. Pasaron `all` con las tres series y `limits` con ambos corpus sin diagnósticos de los sanitizadores. Los recortes y la expansión de la corrida oficial coincidieron con el ejecutable normal. Este ensayo usa el modo de asignación del runtime para AddressSanitizer y se separó de los controles de RAM.

**Controles funcionales de espacio.** Picos absolutos de hijos nuevos en KiB mediante [el lanzador](../bench/launch.c), `wait4`, `MALLOC_ARENA_MAX=1` y pila de 8 MiB en [storage](../tests/storage/main.n). Se comprobaron capacidades y sumas además de la salida del proceso.

| Lado | Un respaldo lógico | Transferir 64 veces | Clonar | Tocar dos respaldos | Operar con dos respaldos |
|---:|---:|---:|---:|---:|---:|
| 1.024 | 4.096 | 4.608 | 8.832 | 8.704 | 8.832 |
| 2.048 | 16.384 | 16.896 | 33.280 | 33.408 | 33.408 |
| 4.096 | 65.536 | 66.048 | 131.584 | 131.712 | 131.712 |

Con `RLIMIT_AS` de 96 MiB, la transferencia de 64 MiB terminó y la copia deliberada salió con 101. Ese control positivo distingue la duplicación. La falta de memoria física al reservar una lista sigue sujeta a [Nexo#70](https://github.com/Hackerprod/Nexo/issues/70). Los límites públicos son lógicos.

En otra prueba conservé **los mismos dos respaldos de 67.108.864 bytes cada uno** durante cuatro llamadas, inicialmente rellenos con 197 y 173. Dentro de una imagen RGBA de lado 4.096, crecieron las regiones superiores izquierdas de lados 64, 256, 1.024 y 4.096. Apliqué relleno `(2,3,5,0)`, marcador en la esquina inferior, traslado de un píxel en los dos ejes, edición del primer byte de cada fila a `y mod 256`, copia desde una subvista y expansión del primer tramo gris de cada fila con paso 16.384. Comprobé todos los píxeles del destino y los márgenes de ambos respaldos. Para lado `n`, la suma de los primeros canales es `173 × (4096² − n²) + 10 × n² / 4 + Σ(y mod 256 − 2)` para `0 ≤ y < n`. Resultaron 2.901.761.888, 2.891.316.608, 2.723.804.672 y 42.457.088. El binario normal y el instrumentado conservaron capacidades, terminaron bajo 160 MiB de espacio virtual y alcanzaron 131.584 KiB de pico cada uno. La función de cálculo pasó `no_alloc` y usa cortes, índices y arreglos de cuatro bytes, con espacio auxiliar constante.

## Matriz de corrección y equivalencia

Regeneré los productos de los cinco índices del §6, sus restricciones de admisión y las etiquetas de biblioteca y control sin tomar filas del registro publicado. Los tres conjuntos ordenados y sus huellas coincidieron con la propuesta. Solo se ejecutó el conjunto de corrección en esta parte de D.

| Conjunto | Trabajos | Rutas | SHA-256 de los identificadores |
|---|---:|---:|---|
| Corrección | 1.296 | 3.960 | `ea9c741f58c81e054c16fc097285c4e488e6c206d3698fde3d51289f3355a867` |
| Completo | 80 | 258 | `1a019637f2c18d9371bddaad3ec7a9a022aa1079d081bfe7732af5c7c74e05c7` |
| Breve | 15 | 48 | `4bd91ebc39060caa55bce0f601f2402ef48ef351929ad88fe0c4049af2667270` |

- En corrección hubo 1.296 rutas L de [Nexo](../bench/nexo/work.n), 912 L y 384 C de [Rust](../bench/rust/src/work.rs), 336 L y 960 C de [Go](../bench/go/work.go) y 24 controles de copia directa RGBA por motor. Las filas, los rellenos y la edición solo tienen controles externos. Rust usa `ImageBuffer` o `FlatSamples`, y `black_box` al consumir los valores. Go usa `Gray`, `NRGBA` y `draw.Src` donde hay equivalente, con coordenadas relativas al padre. La envoltura Go de una lista carece de la transferencia exclusiva de Nexo o Rust. Se conservó la clasificación de control.
- [correct.py](../bench/correct.py) hizo arrancar un proceso por ruta, un calentamiento, restauración y dos ciclos. Contrastó sumas y **todos los bytes** de origen y destino contra [reference.py](../bench/reference.py), incluidos los prefijos, huecos y sufijos. Las longitudes y capacidades coincidieron en cada respaldo. Para revisar el supuesto de que basta un ciclo en la referencia, escribí otro modelo en Python puro con filas de `bytes`, sin usar la lógica de ese oráculo para construirlas.
- El modelo de D ensambló cada fila por coordenadas, repitiendo el periodo de 256 píxeles de la fórmula. Ejecutó **dos ciclos sobre el mismo estado**, con rotación de las lecturas, instantánea previa a cada traslado, expansión por canales y márgenes añadidos al final. Comparé los dos respaldos completos con el modelo NumPy para cada identificador, antes de contrastar las huellas y observaciones de todas las rutas del CSV nuevo. Coincidieron **7.789.744.352 bytes**, contados una vez por trabajo, y las sumas por ciclo. El total observado de los dos ciclos, contando una ruta por trabajo, fue 227.950.560.
- El [CSV de C](../bench/results/correction/correction.csv) y ambos CSV nuevos de D son idénticos, SHA-256 `3079b18dc16b334c9e2e109c1e6c53811a6cd240e0ba1e7eff45b030b6890ff2`. El manifiesto comparte versiones, opciones y huellas de fuentes y oráculos. Los binarios de Nexo y el lanzador coinciden byte a byte con los de C. Los de Rust y Go difieren entre entornos y contienen rutas absolutas de Cargo y de las fuentes. En D sus SHA-256 fueron respectivamente `9751428089da0aabb1cfade0002fdcf08018e7cb268caeb3355392ee742d6a56` y `4d06042f417424e5aa60a4ccbcaecb9f10f97ed556c0b772a639be97f89c034f`. Cada ejecución usó su propio manifiesto.

**Cierre funcional.** No quedaron fallos de datos, alias, costes prometidos o integridad de las regiones por explicar en este corte. El control de capacidad y las pruebas con límites de proceso responden a las exigencias de espacio del núcleo. La decisión de entrega queda abierta hasta revisar el banco y los datos definitivos de CPU, RAM y aplicaciones.
