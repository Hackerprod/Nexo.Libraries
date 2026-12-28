# Nexo.Math 0.1.0 · validación independiente de la implementación

**Dictamen final D · PASS en M1–M6, 28 de diciembre de 2026.** La revisión de `cc6343c` confirma las correcciones D1–D6, la equivalencia del banco principal y la nueva campaña de QR. El historial conserva los fallos y las condiciones de aceptación de cada revisión.

## Primera revisión · FAIL en M1, M4, M5 y el cierre conjunto de M6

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

## Segunda revisión · FAIL en M4 y en el cierre conjunto de M6

El 28 de diciembre de 2026 revisé el commit `80ee74ff2810ff10c6d4a97b6d499611e5681129` con SHA-256 de paquete `e4ec742e8c4fc1cbc798cb0b606b60c5d748cb58d860e9cc8ba46bebbcdfe6bd`. Conservé la referencia de Nexo y la [propuesta](propuesta.md). La [enmienda de distribución](distribucion.md), validada en [el segundo dictamen de diseño](validacion-distribucion.md), tiene SHA-256 `fd3e5840882a9605e26cf30384092634fab779de755237c2996709622dee1fa4`.

| Entrega | Resultado de la segunda revisión |
|---|---|
| M1 · paquete y valores | **PASS**. D3 resuelto para las normas fijas. Los costes de la nueva comprobación exacta constan en la guía. |
| M2 · geometría | **PASS**. Las pruebas originales y los 10.500 giros independientes conservaron sus resultados. |
| M3 · matrices | **PASS**. Los cuatro préstamos y controles de coste dieron exactamente los diagnósticos previstos. Se reprodujeron los 120 productos IEEE de la primera revisión. |
| M4 · factorizaciones | **FAIL**. Pasaron D1–D3 originales, las sustituciones y los determinantes. D4 afecta a la permutación y al rango de QR. |
| M5 · cálculo | **PASS**. La norma dinámica coincide con la fija. Pasaron las 741 semisumas de referencia, los ejemplos y el contraste de integración y probabilidades. |
| M6 · distribución y comparación | **PASS** en traslado, bloqueos, reproducción, documentación y mediciones. **FAIL** en el cierre de exactitud por D4. |

### D4 · una norma corregida se descarta al decidir el pivote y el rango

En [dense/factor.n](../dense/factor.n), líneas 494–501, `Qr` comprueba la finitud con `UpperLength`. Las líneas 508–529 vuelven a estimar la norma sin conservar el valor corregido. La estimación puede superar M incluso para una norma exacta menor que M. El fallo afecta a la decisión de §3.4, además de a la representación de R.

| Datos | Esperado y observado en los tres modos |
|---|---|
| Rango. Tomar x e y de D3, d=3·2⁹⁷², A=[(x,0),(y,0),(0,d)] por filas y b=[x,y,d]. | Columnas ortogonales. La primera norma es menor que M y d/M > 3ε. En el propio R exportado, los bits de `abs(R11)/abs(R00)` son 4379750637617807361 y los de 3ε, 4379750637617807360. Corresponde rango 2 y solución [1,1]. `Rank()` da 1 y las dos llamadas de ajuste dan `RankDeficient(1)`. La decisión de rango se exige también en matrices mal condicionadas. |
| Pivote 1. A=[(M,x),(0,y)]. | La primera columna es mayor en aritmética exacta. Ambas normas públicas redondean a M y en empate corresponde la primera. Se obtiene la permutación [1,0]. |
| Pivote 2. Definir u y w con las palabras 9218130564252598584 y 9212498473391867915. A=[(u,M),(w,0)]. | Las normas públicas son M−ulp(M) y M. El cuadrado de la primera también es menor en aritmética racional. Se espera [1,0] y se obtiene [0,1]. |

Los tres casos fallaron en el [oráculo publicado](../pruebas/fronteras.py) al incorporarlos como registros de la operación 18. Para reproducirlos desde `Nexo.Math/`, ejecutar el siguiente programa con `python -B` y las dependencias de [pruebas](../pruebas/README.md). Se añade un cuarto ensayo de sensibilidad explicado más abajo.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import math, subprocess, sys
sys.path.insert(0, str(Path("pruebas").resolve()))
import fronteras as f
import verificar as v
import numpy as np

