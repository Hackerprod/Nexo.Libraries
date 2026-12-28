# Banco de rendimiento de Nexo.Math

**Banco principal de veinte casos.** Sus tiempos corresponden al commit `100e8116db4e9efee190b48b4a743cc26a5c68f6`. Se conservan sin modificar. La [prueba de equivalencia](../pruebas/equivalencia.py) verifica los seis ejecutables del banco principal y sus salidas sin cronometrarlos. Se repite con `python -B pruebas/reproducir.py "$OUT/repeticion" --binarios` desde `Nexo.Math/` con `OUT` en un directorio externo. El [registro de diferencias](../pruebas/resultados/equivalencia.json) incluye por archivo las huellas de `.text`, los segmentos de carga y las cifras que cambian en `.strtab`, expresadas como posición desde cero, valor anterior y valor actual. La [campaña adicional de QR](qr/README.md) usa el paquete posterior a D5 y D6, aprobado en `3fa3beb`, con sus propios ejecutables y tiempos.

El [informe de 100e811](resultados/informe.md) presenta tiempos, dispersión y diagnósticos de esa revisión. Las [tres campañas anteriores](historico/README.md) quedan separadas. Los tres programas consumen el mismo banco. Las herramientas de este directorio son externas a la biblioteca. Un [ensayo adicional de QR](qr/README.md) comprueba por separado el coste de la selección de reflectores y su efecto en los casos de D4 y D5.

## Ejecutar

