# Nexo.Math 0.1.0 · verificación

La comprobación de la distribución se hizo con Nexo 0.9.0, revisión `b87b8031c08f1e1afec119aa438cf64d5ae7d989`. El bloqueo del consumidor identifica `nexomath` con SHA-256 `0908a8227a37a237b386246a4f8daa3f202974bf3191f580b03c19afc62ef1d8`. Los [pasos de reproducción](../pruebas/README.md) y la [guía de consumo](../README.md) acompañan los resultados.

## Comprobaciones de distribución

| Entrega | Estado y evidencia |
|---|---|
| M1 · paquete y reducciones | **Verificado**. Manifiesto sin dependencias externas, error común y tipos fijos de orden 2, 3 y 4. Las seis pruebas de [valores](../pruebas/resultados/pruebas.txt) incluyen ceros con signo, magnitudes extremas y productos. `std.math` y `nexomath` conviven en el consumidor. |
| M2 · geometría | **Verificado**. Pruebas de ejes, signo, orden de composición, bases degeneradas y profundidades 0 y 1. El [consumidor](../ejemplos/espacio.n) comprueba el centro de cámara y 48 pasos de partículas contra sus soluciones analíticas. |
| M3 · almacenamiento y productos | **Verificado**. Vistas y bloques, formas vacías hasta el máximo I64, errores sin escrituras, transpuestas, copia independiente, coeficientes, ruta contigua y resto de filas. Los [cuatro rechazos](../pruebas/resultados/contratos.txt) tienen programas positivos independientes. |
| M4 · álgebra lineal | **Verificado**. Intercambios, pivotes, Cholesky, QR, rango, inversa y sustitución extrema. El determinante diagonal de orden 128 da 1. Hay 120 contrastes externos por factorización, además de los casos mal condicionados y extremos. Los ejemplos resuelven dos cargas y ajustan una recta. |
| M5 · cálculo y probabilidades | **Verificado**. Compensación, probabilidades, semisumas, bisección, Simpson y una [capa densa](../ejemplos/calculo.n) con las tres clases esperadas. |
| M6 · distribución y exactitud | **Verificado**. 36 pruebas de paquete, cinco ejemplos documentales, ocho pruebas de consumidor, seis de contratos y copia aislada. El banco de rendimiento tiene su [informe independiente](../benchmarks/README.md). |

El [registro por etapa](../pruebas/resultados/etapas.json) conserva las pruebas de cada entrega. Las órdenes de `comprobar.py` vuelven a ejecutar todas las puertas de M1 a M5 en una sola revisión. El [inventario histórico del traslado](../pruebas/resultados/traslado.json) asigna un destino único a los 126 archivos de la revisión `bb5d2f0`. La [enmienda de distribución](distribucion.md) conserva el manifiesto en la raíz. Las [50 pruebas recursivas](../pruebas/resultados/pruebas-recursivas.txt) y los [diez ejemplos documentales](../pruebas/resultados/documentación-recursiva.txt) pasaron en la distribución completa y en su copia aislada. La copia mínima con ejemplos pasó 44 pruebas y cinco documentales. La aplicación hermana creó su propio bloqueo con ruta `../Nexo.Math`. Todos los consumidores de ejemplo imprimieron `Nexo.Math 0.1.0` en intérprete y compilación optimizada y de depuración. Los [trece lanzadores con directorio de trabajo](../pruebas/resultados/revision-d4.json) rechazaron un destino interno antes de escribir. Se alteró un módulo en una copia y el comprobador rechazó el bloqueo obsoleto sin regenerarlo ni modificar los archivos.

- [Firmas y contratos](../pruebas/resultados/distribución.json). `nexo doc --json` y `nexo doc nm --json` coinciden en 87 funciones y métodos públicos. Todos declaran `no_io`, `no_block` y `no_suspend`. Hay 70 con `no_alloc` y 17 operaciones de creación o resultado dinámico que pueden reservar. Los operadores de traits se comprueban además en el [informe de costes](../pruebas/resultados/costes.txt).
- [Comprobación externa](../pruebas/resultados/costes-contratos.txt). El compilador acredita que los cuatro recorridos de matrices, consulta de factores, cálculo y geometría del consumidor no reservan. Estas garantías describen las llamadas y se distinguen del RSS máximo de los procesos.
- [Confianza](../pruebas/resultados/confianza.txt). El paquete no introduce módulos de confianza ni bibliotecas de C. Nexo atribuye a la biblioteca estándar los servicios `f64_bits`, `f64_of_bits`, `list_append`, `list_room`, `math_sqrt` y `u64_high`.

## Exactitud

El [informe numérico completo](../pruebas/resultados/exactitud.json) registra 1.866 casos y una huella de entradas `a94de265b999efd6de4538e7e15b68356055c1745cf72096732aeb8e40f7f6db`. El subconjunto de 753 casos obtuvo salidas idénticas en los tres modos, con SHA-256 `8f364e01828580e42547452c149fdcd5ce8f6a5f946bbbbdd2b2b3f396a8f839`.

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
| Reconstrucción QR | 77 | 0,17 % |
| Ortogonalidad de Q | 332 | 0,31 % |
| Inversa | 108 | 0,16 % |
| Norma del residuo del ajuste | 152 | 0,78 % |
| Simpson frente a SciPy | 1137 | 1,57 % |

