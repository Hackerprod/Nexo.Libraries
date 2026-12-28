# Nexo.Math 0.1.0 · verificación

La comprobación de la distribución se hizo con Nexo 0.9.0, revisión `b87b8031c08f1e1afec119aa438cf64d5ae7d989`. El bloqueo del consumidor identifica `nexomath` con SHA-256 `e4ec742e8c4fc1cbc798cb0b606b60c5d748cb58d860e9cc8ba46bebbcdfe6bd`. Los [pasos de reproducción](../pruebas/README.md) y la [guía de consumo](../README.md) acompañan los resultados.

## Comprobaciones de distribución

| Entrega | Estado y evidencia |
|---|---|
| M1 · paquete y reducciones | **Verificado**. Manifiesto sin dependencias externas, error común y tipos fijos de orden 2, 3 y 4. Las seis pruebas de [valores](../pruebas/resultados/pruebas.txt) incluyen ceros con signo, magnitudes extremas y productos. `std.math` y `nexomath` conviven en el consumidor. |
| M2 · geometría | **Verificado**. Pruebas de ejes, signo, orden de composición, bases degeneradas y profundidades 0 y 1. El [consumidor](../ejemplos/espacio.n) comprueba el centro de cámara y 48 pasos de partículas contra sus soluciones analíticas. |
| M3 · almacenamiento y productos | **Verificado**. Vistas y bloques, formas vacías hasta el máximo I64, errores sin escrituras, transpuestas, copia independiente, coeficientes, ruta contigua y resto de filas. Los [cuatro rechazos](../pruebas/resultados/contratos.txt) tienen programas positivos independientes. |
| M4 · álgebra lineal | **Verificado**. Intercambios, pivotes, Cholesky, QR, rango, inversa y sustitución extrema. El determinante diagonal de orden 128 da 1. Hay 120 contrastes externos por factorización, además de los casos mal condicionados y extremos. Los ejemplos resuelven dos cargas y ajustan una recta. |
| M5 · cálculo y probabilidades | **Verificado**. Compensación, probabilidades, semisumas, bisección, Simpson y una [capa densa](../ejemplos/calculo.n) con las tres clases esperadas. |
| M6 · distribución y exactitud | **Verificado**. 31 pruebas de paquete, cinco ejemplos documentales, ocho pruebas de consumidor, seis de contratos y copia aislada. El banco de rendimiento tiene su [informe independiente](../benchmarks/README.md). |

El [registro por etapa](../pruebas/resultados/etapas.json) conserva las pruebas de cada entrega. Las órdenes de `comprobar.py` vuelven a ejecutar todas las puertas de M1 a M5 en una sola revisión. El [inventario del traslado](../pruebas/resultados/traslado.json) asigna un destino único a los 126 archivos de la revisión `bb5d2f0`. La [enmienda de distribución](distribucion.md) conserva el manifiesto en la raíz. Las [45 pruebas recursivas](../pruebas/resultados/pruebas-recursivas.txt) y los [diez ejemplos documentales](../pruebas/resultados/documentación-recursiva.txt) pasaron en la distribución completa y en su copia aislada. La copia mínima con ejemplos pasó 39 pruebas y cinco documentales. La aplicación hermana creó su propio bloqueo con ruta `../Nexo.Math`. Todos los consumidores de ejemplo imprimieron `Nexo.Math 0.1.0` en intérprete y compilación optimizada y de depuración.

- [Firmas y contratos](../pruebas/resultados/distribución.json). `nexo doc --json` y `nexo doc nm --json` coinciden en 87 funciones y métodos públicos. Todos declaran `no_io`, `no_block` y `no_suspend`. Hay 70 con `no_alloc` y 17 operaciones de creación o resultado dinámico que pueden reservar. Los operadores de traits se comprueban además en el [informe de costes](../pruebas/resultados/costes.txt).
- [Comprobación externa](../pruebas/resultados/costes-contratos.txt). El compilador acredita que los cuatro recorridos de matrices, consulta de factores, cálculo y geometría del consumidor no reservan. Estas garantías describen las llamadas y se distinguen del RSS máximo de los procesos.
- [Confianza](../pruebas/resultados/confianza.txt). El paquete no introduce módulos de confianza ni bibliotecas de C. Nexo atribuye a la biblioteca estándar los servicios `f64_bits`, `f64_of_bits`, `list_append`, `list_room`, `math_sqrt` y `u64_high`.

