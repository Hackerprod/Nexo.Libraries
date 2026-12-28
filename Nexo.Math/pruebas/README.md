# Comprobaciones de Nexo.Math

Todas las órdenes de esta guía se ejecutan desde `Nexo.Math/`. Requieren Nexo 0.9.0, un compilador de C y Python 3.12. El directorio de trabajo se crea fuera del árbol versionado.

```sh
OUT=$(mktemp -d)
python -B pruebas/comprobar.py "$OUT/distribucion"
```

Se comprueban primero los cuatro bloqueos de consumidores, sus rutas, versión y huella, y el de la raíz sin dependencias. La orden compara la documentación completa de la biblioteca y del alias, revisa costes, confianza y formato, y ejecuta la suite recursiva y las pruebas independientes. Procesa también una copia íntegra sin Git ni compilador dentro del árbol, una copia mínima con `ejemplos/` y una aplicación hermana con bloqueo propio que apunta a `../Nexo.Math`. Se contrasta la salida interpretada, optimizada y de depuración con `--no-hot`. Se comprueba que todos los archivos se conservan. Los ejecutables y registros quedan en el directorio indicado.

Los negativos en `contratos/` se ejecutan con `nexo test`. También se exige un único diagnóstico con el código y la línea correspondientes mediante `nexo check archivo.n --json`. El comprobador ejecuta por separado cada programa válido en el mismo proyecto.

| Regla | Rechazo esperado | Programa válido |
|---|---|---|
| Construcción privada | `privado.n` · NX-E1308 | `publico.n` llama a `FromRows`. |
| Préstamos simultáneos | `alias.n` · NX-E1105 | `separado.n` utiliza una matriz distinta como destino. |
| Vista que sobrevive a su dueño | `escapa.n` · NX-E1318 | `prestado.n` recibe el propietario por `view` y devuelve la vista con `from`. |
| Coste de materialización | `reserva.n` · NX-E0412 | `copia.n` permite reservar. |

## Protección de destinos

Con las dependencias Python de la distribución instaladas, ejecuta el [control de D6](destinos.py) en un directorio nuevo.

```sh
python -B pruebas/destinos.py "$OUT/destinos"
```

La prueba obtiene la lista de entradas de órdenes a partir del árbol sintáctico de cada programa Python. Conserva una copia desechable y comprueba su contenido, marcas de modificación y directorios vacíos. Los [15 lanzadores](resultados/destinos.json) deben rechazar un destino interno antes de escribir. Para `benchmarks/informe.py` se prueban también el histórico, la raíz, una ruta relativa, un enlace externo al histórico, la redirección de todo el directorio de salida, de un subdirectorio o de un archivo y una salida explícita por la función `report`. El control positivo reconstruye fuera del proyecto los 18 archivos del informe histórico de traslado. Se comprueba además que un bloqueo de ejemplo obsoleto se rechaza sin regenerarlo.

## Corpus diferencial

La verificación amplia requiere NumPy 2.3.5 y SciPy 1.17.0. Se ejecutó en Linux x86-64 con `longdouble` de al menos 64 bits significativos. El paquete de Nexo no depende de estas herramientas.

```sh
python -m venv "$OUT/venv"
"$OUT/venv/bin/python" -m pip install -r pruebas/requirements.txt
"$OUT/venv/bin/python" -B pruebas/verificar.py "$OUT/oraculo"
```

El programa genera el conjunto completo y el subconjunto pequeño antes de llamar a Nexo. El [manifiesto](resultados/manifiesto.json) fija grupo, familia, dimensiones, posición, semilla y SHA-256 de cada caso. Los casos extremos tienen su regla de decisión escrita de antemano. Se pueden repetir las órdenes del informe sustituyendo `$OUT` por la ruta absoluta de `oraculo` desde `pruebas/corpus/`.