x, y = f.word(9216302312224011387), f.word(9216157443250706045)
u, w = f.word(9218130564252598584), f.word(9212498473391867915)
M, s, d = sys.float_info.max, math.ulp(0.), 3. * 2.**972
rows = [
    ("rango", [[x, 0], [y, 0], [0, d]], [x, y, d]),
    ("pivote1", [[M, x], [0, y]], [M, 0]),
    ("pivote2", [[u, M], [w, 0]], [M, 0]),
    ("proyección", [[s], [s * 2**54]], [s * 2**108, 0]),
]
with TemporaryDirectory() as folder:
    inp, out = Path(folder) / "entrada", Path(folder) / "salida"
    for name, a, b in rows:
        a, b = np.array(a, float), np.array(b, float)
        ref = f.qr_reference(a, b)
        c = v.Case(18, *a.shape, 0, (a, b), "extremos", ref, True)
        inp.write_bytes(c.pack())
        cmd = ["nexo", "run", "--no-hot", ".", inp]
        out.write_bytes(subprocess.check_output(cmd, cwd="pruebas/corpus"))
        try:
            v.compare([c], out)
            print(name, "PASS")
        except AssertionError as error:
            print(name, error.__cause__)
```

**Limitación observada al proyectar un vector casi ortogonal.** Para A=[s,s·2⁵⁴]ᵀ y b=[s·2¹⁰⁸,0]ᵀ, el ajuste exacto es 1/(1+2⁻¹⁰⁸) y redondea a 1. Ambas interfaces dan 0. Si se intercambian las filas y sus correspondientes datos, ambas dan 1. El oráculo adicional detecta `componente perdida`. En `Reflect`, el coeficiente τ redondea a 1. En `ApplyRight`, el término `1−τ` ya es cero aunque la primera componente normalizada de la columna sea representable. Esta observación requiere atención por su efecto sobre la solución. Se distingue del bloqueo D4 porque §3.4 advierte expresamente de la pérdida de información anterior a la división y las cotas normativas del ajuste no garantizan error relativo por componente para estos datos.

### Verificación de las correcciones y de la distribución

Desde una copia aislada del commit y con `OUT` fuera de su árbol, se ejecutaron las siguientes órdenes. La primera comprueba a su vez bloqueo, confianza, coste, formato, API, consumidores, pruebas y documentación en las copias completa y mínima.

```sh
cd Nexo.Math
OUT=$(mktemp -d)
python -B pruebas/reproducir.py "$OUT/replica" --binarios
python -B benchmarks/auditar.py
nexo check --costs --json > "$OUT/costes.json"
```

- **Regresiones.** En los tres modos coincidieron las 13 líneas con [la salida corregida](../pruebas/resultados/regresiones.txt). En D1, QᵀQ=0,9999999999999998 y la solución 0,9999999999999999 se conservan al pasar de h=1 a h=s. D2 da bits 1. D3 da bits de M en las cuatro normas y acepta la columna en QR. Coincidieron las [29 huellas](../pruebas/resultados/reproducción.json). Se verificaron 1.777 casos principales y 3.000 adicionales. Los subconjuntos de 664 y 1.597 coincidieron entre intérprete y ambos binarios.
- **Pruebas adicionales.** Con `random.Random(335729)` y el protocolo documentado, contrasté en los binarios optimizado y de depuración 1.152 diagonales permutadas de órdenes 2, 3, 5, 9, 17, 33, 65 y 97, con producto racional alrededor de s/2, otros empates subnormales y ambos límites de redondeo de M. Coincidieron 784 valores por bits y 368 rechazos. De 3.000 vectores de dimensiones 2–4 próximos a esos límites, el contraste de cuadrados racionales dio 1.291 infinitos y 1.709 finitos, incluidos 420 redondeos a M. En 1.050 ajustes de una columna con entre 2 y 21 filas, usando enteros de −50 a 50 por múltiplos de s y una proyección racional no nula, se conservaron las soluciones y la ortogonalidad dentro de los límites de [fronteras](../pruebas/README.md). Las salidas de ambos binarios coincidieron íntegramente.
- **Traslado.** Contrasté los 154 archivos con los objetos de Git, la correspondencia de los 126 originales de `bb5d2f0` y los 19 y 10 archivos de [historial](../benchmarks/historico/README.md) con sus respectivos commits. Los 110 enlaces locales originales resolvían dentro del paquete. Se comprobó cada bloqueo antes de ejecutar órdenes que pudieran reescribirlo. Los siete lanzadores rechazaron un destino interno y el verificador rechazó un bloqueo obsoleto de ejemplo sin cambiar los archivos de la copia.
- **Contratos y portabilidad.** Los 87 métodos y funciones públicos coincidieron con el alias de consumo. Los 98 contratos `no_alloc` del código, incluidos los operadores y el auxiliar de límites, dieron `verified` y `never`. Pasaron 45 pruebas recursivas (31 de biblioteca, 8 de ejemplos y 6 de contratos), 10 documentales, la copia mínima con 39 pruebas y 5 documentales y la aplicación hermana en los tres modos. La biblioteca conservó los seis servicios de confianza de `std`.
- **Mediciones.** Recompilé los tres comparadores y sus variantes. Coincidieron las huellas del C emitido, los seis binarios y el [contraste](../benchmarks/resultados/contraste.json). Reconstruí por separado los controles y estadísticos de 2.284 registros y 624 diagnósticos. Las 900 muestras de 20 casos se componen de 14 series de la primera CPU y 6 de confirmación. El mínimo de muestra fue 127.596.035 ns y la mayor MAD relativa fue 4,8788 %. Los 13 casos con cociente superior a 2 tienen diagnóstico. Repetí la comprobación de crecimiento de los 60 pares programa y caso en la CPU 2, con 300 mediciones y controles correctos. Al duplicar el trabajo, el cociente mediano fue 1,982 y el intervalo 1,582–2,511. No identifiqué otra limitación del compilador en esta revisión.

**Condición de cierre de la segunda revisión.** Verificar la coherencia de las decisiones de QR con la norma de columna y el criterio de rango, conservar los tres casos D4 y repetir las pruebas y la identificación de los binarios sobre el candidato corregido. Las medidas anteriores siguen vinculadas a sus ejecutables respectivos.

## Tercera revisión · FAIL en M4 y M6

Revisé el commit `100e8116db4e9efee190b48b4a743cc26a5c68f6` de Nexo.Libraries, paquete `sha256:0908a8227a37a237b386246a4f8daa3f202974bf3191f580b03c19afc62ef1d8`, con Nexo 0.9.0 `b87b8031`. La [propuesta](propuesta.md) y la [enmienda de distribución](distribucion.md) mantienen las huellas de las dos revisiones anteriores. Los resultados se refieren a copias aisladas de ese commit.

| Entrega | Resultado de la tercera revisión |
|---|---|
| M1 · paquete y valores | **PASS**. Manifiesto, API, costes y normas fijas verificados. D3 sigue corregido. |
| M2 · geometría | **PASS**. Pasaron las pruebas y el contraste de 10.500 ángulos. La mayor diferencia absoluta fue 8,89·10⁻¹⁶ redondeada hacia arriba. |
| M3 · matrices | **PASS**. Los cuatro negativos dieron el diagnóstico previsto y los positivos se ejecutaron. Se comprobaron además 120 productos con extremos IEEE. |
| M4 · factorizaciones | **FAIL**. Pasan los cuatro hallazgos anteriores y la proyección sensible. D5 invalida la Q delgada que devuelve una factorización aceptada. |
| M5 · cálculo | **PASS**. Pasan las 741 semisumas racionales, las normas dinámicas, las reducciones, la integración y las probabilidades. |
| M6 · distribución y comparación | **FAIL** en el cierre numérico por D5 y en la protección de destinos por D6. **PASS** en estructura, bloqueos, API, pruebas publicadas, reproducibilidad y mediciones. |

### D5 · la norma de una cola subnormal se redondea antes de usar el reflector

Sea s = 2⁻¹⁰⁷⁴. Tomar una matriz de dos columnas con primera fila [2,1] y las m−1 filas restantes iguales a [0,h]. El primer pivote es axial en los tres ensayos siguientes. La componente que queda de la segunda columna tiene longitud h√(m−1). Un reflector de Householder conserva la longitud y la extracción de Q debe producir columnas unitarias. Para m=3 y h=s, la segunda columna de Q debe tener primera entrada cero y magnitudes 1/√2 en las otras dos entradas. Esta comprobación no requiere que R sea capaz de representar s√2.

| m | h | Rango y ajuste observados con b=0 | ‖QᵀQ−I‖∞ | Límite del oráculo de extremos |
|---:|---:|---|---:|---:|
| 3 | 1 | 2, solución [0,0] | 0 en el producto de matrices del consumidor | 8,53·10⁻¹⁴ |
| 3 | s | 1, `RankDeficient(1)` | 0,25 | 8,53·10⁻¹⁴ |
| 32 | s | 1, `RankDeficient(1)` | 1,4767573696145142 | 9,09·10⁻¹³ |

En el caso de tres filas y h=s, `Orthogonal()` devuelve `[0, -1, -0.5]` como segunda columna, con cuadrado de la norma 1,25. La [factorización](../dense/factor.n) elige la escala de cada columna original. El 1 de la segunda impide amplificarla. Tras retirar la primera dirección queda [s,s]ᵀ y `Reflect` guarda −s en la diagonal mediante `Bounded(norm)`. Al materializar Q, `Apply` usa esa diagonal redondeada como divisor. El rango y los errores de las dos interfaces de ajuste son correctos.

La sección 4 restringe las cotas generales del grupo ordinario a matrices bien condicionadas. Aquí se evalúa una propiedad de la factorización admitida por la sección 3.4. La pérdida de rango numérico limita el ajuste y deja disponible la extracción de Q. El [comparador de extremos](../pruebas/fronteras.py) comprueba expresamente la ortogonalidad antes de procesar el resultado del ajuste, también en rango deficiente. Ambos casos subnormales fallan esa comprobación. Se observó el mismo resultado en el intérprete y en las dos compilaciones.

Para repetir el contraste desde `Nexo.Math/`, usar `python -B` con las dependencias de [pruebas](../pruebas/README.md). El esperado de cada entrada se genera antes de ejecutar Nexo.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import math, subprocess, sys
sys.path.insert(0, str(Path("pruebas").resolve()))
import qr
import verificar as v

s = math.ulp(0.)
with TemporaryDirectory() as d:
    inp, out = Path(d)/"entrada", Path(d)/"salida"
    for m, h, r in [(3, 1., 2), (3, s, 1), (32, s, 1)]:
        a = [[2., 1.]] + [[0., h]]*(m-1)
        c = qr.record(v.Case, "cola", a, [0.]*m, True)
        assert c.expected["rango"] == r and c.expected["orden"] == [0, 1]
        inp.write_bytes(c.pack())
        cmd = ["nexo", "run", "--no-hot", ".", inp]
        out.write_bytes(subprocess.check_output(cmd, cwd="pruebas/corpus"))
        try:
            v.compare([c], out)
            print(m, h, "PASS")
        except AssertionError as error:
            print(m, h, error.__cause__ or error)
```