## Exactitud

El [informe numérico completo](../pruebas/resultados/exactitud.json) registra 1.777 casos y una huella de entradas `8d05ad5672801b5faa01d93e38d0fd850962803df19088130fb30989ffe53b72`. El subconjunto de 664 casos obtuvo salidas idénticas en los tres modos, con SHA-256 `3efaeee6aa26ae3daa0d2451c92faaa7dd3e08916a02a0614dc5616bd1676bee`.

La tabla expresa el peor error como porcentaje de su límite en la sección 4 de la propuesta. El identificador parte de cero en el manifiesto reproducible. El límite se calcula con los operandos originales de cada caso.

| Métrica | Caso | Porcentaje del límite |
|---|---:|---:|
| Norma relativa | 681 | 7,21 % |
| Producto de matrices | 526 | 5,67 % |
| Producto matriz-vector | 424 | 4,70 % |
| Suma compensada | 603 | 0,42 % |
| Producto escalar compensado | 1017 | 1,58 % |
| Matriz de rotación | 661 | 6,25 % |
| Probabilidad softmax | 953 | 1,57 % |
| Reconstrucción LU | 75 | 0,15 % |
| Reconstrucción Cholesky | 217 | 0,70 % |
| Reconstrucción QR | 227 | 0,40 % |
| Ortogonalidad de Q | 227 | 1,08 % |
| Inversa | 108 | 0,16 % |
| Norma del residuo del ajuste | 152 | 0,78 % |
| Simpson frente a SciPy | 1137 | 1,57 % |

Los porcentajes se redondean hacia arriba a la centésima. En los casos ordinarios, la mayor condición observada fue inferior a 4. En `diag(1,2⁻⁴⁰)`, κ₂ = 2⁴⁰, pivotes 1 y 2⁻⁴⁰, rango 2 y residuo cero. Para `diag(1,ε)`, κ₂ = 2⁵², se obtuvo `SmallPivot(1)` y rango 1 con `RankDeficient(1)`. El caso escalar con cociente exacto 2⁻²⁰²³ devolvió `OutOfRange` en ambas interfaces de resolución, aunque su condición era 1. Las cotas ordinarias no sustituyen esos esperados específicos.

## Revisión de D1–D3

El [manifiesto](../pruebas/resultados/manifiesto.json) añade 637 casos con esperados previos basados en fracciones. Los casos de la [primera revisión](validacion-implementacion.md) dieron las [mismas trece líneas](../pruebas/resultados/regresiones.txt) con `nexo run --no-hot`, `nexo build --no-hot` y `nexo build --debug --no-hot`.

| Bloque | Corrección y evidencia |
|---|---|
| D1 · 158 ajustes | [QR](../dense/factor.n) opera con escalas binarias independientes para cada columna y cada entrada de b. La mayor norma restante y el rango se comparan en la escala original. En el caso 1140, con s=2⁻¹⁰⁷⁴, se obtuvo rango 1, QᵀQ=0,9999999999999998 y solución 0,9999999999999999 en ambas interfaces. El residuo redondeó a s. Los otros casos incluyen permutaciones, columnas proporcionales y cambios de escala en la matriz o en b. |
| D2 · 314 determinantes | El [producto de pivotes](../dense/factor/product.n) conserva las mantisas enteras cuando la magnitud se aproxima al intervalo subnormal o al desbordamiento. El caso 1362 devolvió bits 1. La malla cubrió 44 magnitudes inferiores a s/2, diez empates y 260 superiores, además de ambos signos y permutaciones. Se comprobaron 184 resultados por bits y 130 errores `OutOfRange`. |
| D3 · 165 normas | La [comparación del límite](../limites.n) suma cuadrados en unidades s² y distingue el máximo M de infinito. El caso 1636 dio bits 9218868437227405311 y QR de rango 1. Los casos 1638 y 1640 añaden ceros hasta tres y cuatro dimensiones. Pasaron 93 normas finitas y 72 desbordamientos. Los casos 1674 y 1680 prueban los empates exactos superior e inferior de M. En 1681, al añadir un componente s al segundo vector, la norma redondea a M. |