- Cada registro binario comienza por cuatro palabras `U64` en orden de bytes de menor a mayor peso. Indican operación, m, n y k. Siguen los operandos en precisión doble y orden de filas. El consumidor emite una palabra decimal por componente mediante `math.Bits`. Los índices y errores se emiten también en líneas independientes.
- Se usan dos secuencias PCG64, con semillas 20261228 para sistemas y 20261229 para el resto del corpus aleatorio. Las dimensiones incluyen 1, 2, 3, 4, 7, 8, 15, 16, 17, 31, 32 y 33. El subconjunto pequeño cubre todas las familias, errores y regresiones críticas.
- Los sistemas ordinarios se construyen con diagonal dominante, suma de Gram y diagonal positiva, o diseño con diagonal reforzada. Las escalas se sitúan entre 2⁻⁸ y 2⁸, con dimensión máxima de 37 filas y 33 columnas. Los pivotes y resultados se comprueban con SciPy. El programa exige además κ₂ ≤ 1000. Las formas mal condicionadas y los cocientes extremos tienen casos separados.
- Los productos ordinarios usan escalas recíprocas entre 2⁻⁸⁰ y 2⁸⁰ sobre mantisas aleatorias en [−1,1]. Un producto no nulo mide al menos 2⁻¹⁰⁴. Se comprueban también los rangos de cada producto y acumulador de la secuencia de referencia. Los casos de subdesbordamiento se generan de forma explícita en el grupo de extremos.
- `Fraction.from_float` fija la suma y el tamaño absolutos exactos de los términos. El oráculo IEEE redondea cada producto y cada suma por separado, con reglas explícitas de ceros con signo, infinito y NaN. Para las reducciones compensadas se compara con la suma racional de los términos ya redondeados y con `math.fsum`. `Decimal.from_float` con precisión creciente determina la referencia de las normas. Las semisumas proceden de una sola conversión desde la fracción exacta.
- `scipy.linalg` contrasta sistemas y ajustes, `scipy.spatial.transform.Rotation` los giros, `scipy.special` las probabilidades y `scipy.integrate` la integración. Se comprueban rangos, permutaciones, reconstrucciones, ortogonalidad, residuos, soluciones y determinantes. Para valores no finitos se exige la clase o signo esperado y en controles ordinarios se rechaza cualquier NaN.

El informe `exactitud.json` incluye el peor caso por métrica, los límites y las huellas. Los archivos de referencia están en [resultados](resultados/). El detalle de los criterios está en [la propuesta](../docs/propuesta.md) y el resumen de la entrega en [la verificación](../docs/verificacion.md).

## Regresiones en los límites de representación

El [oráculo de fronteras](fronteras.py) genera 637 casos fijos, el [oráculo de pivoteo](qr.py) añade otros 89 y los [controles de colas](colas.py) incorporan 21. Con ellos, el corpus principal reúne 1.887 casos. El [informe ampliado](resultados/ampliado.json) corresponde a las 21.361 entradas de la orden siguiente. Incluye 1.000 por familia D1–D3 con `random.Random(20261230)`, 15.778 para D4 y 2.583 para D5.

```sh
"$OUT/venv/bin/python" -B pruebas/verificar.py "$OUT/ampliado" --ampliado
```

Cada ejecución escribe primero el manifiesto con todas las entradas identificadas, los errores tipados esperados y las referencias numéricas por bits. En ambas se contrastan las salidas del subconjunto pequeño en el intérprete, la compilación optimizada y la de depuración. La compilación optimizada procesa además el conjunto entero.

