# Ensayo adicional de QR denso

**Mediciones de `100e811`.** Los tiempos, los controles de coste y las órdenes que contrastan o auditan esos registros corresponden a esa revisión. El QR corregido tras D5 tiene otra [identidad](../../pruebas/resultados/identidad-qr.json) y está pendiente de medición. Para comprobarlo sin cronometrar, usa `python -B benchmarks/qr/comparar.py "$(mktemp -d)" --solo-validar` desde `Nexo.Math/`. La [reproducción completa](../../pruebas/README.md) verifica también las huellas actuales, las [18.471 regresiones por variante](../../pruebas/resultados/regresiones-qr.json) y los 126 bloques adicionales.

Se contrasta la optimización de los [reflectores de Householder](../../docs/qr.md) con una copia del mismo código que siempre transforma las columnas con precisión ampliada. La comparación con Eigen y nalgebra mide la llamada pública completa. El [banco de veinte casos](../README.md) se mantiene separado.

## Reproducción

Desde `Nexo.Math/`, con las [dependencias del banco](../README.md), las órdenes siguientes crean una campaña, verifican de nuevo resultados y binarios en un directorio distinto y auditan las muestras entregadas.

```sh
OUT=$(mktemp -d)
python -B benchmarks/qr/comparar.py "$OUT/qr"
python -B benchmarks/qr/comparar.py "$OUT/control" --solo-validar --contrastar
python -B benchmarks/qr/comparar.py --auditar
```

El lanzador usa los tres primeros núcleos disponibles. Se puede especificar el orden con `--cpu 0 4 3` si están disponibles esos tres núcleos. El primer núcleo es el de la campaña inicial. Se reservan los siguientes para los casos que queden inconclusos. Las muestras quedan en `$OUT/qr/resultados`. Para auditar esa ejecución se usa `python -B benchmarks/qr/comparar.py "$OUT/qr/resultados" --auditar`. La comparación de binarios exige herramientas y opciones coincidentes. Omitir `--contrastar` permite generar y validar de nuevo los controles numéricos en otro entorno.

[comparar.py](comparar.py) compila [el consumidor Nexo](../nexo/qr.n) con el bloqueo de `benchmarks/nexo`. Para [el programa Rust](qr.rs) crea un directorio aislado con el manifiesto y el bloqueo de `benchmarks/rust`. El [programa C++](qr.cpp) comprueba en compilación que Eigen sea 3.4.0. Las opciones de GNU y Cargo se comparten con el banco principal. Se conservan [las órdenes, versiones y huellas](resultados/entorno.json), incluido el C emitido y las bibliotecas usadas.

## Trabajo medido

En cada orden 16, 48 y 96 hay dos matrices cuadradas densas. Los identificadores son 31, 32 y 33. Con PCG64 y semilla 20261228 más el identificador se extraen enteros uniformes entre −1024 y 1024, ambos incluidos, en orden de filas. Se dividen por 1024 y se suma a cada diagonal uno más la suma de magnitudes de su fila. Se genera después el vector solución por el mismo procedimiento de escala y se forma b = Ax. Los productos y sumas para generar b son diádicos exactos en F64. Cada archivo guarda los dos pares A y b por filas, con bytes de menor a mayor peso.

Los tres programas leen y convierten antes de iniciar el reloj. En Nexo.Math se presta una vista por filas. Eigen y nalgebra materializan matrices por columnas. Dentro del reloj se alternan los dos pares de entrada, se factoriza con pivoteo de columnas, se resuelve una carga y se suman en orden las n componentes de la solución. Se incluyen reservas, copias internas y liberación de los resultados de cada iteración. No se materializan Q ni R para cronometrar. El cociente de medianas se refiere a las llamadas completas de cada biblioteca.

| Programa | Garantías y operaciones incluidas |
|---|---|
| Nexo.Math | `factor.Qr` comprueba forma, finitud, normas y rango. Guarda el propietario y los índices de fila y columna. `LeastSquares` aplica los reflectores con acumulación ampliada y valida cada cociente. En caso de pivotes dudosos la factorización puede consultar las columnas originales. |
| Eigen 3.4.0 | `ColPivHouseholderQR` copia la matriz, se consulta `rank()` y se materializa el resultado de `solve` en un vector dinámico. |
| nalgebra 0.34.1 | Se clona la matriz para `col_piv_qr()` y se exige una solución de `solve` mediante el resultado opcional. |