Amplié el estudio a 1.902 casos de colas con escala s·2ᵉ. Antes de ejecutarlos determiné los pivotes y el rango por complementos de Schur racionales sobre la matriz de productos escalares. Las dos compilaciones coincidieron en toda la salida. Rango, permutación, fallo tipado y reconstrucción pasaron en todos. Hubo 1.091 discrepancias de ortogonalidad, desglosadas en 329 con primer pivote axial, 186 con varias columnas y 576 con primer pivote no axial. Las dos últimas familias incluyen, respectivamente, las matrices de filas `[(2,1,1),(0,s,0),(0,s,s),(0,0,s)]` y `[(2,1),(2,1),(0,s),(0,s)]`. En ambas corresponde rango 1 y una Q de columnas ortonormales. Ambas dieron un defecto de 0,25.

### D6 · la entrada independiente de informe admite destinos internos

El punto 2 de las comprobaciones de [distribución](distribucion.md) exige mantener la protección de destinos internos. Doce lanzadores la aplican. En cambio, la entrada `__main__` de [informe.py](../benchmarks/informe.py) pasa el directorio a `report` sin el control `external`. Con una ruta vacía crea `resultados/` antes de fallar al abrir `selección.json`. Con la carpeta histórica de la segunda revisión termina con código 0 y genera otros 18 archivos dentro de la copia del paquete. Las rutas habituales que pasan por los lanzadores protegidos sí rechazan el destino.