| Código | Datos y criterio |
|---|---|
| 18 · D1 | A de una o dos columnas seguida de b. Se calcula el ajuste analítico sobre fracciones exactas, incluida la proyección del residuo. Se comprueban rango, permutación, Q, R, solución y residuo. Las dos interfaces de ajuste deben coincidir por bits. Para los casos axiales, k=1, se exigen además los bits exactos del oráculo. |
| 19 · D2 | Matriz diagonal con posibles cambios de signo y permutaciones de filas. Se cuenta la paridad de las inversiones y se convierte a F64 el producto racional una sola vez. El resultado debe coincidir por bits o dar `OutOfRange` cuando redondee a cero o infinito. |
| 20 · D3 | Vector de dos a cuatro elementos. Se verifican la norma fija y la dinámica, QR de la columna y el ajuste tomando esa columna como segundo miembro. La raíz de la suma de cuadrados se aproxima en decimal y se decide el redondeo comparando cuadrados de puntos medios racionales. En el máximo, sus empates y el desbordamiento se exige coincidencia por bits. |
| 21 · D4 | A de una a nueve columnas seguida de b. Gram-Schmidt sin normalizar calcula con fracciones el primer máximo actual, el rango por cuadrados, la solución por sustitución y el residuo. En una y dos columnas se exige además acuerdo previo con las fórmulas de determinantes de D1. |
| 21 · D5 | De dos a veinte columnas y hasta cuarenta filas. Se contrastan primero el rango y el orden de Gram-Schmidt con complementos de Schur racionales. Las direcciones conocidas se calculan a partir de razones exactas de cuadrados. Se corrige el signo de cada columna de Q según la diagonal de R y se comprueba la magnitud de esa diagonal por bits. |

En todos los registros 18, 20 y 21 que admiten la factorización, el valor absoluto de la primera diagonal debe coincidir por bits con la mayor norma redondeada al par. Se incluyen las normas subnormales.

Los datos D4 cubren las dos orientaciones de cada columna, escalas próximas a s y M, intercambios de fila, cancelaciones entre términos de distinto orden, columnas casi proporcionales o casi ortogonales y un paso a cada lado del umbral. El generador de perturbaciones usa `random.Random(793789)`. La muestra de tres a nueve columnas usa `numpy.random.default_rng(511679)`. Incluye 200 bloques extremos, 120 matrices densas, 180 matrices de Hadamard reordenadas y 150 dependencias exactas. El ajuste se contrasta en las dos interfaces, incluida cada carga no nula. El [detalle de QR](../docs/qr.md) explica cómo interpretar el rango y los límites de precisión.

Sea s=2⁻¹⁰⁷⁴, ε=2⁻⁵² y t=128mε. En estas matrices pequeñas la ortogonalidad de Q admite t en norma infinito. La reconstrucción de la matriz permutada admite t·‖A‖∞ + ns/2, incluida la cuantización de R al extraerla. Cada componente de solución admite el mayor entre dos pasos subnormales y t por la magnitud de referencia. Una componente no nula debe conservarse. La norma del residuo admite 2t·(‖A‖F·‖x‖₂ + ‖b‖₂) + s/2. Las cotas del grupo ordinario permanecen independientes.

## Colas subnormales de QR

En los casos 1866 a 1886 hay primeras componentes de orden ordinario con colas iguales a s o múltiplos de s. Se incluyen varias escalas de columna, pivotes oblicuos, intercambios y una columna proporcional. El grupo ampliado de D5 se genera en este orden.

| Índices en el ampliado | Familia y control |
|---|---|
| 18778–20679 | Malla de 1.902 matrices de la [tercera revisión](../docs/validacion-implementacion.md). Comprende 864 casos de primer pivote axial, 270 de varias columnas con colas superpuestas y 768 con pivote oblicuo en todas las permutaciones de cuatro filas. |
| 20680–20784 | 105 matrices con uno a dieciséis pivotes previos de direcciones (3,4) con soportes disjuntos, seguidos de una, dos o cuatro colas. PCG64 con semilla 907579 permuta filas y columnas y genera cargas y signos. |
| 20785–21360 | 576 matrices con dos a diez columnas, colas densas de signos mixtos, dependencias y escalas iniciales de 2⁻⁸²² a 2¹⁰¹⁹. PCG64 con semilla 1193 genera los múltiplos de s, permutaciones y cargas. |

