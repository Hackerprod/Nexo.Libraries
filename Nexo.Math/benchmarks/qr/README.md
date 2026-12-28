# Ensayo adicional de QR denso

**QR del paquete aprobado en `3fa3beb`.** Se midió la revisión `bb64f3f`, cuyo único cambio respecto del candidato fue actualizar el dictamen de validación. Los tres archivos C, los siete ejecutables, las 16 fuentes y los dos bloqueos del [entorno medido](resultados/entorno.json) coinciden con la [identidad fijada antes de la campaña](../../pruebas/resultados/identidad-qr.json). El ejecutable Nexo tiene SHA-256 `23f01d98e726ab745e876ce3c285ed69e8f863bd2e0a53ee343e99123ff752ca`. Las mediciones previas de QR se conservan en el commit `100e811`.

Se contrasta la optimización de los [reflectores de Householder](../../docs/qr.md) con una copia del mismo código que siempre transforma las columnas con precisión ampliada. La comparación con Eigen y nalgebra mide la llamada pública completa. El [banco de veinte casos](../README.md) se mantiene separado.

## Reproducción

Desde `Nexo.Math/`, con las [dependencias del banco](../README.md), las órdenes siguientes crean una campaña, verifican de nuevo resultados y binarios en un directorio distinto y auditan las muestras entregadas.

```sh
OUT=$(mktemp -d)
python -B benchmarks/qr/comparar.py "$OUT/qr"
python -B benchmarks/qr/comparar.py "$OUT/control" --solo-validar --contrastar
python -B benchmarks/qr/comparar.py --auditar
```

El lanzador usa los tres primeros núcleos disponibles. Se puede especificar el orden con `--cpu 3 1 2` si están disponibles esos tres núcleos. El primer núcleo es el de la campaña inicial. Se reservan los siguientes para los casos que queden inconclusos. Las muestras quedan en `$OUT/qr/resultados`. Para auditar esa ejecución se usa `python -B benchmarks/qr/comparar.py "$OUT/qr/resultados" --auditar`. La comparación de binarios exige herramientas y opciones coincidentes. Omitir `--contrastar` permite generar y validar de nuevo los controles numéricos en otro entorno.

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

La variante `Ampliada` retira exclusivamente el retorno de `Direct` en `Transform` sobre una copia externa de la distribución y regenera sus cuatro bloqueos. Se conserva la misma decisión de pivote y la misma ruta de cálculo de la carga. Los [18.471 casos de QR](resultados/regresiones.json) se comprobaron contra los [oráculos racionales](../../pruebas/qr.py) en ambas variantes antes de cronometrar. El caso ordinario de cada tamaño también se comprueba en cinco programas antes de medirlo.

La [reproducción independiente](../../pruebas/README.md) con `--qr` también verifica [126 casos de 10 a 32 columnas](../../pruebas/resultados/bloques.json) sobre el candidato optimizado, la variante ampliada y el candidato en depuración. El control incluye dependencias y decisiones entre columnas con normas casi iguales después de hasta 30 transformaciones.

La variante `SinVectorizar` usa el C emitido por Nexo. Se elimina la directiva de vectorización de GCC y se añade `-fno-tree-vectorize`. Se conservan el [informe de costes](resultados/costes.txt), las huellas y las opciones de compilación.

Para esos controles se miden tres ejecutables por turno en el núcleo elegido para cada orden. La ronda −1 calibra cada variante por separado hacia 100 ms y la ronda 0 calienta. El [registro de diagnóstico](resultados/diagnóstico/muestras.csv) incluye ambas y los siete turnos siguientes. Se comparan las [medianas en ns por operación](resultados/diagnóstico/resumen.json) de esos siete turnos. Los ensayos auxiliares miden el efecto conjunto de cambiar de ruta o desactivar la vectorización en el mismo programa. No aíslan los costes de cada comprobación, del diseño de datos o del algoritmo de las otras bibliotecas.

## Perfil de la aritmética ampliada

El [perfilador](perfil.py) recompila el C emitido con la opción adicional `-pg` y verifica por bits las dos soluciones y la suma acumulada en cada orden. Requiere `nm` y `gprof` de GNU Binutils. Se puede ejecutar después de la validación de la primera sección sobre el mismo directorio externo. El subdirectorio `perfil` debe estar libre.

