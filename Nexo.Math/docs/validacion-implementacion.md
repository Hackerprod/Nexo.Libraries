# Nexo.Math 0.1.0 · validación independiente de la implementación

**Dictamen D · FAIL, 28 de diciembre de 2026.** Quedan tres discrepancias numéricas reproducibles. Impiden cerrar M1, M4, M5 y la validación conjunta de M6. Los datos publicados de rendimiento sí superaron la auditoría.

## Primera revisión

Revisé los 109 archivos del árbol Git `bbeaaead3982064dc694fc16d175786e43f4315b` contra la [propuesta](propuesta.md) de SHA-256 `6fdc1b86a508e8d83dbae3c7049e4b8c0b4ed2e59f302352aa61e30e5067b3aa` y la [validación del diseño](validacion-propuesta.md). El consumidor fijó la biblioteca con SHA-256 `b48dc1ad1d6b2043ef5dbe1c4257630928972d2009a896dbf3c17f1fea91666e`. Los números de línea siguientes se refieren a ese árbol.

| Entrega | Dictamen y evidencia |
|---|---|
| M1 · paquete y valores | **FAIL**. El manifiesto, el uso junto a `std.math`, los operadores y los costes pasaron. D3 incumple la cota de error de norma de 2 a 4 componentes. |
| M2 · geometría | **PASS**. Orden de composición, ejes, signo del cuaternión, cámara y planos de recorte comprobados. El ejemplo valida 48 pasos de partículas. Se contrastaron además 10.500 ángulos con funciones trigonométricas externas. |
| M3 · matrices | **PASS**. Límites, préstamos, salidas intactas ante errores, formas vacías enormes, bloques, transpuestas y coeficientes verificados. Se añadieron 120 ensayos de productos con extremos IEEE. |
| M4 · factorizaciones | **FAIL**. Las reconstrucciones y soluciones ordinarias pasaron el contraste con SciPy. D1 invalida el reflector y el ajuste de una columna subnormal. D2 da un rechazo indebido al calcular un determinante. D3 también afecta a la norma de columna de QR. |
| M5 · cálculo | **FAIL**. Pasaron bisección, Simpson, reducciones compensadas, probabilidades y clasificación. `numeric.Norm` comparte el fallo D3. |
| M6 · distribución y comparación | **FAIL** para el cierre numérico. **PASS** en distribución, reproducción del corpus publicado y auditoría del banco. El corpus inicial no detecta D1–D3. Se requieren regresiones específicas y evidencia de la revisión corregida. |

## Bloqueantes de la primera revisión

**D1 · QR deja de producir una base ortonormal.** Para `s=2⁻¹⁰⁷⁴`, `A=[s,s]ᵀ` y `b=[0,2s]ᵀ`, la única columna de Q es `[-1,-1]ᵀ`. Se obtiene `QᵀQ=2` y ambas interfaces de mínimos cuadrados devuelven 2. Para todo `h>0`, el objetivo de ese ajuste es `h²(x²+(x−2)²)`. Su único mínimo está en 1. La matriz tiene condición 1. Con `h=1` se obtuvieron `0,9999999999999998` y `0,9999999999999999` respectivamente. En `dense/factor.n:364–408`, la norma se redondea a `s` antes de formar el reflector. La pérdida se transmite a sus coeficientes y al aplicar la transformación. El contrato de Householder de §3.4 exige columnas ortonormales. Conviene comprobar también el rango y el residuo al cambiar la escala.

**D2 · el determinante de una diagonal pierde el último subnormal.** Los dos pivotes normales del programa representan `a=2⁻⁵³⁷(1+ε)` y `b=2⁻⁵³⁸(1−ε/2)`. Su producto exacto supera estrictamente `s/2` y es menor que `s`. El producto directo da bits 1. El determinante de `diag(a,b)` devuelve `OutOfRange`. En `dense/factor.n:201–215,259–276`, el redondeo de la mantisa y la división final producen un empate artificial en `s/2`. El resultado representable de §3.4 es `s`. Deben distinguirse los casos por debajo, en y por encima del empate, incluidos signos y permutaciones.