La ortogonalidad y la reconstrucción se verifican incluso en rango deficiente. En los 1.903 controles con dirección conocida se exige también que la distancia máxima a la dirección normalizada sea a lo sumo t. Se conserva el [detalle de las tres ejecuciones](resultados/revision-d5-d6.json) de las 21 entradas principales y de los seis casos directos de D4. El [informe de QR](../benchmarks/qr/resultados/regresiones.json) añade la comparación entre el algoritmo normal y el que fuerza la transformación ampliada.

## Pivotes tardíos con 10 a 32 columnas

El [control adicional](bloques.py) construye 126 matrices mediante columnas de Hadamard de longitud m, la primera potencia de dos mayor o igual al número de columnas. La columna inicial es 4h₀. Las demás contienen un término común h₀/8 y una columna ortogonal de peso 2+i/32, salvo las dos últimas, con peso 1. Se permutan filas y columnas con PCG64 y semilla 289371. Se ensayan escalas 2⁻⁸⁰⁰, 1 y 2⁸⁰⁰.

- En 54 entradas se mueve la primera componente de la última columna cero o un paso de representación. Tras retirar las direcciones anteriores, la diferencia de cuadrados de las dos últimas normas, antes de escalar, es 2δ + δ²‖Pe₀‖², donde δ es el paso con signo y P la proyección sobre el complemento del prefijo. El signo de δ decide el pivote. Con δ=0 se respeta el orden dejado por los intercambios.
- En 54 entradas se cambia la última columna por d·h, con d igual a 4mε o a uno de sus vecinos. El rango es completo únicamente para el vecino superior.
- En 18 entradas se sustituye la última columna por la suma de otras dos y se exige un defecto de rango de una unidad.

Se verifican rango y pivotes contra fracciones exactas, con un segundo cálculo analítico del rango en las 126 entradas y del orden en las primeras dos familias. Las cargas son combinaciones con signos aleatorios salvo en la familia de rango, que usa cero para aislar la decisión. La [ejecución](resultados/bloques.json) contrasta ambos métodos de ajuste, la factorización y la solución del código entregado y de la variante que fuerza la transformación ampliada. Se exige salida idéntica en el binario optimizado y en depuración para el código entregado.

## Reproducción en una copia independiente

Con las dependencias del [banco](../benchmarks/README.md) disponibles, la orden siguiente trabaja en una copia aislada de la distribución. Ejecuta la verificación funcional de ambos bancos con `--solo-validar` y contrasta [60 huellas](resultados/reproducción.json). Para comparar binarios hace falta el mismo entorno de compilación en Linux x86-64.

| Opciones | Huellas comprobadas |
|---|---|
| Sin opciones | 27 de distribución, protección de destinos, ambos corpus, entradas y validación del banco. |
| `--binarios` | 11 más para los seis comparadores principales y de diagnóstico, sus dos archivos C, el dato y el control de disposición y la [equivalencia de carga](resultados/equivalencia.json). |
| `--qr` | 11 más para los datos y resultados de QR, las regresiones y los bloques de 10 a 32 columnas. |
| `--binarios --qr` | Otras 11 de la [identidad de QR](resultados/identidad-qr.json), siete ejecutables y tres archivos C. |

```sh
"$OUT/venv/bin/python" -B pruebas/reproducir.py "$OUT/repeticion" --binarios --qr
```

Con `--binarios` se reconstruyen además la selección, los controles, los estadísticos y el informe del [banco principal de 100e811](../benchmarks/README.md). Los tiempos permanecen ligados a los seis ejecutables de aquel registro. Con `--binarios --qr` se contrastan también los identificadores con el [entorno de la nueva medición](../benchmarks/qr/resultados/entorno.json), se auditan los datos de QR y de las variantes de 15 rondas y se recompila el ejecutable instrumentado. Este último control necesita `nm` de GNU Binutils y comprueba el mapa de símbolos, los tres perfiles y sus sumas de control sin repetir los cronometrajes.
