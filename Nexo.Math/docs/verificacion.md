# Nexo.Math 0.1.0 · verificación

La comprobación de la distribución se hizo con Nexo 0.9.0, revisión `b87b8031c08f1e1afec119aa438cf64d5ae7d989`. El bloqueo del consumidor identifica `nexomath` con SHA-256 `51c2a34a14fdf1a2ab7d5ab6f315a06da846a6b5f6cba676580aa810c348666b`. Los [pasos de reproducción](../pruebas/README.md) y la [guía de consumo](../README.md) acompañan los resultados.

## Comprobaciones de distribución

| Entrega | Estado y evidencia |
|---|---|
| M1 · paquete y reducciones | **Verificado**. Manifiesto sin dependencias externas, error común y tipos fijos de orden 2, 3 y 4. Las seis pruebas de [valores](../pruebas/resultados/pruebas.txt) incluyen ceros con signo, magnitudes extremas y productos. `std.math` y `nexomath` conviven en el consumidor. |
| M2 · geometría | **Verificado**. Pruebas de ejes, signo, orden de composición, bases degeneradas y profundidades 0 y 1. El [consumidor](../ejemplos/espacio.n) comprueba el centro de cámara y 48 pasos de partículas contra sus soluciones analíticas. |
| M3 · almacenamiento y productos | **Verificado**. Vistas y bloques, formas vacías hasta el máximo I64, errores sin escrituras, transpuestas, copia independiente, coeficientes, ruta contigua y resto de filas. Los [cuatro rechazos](../pruebas/resultados/contratos.txt) tienen programas positivos independientes. |
| M4 · álgebra lineal | **Verificado**. Intercambios, pivotes, Cholesky, QR, rango, inversa y sustitución extrema. El determinante diagonal de orden 128 da 1. Hay 120 contrastes externos por factorización, además de los casos mal condicionados y extremos. Los ejemplos resuelven dos cargas y ajustan una recta. |
| M5 · cálculo y probabilidades | **Verificado**. Compensación, probabilidades, semisumas, bisección, Simpson y una [capa densa](../ejemplos/calculo.n) con las tres clases esperadas. |
| M6 · distribución, exactitud y comparación | **Verificado**. 40 pruebas de paquete, cinco ejemplos documentales, ocho pruebas de consumidor, seis de contratos y copia aislada. Se verificaron los [20 casos del banco principal](../benchmarks/README.md) de `100e811` por equivalencia y se midió de nuevo [QR](../benchmarks/qr/README.md) con el paquete de `3fa3beb`. |

El [registro por etapa](../pruebas/resultados/etapas.json) conserva las pruebas de cada entrega. Las órdenes de `comprobar.py` vuelven a ejecutar todas las puertas de M1 a M5 en una sola revisión. El [inventario histórico del traslado](../pruebas/resultados/traslado.json) asigna un destino único a los 126 archivos de la revisión `bb5d2f0`. La [enmienda de distribución](distribucion.md) conserva el manifiesto en la raíz. Las [54 pruebas recursivas](../pruebas/resultados/pruebas-recursivas.txt) y los [diez ejemplos documentales](../pruebas/resultados/documentación-recursiva.txt) pasaron en la distribución completa y en su copia aislada. La copia mínima con ejemplos pasó 48 pruebas y cinco documentales. La aplicación hermana creó su propio bloqueo con ruta `../Nexo.Math`. Todos los consumidores de ejemplo imprimieron `Nexo.Math 0.1.0` en intérprete y compilación optimizada y de depuración. Los [quince lanzadores con directorio de trabajo](../pruebas/resultados/destinos.json) rechazaron un destino interno antes de escribir. Se alteró un módulo en una copia y el comprobador rechazó el bloqueo obsoleto sin regenerarlo ni modificar los archivos.

