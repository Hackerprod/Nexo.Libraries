# Nexo.Math 0.1.0 · verificación

La comprobación de la distribución se hizo con Nexo 0.9.0, revisión `b87b8031c08f1e1afec119aa438cf64d5ae7d989`. El bloqueo del consumidor identifica `nexomath` con SHA-256 `b48dc1ad1d6b2043ef5dbe1c4257630928972d2009a896dbf3c17f1fea91666e`. Los [pasos de reproducción](../../pruebas/math/README.md) y la [guía de consumo](../../Nexo.Math/README.md) acompañan los resultados.

## Comprobaciones de distribución

| Entrega | Estado y evidencia |
|---|---|
| M1 · paquete y reducciones | **Verificado**. Manifiesto sin dependencias externas, error común y tipos fijos de orden 2, 3 y 4. Las cinco primeras pruebas de [valores](../../pruebas/math/resultados/pruebas.txt) incluyen ceros con signo, magnitudes extremas y productos. `std.math` y `nexomath` conviven en el consumidor. |
| M2 · geometría | **Verificado**. Pruebas de ejes, signo, orden de composición, bases degeneradas y profundidades 0 y 1. El [consumidor](../../ejemplos/math/espacio.n) comprueba el centro de cámara y 48 pasos de partículas contra sus soluciones analíticas. |
| M3 · almacenamiento y productos | **Verificado**. Vistas y bloques, formas vacías hasta el máximo I64, errores sin escrituras, transpuestas, copia independiente, coeficientes, ruta contigua y resto de filas. Los [cuatro rechazos](../../pruebas/math/resultados/contratos.txt) tienen programas positivos independientes. |
| M4 · álgebra lineal | **Verificado**. Intercambios, pivotes, Cholesky, QR, rango, inversa y sustitución extrema. El determinante diagonal de orden 128 da 1. Hay 120 contrastes externos por factorización, además de los casos mal condicionados y extremos. Los ejemplos resuelven dos cargas y ajustan una recta. |
| M5 · cálculo y probabilidades | **Verificado**. Compensación, probabilidades, semisumas, bisección, Simpson y una [capa densa](../../ejemplos/math/calculo.n) con las tres clases esperadas. |
| M6 · distribución y exactitud | **Verificado**. 26 pruebas de paquete, cinco ejemplos documentales, ocho pruebas de consumidor, seis de contratos y copia aislada. El banco de rendimiento tiene su [informe independiente](../../benchmarks/math/README.md). |

El [registro por etapa](../../pruebas/math/resultados/etapas.json) conserva las pruebas de cada entrega. Las órdenes de `comprobar.py` vuelven a ejecutar todas las puertas de M1 a M5 en una sola revisión. Una copia con los dos proyectos conservó los bloqueos y produjo la misma salida con el intérprete, el ejecutable optimizado y el ejecutable de depuración.

- [Firmas y contratos](../../pruebas/math/resultados/distribución.json). `nexo doc --json` y `nexo doc nm --json` coinciden en 87 funciones y métodos públicos. Todos declaran `no_io`, `no_block` y `no_suspend`. Hay 70 con `no_alloc` y 17 operaciones de creación o resultado dinámico que pueden reservar. Los operadores de traits se comprueban además en el [informe de costes](../../pruebas/math/resultados/costes.txt).
- [Comprobación externa](../../pruebas/math/resultados/costes-contratos.txt). El compilador acredita que los cuatro recorridos de matrices, consulta de factores, cálculo y geometría del consumidor no reservan. Estas garantías describen las llamadas y se distinguen del RSS máximo de los procesos.
- [Confianza](../../pruebas/math/resultados/confianza.txt). El paquete no introduce módulos de confianza ni bibliotecas de C. Nexo atribuye a la biblioteca estándar los servicios `f64_bits`, `f64_of_bits`, `list_append`, `list_room`, `math_sqrt` y `u64_high`.

## Exactitud

El [informe numérico completo](../../pruebas/math/resultados/exactitud.json) registra 1.140 casos y una huella de entradas `4d588aa775510b17116d771416f4dfc740566d4968cf4d20a8685cdda34c3039`. El subconjunto de 75 casos obtuvo salidas idénticas en los tres modos, con SHA-256 `02961ae5cd0d54bed809896e0e648fa03ffe63c8d1eff1bc2319516698abdff5`.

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
| Reconstrucción QR | 185 | 0,52 % |
| Ortogonalidad de Q | 227 | 1,16 % |
| Inversa | 108 | 0,16 % |
| Norma del residuo del ajuste | 152 | 0,78 % |
| Simpson frente a SciPy | 1137 | 1,57 % |

Los porcentajes se redondean hacia arriba a la centésima. En los casos ordinarios, la mayor condición observada fue inferior a 4. En `diag(1,2⁻⁴⁰)`, κ₂ = 2⁴⁰, pivotes 1 y 2⁻⁴⁰, rango 2 y residuo cero. Para `diag(1,ε)`, κ₂ = 2⁵², se obtuvo `SmallPivot(1)` y rango 1 con `RankDeficient(1)`. El caso escalar con cociente exacto 2⁻²⁰²³ devolvió `OutOfRange` en ambas interfaces de resolución, aunque su condición era 1. Las cotas ordinarias no sustituyen esos esperados específicos.

## M6 · comparación en CPU

**Verificado.** Los tres binarios pasaron el contraste de todas las componentes en 20 casos. La [auditoría de las series](../../benchmarks/math/resultados/auditoría.json) recalculó controles y estadísticos de 2.112 registros. Se emplearon 900 muestras para los cocientes, con 15 rondas de tres programas por caso. En la selección final la muestra mínima duró 106,77 ms y la MAD relativa más alta fue 4,75 % redondeada hacia arriba.

El núcleo 4 produjo 15 series aceptadas. En cinco casos la dispersión persistió tras repetir la serie inicial. En un intervalo de unos 110 s de esa campaña, el contador `steal` de la CPU 4 en `/proc/stat` pasó de 2.399 a 3.579 ticks, sin saturación de la cuota del grupo de procesos. Esa espera de la máquina virtual puede contribuir a la variabilidad. Las cinco [series independientes de confirmación](../../benchmarks/math/resultados/confirmación/resumen.json) en el núcleo 3, con mayor duración objetivo, pasaron el límite del 5 %. Cada cociente procede de un único intento completo.

Los [resultados y diagnósticos](../../benchmarks/math/resultados/informe.md) incluyen las 13 series con algún cociente superior a 2. En este equipo los tiempos de Nexo para la multiplicación fija 4×4 fueron similares a Eigen, y la normalización de probabilidades tardó alrededor de la mitad que ambos comparadores. El mayor cociente se observó en el producto rectangular con salida nueva, 4,989 frente a nalgebra. El efecto de la vectorización es medible en los tres programas. No se aisló la contribución individual de comprobaciones, disposición y operaciones del compilador a cada diferencia.

### Segunda ejecución

En un árbol limpio se regeneraron los datos, se recompilaron los tres comparadores y se ejecutó el corpus completo. Las [20 huellas coincidentes](../../pruebas/math/resultados/reproducción.json) incluyen las 13 entradas binarias del banco, su índice y su validación completa, los dos corpus binarios, su manifiesto, las salidas del corpus grande y el informe de exactitud. Esta repetición comprueba entradas y veredictos. Los tiempos dependen de la máquina y la carga.
