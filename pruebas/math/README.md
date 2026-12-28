# Comprobaciones de Nexo.Math

Se ejecutan desde la raíz del repositorio. Requieren Nexo 0.9.0, un compilador de C y Python 3.12. El directorio de trabajo se crea fuera del árbol versionado.

```sh
OUT=$(mktemp -d)
python pruebas/math/comprobar.py "$OUT/distribucion"
```

Esta orden revisa las firmas de la biblioteca y del alias de consumo, los costes, la confianza, el formato, los bloqueos, las pruebas internas, los ejemplos documentales y los préstamos. Copia solo `Nexo.Math/` y `ejemplos/math/` con la misma ruta relativa. Comprueba el paquete en la copia, interpreta el consumidor, compila con y sin depuración y exige la misma salida. Los ejecutables y registros quedan en el directorio indicado.

Los negativos en `contratos/` se ejecutan con `nexo test`. El comprobador también ejecuta por separado cada programa válido en el mismo proyecto.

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
"$OUT/venv/bin/python" -m pip install -r pruebas/math/requirements.txt
"$OUT/venv/bin/python" pruebas/math/verificar.py "$OUT/oraculo"
```

El programa genera el conjunto completo y el subconjunto pequeño antes de llamar a Nexo. El [manifiesto](resultados/manifiesto.json) fija grupo, familia, dimensiones, posición, semilla y SHA-256 de cada caso. Los casos extremos tienen su regla de decisión escrita de antemano. Se pueden repetir las órdenes del informe sustituyendo `$OUT` por la ruta absoluta de `oraculo` desde `pruebas/math/corpus/`.

- Cada registro binario comienza por cuatro palabras `U64` en orden de bytes de menor a mayor peso. Indican operación, m, n y k. Siguen los operandos en precisión doble y orden de filas. El consumidor emite una palabra decimal por componente mediante `math.Bits`. Los índices y errores se emiten también en líneas independientes.
- Se usan dos secuencias PCG64, con semillas 20261228 para sistemas y 20261229 para el resto del corpus aleatorio. Las dimensiones incluyen 1, 2, 3, 4, 7, 8, 15, 16, 17, 31, 32 y 33. El subconjunto pequeño cubre todas las familias, errores y regresiones críticas.
- Los sistemas ordinarios se construyen con diagonal dominante, suma de Gram y diagonal positiva, o diseño con diagonal reforzada. Las escalas se sitúan entre 2⁻⁸ y 2⁸, con dimensión máxima de 37 filas y 33 columnas. Los pivotes y resultados se comprueban con SciPy. El programa exige además κ₂ ≤ 1000. Las formas mal condicionadas y los cocientes extremos tienen casos separados.
- Los productos ordinarios usan escalas recíprocas entre 2⁻⁸⁰ y 2⁸⁰ sobre mantisas aleatorias en [−1,1]. Un producto no nulo mide al menos 2⁻¹⁰⁴. Se comprueban también los rangos de cada producto y acumulador de la secuencia de referencia. Los casos de subdesbordamiento se generan de forma explícita en el grupo de extremos.
- `Fraction.from_float` fija la suma y el tamaño absolutos exactos de los términos. El oráculo IEEE redondea cada producto y cada suma por separado, con reglas explícitas de ceros con signo, infinito y NaN. Para las reducciones compensadas se compara con la suma racional de los términos ya redondeados y con `math.fsum`. `Decimal.from_float` con precisión creciente determina la referencia de las normas. Las semisumas proceden de una sola conversión desde la fracción exacta.
- `scipy.linalg` contrasta sistemas y ajustes, `scipy.spatial.transform.Rotation` los giros, `scipy.special` las probabilidades y `scipy.integrate` la integración. Se comprueban rangos, permutaciones, reconstrucciones, ortogonalidad, residuos, soluciones y determinantes. Para valores no finitos se exige la clase o signo esperado y en controles ordinarios se rechaza cualquier NaN.

El informe `exactitud.json` incluye el peor caso por métrica, los límites y las huellas. Los archivos de referencia están en [resultados](resultados/). El detalle de los criterios está en [la propuesta](../../docs/math/propuesta.md) y el resumen de la entrega en [la verificación](../../docs/math/verificacion.md).