Los porcentajes se redondean hacia arriba a la centésima. En los casos ordinarios, la mayor condición observada fue inferior a 4. En `diag(1,2⁻⁴⁰)`, κ₂ = 2⁴⁰, pivotes 1 y 2⁻⁴⁰, rango 2 y residuo cero. Para `diag(1,ε)`, κ₂ = 2⁵², se obtuvo `SmallPivot(1)` y rango 1 con `RankDeficient(1)`. El caso escalar con cociente exacto 2⁻²⁰²³ devolvió `OutOfRange` en ambas interfaces de resolución, aunque su condición era 1. Las cotas ordinarias no sustituyen esos esperados específicos.

## Revisión de D1–D3

El [manifiesto](../pruebas/resultados/manifiesto.json) añade 637 casos con esperados previos basados en fracciones. Los casos de la [primera revisión](validacion-implementacion.md) dieron las [mismas trece líneas](../pruebas/resultados/regresiones.txt) con `nexo run --no-hot`, `nexo build --no-hot` y `nexo build --debug --no-hot`.

| Bloque | Corrección y evidencia |
|---|---|
| D1 · 158 ajustes | [QR](../dense/factor.n) opera con escalas binarias independientes para cada columna y cada entrada de b. La mayor norma restante y el rango se comparan en la escala original. En el caso 1140, con s=2⁻¹⁰⁷⁴, se obtuvo rango 1, QᵀQ=1 y solución 0,9999999999999999 en ambas interfaces. El residuo redondeó a s. Los otros casos incluyen permutaciones, columnas proporcionales y cambios de escala en la matriz o en b. |
| D2 · 314 determinantes | El [producto de pivotes](../dense/factor/product.n) conserva las mantisas enteras cuando la magnitud se aproxima al intervalo subnormal o al desbordamiento. El caso 1362 devolvió bits 1. La malla cubrió 44 magnitudes inferiores a s/2, diez empates y 260 superiores, además de ambos signos y permutaciones. Se comprobaron 184 resultados por bits y 130 errores `OutOfRange`. |
| D3 · 165 normas | La [comparación del límite](../limites.n) suma cuadrados en unidades s² y distingue el máximo M de infinito. El caso 1636 dio bits 9218868437227405311 y QR de rango 1. Los casos 1638 y 1640 añaden ceros hasta tres y cuatro dimensiones. Pasaron 93 normas finitas y 72 desbordamientos. Los casos 1674 y 1680 prueban los empates exactos superior e inferior de M. En 1681, al añadir un componente s al segundo vector, la norma redondea a M. |

El [muestreo ampliado](../pruebas/resultados/ampliado.json) contiene 18.778 casos. Los 1.857 pequeños coincidieron en los tres modos. Los primeros 3.000, con semilla 20261230, corresponden a D1–D3. Las 1.000 diagonales se comprobaron frente al producto racional y se obtuvieron 683 resultados representables y 317 rechazos. En 1.000 vectores próximos al límite superior hubo 693 normas finitas y 307 infinitas. Los 1.000 ajustes de columnas pequeñas pasaron los controles de [reconstrucción, ortogonalidad, solución y residuo](../pruebas/README.md).

## Revisión de D4

La [segunda revisión](validacion-implementacion.md) encontró tres decisiones erróneas y una proyección casi ortogonal que perdía una componente. El [registro de D4](../pruebas/resultados/revision-d4.json) conserva los resultados por bits y las huellas de los seis primeros casos de esta familia. El intérprete y las dos compilaciones dieron salidas idénticas. El ajuste directo y el del factor preparado coincidieron en todos los casos.

| Caso | Resultado |
|---|---|
| 1777 · rango | Rango 2, solución [0,9999999999999999, 1] y residuo cero. El cociente de las diagonales exportadas dio bits 4379750637617807361, un paso por encima de 3ε. |
| 1778 · primer pivote | Permutación [0,1], solución [1,0] y residuo cero. |
| 1779 · segundo pivote | Permutación [1,0], solución [0,1] y residuo cero. |
| 1780 y 1781 · proyección | Con A=[s, s·2⁵⁴]ᵀ y b=[s·2¹⁰⁸, 0]ᵀ se obtuvo solución 1. Al permutar las dos filas y sus cargas se conservan la solución y la norma residual. |
| 1782 · dirección inferior a s | Para A=[s,2]ᵀ y b=[M,0]ᵀ, la solución dio bits 4372995238176751615. Se conserva la contribución que se perdería al materializar s/2. |

La [guía de QR](qr.md) explica el tratamiento de los empates, la aplicación de los reflectores y las limitaciones de las componentes sensibles al redondeo. La [batería específica](../pruebas/qr.py) parte de las columnas originales. Gram-Schmidt racional coincide con un segundo oráculo por determinantes en los casos de una o dos columnas. Las pruebas de tres a nueve columnas incluyen matrices de Hadamard, dependencias exactas y un bloque de orden cuatro prestado con transposición.