El [oráculo](resultados/validación.json) comprueba cada componente de las dos soluciones y los residuos, con condición 2 inferior a 1.000. Se comparan la solución analítica y la de SciPy. Para cada programa se exige error relativo infinito de la solución ≤ 128nε·κ₂ y residuo escalado ≤ 128nε. Las [entradas](resultados/entradas.json) tienen huellas estables. Una invocación con cero repeticiones devuelve todos los bits de salida fuera del reloj y permite reconstruir la suma de control de cada muestra.

Se usan los relojes y la [política de medición](../README.md) de las veinte series obligatorias. La calibración establece un número común par de repeticiones para las tres bibliotecas. Cada programa tiene dos calentamientos, calibración y control de crecimiento. Se rotan los programas en 15 rondas en un núcleo. Se verifican el mínimo de 100 ms y la MAD relativa máxima de 5 %. Los [registros](resultados/muestras.csv) y el [resumen inicial](resultados/resumen.json) conservan también intentos rechazados. La [selección](resultados/selección.json) identifica cada serie completa aceptada con su CPU, repeticiones, mediana, percentil 90, MAD y RSS máximo. La [auditoría](resultados/auditoría.json) recalcula los controles y estadísticos a partir de todas las muestras.

## Controles específicos

La variante `Ampliada` retira exclusivamente el retorno de `Direct` en `Transform` sobre una copia externa de la distribución y regenera sus cuatro bloqueos. Se conserva la misma decisión de pivote y la misma ruta de cálculo de la carga. En `100e811`, los [15.867 casos de QR](resultados/regresiones.json) se comprobaron contra los [oráculos racionales](../../pruebas/qr.py) en ambas variantes antes de cronometrar. El caso ordinario de cada tamaño también se comprueba en cinco programas antes de medirlo.

La [reproducción independiente](../../pruebas/README.md) con `--qr` también verifica [126 casos de 10 a 32 columnas](../../pruebas/resultados/bloques.json) sobre el candidato optimizado, la variante ampliada y el candidato en depuración. El control incluye dependencias y decisiones entre columnas con normas casi iguales después de hasta 30 transformaciones.

La variante `SinVectorizar` usa el C emitido por Nexo. Se elimina la directiva de vectorización de GCC y se añade `-fno-tree-vectorize`. Se conservan el [informe de costes](resultados/costes.txt), las huellas y las opciones de compilación.

Para esos controles se miden tres ejecutables por turno en el núcleo elegido para cada orden. La ronda −1 calibra cada variante por separado hacia 100 ms y la ronda 0 calienta. El [registro de diagnóstico](resultados/diagnóstico/muestras.csv) incluye ambas y los siete turnos siguientes. Se comparan las [medianas en ns por operación](resultados/diagnóstico/resumen.json) de esos siete turnos. Los ensayos auxiliares miden el efecto conjunto de cambiar de ruta o desactivar la vectorización en el mismo programa. No aíslan los costes de cada comprobación, del diseño de datos o del algoritmo de las otras bibliotecas.

## Perfil de la aritmética ampliada

El [perfilador](perfil.py) recompila el C emitido con la opción adicional `-pg` y verifica por bits las dos soluciones y la suma acumulada en cada orden. Requiere `nm` y `gprof` de GNU Binutils. Se puede ejecutar después de la validación de la primera sección sobre el mismo directorio externo. El subdirectorio `perfil` debe estar libre.

```sh
python -B benchmarks/qr/perfil.py "$OUT/control"
```

Se muestran porcentajes de tiempo propio estimados por muestreo. `Apply` transforma la carga mediante diferencias de productos y usa la misma aritmética para columnas con cancelación. `Difference` resta los acumuladores de signo y redondea. `Qr` incluye los auxiliares que GCC integró en la factorización. Los [comandos y controles](perfil/control.json) identifican las huellas del C y del ejecutable instrumentado. Este diagnóstico en la CPU 3 se hizo por separado y sus tiempos se excluyen de los cocientes entre bibliotecas.