El [muestreo ampliado](../pruebas/resultados/ampliado.json) añade 3.000 casos reproducibles con semilla 20261230. Los 1.597 pequeños coincidieron en los tres modos. Las 1.000 diagonales se comprobaron frente al producto racional y se obtuvieron 683 resultados representables y 317 rechazos. En 1.000 vectores próximos al límite superior hubo 693 normas finitas y 307 infinitas. Los 1.000 ajustes de columnas pequeñas pasaron los controles de [reconstrucción, ortogonalidad, solución y residuo](../pruebas/README.md).

## M6 · comparación en CPU

La distribución conserva las huellas de los módulos, mientras que el C generado para el consumidor del banco cambia la tabla `nx_files` en la línea 4. El SHA-256 del C pasó de `d460a3b5…` a `12673013…` y el del programa, de `0bf53855…` a `00361a6a…`. El [inventario](../pruebas/resultados/traslado.json) contiene los valores íntegros. Las [dos campañas anteriores](../benchmarks/historico/README.md) se conservan con sus datos y huellas originales. La selección de ISA de la CLI se documentó en [Nexo#42](https://github.com/Hackerprod/Nexo/issues/42).

La nueva campaña utiliza exclusivamente los ejecutables de la distribución actual. Las tres implementaciones pasaron la validación de todas las componentes de los 20 casos. La [auditoría de tiempos](../benchmarks/resultados/auditoría.json) recalculó sumas y estadísticas de 2.284 registros y seleccionó 900 mediciones en series completas de 15 rondas. La muestra mínima duró 127,60 ms. La mayor MAD relativa, redondeada hacia arriba, fue 4,88 %.

| Campaña | CPU | Casos medidos | Casos aceptados | Registros |
|---|---:|---:|---:|---:|
| Inicial | 1 | 20 | 14 | 1.744 |
| Confirmación | 2 | 6 | 6 | 540 |

Cada campaña posterior se limita a los casos inconclusos de la anterior. Se conservan los intentos previos. En V3-dot, el contador de espera de la CPU virtual (`steal`) pasó de 2.392 a 2.774 ticks entre 03:12:14 y 03:12:51 UTC. La variación de carga es una posible fuente de dispersión.

Los [tiempos por operación](../benchmarks/resultados/informe.md) dieron un cociente máximo de 5,026 en MM-63x97x31-reuso frente a nalgebra y un mínimo de 0,356 en V3-dot frente a Eigen. En 13 casos algún cociente superó 2. Se comprobaron los 624 [registros auxiliares](../benchmarks/resultados/contraste.json) de variantes con vectorización restringida. El efecto medido reúne los cambios de cada variante. Sigue sin aislarse la contribución individual de disposición, copias y comprobaciones en cada diferencia entre bibliotecas.

### Segunda ejecución

En un árbol limpio se regeneraron los datos, se recompilaron los tres comparadores y se ejecutaron ambos corpus completos. Las [29 huellas coincidentes](../pruebas/resultados/reproducción.json) incluyen las 13 entradas binarias del banco, su índice y su validación, cinco archivos de cada corpus, los tres ejecutables del banco y el C emitido por Nexo. La repetición comprueba entradas, programas y veredictos. Los tiempos dependen de la máquina y la carga.