En el corpus principal hay 89 casos D4. Se obtuvieron 51 ajustes y 38 errores de rango esperados. Los 15.778 casos D4 del corpus ampliado dieron 8.226 ajustes, 7.438 errores de rango y 114 resultados fuera de rango de representación. En ambas ejecuciones se verificaron 20.644 casos de todas las familias. Las 2.610 entradas del subconjunto pequeño coincidieron en los tres modos. Los [110 contratos sin reserva](../pruebas/resultados/revision-d4.json), incluidos auxiliares privados y operadores, dieron `verified` y `never` en `nexo check --costs --json`.

## M6 · comparación en CPU

El [histórico](../benchmarks/historico/README.md) conserva las tres campañas anteriores. La de `80ee74f` tenía la misma distribución de carpetas pero otro paquete. El C del banco incluía ya funciones de QR. Al corregir D4, el SHA-256 de ese C pasó de `12673013…` a `6407f3fe…` y el del ejecutable Nexo de `00361a6a…` a `2e575443…`. El [registro de la revisión](../pruebas/resultados/revision-d4.json) conserva las huellas completas. Se repitieron las mediciones para los ejecutables actuales. La selección de ISA de la CLI se documentó por separado en [Nexo#42](https://github.com/Hackerprod/Nexo/issues/42). El [análisis de los acumuladores](../benchmarks/qr/copias/README.md) documenta la falta de una interfaz pública para tres operaciones U64 en [Nexo#48](https://github.com/Hackerprod/Nexo/issues/48) y las copias de arreglos en el C emitido en [Nexo#49](https://github.com/Hackerprod/Nexo/issues/49).

El [informe de los veinte casos](../benchmarks/resultados/informe.md) usa 900 muestras seleccionadas. El [contraste](../benchmarks/resultados/contraste.json) verificó 4.460 registros de todas las fases y 672 registros auxiliares. El mínimo de duración aceptado fue 182.425.222 ns y la mayor MAD relativa, 4,8854 %. Los 14 casos con algún cociente superior a 2 tienen [diagnóstico](../benchmarks/resultados/diagnóstico/resumen.json).

En las series aceptadas, al duplicar el trabajo, las 60 razones de tiempo por programa y caso quedaron entre 1,612 y 2,503, con mediana 1,995. Cada razón corresponde a la mediana del registro `crecimiento` de ese programa.

Cada cociente divide el tiempo de Nexo por el tiempo del comparador. El intervalo abarca los casos indicados y no es un intervalo de confianza.

| Ensayo | Muestras aceptadas | Nexo/Eigen | Nexo/nalgebra |
|---|---:|---:|---:|
| [Banco principal](../benchmarks/README.md) | 900 | 0,381–3,683 | 0,511–5,273 |
| [QR de órdenes 16, 48 y 96](../benchmarks/qr/README.md) | 135 | 32,703–38,008 | 15,086–36,530 |

El [control de QR](../benchmarks/qr/resultados/auditoría.json) reconstruyó 780 registros y 81 auxiliares. La mayor MAD relativa aceptada fue 4,1029 % y la duración mínima, 630.309.079 ns. Los diagnósticos exploratorios de siete tiempos tuvieron [dispersión superior al 5 %](../benchmarks/condiciones.md) en 5 de los 9 grupos de QR y en 27 de los 84 del banco principal. En el [ensayo aislado de 15 rondas](../benchmarks/qr/variantes/resumen.json), transformar siempre con precisión ampliada costó entre 8,61 y 37,08 veces el tiempo del candidato. El perfil instrumentado concentra entre un 47,70 % y un 64,94 % del tiempo propio en dos funciones de la biblioteca que conservan las proyecciones pequeñas.

Al inicializar en destino los dos arreglos de `Zero` y el arreglo de `Difference` sobre copias del C emitido, la mediana por llamada se redujo un 26,97 %, un 23,32 % y un 16,11 % en órdenes 16, 48 y 96. Se comprobaron las salidas por bits. Los binarios de la distribución conservan el C original.

Las [condiciones de carga](../benchmarks/condiciones.md) registran intervalos, núcleos e intentos de cada campaña. Los casos inconclusos por dispersión se repitieron en series independientes. Las comparaciones miden el comportamiento de las llamadas públicas y sus garantías respectivas. Además de #42, #48 y #49, estos ensayos no demostraron otra limitación específica del compilador.

### Segunda ejecución

La [reproducción en una copia limpia](../pruebas/resultados/reproducción.json) comprueba 50 huellas. Las 29 del banco principal y los dos corpus incluyen 13 entradas binarias, el índice y la validación del banco, cinco archivos por corpus, tres ejecutables y el C emitido. Las 16 de QR comprenden tres entradas, tres registros de datos y veredictos, siete ejecutables y tres archivos C. Otras cinco identifican las entradas, las tres salidas y el informe de los [126 controles adicionales de 10 a 32 columnas](../pruebas/resultados/bloques.json). Las mediciones de tiempo dependen de la máquina y de la carga.