Para reproducirlo desde `Nexo.Math/` sin escribir en el árbol original, ejecutar el siguiente ensayo en una copia desechable. Debe rechazarse el destino antes de crear el directorio de salida.

```sh
OUT=$(mktemp -d)
cp -R . "$OUT/Nexo.Math"
(
  cd "$OUT/Nexo.Math"
  python -B benchmarks/informe.py benchmarks/historico/traslado
  find benchmarks/historico/traslado/resultados -type f | wc -l
)
```

### Controles de la tercera revisión

```sh
cd Nexo.Math
OUT=$(mktemp -d)
python -B pruebas/reproducir.py "$OUT/repro" --binarios --qr
python -B benchmarks/confirmar.py --auditar
python -B benchmarks/qr/comparar.py --auditar
python -B benchmarks/qr/variantes.py --auditar
python -B benchmarks/carga.py
nexo check --costs --json > "$OUT/costes.json"
```

- **Paquete y distribución.** Verifiqué los 254 archivos del commit frente a sus objetos Git, las 126 rutas originales y los 19, 10 y 20 archivos de las tres campañas [históricas](../benchmarks/historico/README.md). Los 270 enlaces locales de esa copia resolvían dentro de la carpeta. Se comprobaron los bloqueos antes de otras órdenes de proyecto. Un bloqueo de ejemplo alterado se rechazó sin reescribirlo. La API publicada y la del alias coinciden en 87 funciones y métodos. Los 110 contratos explícitos `no_alloc` constan como `verified` y `never`. Se mantienen los seis servicios de confianza de `std`.
- **Reproducción.** Pasaron 50 pruebas recursivas, 10 documentales, la copia mínima con 44 y 5 respectivamente y el consumidor hermano con los tres modos. Coincidieron [50 huellas](../pruebas/resultados/reproducción.json). En los corpus principal y ampliado pasaron 1.866 y 18.778 casos, con 753 y 1.857 entradas iguales en los tres modos. Se comprobaron por variante de QR 15.867 entradas y 126 bloques adicionales de 10 a 32 columnas. Estas cifras describen los corpus publicados, anteriores a D5.
- **D1–D4.** Coincidieron las trece líneas del consumidor de D1–D3 con [las salidas actuales](../pruebas/resultados/regresiones.txt). Repetí la muestra independiente de la segunda revisión con 1.152 determinantes, 3.000 normas y 1.050 ajustes de columnas subnormales. El ejemplo de rango de D4 da ahora 2 y ambas soluciones son `[0.9999999999999999, 1]`. Las permutaciones de los otros dos ejemplos son [0,1] y [1,0]. La proyección casi ortogonal da 1 en las dos orientaciones.
- **Cobertura independiente de QR.** Con semilla 151549 comprobé 1.719 matrices de 2 a 40 columnas, con diagonales próximas a mε, columnas giradas, empates de Hadamard, dependencias, permutaciones y cargas ordinarias. Usé pivotes racionales hasta 16 columnas y SciPy para las densas de 24 y 40. Con semilla 192391, 4.684 proyecciones de una columna cubrieron 1.324 cambios de escala, 2.200 cancelaciones, 900 mezclas de exponentes y 260 cargas perpendiculares. Se contrastaron los productos escalares y el cuadrado del residuo con fracciones. Pasaron esas familias en los dos binarios. El máximo error relativo de componentes normales de una columna fue inferior a 3,34·10⁻¹⁶.