**D3 · una norma finita se clasifica como infinita.** Para las palabras `x` e `y` del ensayo, la norma exacta cae entre `M−ulp(M)/2` y `M`. La distancia al máximo es aproximadamente 0,468052 ulp. Las cuatro llamadas dan bits `9218868437227405312` (+∞), mientras que la referencia redondeada tiene bits `9218868437227405311` (M). QR de la misma columna devuelve `OutOfRange`. En `nexomath.n:77–92` y `dense/factor.n:364–380`, el redondeo del cálculo escalado empuja el producto final fuera de rango. Esta norma está en el intervalo normal y su error excede la cota de §4. La corrección debe distinguir ese caso de una longitud que realmente desborda, por ejemplo `[M,M]`.

### Reproducción de D1–D3

Desde la raíz del repositorio, en una copia de trabajo limpia, guardar el siguiente programa como `Nexo.Math/ejemplos/revision.n`. Se utiliza la dependencia `nexomath` de ese proyecto.

```nexo
use std.math;
use std.test;
use nexomath.{dense, numeric};
use nexomath.dense.factor;
use nexomath.fixed.{Vec2, Vec3, Vec4};

fn Main() {
    let s = math.FromBits(1);
    for h in [1.0, s] {
        let a = test.Value(dense.FromRows(2, 1, [h, h]));
        let qr = test.Value(factor.Qr(a.AsView()));
        let q = test.Value(qr.Orthogonal());
        let gram = test.Value(dense.Multiply(q.AsView().Transpose(), q.AsView()));
        Print(gram.Get(0, 0));
        Print(test.Value(qr.LeastSquares([0.0, 2.0 * h])).Solution);
        Print(test.Value(factor.LeastSquares(a.AsView(), [0.0, 2.0 * h])).Solution);
    }
    let a = math.FromBits(2188749418902061057);
    let b = math.FromBits(2184245819274690559);
    Print(math.Bits(a * b));
    let d = test.Value(dense.FromRows(2, 2, [a, 0.0, 0.0, b]));
    match test.Value(factor.Lu(d.AsView())).Determinant() {
        Ok(v) => {
            Print(math.Bits(v));
        },
        Err(e) => {
            Print(e);
        }
    }
    let x = math.FromBits(9216302312224011387);
    let y = math.FromBits(9216157443250706045);
    Print(math.Bits(Vec2(x, y).Norm()));
    Print(math.Bits(Vec3(x, y, 0.0).Norm()));
    Print(math.Bits(Vec4(x, y, 0.0, 0.0).Norm()));
    Print(math.Bits(numeric.Norm([x, y])));
    let column = test.Value(dense.FromRows(2, 1, [x, y]));
    Print(factor.Qr(column.AsView()).IsOk());
}
```

```sh
OUT=$(mktemp -d)
cd Nexo.Math/ejemplos
nexo lock --check
nexo run --no-hot revision.n
nexo build --no-hot revision.n -o "$OUT/normal" && "$OUT/normal"
nexo build --no-hot --debug revision.n -o "$OUT/debug" && "$OUT/debug"
```

Las tres ejecuciones dieron esta salida para la primera revisión.

```text
Some(0.9999999999999998)
[0.9999999999999999]
[0.9999999999999999]
Some(2.0)
[2.0]
[2.0]
1
Error.OutOfRange
9218868437227405312
9218868437227405312
9218868437227405312
9218868437227405312
false
```

Las dos desigualdades de rango se comprueban sin aproximar raíces ni redondear productos intermedios.