| Orden | Repeticiones | Apply | Difference | Qr |
|---|---:|---:|---:|---:|
| [16](perfil/QR-16.txt) | 50.000 | 27,36 % | 37,11 % | 8,18 % |
| [48](perfil/QR-48.txt) | 5.000 | 28,88 % | 36,06 % | 18,37 % |
| [96](perfil/QR-96.txt) | 1.000 | 20,56 % | 27,14 % | 38,00 % |

`Apply` y `Difference` suman entre el 47,70 % y el 64,94 %. La instrumentación añade trabajo y el muestreo tiene resolución de 10 ms. Las cifras localizan trabajo en el código ampliado de la biblioteca. No bastan para asignar al compilador una fracción de la diferencia con Eigen o nalgebra.

En el sondeo inicial de orden 48, con 200 repeticiones, el proceso imprimió 263.753.649 ns y la suma de control 4642044908859817987. La [tabla directa de gprof](perfil/sondeo-sin-tabla.txt) omitía clones locales con puntos en su nombre y contaba una sola llamada a `Qr`. El perfilador usa `nm -n --defined-only` y sustituye los puntos por guiones bajos al entregar los nombres a `gprof -S`. Las direcciones se conservan. El [mismo sondeo con símbolos completos](perfil/sondeo.txt) ya identifica las 200 llamadas a `Qr` y las 9.600 a `Apply`. Las tres mediciones de perfil de la tabla usan el mapa de símbolos completo.