Se necesita Linux x86-64 con `taskset`, GCC y G++, Nexo 0.9.0 de la revisión `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, Python 3.12 con las versiones de [requirements.txt](requirements.txt), Rust con Cargo y Eigen 3.4.0. Se usaron GCC 14.2.0, rustc 1.99.1 y Cargo 1.99.1. Los binarios de Nexo y Rust deben estar en `PATH`. `EIGEN_INCLUDE_DIR` apunta al directorio que contiene `Eigen/Core`, por defecto `/usr/include/eigen3`.

Desde `Nexo.Math/`, con las dependencias disponibles, una orden genera los datos, compila los tres comparadores, valida todos los componentes, mide, repite las series ruidosas y genera los diagnósticos y el informe.

```sh
python -B benchmarks/confirmar.py "$(mktemp -d)"
```

Se puede sustituir `$(mktemp -d)` por una ruta nueva para conservar los resultados en un lugar conocido. Dentro quedan `resultados/informe.md`, las muestras, los datos de entrada, los ejecutables y el C emitido. Para la comprobación corta, usa otra carpeta limpia.

```sh
python -B benchmarks/medir.py "$(mktemp -d)" --solo-validar
```

Las huellas de [entradas](resultados/entradas.json) y la [validación completa](resultados/validación.json) permiten contrastar dos ejecuciones. El oráculo parte de los valores generados. Los productos de los datos diádicos son exactos en doble precisión. Se compara cada entrada de los productos y cada componente de cada solución y fila de probabilidades. En sistemas se valida también el residuo y el dominio común de las tres API. El controlador específico de Nexo comprueba `NotSymmetric` y `SmallPivot(1)` fuera del reloj. El [control de disposición](resultados/disposición.json) verifica cada elemento de dos matrices rectangulares al multiplicarlas por la identidad.

## Dependencias y compilación

- El manifiesto [nexo.toml](nexo/nexo.toml) apunta a la distribución local y se comprueba con `nexo lock --check`. Se usa `nexo build --no-hot --cc gcc`. La ruta GNU añade `-std=gnu11 -w -fno-strict-aliasing -ffp-contract=off -O3 -DNDEBUG`.
- [Eigen](eigen.lock) está fijado a 3.4.0. El binario comprueba la versión al compilar. La huella de encabezados se calcula en `medir.py` por ruta relativa ordenada y contenido. Las opciones de G++ son `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -DEIGEN_DONT_PARALLELIZE`.
- [Cargo.toml](rust/Cargo.toml) fija nalgebra 0.34.1 con `std` y `opt-level=3`. [Cargo.lock](rust/Cargo.lock) fija las dependencias transitivas. La compilación se hace con `cargo build --release --locked`.
- [Entorno](resultados/entorno.json) registra comandos, CPU, sistema, compiladores, versiones, selección SIMD y huellas de los fuentes de la medición. Se usa la ISA base de cada compilador, sin activar `native` ni `fast-math`. Eigen informa SSE/SSE2. En el equipo registrado, `matrixmultiply` 0.3.11 detectó AVX-512 para GEMM dinámica. El lanzador contrasta la configuración de la crate y las extensiones de la CPU con el orden de selección de `dgemm_kernel.rs`. Las cinco variables de hilos se fijan en 1.

## Diseño de los casos

El manifiesto identifica cada entrada por SHA-256, dimensiones, semilla, orden y código de operación. Se crean dos bancos consecutivos por archivo con `Generator(PCG64(20261228 + id))`, enteros uniformes entre −1024 y 1024 inclusive y división por 1024. Cada bloque contiene datos `F64` por filas en orden de bytes de menor a mayor peso. La huella se comprueba antes de cada invocación. La conversión a la disposición nativa queda fuera del reloj. Nexo usa filas contiguas, Eigen y nalgebra columnas contiguas.

| Caso | Qué mide una repetición |
|---|---|
| V3-dot y V3-cross | 65.536 productos escalares o vectoriales de pares 3D. |
| M4-MM y M4-MV | 8.192 productos de matrices 4×4 o matriz por vector homogéneo. |
| MV | Matriz 256×384 por vector, con salida preparada. |
| MM | Producto completo de 32, 128 o 256 por lado, o 63×97 por 97×31. Las variantes de reuso y salida nueva tienen los mismos datos. |
| LU-1 y LU-16 | Órdenes 64 y 128. Se suma 1 más la norma 1 de cada fila a su diagonal y se generan 16 cargas. LU-1 toma la primera. La factorización de Nexo prepara también el producto escalado de la diagonal de U. LU-16 hace 16 llamadas independientes con el mismo factor preparado. |
| SPD-1 | Órdenes 64 y 128. Se genera D, se forma DᵀD + nI una vez y se añade un segundo miembro. |
| IA | 256 filas de 128, con sesgo +1000 en las pares y −1000 en las impares. Forma y finitud, máximo, exponenciales, suma compensada y normalización en el intervalo. |

En MM de reuso se llama a `Gemm`, `noalias()` o `gemm` según la biblioteca. En MM nueva se materializa y libera el resultado dentro del bucle. Las modalidades de sistemas y sus costes están diferenciadas junto a los cocientes en el informe. Se suma cada componente en orden lógico, comenzando por +0 para cada repetición. LU-16 suma primero cada vector y después las 16 sumas del lote. Cada programa alterna las dos entradas por paridad de la repetición. La suma total se valida por bits en todas las muestras con los componentes exportados fuera del reloj.

## Relojes y ruido

Se usan `std.time.Ticks`, `std::chrono::steady_clock` y `std::time::Instant`. El intervalo cubre el cálculo y el consumo de salidas. Se excluyen lectura, impresión, compilación, exportación de controles y comprobación externa. Un proceso auxiliar registra el RSS máximo del hijo con `wait4`. Cada fila de los CSV conserva programa, fase, caso, intento, ronda, repeticiones, operaciones, ns, suma y RSS.

El [lanzador](confirmar.py) comienza en la segunda CPU disponible y reserva hasta otras cuatro para campañas independientes. En una máquina con CPU de 0 a 4 el orden predeterminado del banco es 1, 2, 3, 0 y 4. La opción `--cpu` admite la lista completa en el orden deseado. Los objetivos iniciales son 190 ms en la calibración y 320 ms tras observar dispersión. En cada serie los tres programas se ejecutan por turnos en una misma CPU, con dos calentamientos por programa, calibración común, prueba de crecimiento al duplicar el trabajo y 15 rondas. Los órdenes comienzan con Nexo, Eigen y nalgebra de forma cíclica. La MAD es la mediana de las desviaciones absolutas respecto de la mediana. Se usa el percentil 90 con interpolación lineal.

Si alguna muestra queda por debajo de 100 ms se recalibra la serie completa. Con MAD superior al 5 % se conservan carga, límites y contadores de CPU antes y después del ensayo y se repiten las 15 rondas. Un segundo exceso deja esa serie inconclusa. La confirmación usa los mismos ejecutables e insumos, otra CPU y objetivos 3,5 veces mayores. Si quedan casos inconclusos y hay un tercer núcleo, la ampliación independiente los mide con objetivos siete veces mayores que en la serie inicial. Para el ruido persistente se admiten otras dos condiciones con objetivos 14 y 28 veces mayores, siempre en CPU distintas. Cada cambio de condiciones conserva todos los registros anteriores y se restringe a los casos pendientes. Al agotar esas condiciones, cualquier caso inconcluso hace terminar el programa con error. Los resultados no mezclan muestras de intentos distintos.

La campaña de `100e811` se inició con [ejecutar.py](ejecutar.py), el lanzador original de tres condiciones. Al seguir habiendo dispersión en la última, se guardó la [selección inconclusa](resultados/corte-3.json) y se reanudó exclusivamente para los pendientes. La [continuación](resultados/continuación.json) identifica los lanzadores, el corte y los datos anteriores por huella. El [auditor original](auditar.py) conserva sus funciones de verificación de las series, los controles y los ejecutables. Para las campañas con más condiciones, `confirmar.py` aplica esas funciones a cada una y reconstruye el historial completo. Se comprueba también que cada corte sea la selección que se obtiene de los intentos anteriores.

Si ya se usó `ejecutar.py` y quedaron casos inconclusos, la orden siguiente amplía esa misma campaña en una máquina de cinco CPU. Requiere el directorio externo original con sus binarios y datos intactos. Los tres primeros números deben coincidir con las CPU utilizadas. Con un directorio nuevo basta la orden de la primera sección.

```sh
python -B benchmarks/confirmar.py "$OUT/banco" --reanudar --cpu 1 2 3 0
```

Los informes de compilación, carga y medición se imprimen sin rutas privadas. El [registro inicial](resultados/resumen.json) y sus [muestras](resultados/muestras.csv) incluyen los intentos descartados. La [campaña de confirmación](resultados/confirmación/resumen.json) conserva sus [condiciones](resultados/confirmación/condiciones.json) y [muestras](resultados/confirmación/muestras.csv). El [resumen de selección](resultados/selección.json) contiene una única serie válida por caso. La [ampliación](resultados/ampliación/resumen.json) conserva igualmente sus [condiciones](resultados/ampliación/condiciones.json) y [muestras](resultados/ampliación/muestras.csv). El ensayo de [confirmación-larga](resultados/confirmación-larga/resumen.json) incluye sus [condiciones](resultados/confirmación-larga/condiciones.json) y [muestras](resultados/confirmación-larga/muestras.csv). Las [condiciones de la ejecución](condiciones.md) permiten comprobar las CPU, los intervalos y la carga de las dos campañas.

## Diagnóstico

Todo cociente mayor que 2 activa un ensayo dirigido en los tres programas. Se guardan los costes del [consumidor](resultados/costes.txt) y de la [biblioteca](../pruebas/resultados/costes.txt), huella del C generado y [opciones de las variantes](resultados/diagnóstico/compilación.json). El C completo se regenera desde `Nexo.Math/` con `(cd benchmarks/nexo && nexo build --no-hot --emit-c -o "$OUT/nexo.c")`, con `OUT` como directorio externo absoluto. El lanzador conserva el original y trabaja en una copia.

- En la copia de Nexo se retira la directiva de GCC que activa la vectorización y se compila con `-fno-tree-vectorize`.
- En Eigen se desactivan la vectorización de la biblioteca y la de GCC.
- En Rust se desactiva la autovectorización de LLVM y se restringe la detección de `matrixmultiply` mediante `MMTEST_FEATURE=sse2` en otro directorio de compilación. La ruta de GEMM pierde el despacho a AVX-512.

Las [muestras auxiliares](resultados/diagnóstico/muestras.csv) alternan el binario original y el de control. La ronda 0 es el calentamiento. Se conservan los siete pares siguientes y se compara el cociente de las medianas. Estas variantes sirven para estudiar un mecanismo sobre el mismo dato. Las cifras principales proceden siempre de la compilación optimizada con las opciones comunes. En 27 de los 84 grupos auxiliares de siete tiempos, la MAD relativa superó el 5 %, con un máximo de 13,87 %. Los cocientes de estas variantes son exploratorios. La [tabla de condiciones](condiciones.md) explica cómo comprobar esa dispersión.

Una [prueba independiente de selección de ISA](isa/README.md) usa exclusivamente la biblioteca estándar. Documenta la limitación [Nexo#42](https://github.com/Hackerprod/Nexo/issues/42) en las opciones aceptadas por la CLI de Nexo y examina el código que GCC genera para una actualización de vector.


## Revisar las muestras

Desde `Nexo.Math/`, con las dependencias indicadas y el entorno de compilación registrado, la primera orden verifica la equivalencia del banco de `100e811`, vuelve a calcular las estadísticas históricas y contrasta los ejecutables del QR actual. La segunda comprueba solo la campaña publicada de QR. Ambas dejan los tiempos originales intactos.

```sh
OUT=$(mktemp -d)
python -B pruebas/reproducir.py "$OUT/repeticion" --binarios --qr
python -B benchmarks/qr/comparar.py --auditar
```

La orden `python -B benchmarks/confirmar.py --auditar "$OUT/banco"` audita un banco propio que se haya generado en `"$OUT/banco"` con la misma revisión. Sin ruta, el auditor exige que las muestras publicadas correspondan al paquete de trabajo. El bloqueo de la revisión posterior es distinto y se rechaza. Para auditar el banco histórico junto a sus fuentes originales se puede usar una copia de `100e811`. Desde `Nexo.Math/` dentro del repositorio, estas órdenes extraen solo esa carpeta y mantienen intactos el árbol y la rama de trabajo.

```sh
ANTERIOR=$(mktemp -d)
git -C .. archive 100e8116db4e9efee190b48b4a743cc26a5c68f6 Nexo.Math | tar -xf - -C "$ANTERIOR"
(cd "$ANTERIOR/Nexo.Math" && python -B benchmarks/confirmar.py --auditar)
```

La auditoría reconstruye los controles por bits, los calentamientos, el orden rotativo, los pares de crecimiento, las medianas, la dispersión y los diagnósticos. Durante la generación del informe con los ejecutables disponibles, vuelve a exportar los dos bancos de cada variante y comprueba las huellas de los seis binarios y del C. La auditoría usa también el consumidor del corpus para recuperar las diagonales de U de los cuatro bancos de LU y calcular su producto racional. Los exponentes de los productos fueron 321 y 320 para orden 64 y 771 en ambas entradas de orden 128. En estos casos se calcula el producto escalado sin activar la ruta de enteros de precisión ampliada.

El [contraste](resultados/contraste.json) guarda los controles completos y las huellas de Rust y Cargo dentro del sistema de herramientas seleccionado. En `entorno.json` se registran también las rutas de compilación relativas y las huellas de los ejecutables invocados a través de `PATH`, que pueden ser el mismo selector de rustup.