```python
from fractions import Fraction
from struct import pack, unpack
from math import ulp
from sys import float_info
def value(word):
    return Fraction.from_float(unpack("<d", pack("<Q", word))[0])
a, b = value(2188749418902061057), value(2184245819274690559)
s = value(1)
assert s / 2 < a * b < s and float(a * b) == float(s)
x, y = value(9216302312224011387), value(9216157443250706045)
M = Fraction.from_float(float_info.max)
q = Fraction.from_float(ulp(float_info.max))
assert (M - q / 2)**2 < x*x + y*y < M*M
```

## Comprobaciones independientes

Se utilizó la guía local de Nexo y una copia aislada bajo Linux x86-64, Nexo 0.9.0 en [b87b8031](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador), GCC/G++ 14.2.0, Rust/Cargo 1.99.1, Eigen 3.4.0, nalgebra 0.34.1, Python 3.12.14, NumPy 2.3.5 y SciPy 1.17.0. Se comprobó la identidad de los archivos con los objetos del árbol candidato antes de emitir el dictamen. Las órdenes se ejecutan desde la raíz de la copia con Nexo, GCC y Rust en `PATH` y `EIGEN_INCLUDE_DIR` apuntando a Eigen.

```sh
OUT=$(mktemp -d)
python -B Nexo.Math/pruebas/comprobar.py "$OUT/dist"
python -B Nexo.Math/pruebas/verificar.py "$OUT/diff"
python -B Nexo.Math/benchmarks/medir.py "$OUT/bench" --solo-validar
(cd Nexo.Math && nexo doc --json > "$OUT/pub.json" && nexo check --costs --json > "$OUT/costes.json")
(cd Nexo.Math/pruebas/contratos && nexo doc nm --json > "$OUT/alias.json")
```

- **Paquete.** Se ejecutaron `check`, `check --costs`, `check --trust`, `test`, `test --doc`, `fmt . --check` y `doc --json`. Al normalizar el alias y las rutas, ambos documentos públicos coincidieron íntegramente. De 87 funciones y métodos, 70 prometen `no_alloc`. Sumando las 27 implementaciones de operadores, los 97 contratos de ausencia de reservas figuran como comprobados. Los seis servicios de confianza son de `std`. El paquete no incorpora FFI ni módulos de confianza propios.
- **Consumidores.** Comprobé cuatro bloqueos de versión, la copia con solo biblioteca y ejemplo y la salida en intérprete, optimizado y depuración. Pasaron 26 pruebas internas, cinco documentales, ocho de ejemplo y seis del consumidor de contratos. Al ejecutar `nexo check` por separado sobre `privado.n`, `alias.n`, `escapa.n` y `reserva.n`, las líneas 6, 9, 7 y 5 señalaron respectivamente NX-E1308, NX-E1105, NX-E1318 y NX-E0412. Los cuatro positivos compilaron y se ejecutaron.
- **Oráculos.** Coincidieron las [20 huellas de reproducción](../benchmarks/historico/primera/reproducción.json). El corpus completo inicial contenía 1.140 casos, con 120 por factorización. Los 75 pequeños dieron las mismas palabras en los tres modos. Revisé el redondeo con fracciones, las normas decimales, la finitud, el sentido de las permutaciones, los residuos escalados, la condición y las referencias de SciPy. Las cifras del informe inicial son reproducibles para sus entradas.
- **Bisección.** Probé los 741 pares de la [validación de la propuesta](validacion-propuesta.md) con la función pública, en los tres modos. En el protocolo de `Nexo.Math/pruebas/corpus`, operación 12, usé tolerancia M y presupuesto 1. Para `a<0<b`, la función fue `x`. Si ambas magnitudes y la diferencia no excedían M/2, en los demás pares usé `(2x−2a)−s`. Para el resto usé `(x−a)−s`. Coincidieron las 2.964 palabras de semisuma, límites e iteraciones con las referencias racionales. SHA-256 de salida `058a3309f04285c7c1c2805ef2ee79c18e138ca69c3918171e508d72e6d3bfef`.
- **Productos.** Para la operación 8, `random.Random(334171)` de Python produjo 120 ternas m,n,k con `randint(1,8)`. Cada entrada de A y después de B, por filas, se eligió con `choice` sobre `[+0,−0,1,−1,2,−2,M/2,M,−M,s,−s,N,−N,2⁻⁵³⁸,2⁻⁵³⁷,2⁵³,NaN,+∞,−∞]`. Las 5.630 palabras de AB, BᵀAᵀ y el producto por la primera columna de B coincidieron con la secuencia IEEE de §3.5 en los tres modos. Solo varió el signo de 101 NaN, admitido por §4. Si se incorpora este conjunto, la comparación entre modos debe admitir NaN por clase.
- **Rotaciones.** En operación 15 probé eje X y vector Y para M, s, N, π, 2π y cinco instancias por exponente de −1074 a 1024, con `math.ldexp(rng.uniform(-1,1), e)` y `rng=random.Random(10249)`. En los dos binarios el peor error absoluto ante `(0,cos θ,sin θ)` de Python fue 8,882·10⁻¹⁶.