- [Firmas y contratos](../pruebas/resultados/distribución.json). `nexo doc --json` y `nexo doc nm --json` coinciden en 87 funciones y métodos públicos. Todos declaran `no_io`, `no_block` y `no_suspend`. Hay 70 con `no_alloc` y 17 operaciones de creación o resultado dinámico que pueden reservar. Los operadores de traits se comprueban además en el [informe de costes](../pruebas/resultados/costes.txt).
- [Comprobación externa](../pruebas/resultados/costes-contratos.txt). El compilador acredita que los cuatro recorridos de matrices, consulta de factores, cálculo y geometría del consumidor no reservan. Estas garantías describen las llamadas y se distinguen del RSS máximo de los procesos.
- [Confianza](../pruebas/resultados/confianza.txt). El paquete no introduce módulos de confianza ni bibliotecas de C. Nexo atribuye a la biblioteca estándar los servicios `f64_bits`, `f64_of_bits`, `list_append`, `list_room`, `math_sqrt` y `u64_high`.

## Exactitud

El [informe numérico completo](../pruebas/resultados/exactitud.json) registra 1.887 casos y una huella de entradas `719c25f44f4fd2f7e94a9583609f568195068e60de0b1ca2e1c4b63bf86efe39`. El subconjunto de 774 casos obtuvo salidas idénticas en los tres modos, con SHA-256 `319e44caff615f9f7810202a53e06e6b0bf4e5bdc9725af38dd81df5167a3b17`.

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

El [muestreo ampliado](../pruebas/resultados/ampliado.json) contiene 21.361 casos. Los 1.942 pequeños coincidieron en los tres modos. Los primeros 3.000, con semilla 20261230, corresponden a D1–D3. Las 1.000 diagonales se comprobaron frente al producto racional y se obtuvieron 683 resultados representables y 317 rechazos. En 1.000 vectores próximos al límite superior hubo 693 normas finitas y 307 infinitas. Los 1.000 ajustes de columnas pequeñas pasaron los controles de [reconstrucción, ortogonalidad, solución y residuo](../pruebas/README.md).

## Revisión de D4

La [segunda revisión](validacion-implementacion.md) encontró tres decisiones erróneas y una proyección casi ortogonal que perdía una componente. El [registro de D4 de la revisión 100e811](../pruebas/resultados/revision-d4.json) conserva los resultados por bits y las huellas de los seis primeros casos de esta familia. El intérprete y las dos compilaciones dieron salidas idénticas. El ajuste directo y el del factor preparado coincidieron en todos los casos.

| Caso | Resultado |
|---|---|
| 1777 · rango | Rango 2, solución [0,9999999999999999, 1] y residuo cero. El cociente de las diagonales exportadas dio bits 4379750637617807361, un paso por encima de 3ε. |
| 1778 · primer pivote | Permutación [0,1], solución [1,0] y residuo cero. |
| 1779 · segundo pivote | Permutación [1,0], solución [0,1] y residuo cero. |
| 1780 y 1781 · proyección | Con A=[s, s·2⁵⁴]ᵀ y b=[s·2¹⁰⁸, 0]ᵀ se obtuvo solución 1. Al permutar las dos filas y sus cargas se conservan la solución y la norma residual. |
| 1782 · dirección inferior a s | Para A=[s,2]ᵀ y b=[M,0]ᵀ, la solución dio bits 4372995238176751615. Se conserva la contribución que se perdería al materializar s/2. |

La [guía de QR](qr.md) explica el tratamiento de los empates, la aplicación de los reflectores y las limitaciones de las componentes sensibles al redondeo. La [batería específica](../pruebas/qr.py) parte de las columnas originales. Gram-Schmidt racional coincide con un segundo oráculo por determinantes en los casos de una o dos columnas. Las pruebas de tres a nueve columnas incluyen matrices de Hadamard, dependencias exactas y un bloque de orden cuatro prestado con transposición.

En el corpus principal hay 89 casos D4. Se obtuvieron 51 ajustes y 38 errores de rango esperados. Los 15.778 casos D4 del corpus ampliado dieron 8.226 ajustes, 7.438 errores de rango y 114 resultados fuera de rango de representación. La [repetición de los seis casos directos](../pruebas/resultados/revision-d5-d6.json) conservó por bits los resultados de D4 en los tres modos.

## Correcciones de D5 y D6