### Mediciones y límites de la evidencia

- **Banco principal.** Recompilé las tres variantes de diagnóstico y comprobé las huellas, la disposición de datos y los controles de cada programa. Recalculé los estadísticos de 4.460 registros y 672 controles. Las 900 muestras aceptadas corresponden a 5, 9, 3 y 3 casos de las cuatro campañas, respectivamente. La mínima fue 182.425.222 ns y la MAD relativa máxima, 4,8854 %. Los 14 casos con cociente superior a 2 tienen diagnóstico. En la CPU 2 repetí 300 ejecuciones de crecimiento, cinco por combinación de caso y programa. Pasaron todas las sumas de control. Las 60 razones de tiempo para el doble de trabajo fueron de 1,631 a 2,470, con mediana 1,932.
- **QR.** Reconstruí los 780 registros, 81 controles y 153 mediciones de variantes de las [campañas adicionales](../benchmarks/qr/README.md). La selección de 135 muestras tiene mínimo 630.309.079 ns y MAD relativa máxima 4,1029 %. Verifiqué las dos cargas diádicas por tamaño y los resultados de cinco ejecutables. En la CPU 4 repetí tres pares de tamaños de trabajo por programa y orden. Las 90 sumas de control coincidieron. Las 15 medianas de crecimiento se situaron entre 1,796 y 2,225. Las llamadas de Nexo son más caras en las tres dimensiones. La comparación incluye las validaciones y los algoritmos propios de cada biblioteca.
- **Copias de arreglos.** Contrasté por separado 204 registros del ejemplo mínimo y 504 del [control en QR](../benchmarks/qr/copias/README.md). Repetí `pair4` y `copias1` en la CPU 4. Se reprodujeron las huellas de código y los controles, incluidos los cinco movimientos del bucle original de `pair4` y la suma 80.202.254.080. Los tiempos de estas repeticiones fueron inconclusos por dispersión. El tráfico adicional ya se documenta en [Nexo#49](https://github.com/Hackerprod/Nexo/issues/49). No identifiqué una carencia nueva del compilador.
- **Coste de los empates, observación sin bloqueo.** Probé el ejecutable de QR con una matriz de orden 48 formada por un bloque B y la diagonal [h,1]. Para construir B usé `random.Random(311531)` y 46×46 enteros sucesivos de `randint(-4,4)` por filas, más 256 en la diagonal. En ambos bancos, cada componente de b es la suma de su fila y la solución es el vector de unos. Tanto h=2 como h=1 dieron κ₂≈279 y soluciones correctas. El empate tardío con h=1 activa el coste de Bareiss descrito en la [guía](qr.md). Las dos comprobaciones de 15 rondas, en CPU 1 y 3, tuvieron MAD relativas máximas del 12,56 % y 5,83 %. El cociente de tiempos queda **inconcluso**. Esta observación se mantiene separada de los casos obligatorios.

**Condición de cierre de la tercera revisión.** Revalidar la ortogonalidad de las colas de D5 tras uno o varios reflectores, conservar las decisiones de rango y pivote, comprobar que la entrada de D6 rechaza destinos internos antes de escribir y repetir la verificación con las huellas del candidato corregido. Las cifras de rendimiento siguen asociadas a los ejecutables y controladores identificados en sus informes.

## Cuarta revisión · PASS funcional, M6 pendiente de medición de QR

Revisé el commit `3fa3bebdf42f856a5a6d8458abaae295f22894ea` de Nexo.Libraries, paquete `sha256:51c2a34a14fdf1a2ab7d5ab6f315a06da846a6b5f6cba676580aa810c348666b`. Se mantienen Nexo 0.9.0 `b87b8031`, la [propuesta](propuesta.md) y la [enmienda de distribución](distribucion.md). Los ensayos se hicieron en copias aisladas.

| Entrega | Resultado de la cuarta revisión |
|---|---|
| M1 · paquete y valores | **PASS**. La API conserva las 87 funciones y métodos. Respecto a `100e811`, en `nexo doc --json` solo cambiaron siete números de línea. Pasan las normas fijas de D3. |
| M2 · geometría | **PASS**. Se reprodujeron los contratos, ejemplos y 10.500 giros independientes. |
| M3 · matrices | **PASS**. Verificados los cuatro pares de controles de compilación y 120 productos con extremos IEEE. |
| M4 · factorizaciones | **PASS**. Corregida la ortogonalidad de D5. Se conservan las soluciones, el rango y las permutaciones de D1–D4. Pasaron además 1.152 determinantes, 1.050 ajustes subnormales, 1.719 casos de pivotes y 4.684 proyecciones de los lotes anteriores. |
| M5 · cálculo | **PASS**. Se reprodujeron las 741 semisumas, las 3.000 comparaciones entre normas fijas y dinámicas, las reducciones, las probabilidades y la integración. |
| M6 · distribución y comparación | **PASS** en distribución, D6, reproducción funcional y equivalencia del banco principal. **Sin ejecutar** la nueva campaña de QR en este corte. El cierre conjunto sigue pendiente. |

### D5 y D6 resueltos

- **Ortogonalidad.** El programa de la tercera revisión pasa ahora en el intérprete y en las dos compilaciones. Con m=3 y h=s, la segunda columna de Q es `[0, -0.7071067811865475, -0.7071067811865476]`. El producto del consumidor da 1 en la segunda diagonal de QᵀQ. Se mantienen rango 1, `RankDeficient(1)` y la diagonal de R redondeada a −s. Las 1.902 matrices de entrada de SHA-256 `1abbf81ef2bb9271ff43ee535fcae4ed49bfda46bd0c75102a2644c5b05a1001` dieron cero discrepancias con los mismos esperados que antes detectaban 1.091 fallos. Se comprobó la [escala propia de cada reflector](qr.md) y que solo afecta a la diagonal correspondiente.
- **Nuevos límites.** En un ensayo independiente con semilla 179129 generé 3.726 matrices con dos columnas y permutaciones de filas y columnas, variando la escala del pivote entre 2⁻¹⁰¹⁰ y 2¹⁰¹⁸. Partí de un prefijo de filas `[2x, -x]` y colas `[0, kᵢ·s]` con enteros de ambos signos. La dirección restante es proporcional a los kᵢ. Para obtener la diagonal esperada redondeé √S en la malla entera, con S = Σ kᵢ² y t = ⌊√S⌋. Se elige t+1 cuando 4S > (2t+1)². Coincidieron por bits las 2.939 magnitudes subnormales y las 787 normales. Hubo 381 casos de rango completo y 3.345 de rango 1. El máximo de ‖QᵀQ−I‖∞ fue inferior a 1,56·10⁻¹⁵. Las dos compilaciones dieron salidas idénticas.
- **Destinos.** El reproductor de D6 rechazó la ruta histórica y la ruta inexistente antes de crear directorios. Comprobé que el inventario de archivos y directorios de la copia permaneció intacto. Con una carpeta externa se reprodujeron los 18 archivos históricos por contenido. El [control permanente](../pruebas/destinos.py) confirmó el rechazo de los destinos internos por los 15 lanzadores y del bloqueo obsoleto sin reescribirlo.

### Reproducción y equivalencia del banco principal

Desde una copia de `3fa3beb` se ejecutaron las órdenes siguientes con las dependencias del [banco](../benchmarks/README.md).

```sh
cd Nexo.Math
OUT=$(mktemp -d)
for p in ejemplos pruebas/contratos pruebas/corpus benchmarks/nexo
do
    nexo lock "$p" --check
done
nexo lock --check
python -B pruebas/reproducir.py "$OUT/repro" --binarios --qr
cmp pruebas/resultados/equivalencia.json "$OUT/repro/banco/equivalencia.json"
nexo check --costs --json > "$OUT/costes.json"
```

- **Distribución.** Los 262 archivos cotejados con Git conservan el mapa de los 126 originales y los 19, 10 y 20 archivos históricos. Los 309 enlaces locales del candidato resuelven dentro del paquete. La copia completa pasó 54 pruebas y 10 documentales. La mínima pasó 48 y 5 respectivamente. La aplicación hermana funcionó en los tres modos. Los 111 contratos explícitos `no_alloc` dieron `verified` y `never`.
- **Oráculos.** Se verificaron los 1.887 casos principales y 21.361 ampliados. En los subconjuntos de 774 y 1.942 entradas coincidieron los tres modos. Pasaron 18.471 casos de QR y 126 bloques por variante. Coincidieron las [60 huellas](../pruebas/resultados/reproducción.json). No observé una nueva carencia del compilador.
- **Seis ejecutables.** Además de ejecutar la [prueba de equivalencia](../pruebas/equivalencia.py), comparé los binarios recién compilados con los que conservé de mi reproducción de `100e811`, verificando antes sus huellas frente al informe de esa revisión. Con `readelf -lW`, `-SW` y `-sW` comprobé los límites de los segmentos, las secciones y los símbolos. Coinciden por bytes las seis secciones `.text`, los 24 segmentos `PT_LOAD` y las páginas completas de archivo de 4.096 bytes que los contienen. Los cuatro binarios de Eigen y nalgebra son idénticos. Las dos compilaciones de Nexo difieren cada una en 30 bytes de nombres de símbolos locales de `.strtab`, en los 16 grupos de posiciones del [registro](../pruebas/resultados/equivalencia.json). El último byte de archivo de las páginas de carga está en el desplazamiento 118.783 de ambos binarios. La tabla comienza en 119.712.
- **Datos y controles.** Los tres programas del banco principal dieron las mismas 60 salidas completas, y sus variantes de diagnóstico las mismas 42, al ejecutar ambas revisiones con cero repeticiones de medida. Los datos, condiciones de compilación y fuentes de los controladores coinciden salvo el auxiliar de generación de informes corregido por D6. En una copia de `100e811`, `python -B benchmarks/confirmar.py --auditar` verificó 4.460 registros y 672 controles auxiliares. Al ejecutarlo en `3fa3beb` se rechazó correctamente la atribución de esas muestras a otro paquete.

**Alcance del dictamen.** La equivalencia acredita que los 20 casos del [banco principal](../benchmarks/resultados/informe.md) ejercitan la misma imagen de ejecución bajo las condiciones registradas. Los tiempos y las huellas de la campaña siguen atribuidos a `100e811`. En el ensayo adicional de QR cambiaron las secciones `.text` de Nexo, Ampliada y SinVectorizar. Se debe verificar la [nueva identidad de QR](../pruebas/resultados/identidad-qr.json) frente a los binarios de su próxima campaña y revisar esa medición antes de cerrar M6.

## Quinta revisión · PASS final de Nexo.Math 0.1.0

Revisé el commit `cc6343cba71f1001765d19daa41a72ce149e01cf` de Nexo.Libraries con Nexo 0.9.0 `b87b8031`. La huella del paquete es `sha256:51c2a34a14fdf1a2ab7d5ab6f315a06da846a6b5f6cba676580aa810c348666b`. La biblioteca y los programas de medida conservan el código aprobado en `3fa3beb`. Entre esa revisión y `bb64f3f`, usada para medir QR, solo cambió el dictamen. Después se actualizaron los documentos, las evidencias y los dos comprobadores Python de reproducción y equivalencia.

| Entrega | Dictamen final |
|---|---|
| M1 · paquete y valores | **PASS**. Se mantienen los bloqueos, las 87 funciones y métodos de la API, sus contratos y las normas fijas corregidas. |
| M2 · geometría | **PASS**. Pasan ejemplos, pruebas de orientación y composición y el contraste independiente de 10.500 giros. |
| M3 · matrices | **PASS**. Pasan los controles de préstamos y costes, las verificaciones de vistas, productos, dimensiones y escrituras y los 120 productos con extremos IEEE. |
| M4 · factorizaciones | **PASS**. Confirmados los determinantes, las sustituciones y las decisiones de rango y pivote. Los 1.902 casos de D5 y los 3.726 adicionales de la cuarta revisión siguen dando los resultados esperados. |
| M5 · cálculo | **PASS**. Pasan las normas dinámicas, reducciones, probabilidades, integración y bisección, incluidas las 741 semisumas racionales. |
| M6 · distribución y comparación | **PASS**. Reproducción limpia, protección de destinos, 20 casos principales y ensayo adicional de QR verificados. Los diagnósticos de los casos con cociente superior a 2 están identificados. |

### Verificación del candidato y de la distribución

Cotejé los 253 archivos del candidato con Git. Las 126 rutas originales conservan su correspondencia y los tres conjuntos históricos siguen íntegros. Los 311 enlaces locales del candidato resolvían dentro del paquete. Los dos corpus, sus binarios y las salidas de los tres modos coincidieron por bytes con la cuarta revisión. El [control de destinos](../pruebas/resultados/destinos.json) verificó los 15 lanzadores y la reproducción externa de los 18 archivos de D6.

La [reproducción completa](../pruebas/resultados/reproducción.json) contrastó 60 huellas. Pasaron 23.248 entradas de los dos corpus y las 2.716 del subconjunto de tres modos. Se verificaron 18.471 entradas y 126 bloques por variante de QR. Con el dictamen final, la distribución completa pasó 54 pruebas y 10 documentales. La copia mínima pasó 48 y 5 respectivamente.

Para repetir los controles desde la raíz de esta revisión, con las herramientas del [banco](../benchmarks/README.md) y GNU Binutils, ejecutar las órdenes siguientes. La primera comprobación en la copia aislada verifica los bloqueos antes de las órdenes que podrían regenerarlos.

```sh
set -eu
cd Nexo.Math
OUT=$(mktemp -d)
python -B pruebas/reproducir.py "$OUT/repro" --binarios --qr
python -B benchmarks/qr/comparar.py --auditar
python -B benchmarks/qr/variantes.py --auditar
python -B benchmarks/carga.py
```

### Identidad, mediciones y alcance del PASS

- **Banco principal.** Conserva las muestras y los identificadores de `100e811`. Repetí el contraste de los [seis ejecutables](../pruebas/resultados/equivalencia.json). Coinciden sus 24 segmentos de carga y las 102 salidas completas de programas y casos. La reconstrucción independiente de 4.460 registros y 672 controles confirmó 900 muestras aceptadas, un mínimo de 182.425.222 ns y una MAD relativa máxima de 4,8854 %. Los 14 casos que superan el umbral tienen [diagnóstico](../benchmarks/resultados/diagnóstico/resumen.json).
- **Nueva campaña de QR.** La [identidad previa](../pruebas/resultados/identidad-qr.json) coincide con el [entorno medido](../benchmarks/qr/resultados/entorno.json) y con la recompilación limpia en las 16 fuentes, los dos bloqueos, los tres archivos C y los siete ejecutables. Reconstruí las cargas y las soluciones diádicas, las sumas de control, el orden de los programas y los estadísticos de los 180 registros. Las tres series pasaron en el primer intento. Las 135 muestras de 15 rondas tuvieron mínimo de 179.574.727 ns y MAD relativa máxima de 3,8663 %. En 90 ejecuciones adicionales sobre la CPU 2, los cinco programas en los tres tamaños conservaron sus controles al duplicar el trabajo. Las 15 medianas de crecimiento estuvieron entre 1,850 y 2,201, con mediana global de 1,999.
- **Variantes y perfil.** Verifiqué 81 registros auxiliares y 153 del ensayo aislado. Tres de los nueve grupos cortos superan el 5 % de MAD relativa y se consideran exploratorios. El control de 15 rondas alcanzó una MAD relativa máxima de 3,2467 %. Recompilé y ejecuté el [perfil instrumentado](../benchmarks/qr/perfil/control.json). Coincidieron la huella del binario y el mapa de símbolos, las soluciones y las sumas de control, así como los recuentos de llamadas a `Qr`, `Apply` y `Difference`. Los porcentajes de tiempo variaron con el muestreo.
- **Interpretación.** En los [tres tamaños de QR](../benchmarks/qr/README.md), las razones de tiempo Nexo/Eigen fueron de 32,619 a 38,681 y Nexo/nalgebra de 15,033 a 37,714. La ruta que siempre aplica la transformación ampliada tardó de 8,63 a 37,51 veces lo que la ruta entregada. El PASS acredita los contratos y el protocolo de comprobación. Los cocientes describen esas cargas y las garantías de cada programa en el entorno registrado. La revisión final no identificó otra carencia de Nexo.