Un [diagnóstico de las copias](copias/README.md) compara la inicialización de los arreglos de las proyecciones sobre copias independientes del C. Incluye el ejemplo mínimo de [Nexo#49](https://github.com/Hackerprod/Nexo/issues/49) y distingue la solicitud de operaciones U64 de [Nexo#48](https://github.com/Hackerprod/Nexo/issues/48).

## Resultados de la distribución

La [auditoría](resultados/auditoría.json) reconstruyó 780 registros de calentamiento, calibración, crecimiento y medida y 81 registros de diagnóstico. La selección de 135 muestras tiene un mínimo de 630.309.079 ns y una MAD relativa máxima de 4,1029 %. Las [condiciones observadas](../condiciones.md) incluyen el reparto de CPU y la carga. La [serie de confirmación](resultados/confirmación/resumen.json) incluye sus [condiciones](resultados/confirmación/condiciones.json) y [muestras](resultados/confirmación/muestras.csv). La [serie de ampliación](resultados/ampliación/resumen.json) incluye sus [condiciones](resultados/ampliación/condiciones.json) y [muestras](resultados/ampliación/muestras.csv).

### Factorización y resolución

En las series aceptadas, al duplicar el trabajo, las 9 razones de tiempo por programa y caso quedaron entre 1,850 y 2,070, con mediana 2,003. Cada razón corresponde a la mediana del registro `crecimiento` de ese programa.

La tabla muestra la mediana de tiempo por llamada completa en ns. Cada cociente divide el tiempo de Nexo por el del comparador. Las garantías de cada llamada se detallan en la sección «Trabajo medido».

| Orden | CPU | Repeticiones | Nexo | Eigen | nalgebra | Nexo/Eigen | Nexo/nalgebra |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 16 | 3 | 384.866 | 136.126,71 | 3.855,88 | 3.726,42 | 35,304 | 36,530 |
| 48 | 4 | 20.570 | 1.296.538,44 | 34.112,06 | 56.715,13 | 38,008 | 22,861 |
| 96 | 3 | 7.448 | 6.137.429,19 | 187.670,46 | 406.833,02 | 32,703 | 15,086 |

Cada celda de la tabla siguiente contiene la MAD relativa, el p90 en ns por llamada y el RSS máximo del proceso en KiB.

| Orden | Nexo | Eigen | nalgebra |
|---:|---:|---:|---:|
| 16 | 1,757 % · 139.345,67 · 896 | 3,268 % · 4.037,01 · 1.664 | 3,435 % · 3.941,56 · 1.100 |
| 48 | 2,402 % · 1.339.818,84 · 1.024 | 4,103 % · 35.754,14 · 1.792 | 1,858 % · 60.111,08 · 1.232 |
| 96 | 1,083 % · 6.276.020,07 · 1.280 | 3,537 % · 198.916,10 · 2.048 | 1,168 % · 416.655,98 · 1.612 |

### Efecto de las variantes de control

Las medianas de los siete turnos auxiliares se expresan en ns por llamada. Los cocientes usan como denominador la mediana del ejecutable de referencia medida en esos mismos turnos.

| Orden | Nexo | Ampliada | SinVectorizar | Ampliada/Nexo | SinVectorizar/Nexo |
|---:|---:|---:|---:|---:|---:|
| 16 | 152.868,12 | 1.331.073,17 | 171.371,54 | 8,707 | 1,121 |
| 48 | 1.282.440,23 | 30.419.547,00 | 1.370.592,96 | 23,720 | 1,069 |
| 96 | 5.944.315,50 | 214.951.426,00 | 6.323.388,36 | 36,161 | 1,064 |

La ruta que siempre transforma con precisión ampliada tardó entre 8,71 y 36,16 veces el tiempo del candidato. El cociente al retirar la vectorización osciló entre 1,064 y 1,121. La comparación entre bibliotecas incluye las diferencias de validación, algoritmo, almacenamiento y resolución. El [perfil](perfil/control.json) identifica trabajo de aritmética ampliada en el programa de Nexo. La contribución individual de las restantes diferencias sigue sin aislar.

En cinco de los nueve grupos auxiliares de siete tiempos la MAD relativa superó el 5 %. El máximo fue del 7,36 %. Estos diagnósticos cortos son exploratorios. Se hizo un ensayo aislado de 15 rondas para cuantificar la diferencia entre las rutas de cálculo.

## Comprobación aislada de las variantes

La [comprobación de mayor duración](variantes.py) usa los mismos ejecutables, entradas y oráculos que la comparación anterior. Se ejecutó sin otras campañas en la CPU 1. Se eligieron de antemano repeticiones pares por programa y tamaño a partir del coste estimado por el primer diagnóstico, para aproximarse a tres segundos por muestra. Cada programa alterna los dos bancos por igual. Los dos calentamientos por programa y las 15 rondas rotan los tres ejecutables. Se conserva este único intento con sus [153 registros](variantes/muestras.csv), las [condiciones](variantes/condiciones.json) y el [resumen](variantes/resumen.json).

Después de crear `"$OUT/control"` con `--solo-validar --contrastar`, estas órdenes miden una nueva serie y verifican los controles y los estadísticos de la serie entregada. Sustituye el número de CPU si es necesario.

```sh
python -B benchmarks/qr/variantes.py "$OUT/control" --cpu 1
python -B benchmarks/qr/variantes.py --auditar
```

Cada celda de programa indica repeticiones, mediana en μs por llamada y MAD relativa. Las dos últimas razones usan las medianas por llamada. Exigir al menos 100 ms por muestra y MAD relativa ≤ 5 % en todos los programas determina el estado de cada fila.

| Orden | Nexo | Ampliada | SinVectorizar | Ampliada/Nexo | SinVectorizar/Nexo | Estado |
|---:|---:|---:|---:|---:|---:|---|
| 16 | 24.000 · 141,68 · 2,527 % | 2.400 · 1.220,49 · 2,146 % | 24.000 · 140,96 · 1,309 % | 8,614 | 0,995 | verificado |
| 48 | 2.400 · 1.331,23 · 3,358 % | 100 · 30.100,88 · 1,540 % | 2.400 · 1.339,15 · 2,823 % | 22,611 | 1,006 | verificado |
| 96 | 512 · 6.097,80 · 2,418 % | 14 · 226.088,35 · 2,638 % | 512 · 6.223,34 · 1,475 % | 37,077 | 1,021 | verificado |

Se comprobaron todas las sumas por bits. Las 135 observaciones posteriores al calentamiento duraron al menos 2.727.712.867 ns. La MAD relativa máxima fue del 3,3584 %. En el ensayo aislado de 15 rondas, transformar siempre con precisión ampliada costó entre 8,61 y 37,08 veces el tiempo del candidato. Las únicas diferencias de la variante ampliada son la retirada del retorno rápido en `Transform` y las consecuencias de ese cambio en el código generado. El cociente no se puede trasladar a otras dimensiones o familias de matrices sin medirlas.

Al desactivar la vectorización el tiempo quedó entre 0,995 y 1,021 veces el original, una diferencia pequeña en comparación con la dispersión observada. Estas mediciones no establecen una ventaja de la vectorización para QR. La [inicialización en destino](copias/README.md) se estudió por separado sobre copias del C y conservó por bits los resultados de las 15.993 matrices de control.