El [informe de esta revisión](../pruebas/resultados/revision-d5-d6.json) registra los controles de los dos fallos. Se verificaron 23.248 casos entre los dos corpus. Las 2.716 entradas pequeñas coincidieron en los tres modos. Los 111 contratos sin reserva, incluidos auxiliares privados y operadores, dieron `verified` y `never` en `nexo check --costs --json`.

**D5.** Cada [reflector](qr.md) usa una escala propia si la parte activa queda en el intervalo subnormal. Se evita el doble redondeo al extraer la diagonal de R. Para los tres ejemplos de D, la norma infinito de QᵀQ−I se calculó sobre las salidas de Nexo en precisión `longdouble`.

| Caso | m | h | Rango | Error de ortogonalidad | Resultado de ambos ajustes |
|---|---:|---:|---:|---:|---|
| 1866 | 3 | 1 | 2 | 2,03·10⁻¹⁷ | [0,0] |
| 1867 | 3 | s | 1 | 2,03·10⁻¹⁷ | `RankDeficient(1)` |
| 1868 | 32 | s | 1 | 1,05·10⁻¹⁶ | `RankDeficient(1)` |

En las 1.902 matrices del tercer dictamen, con idéntica huella de entrada, se pasó de 1.091 fallos de ortogonalidad a cero. El [oráculo ampliado](../pruebas/colas.py) añade 105 casos tras varios pivotes y 576 con colas densas. En los 2.604 casos de D5 se comprobaron rango, pivotes, ortogonalidad, reconstrucción y ambos ajustes. Se obtuvieron una solución y 2.603 rechazos de rango previstos. Las 1.903 diagonales con referencias analíticas coincidieron por bits. También pasaron los lotes independientes de 1.719 casos de pivotes y 4.684 proyecciones de la tercera revisión.

**D6.** [El generador de informes](../benchmarks/informe.py) comprueba el directorio de campaña y cada destino antes de empezar a escribir. La [prueba permanente](../pruebas/destinos.py) cubre el histórico dentro del proyecto, rutas relativas, enlaces y una salida explícita por la API Python. El control positivo regeneró los 18 archivos fuera del proyecto sin cambiar el contenido original.

## M6 · comparaciones verificadas

Cada cociente divide el tiempo de Nexo por el del comparador para la misma tarea. Los extremos de la tabla son los valores mínimo y máximo entre los casos de cada ensayo. Las llamadas públicas incluyen las comprobaciones y reservas propias de cada biblioteca.

| Ensayo | Código medido | Muestras aceptadas | Nexo/Eigen | Nexo/nalgebra |
|---|---|---:|---:|---:|
| [Banco principal](../benchmarks/README.md) | `100e811` | 900 | 0,381–3,683 | 0,511–5,273 |
| [QR de órdenes 16, 48 y 96](../benchmarks/qr/README.md) | `3fa3beb` | 135 | 32,619–38,681 | 15,033–37,714 |

### Banco principal de `100e811`

El banco principal produce la misma imagen de carga que la campaña de `100e811`. La [prueba de equivalencia](../pruebas/equivalencia.py) reconstruye en memoria las huellas de los seis binarios medidos a partir de los actuales y del [registro de diferencias](../pruebas/resultados/equivalencia.json). En las dos compilaciones de Nexo cambian 30 cifras en la tabla de nombres estáticos `.strtab` de cada archivo. Todas están fuera de las páginas de 4 KiB de los segmentos `PT_LOAD`. Los cuatro binarios de Eigen y nalgebra son idénticos. Coinciden las entradas y salidas de los 20 casos principales y de los 14 diagnósticos. El único cambio del controlador de Python afecta a los destinos del informe.

El [informe de los veinte casos](../benchmarks/resultados/informe.md) usa 900 muestras seleccionadas. El [contraste](../benchmarks/resultados/contraste.json) verificó 4.460 registros de todas las fases y 672 registros auxiliares. El mínimo de duración aceptado fue 182.425.222 ns y la mayor MAD relativa, 4,8854 %. Los 14 casos con algún cociente superior a 2 tienen [diagnóstico](../benchmarks/resultados/diagnóstico/resumen.json).

Al duplicar el trabajo se obtuvieron 60 razones de tiempo entre 1,612 y 2,503, con mediana 1,995. Cada razón es la mediana de los controles de crecimiento de un programa y caso en la serie aceptada.

