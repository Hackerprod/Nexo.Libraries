# QR de Householder con pivoteo de columnas

El punto de entrada es [factor.Qr](../dense/factor.n). La factorización devuelve una Q delgada, una R triangular y una permutación de columnas p que cumplen A[:,p] ≈ QR. Conserva el factor para resolver varias cargas sobre la misma matriz. `Rank()` describe un rango numérico. Si es menor que el número de columnas, ambas interfaces de ajuste devuelven `RankDeficient` con ese rango.

## Elección del pivote y rango

Se conserva la primera posición actual en un empate. Los cuadrados permiten distinguir dos longitudes que redondearían al mismo F64. El primer pivote se compara con todos los dígitos de la suma de cuadrados en unidades de s², donde s = 2⁻¹⁰⁷⁴. Las columnas pequeñas se amplifican por una potencia de dos antes de transformarlas. Se conserva ese exponente para comparar en las unidades de entrada. Dejar las columnas grandes en su escala original evita eliminar una componente s cuando otra es el máximo finito M.

[El acumulador](../limites.n) reserva 164 dígitos de 27 bits en el propio valor. El cuadrado de una entrada ocupa como máximo 4.196 bits. Sumar hasta 2⁶³ términos y multiplicar por m² requiere a lo sumo 4.385 bits, frente a los 4.428 disponibles. La raíz entera consume 54 pares de bits. La cifra de guarda, el resto y los bits pendientes determinan el redondeo al par. El primer pivote es el máximo de las normas originales, por lo que basta clasificar su desbordamiento.

En cada paso, z es la columna elegida e y otra candidata. Matemáticamente, tras retirar la dirección de z, el cuadrado de la norma de y vale

    (‖z‖²·‖y‖² − (zᵀy)²) / ‖z‖².

Se comparan estas cantidades antes de almacenar la siguiente cola redondeada. En escalas normales, `ClearPivot` acepta un máximo bien separado. Calcula las estimaciones en unidades de la potencia de dos de la primera norma. La diferencia entre las dos mayores estimaciones debe superar 128·(m+4)·ε por el máximo entre los cuadrados de la primera norma y las candidatas. La segunda estimación se limita por abajo a cero. Así se excluyen también los resultados cercanos al umbral de rango. Con más de 2³² filas o un divisor fuera del intervalo normal se omite este atajo.

Cuando los intervalos se solapan, hay dos formas de resolver la decisión.

- Si solo se han intercambiado filas, se comparan los numeradores enteros, con el mismo denominador positivo. Las potencias de dos se incorporan como desplazamientos. La comparación estricta para el rango usa el cuadrado del umbral m²·2⁻¹⁰⁴·‖R₀₀‖².
- Si alguna cola se redondeó tras aplicar un reflector, se vuelven a consultar las columnas originales mediante [eliminación de Bareiss](../dense/factor/pivots.n). Para un prefijo independiente, cada diagonal de la tabla de productos escalares es el cuadrado de la norma proyectada multiplicado por el mismo menor principal del prefijo. La recurrencia usa productos enteros y divisiones exactas por el menor de la etapa anterior. Si las columnas son ortogonales bastan las diagonales. Se conserva el orden del prefijo ya procesado y se decide el resto una sola vez.

El rango cuenta el prefijo que satisface |Rᵢᵢ|/|R₀₀| > mε, con ε = 2⁻⁵². Es cero cuando R₀₀ = 0. `Upper()` tiene que devolver números F64. Dividir dos diagonales ya exportadas puede crear un empate que la comparación de cuadrados distingue. Para conocer la decisión de la factorización consulta `Rank()`.

## Proyecciones pequeñas

La cabeza de cada reflector se elige entre las componentes de mayor magnitud. El intercambio se aplica también a la carga al evaluar Qᵀb y se invierte al materializar Q. Estos cambios de fila son internos y quedan incluidos en Q. Si no hay cola, la transformación es la identidad.

Sea d la norma de z con signo opuesto al de su cabeza zₖ. La primera componente de Hy es zᵀy/d. La biblioteca guarda zₖ por separado para evitar recuperar zₖ/d mediante la resta 1−τ cuando τ ya se redondeó a uno. Las transformaciones de R y de Q pueden usar una suma compensada. Para decidirlo, `Direct` exige que las magnitudes no nulas de la diagonal y de las componentes de z e y estén entre 2⁻⁴⁵⁰ y 2⁴⁵⁰. Sea S la suma de magnitudes de los productos zᵢyᵢ.

