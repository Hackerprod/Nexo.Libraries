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

El [oráculo de fronteras](fronteras.py) genera 637 casos fijos y el [oráculo de pivoteo](qr.py) añade otros 89. Con ellos, el corpus principal reúne 1.866 casos. El [informe ampliado](resultados/ampliado.json) corresponde a las 18.778 entradas de la orden siguiente. Incluye 1.000 por familia D1–D3 con `random.Random(20261230)` y 15.778 para D4.

```sh
"$OUT/venv/bin/python" -B pruebas/verificar.py "$OUT/ampliado" --ampliado
```

Cada ejecución escribe primero el manifiesto con todas las entradas identificadas, los errores tipados esperados y las referencias numéricas por bits. En ambas se contrastan las salidas del subconjunto pequeño en el intérprete, la compilación optimizada y la de depuración. La compilación optimizada procesa además el conjunto entero.

| Código | Datos y criterio |
|---|---|
| 18 · D1 | A de una o dos columnas seguida de b. Se calcula el ajuste analítico sobre fracciones exactas, incluida la proyección del residuo. Se comprueban rango, permutación, Q, R, solución y residuo. Las dos interfaces de ajuste deben coincidir por bits. Para los casos axiales, k=1, se exigen además los bits exactos del oráculo. |
| 19 · D2 | Matriz diagonal con posibles cambios de signo y permutaciones de filas. Se cuenta la paridad de las inversiones y se convierte a F64 el producto racional una sola vez. El resultado debe coincidir por bits o dar `OutOfRange` cuando redondee a cero o infinito. |
| 20 · D3 | Vector de dos a cuatro elementos. Se verifican la norma fija y la dinámica, QR de la columna y el ajuste tomando esa columna como segundo miembro. La raíz de la suma de cuadrados se aproxima en decimal y se decide el redondeo comparando cuadrados de puntos medios racionales. En el máximo, sus empates y el desbordamiento se exige coincidencia por bits. |
| 21 · D4 | A de una a nueve columnas seguida de b. Gram-Schmidt sin normalizar calcula con fracciones el primer máximo actual, el rango por cuadrados, la solución por sustitución y el residuo. En una y dos columnas se exige además acuerdo previo con las fórmulas de determinantes de D1. Se exige la primera diagonal en valor absoluto por bits cuando su norma es normal. |

Los datos D4 cubren las dos orientaciones de cada columna, escalas próximas a s y M, intercambios de fila, cancelaciones entre términos de distinto orden, columnas casi proporcionales o casi ortogonales y un paso a cada lado del umbral. El generador de perturbaciones usa `random.Random(793789)`. La muestra de tres a nueve columnas usa `numpy.random.default_rng(511679)`. Incluye 200 bloques extremos, 120 matrices densas, 180 matrices de Hadamard reordenadas y 150 dependencias exactas. El ajuste se contrasta en las dos interfaces, incluida cada carga no nula. El [detalle de QR](../docs/qr.md) explica cómo interpretar el rango y los límites de precisión.

Sea s=2⁻¹⁰⁷⁴, ε=2⁻⁵² y t=128mε. En estas matrices pequeñas la ortogonalidad de Q admite t en norma infinito. La reconstrucción de la matriz permutada admite t·‖A‖∞ + ns/2, incluida la cuantización de R al extraerla. Cada componente de solución admite el mayor entre dos pasos subnormales y t por la magnitud de referencia. Una componente no nula debe conservarse. La norma del residuo admite 2t·(‖A‖F·‖x‖₂ + ‖b‖₂) + s/2. Las cotas del grupo ordinario permanecen independientes.

## Pivotes tardíos con 10 a 32 columnas

El [control adicional](bloques.py) construye 126 matrices mediante columnas de Hadamard de longitud m, la primera potencia de dos mayor o igual al número de columnas. La columna inicial es 4h₀. Las demás contienen un término común h₀/8 y una columna ortogonal de peso 2+i/32, salvo las dos últimas, con peso 1. Se permutan filas y columnas con PCG64 y semilla 289371. Se ensayan escalas 2⁻⁸⁰⁰, 1 y 2⁸⁰⁰.

- En 54 entradas se mueve la primera componente de la última columna cero o un paso de representación. Tras retirar las direcciones anteriores, la diferencia de cuadrados de las dos últimas normas, antes de escalar, es 2δ + δ²‖Pe₀‖², donde δ es el paso con signo y P la proyección sobre el complemento del prefijo. El signo de δ decide el pivote. Con δ=0 se respeta el orden dejado por los intercambios.
- En 54 entradas se cambia la última columna por d·h, con d igual a 4mε o a uno de sus vecinos. El rango es completo únicamente para el vecino superior.
- En 18 entradas se sustituye la última columna por la suma de otras dos y se exige un defecto de rango de una unidad.

Se verifican rango y pivotes contra fracciones exactas, con un segundo cálculo analítico del rango en las 126 entradas y del orden en las primeras dos familias. Las cargas son combinaciones con signos aleatorios salvo en la familia de rango, que usa cero para aislar la decisión. La [ejecución](resultados/bloques.json) contrasta ambos métodos de ajuste, la factorización y la solución del código entregado y de la variante que fuerza la transformación ampliada. Se exige salida idéntica en el binario optimizado y en depuración para el código entregado.

## Reproducción en una copia independiente

Con las dependencias del [banco](../benchmarks/README.md) disponibles, una orden crea una copia aislada de la distribución y directorios vacíos para los resultados y ejecuta distribución, ambos corpus y el banco con `--solo-validar`. Comprueba 25 [huellas de datos y resultados](resultados/reproducción.json). Añadir `--binarios` verifica además los tres comparadores y el C emitido. La opción `--qr` incluye el [ensayo de QR](../benchmarks/qr/README.md) con seis huellas de datos y resultados. Añade cinco de los bloques grandes y otras diez de ejecutables y archivos C cuando se usa también `--binarios`. En conjunto se verifican 50 huellas. Para comparar binarios hace falta el mismo entorno de compilación.

```sh
"$OUT/venv/bin/python" -B pruebas/reproducir.py "$OUT/repeticion" --binarios --qr
```