## Auditoría del rendimiento de la primera revisión

La [tabla original](../benchmarks/historico/primera/informe.md) corresponde a una campaña de 15 rondas por caso. La revisión recompiló los tres programas y las tres variantes de diagnóstico, contrastó los binarios por SHA-256, ejecutó las validaciones completas y repitió mediciones de crecimiento. Para generar otra campaña de 15 rondas desde cero se usa `python -B Nexo.Math/benchmarks/ejecutar.py "$(mktemp -d)"`.

1. Revisé entradas por filas, conversión antes de medir, dos bancos alternos, misma ISA base de compilación, un hilo y sumas de control de cada componente. El despacho de `matrixmultiply` a AVX-512 está registrado. Comprobé que LU-1 y SPD-1 incluyen copia, factorización, resolución y liberación. LU-16 presta el factor preparado y materializa 16 soluciones distintas. Las comparaciones de sistemas identifican las garantías diferentes, como exige el punto B4 del diseño.
2. Desde los CSV reconstruí las 2.112 entradas de la campaña inicial y la confirmación. Verifiqué controles por bits, repeticiones, orden rotativo, tiempos por operación, RSS, mediana, MAD, p90, GFLOP/s y cocientes. Se seleccionaron 900 muestras sin combinar intentos. El mínimo fue 106.768.107 ns y la mayor MAD relativa, 4,74253 %. Los cinco casos inconclusos de la primera campaña tienen confirmación separada.
3. Los 13 casos con algún cociente superior a 2 tienen diagnóstico. Contrasté el C emitido y las seis huellas de binarios. Recalculé los controles de los 624 registros auxiliares y cocientes de medianas de los siete pares posteriores al calentamiento. La comparación distingue el efecto conjunto de la variante. No permite atribuir todo el coste a Nexo. La limitación sobre la selección explícita de ISA ya consta en [Nexo#42](https://github.com/Hackerprod/Nexo/issues/42).
4. Como control independiente de eliminación de trabajo, ejecuté cada programa en la CPU 2 con el archivo, operación, m, k y n de `entradas.json`, y después el número de repeticiones. Con cero se vuelcan las palabras de los dos bancos. Con `r` de `selección.json`, usé `2,2,r/2,r,2r` y orden rotativo, 300 mediciones. Repetí dos veces el par r,2r en cuatro combinaciones con cociente inicial fuera de [1,5, 2,7]. Las 316 sumas de control coincidieron con la acumulación secuencial de las salidas. La mediana de los 60 cocientes de crecimiento finales fue 2,031 y el intervalo 1,464–2,483. Este control complementa la campaña publicada.

**Condición de revalidación.** Corregir D1–D3, fijar los esperados adversos antes de ejecutar Nexo y repetir las comprobaciones sobre el nuevo paquete. Deben actualizarse los bloqueos y los informes vinculados a su huella. Las mediciones conservadas deben identificar con precisión el código que se cronometró.