- Si la magnitud de la suma compensada es inferior a 128·(m+4)·ε·S, se transforma el vector completo con la vía ampliada.
- En los demás casos con magnitud inferior a S/64 se vuelve a calcular la proyección con el acumulador de signo.
- Si la proyección al cuadrado supera los 63/64 de la suma de cuadrados de y, se usa también la vía ampliada para conservar la cola. En caso contrario se aplica la actualización directa.
- Las escalas que quedan fuera del intervalo anterior usan directamente la vía ampliada.

Estas decisiones se toman antes de sobrescribir y. La [variante de control](../benchmarks/qr/README.md) fuerza la vía ampliada para comparar las dos rutas sobre las mismas matrices.

La aplicación a b utiliza siempre la vía ampliada. Para separar la componente paralela se forma rₖ = 0 y, para cada i > k, se calcula

    rᵢ = (zₖ·yᵢ − zᵢ·yₖ) / zₖ
    (Hy)ᵢ = rᵢ + (zᵢ / (zₖ − d)) · (zᵀr / d).

Las diferencias de productos se suman antes de redondear. Si r es cero, se usa directamente (yₖ/zₖ)·d para la cabeza. Se resuelve el triangular aplicando los exponentes de las columnas y se deshace la permutación de incógnitas. Los productos escalares auxiliares de Bareiss solo determinan pivotes y rango. La resolución opera sobre los reflectores y R.

En el caso de una sola columna z = [s, s·2⁵⁴]ᵀ y b = [s·2¹⁰⁸, 0]ᵀ, la solución exacta es 1/(1+2⁻¹⁰⁸). El primer elemento de la dirección normalizada es del orden de 2⁻⁵⁴. Recuperarlo restando de uno un coeficiente ya redondeado puede dar cero. El intercambio de filas y el cálculo directo de zᵀb conservan esta contribución. Las dos orientaciones de los datos dan solución 1 en las [pruebas 1780 y 1781](../pruebas/resultados/revision-d4.json).

## Precisión y coste

El acumulador de proyecciones cubre 5.670 bits desde 2⁻³³⁸⁴. Admite los productos de dos entradas F64 finitas. En datos intermedios con exponente separado se omiten los productos cuyos exponentes normalizados sumen menos de −3.280. Un producto escalar se redondea a una mantisa de 53 bits antes de dividir. Los reflectores anteriores, los valores almacenados de R, la sustitución triangular y la exportación de Q y R también redondean.

Una división con numerador distinto de cero que devuelve cero o un resultado no finito da `OutOfRange`. Si el numerador ya perdió una componente antes de dividir, esta prueba no puede recuperarla. Una proyección casi ortogonal o un sistema mal condicionado pueden tener errores relativos grandes en componentes aisladas. Evalúa la condición y el residuo junto al rango. El [conjunto de regresiones](../pruebas/README.md) comprueba componentes concretas y los límites de la [propuesta](propuesta.md).

El recorrido habitual realiza O(mn²) operaciones, con una copia m×n y cuatro vectores de longitud n en el factor. Para transformar columnas se usan temporalmente hasta m escalares y m pares de mantisa y exponente. Materializar Q añade una salida m×n y esos dos vectores de trabajo. Resolver una carga sobre el factor cuesta O(mn). En un desempate con Bareiss se añade una tabla triangular de n(n+1)/2 enteros y O(n³) operaciones sobre ellos. El coste por operación crece con los dígitos de los menores. Con B dígitos por entero, la tabla ocupa O(n²B) palabras y el producto y la división largos cuestan O(B²) operaciones por pareja. Las matrices grandes con pivotes casi iguales pueden requerir más tiempo y memoria. El [ensayo de QR](../benchmarks/qr/README.md) mide por separado la ruta densa y la transformación ampliada.

En el backend GNU se observaron copias temporales al construir los dos arreglos de un acumulador de signo. El [diagnóstico de inicialización](../benchmarks/qr/copias/README.md) separa ese tráfico adicional de las operaciones sobre los dígitos. Esas operaciones siguen siendo necesarias en la ruta ampliada actual aunque se eliminen las copias.
