# Banco de rendimiento de Nexo.Math

El [informe de la primera ejecución](resultados/informe.md) corresponde al paquete anterior a D1–D3. La [campaña provisional](previo/README.md) consta por separado. Queda pendiente la medición de la distribución definitiva. Los tres programas consumen el mismo banco. Las herramientas de este directorio son externas a la biblioteca.

## Ejecutar

Se necesita Linux x86-64 con `taskset`, GCC y G++, Nexo 0.9.0 de la revisión `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, Python 3.12 con las versiones de [requirements.txt](requirements.txt), Rust con Cargo y Eigen 3.4.0. Se usaron GCC 14.2.0, rustc 1.99.1 y Cargo 1.99.1. Los binarios de Nexo y Rust deben estar en `PATH`. `EIGEN_INCLUDE_DIR` apunta al directorio que contiene `Eigen/Core`, por defecto `/usr/include/eigen3`.

Desde la raíz del repositorio, con las dependencias disponibles, una orden genera los datos, compila los tres comparadores, valida todos los componentes, mide, repite las series ruidosas y genera los diagnósticos y el informe.

```sh
python benchmarks/math/ejecutar.py "$(mktemp -d)"
```

Se puede sustituir `$(mktemp -d)` por una ruta nueva para conservar los resultados en un lugar conocido. Dentro quedan `resultados/informe.md`, las muestras, los datos de entrada, los ejecutables y el C emitido. Para la comprobación corta, usa otra carpeta limpia.

```sh
python benchmarks/math/medir.py "$(mktemp -d)" --solo-validar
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

El lanzador usa las dos últimas CPU lógicas disponibles para la serie inicial y una eventual confirmación. Se pueden seleccionar mediante `--cpu` y `--alterno`. En cada serie los tres programas se ejecutan por turnos en una misma CPU, con dos calentamientos por programa, calibración común, prueba de crecimiento al duplicar el trabajo y 15 rondas. Los órdenes comienzan con Nexo, Eigen y nalgebra de forma cíclica. La MAD es la mediana de las desviaciones absolutas respecto de la mediana. Se usa el percentil 90 con interpolación lineal.

Si alguna muestra queda por debajo de 100 ms se recalibra la serie completa. Con MAD superior al 5 % se conservan carga, límites y contadores de CPU antes y después del ensayo y se repiten las 15 rondas. Un segundo exceso deja esa serie inconclusa. La campaña de confirmación usa los mismos ejecutables e insumos, con afinidad diferente y un objetivo de calibración 3,5 veces mayor. Si sigue habiendo una serie inconclusa, el programa termina con error. Los resultados no mezclan muestras de intentos distintos.

El [registro inicial](resultados/resumen.json) y sus [muestras](resultados/muestras.csv) incluyen los intentos descartados. La [confirmación](resultados/confirmación/resumen.json) conserva sus [condiciones](resultados/confirmación/condiciones.json) y [muestras](resultados/confirmación/muestras.csv). El [resumen de selección](resultados/selección.json) contiene una única serie válida por caso.

## Diagnóstico

Todo cociente mayor que 2 activa un ensayo dirigido en los tres programas. Se guardan los costes del [consumidor](resultados/costes.txt) y de la [biblioteca](../../pruebas/math/resultados/costes.txt), huella del C generado y [opciones de las variantes](resultados/diagnóstico/compilación.json). El C completo se regenera con `nexo build --no-hot --emit-c -o "$OUT/nexo.c"` en el consumidor. El lanzador conserva el original y trabaja en una copia.

- En la copia de Nexo se retira la directiva de GCC que activa la vectorización y se compila con `-fno-tree-vectorize`.
- En Eigen se desactivan la vectorización de la biblioteca y la de GCC.
- En Rust se desactiva la autovectorización de LLVM y se restringe la detección de `matrixmultiply` mediante `MMTEST_FEATURE=sse2` en otro directorio de compilación. La ruta de GEMM pierde el despacho a AVX-512.

Las [muestras auxiliares](resultados/diagnóstico/muestras.csv) alternan el binario original y el de control. La ronda 0 es el calentamiento. Se conservan los siete pares siguientes y se compara el cociente de las medianas. Estas variantes sirven para estudiar un mecanismo sobre el mismo dato. Las cifras principales proceden siempre de la compilación optimizada con las opciones comunes.

Una [prueba independiente de selección de ISA](isa/README.md) usa exclusivamente la biblioteca estándar. Documenta la limitación [Nexo#42](https://github.com/Hackerprod/Nexo/issues/42) en las opciones aceptadas por la CLI de Nexo y examina el código que GCC genera para una actualización de vector.
