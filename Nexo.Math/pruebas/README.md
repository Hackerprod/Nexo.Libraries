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

El [oráculo de fronteras](fronteras.py) genera 637 casos fijos del corpus principal. También permite repetir las 3.000 comprobaciones complementarias, con 1.000 entradas por familia y `random.Random(20261230)`. El [informe ampliado](resultados/ampliado.json) corresponde al `exactitud.json` de esta segunda orden.

```sh
"$OUT/venv/bin/python" -B pruebas/verificar.py "$OUT/ampliado" --ampliado
```

Cada ejecución escribe primero el manifiesto con todas las entradas identificadas, los errores tipados esperados y las referencias numéricas por bits. En ambas se contrastan las salidas del subconjunto pequeño en el intérprete, la compilación optimizada y la de depuración. La compilación optimizada procesa además el conjunto entero.

| Código | Datos y criterio |
|---|---|
| 18 · D1 | A de una o dos columnas seguida de b. Se calcula el ajuste analítico sobre fracciones exactas, incluida la proyección del residuo. Se comprueban rango, permutación, Q, R, solución y residuo. Las dos interfaces de ajuste deben coincidir por bits. Para los casos axiales, k=1, se exigen además los bits exactos del oráculo. |
| 19 · D2 | Matriz diagonal con posibles cambios de signo y permutaciones de filas. Se cuenta la paridad de las inversiones y se convierte a F64 el producto racional una sola vez. El resultado debe coincidir por bits o dar `OutOfRange` cuando redondee a cero o infinito. |
| 20 · D3 | Vector de dos a cuatro elementos. Se verifican la norma fija y la dinámica, QR de la columna y el ajuste tomando esa columna como segundo miembro. La raíz de la suma de cuadrados se aproxima en decimal y se decide el redondeo comparando cuadrados de puntos medios racionales. En el máximo, sus empates y el desbordamiento se exige coincidencia por bits. |

Sea s=2⁻¹⁰⁷⁴, ε=2⁻⁵² y t=128mε. En estas matrices pequeñas la ortogonalidad de Q admite t en norma infinito. La reconstrucción de la matriz permutada admite t·‖A‖∞ + ns/2, incluida la cuantización de R al extraerla. Cada componente de solución admite el mayor entre dos pasos subnormales y t por la magnitud de referencia. Una componente no nula debe conservarse. La norma del residuo admite 2t·(‖A‖F·‖x‖₂ + ‖b‖₂) + s/2. Las cotas del grupo ordinario permanecen independientes.

## Reproducción en una copia independiente

Con las dependencias del [banco](../benchmarks/README.md) disponibles, una orden crea una copia aislada de la distribución y directorios vacíos para los resultados y ejecuta distribución, ambos corpus y el banco con `--solo-validar`. Comprueba 25 [huellas de datos y resultados](resultados/reproducción.json). En el mismo entorno de compilación se puede añadir `--binarios` para verificar también los tres comparadores y el C emitido.

```sh
"$OUT/venv/bin/python" -B pruebas/reproducir.py "$OUT/repeticion" --binarios
```