```sh
python -B benchmarks/qr/perfil.py "$OUT/control" --cpu 3
```

Las columnas siguientes indican tiempo propio estimado por muestreo. `Apply` transforma el segundo miembro mediante diferencias de productos y usa la misma aritmética para las columnas con cancelación. `Difference` resta los acumuladores de signo y redondea. `Qr` incluye los auxiliares que GCC integró en la factorización. Los [comandos y controles](perfil/control.json) conservan las huellas del C, de la tabla de símbolos y del ejecutable instrumentado. El perfilador normaliza los nombres de clones locales de GCC mediante `nm` y `gprof -S`, conservando sus direcciones. Este diagnóstico se hizo en la CPU 3, al terminar la campaña, y se excluye de los cocientes entre bibliotecas.

| Orden | Repeticiones | Apply | Difference | Qr |
|---|---:|---:|---:|---:|
| [16](perfil/QR-16.txt) | 50.000 | 29,40 % | 35,47 % | 4,47 % |
| [48](perfil/QR-48.txt) | 5.000 | 27,86 % | 32,88 % | 7,84 % |
| [96](perfil/QR-96.txt) | 1.000 | 19,00 % | 27,42 % | 15,23 % |

`Apply` y `Difference` suman del 46,42 % al 64,87 % del tiempo propio en el perfil instrumentado. La resolución del muestreo es de 10 ms. La propia instrumentación añade trabajo. El perfil señala el coste de las proyecciones y la factorización. Para cuantificar la parte de la diferencia entre bibliotecas atribuible al compilador haría falta un ensayo que aislara ese efecto.