### QR del paquete de `3fa3beb`

Al corregir D5 cambiaron las secciones `.text` del programa Nexo, de la variante ampliada y del control sin vectorización. Se midió de nuevo cada tamaño y se conservaron los datos del QR anterior en `100e811`. La [identidad fijada antes de cronometrar](../pruebas/resultados/identidad-qr.json) coincide con la del [entorno medido](../benchmarks/qr/resultados/entorno.json). Entre `3fa3beb` y la revisión `bb64f3f` usada en el ensayo solo cambió el dictamen de D.

Los tres tamaños pasaron en la primera serie. La [auditoría de QR](../benchmarks/qr/resultados/auditoría.json) reconstruyó 180 registros y 81 auxiliares. La muestra aceptada más corta duró 179.574.727 ns y la MAD relativa máxima fue del 3,8663 %. Al duplicar el trabajo se obtuvieron 9 razones de tiempo entre 1,865 y 2,127, con mediana 1,964. Cada razón es la mediana de los controles de crecimiento de un programa y caso en la serie aceptada.

Las [condiciones](../benchmarks/condiciones.md) documentan la afinidad, la carga y los intervalos de las mediciones. Tras los controles cortos de QR se hizo el perfil instrumentado y después el control de 15 rondas, sin otros cronometrajes simultáneos del proyecto. En los diagnósticos exploratorios de siete tiempos, la MAD relativa superó el 5 % en 3 de los 9 grupos de QR y en 27 de los 84 del banco principal.

En el ensayo aislado de 15 rondas, transformar siempre con precisión ampliada costó entre 8,63 y 37,51 veces el tiempo del algoritmo entregado. La [serie de control](../benchmarks/qr/variantes/resumen.json) tuvo una MAD relativa máxima del 3,2467 %. `Apply` y `Difference` suman del 46,42 % al 64,87 % del tiempo propio en el perfil instrumentado. Los [perfiles](../benchmarks/qr/perfil/control.json) ayudan a ubicar el coste de conservar proyecciones pequeñas. La comparación entre bibliotecas depende también de la disposición de los datos, las reservas y los algoritmos de resolución.

### Antecedentes y límites

El [histórico](../benchmarks/historico/README.md) conserva las tres campañas anteriores. La de `80ee74f` tenía la misma distribución de carpetas pero otro paquete. El C del banco incluía ya funciones de QR. Al corregir D4, el SHA-256 de ese C pasó de `12673013…` a `6407f3fe…` y el del ejecutable Nexo de `00361a6a…` a `2e575443…`. El [registro de la revisión](../pruebas/resultados/revision-d4.json) conserva las huellas completas. Entonces se repitieron las mediciones para los ejecutables de `100e811`.

La selección de ISA de la CLI se documentó por separado en [Nexo#42](https://github.com/Hackerprod/Nexo/issues/42). El [análisis de los acumuladores](../benchmarks/qr/copias/README.md) documenta la falta de una interfaz pública para tres operaciones U64 en [Nexo#48](https://github.com/Hackerprod/Nexo/issues/48) y las copias de arreglos en el C emitido en [Nexo#49](https://github.com/Hackerprod/Nexo/issues/49). El estudio de copias utilizó la emisión de C de `100e811`. Los porcentajes obtenidos al modificar inicializaciones en copias de aquel C se limitan a esa revisión. La campaña nueva utilizó el C emitido por Nexo sin esos cambios. Las pruebas actuales no demostraron otra limitación específica del compilador.

## Reproducción

La [reproducción en una copia limpia](../pruebas/resultados/reproducción.json) comprueba 60 huellas. La [guía de pruebas](../pruebas/README.md) detalla los grupos. El QR de Nexo y su variante de precisión ampliada pasaron, cada uno, [18.471 regresiones](../benchmarks/qr/resultados/regresiones.json) y [126 controles adicionales de 10 a 32 columnas](../pruebas/resultados/bloques.json). La orden con `--binarios --qr` recalcula también la selección, los diagnósticos y el informe del banco principal, audita las series de QR y comprueba de nuevo el ejecutable instrumentado y los tres perfiles.