El [estudio de las copias](copias/README.md) corresponde al C del commit `100e811`. Incluye el reproductor mínimo de [Nexo#49](https://github.com/Hackerprod/Nexo/issues/49) y la solicitud de operaciones U64 de [Nexo#48](https://github.com/Hackerprod/Nexo/issues/48). Las cifras de ese estudio se refieren exclusivamente al código anterior.

## Resultados de la campaña de QR

La [auditoría](resultados/auditoría.json) reconstruyó 180 registros de calentamiento, calibración, crecimiento y medición, además de 81 observaciones de diagnóstico. La selección de 135 muestras tuvo un mínimo de 179.574.727 ns y una MAD relativa máxima de 3,8663 %. Las [condiciones](../condiciones.md) indican los intervalos, núcleos, intentos y carga del equipo.

### Factorización y resolución

Al duplicar el trabajo se obtuvieron 9 razones de tiempo entre 1,865 y 2,127, con mediana 1,964. Cada razón es la mediana de los controles de crecimiento de un programa y caso en la serie aceptada.

La primera tabla muestra medianas en ns por llamada completa. Cada cociente divide el tiempo de Nexo por el del comparador. Las garantías de cada llamada se detallan en la sección «Trabajo medido».

| Orden | CPU | Repeticiones | Nexo | Eigen | nalgebra | Nexo/Eigen | Nexo/nalgebra |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 16 | 3 | 54.256 | 138.880,01 | 3.838,56 | 3.682,45 | 36,180 | 37,714 |
| 48 | 3 | 5.960 | 1.281.280,67 | 33.124,37 | 57.464,76 | 38,681 | 22,297 |
| 96 | 3 | 1.032 | 6.324.884,09 | 193.900,77 | 420.738,35 | 32,619 | 15,033 |

Cada celda de la tabla siguiente contiene la MAD relativa, el p90 en ns por llamada y el RSS máximo del proceso en KiB.

| Orden | Nexo | Eigen | nalgebra |
|---:|---:|---:|---:|
| 16 | 1,355 % · 146.389,11 · 904 | 3,047 % · 4.223,62 · 1.664 | 2,868 % · 4.017,17 · 1.100 |
| 48 | 1,086 % · 1.341.028,10 · 1.040 | 3,866 % · 38.827,56 · 1.792 | 2,781 % · 60.375,55 · 1.232 |
| 96 | 1,669 % · 6.589.789,41 · 1.296 | 3,384 % · 204.982,19 · 2.048 | 2,531 % · 451.281,07 · 1.616 |

### Efecto de las variantes de control

Las medianas de los siete turnos auxiliares se expresan en ns por llamada. Los cocientes usan como denominador la mediana del ejecutable de referencia medida en esos mismos turnos.

| Orden | Nexo | Ampliada | SinVectorizar | Ampliada/Nexo | SinVectorizar/Nexo |
|---:|---:|---:|---:|---:|---:|
| 16 | 148.161,10 | 1.296.738,00 | 154.725,67 | 8,752 | 1,044 |
| 48 | 1.326.122,15 | 29.806.199,25 | 1.295.182,24 | 22,476 | 0,977 |
| 96 | 5.979.951,67 | 237.259.759,00 | 6.145.803,19 | 39,676 | 1,028 |

La MAD relativa de los siete tiempos superó el 5 % en 3 de 9 grupos. El máximo fue del 9,18 %. Estos diagnósticos cortos son exploratorios. Para cuantificar la diferencia entre rutas se hizo un ensayo aislado de 15 rondas.

## Comprobación aislada de las variantes

La [comprobación de mayor duración](variantes.py) utiliza los mismos ejecutables, entradas y oráculos que la campaña actual. Se ejecutó sin otros cronometrajes en la CPU 1. Se conservaron las repeticiones pares por programa y tamaño del ensayo anterior, fijadas para aproximarse a tres segundos por muestra. Cada programa alterna los dos bancos por igual. Los dos calentamientos por programa y las 15 rondas rotan los tres ejecutables. Se conservan los [153 registros](variantes/muestras.csv), las [condiciones](variantes/condiciones.json) y el [resumen](variantes/resumen.json).

Después de crear `"$OUT/control"` con `--solo-validar --contrastar`, estas órdenes miden la serie de control y auditan los resultados distribuidos. Sustituye el número de CPU si es necesario.

```sh
python -B benchmarks/qr/variantes.py "$OUT/control" --cpu 1
python -B benchmarks/qr/variantes.py --auditar
```

Cada celda de programa indica repeticiones, mediana en μs por llamada y MAD relativa. Los cocientes usan las medianas por llamada. Se exige un mínimo de 100 ms por muestra y MAD relativa ≤ 5 % en todos los programas para aceptar cada fila.

| Orden | Nexo | Ampliada | SinVectorizar | Ampliada/Nexo | SinVectorizar/Nexo | Estado |
|---:|---:|---:|---:|---:|---:|---|
| 16 | 24.000 · 142,13 · 3,247 % | 2.400 · 1.227,20 · 2,691 % | 24.000 · 142,60 · 1,643 % | 8,635 | 1,003 | verificado |
| 48 | 2.400 · 1.286,95 · 2,502 % | 100 · 29.286,90 · 1,726 % | 2.400 · 1.273,56 · 2,867 % | 22,757 | 0,990 | verificado |
| 96 | 512 · 6.119,65 · 3,128 % | 14 · 229.568,90 · 1,819 % | 512 · 6.162,74 · 1,674 % | 37,513 | 1,007 | verificado |

En cada programa coincidieron por bits las sumas de control con las previstas. Las 135 observaciones posteriores al calentamiento duraron al menos 2.757.159.334 ns. La MAD relativa máxima fue del 3,2467 %. En el ensayo aislado de 15 rondas, transformar siempre con precisión ampliada costó entre 8,63 y 37,51 veces el tiempo del algoritmo entregado. La variante ampliada omite el retorno rápido en `Transform`. El cociente incluye las consecuencias de ese cambio en el código generado. Para trasladar el cociente a otras dimensiones o familias hacen falta mediciones adicionales.

Al desactivar la vectorización, la razón de tiempos respecto del programa original quedó entre 0,990 y 1,007. Estos cocientes describen el conjunto de cambios en el ejecutable. La comparación con Eigen y nalgebra incluye además las diferencias de validación, almacenamiento, aritmética y resolución. El perfil y los controles sobre el propio algoritmo permiten identificar el coste de la aritmética ampliada. Sigue sin aislarse la contribución de cada factor al cociente entre bibliotecas.
