# Nexo.Math 0.1.0 · validación independiente de la propuesta

**Dictamen final B · PASS de diseño, 28 de diciembre de 2026.** Los cuatro bloqueantes de la primera revisión están resueltos. El alcance del dictamen es la especificación. Las entregas M1–M6 deberán demostrar la exactitud, la portabilidad, los costes y los tiempos de la biblioteca.

La revisión vigente de [propuesta.md](propuesta.md) tiene SHA-256 `6fdc1b86a508e8d83dbae3c7049e4b8c0b4ed2e59f302352aa61e30e5067b3aa`. Se mantuvieron Nexo 0.9.0 y la revisión [b87b8031](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador). El historial de la primera revisión se conserva a continuación de la revalidación.

## Revalidación de los cambios

| Punto | Resultado y evidencia de cierre |
|---|---|
| B1 · Punto medio | **PASA**. Las ramas de las líneas 130–138 coinciden con [libstdc++ 14.2, líneas 238–248](https://raw.githubusercontent.com/gcc-mirror/gcc/releases/gcc-14.2.0/libstdc%2B%2B-v3/include/std/numeric). Verifiqué en los nueve casos de las líneas 160–172 que ambas evaluaciones son finitas y de signos opuestos, que la distancia máxima cumple la tolerancia inicial y que el valor esperado coincide en bits con la semisuma racional redondeada al par. Incluye el empate subnormal negativo que produce −0. |
| B2 · Subdesbordamiento | **PASA**. Las líneas 57–60, 93, 110, 122, 152–153 y 174–204 separan la referencia matemática de la secuencia IEEE y los extremos de las cotas ordinarias. Los casos se clasifican antes de ejecutar Nexo. Las divisiones de sustitución con numerador no nulo cuyo cociente redondea a cero exigen `OutOfRange`. La propuesta delimita la pérdida anterior a la división, conserva los subnormales no nulos y acepta el numerador cero. Verifiqué los bits de las operaciones subyacentes en los tres modos de Nexo. |
| B3 · Vista prestada | **PASA**. Las líneas 28 y 158 exigen `NX-E1318` al devolver la vista de un propietario local y `from(a)` para el préstamo del llamante. Se aceptó el positivo de un consumidor con descriptor devuelto por método. Las cuatro pruebas negativas aisladas pasaron con `nexo test`. |
| B4 · Interpretación de tiempos | **PASA**. Las líneas 218–249 definen LU-1, LU-16 y SPD-1 como costes de llamadas públicas para datos válidos comunes. Cada cociente debe identificar los controles y costes incluidos. Se especifican la copia de la matriz, la vida del factor, los segundos miembros, las soluciones propietarias, la suma de control y las liberaciones. LU-16 cronometra 16 llamadas separadas y distingue tiempo por lote y por solución. Reproduje las diferencias de Eigen del primer dictamen y contrasté en nalgebra 0.34.1 `src/linalg/lu.rs:93,221–234` y `src/linalg/cholesky.rs:134–142,194–198` la propiedad de las entradas, la copia de los segundos miembros y los retornos opcionales. |
| [Nexo#38](https://github.com/Hackerprod/Nexo/issues/38) · Cero con signo | **PASA**. Las líneas 74 y 155 exigen directamente bits 0 en la norma de secuencias de ceros, también negativos, y de la entrada vacía. En `b87b8031` no se puede deducir esa propiedad de `math.Abs`. |

### Comprobaciones adicionales

En B1 comparé también **741 pares ordenados por valor** con extremos distintos. Para reproducirlos, tomar el conjunto siguiente y añadir el negativo de cada elemento. Los 39 valores distintos dan 741 elecciones de dos extremos `a < b`. Las constantes siguen la sección 3.1 y `q=2⁹⁷¹`.

```text
0, s, 2s, 3s, 4s, N−s, N, N+s, N+3s, 2N−s, 2N, 2N+2s,
1, 10¹⁶, M/2−q/2, M/2, M/2+q/2, M−2q, M−q, M
```

En cada par comprobé igualdad bit a bit entre `float((Fraction.from_float(a)+Fraction.from_float(b))/2)` en Python y `std::midpoint(a,b)` en C++20 con GCC 14.2.0 y `-ffp-contract=off`. Los 741 pares coincidieron. Este contraste verifica la referencia que adopta la propuesta.

Para B2 y #38 se comprobaron los redondeos con `nexo run --no-hot`, `nexo build --no-hot` y `nexo build --no-hot --debug`. El resultado de la tercera operación es precisamente el cero que la resolución deberá detectar al producir `OutOfRange`.

Para repetir la prueba con la biblioteca implementada, guardar el programa como `Nexo.Math/ejemplos/redondeos.n` y ejecutar `nexo run --no-hot redondeos.n` desde esa carpeta. Los dos programas de coma flotante de este documento comprueban que `z` es −0 y que la norma de ambos vectores es +0. Por defecto, la última línea muestra los bits de la norma de `[z, z]`. El argumento `abs` conserva las comprobaciones y muestra en esa línea los bits de `math.Abs(z)`, la medida original.

```nexo
use std.cli;
use std.math;

fn Main() {
    let x = math.Pow(2.0, -538.0);
    let y = math.Pow(2.0, -537.0);
    let divisor = math.Pow(2.0, 1023.0);
    Print(math.Bits(x*y));
    Print(math.Bits(2.0*x*y));
    Print(math.Bits(math.Pow(2.0, -1000.0)/divisor));
    Print(math.Bits(1.0/divisor));
    Print(math.Bits(0.0/divisor));
    let z = -0.0;
    AssertEq(math.Bits(z), 9223372036854775808);
    let absoluto = math.Abs(z);
    let bitsNorma = math.Bits(nexomath.numeric.Norm([z, z]));
    AssertEq(bitsNorma, 0);
    AssertEq(math.Bits(nexomath.numeric.Norm([z, absoluto])), 0);
    Print(if cli.Get(0) == Some("abs") then math.Bits(absoluto) else bitsNorma);
}
```

```salida
0
1
0
2251799813685248
0
0
```

Salida original de `b87b8031`, reproducible con `nexo run --no-hot redondeos.n abs`. En [`4badaa41`](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680/compilador) solo cambia la última línea, de `9223372036854775808` a `0`. Ambas revisiones anuncian Nexo 0.9.0. La segunda incluye la [corrección 914417b0](https://github.com/Hackerprod/Nexo/commit/914417b088f99badd215136e570705c97c53164e) que elimina el signo de −0 en `std.math.Abs`.

```text
0
1
0
2251799813685248
0
9223372036854775808
```

El positivo mínimo de B3 conserva al propietario en el llamante. Es el complemento del negativo reproducible en el historial.

```nexo
struct Vista { datos: Slice<F64>; }
fn F(xs: view List<F64>) -> Vista from(xs) {
    return Vista(xs[0..<1]);
}
fn Main() {
    let xs = [1.0];
    Print(F(xs).datos[0]);
}
```

```salida
1.0
```

## Historial de la primera revisión

Los resultados de esta sección corresponden exclusivamente a la versión inicial. Los cuatro puntos quedaron cerrados en la revalidación anterior.

**Dictamen inicial B · FAIL, 28 de diciembre de 2026.** Cuatro puntos requieren corrección en el diseño. No se ha evaluado una implementación de Nexo.Math ni se han medido sus tiempos.

Revisión de [propuesta.md](propuesta.md) con SHA-256 `fd1f1e58d8b1acc0a6b8a41ca8de41ced1fa3a8e533e28e1d0ddc6d2c3cfd706`. Las líneas citadas corresponden a esa copia. La referencia de Nexo es [b87b8031](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador), versión 0.9.0. Se consultaron la skill local `.agents/skills/nexo/SKILL.md`, sus tres guías, los paquetes de ejemplo y el árbol `compilador/`.

### Bloqueantes

1. **El punto medio de `Bisect` puede estar mal redondeado** (§3.5, línea 126). Para `lo=1`, `hi=10¹⁶`, la fórmula `lo+(hi−lo)/2` da 5 000 000 000 000 001 en Nexo. El valor exacto es 5 000 000 000 000 000,5 y el redondeo al par da 5 000 000 000 000 000, también obtenido con `std::midpoint` de C++20. Con `f(x)=x−2`, `absTol=5·10¹⁵`, `relTol=0` y presupuesto 1, la divergencia ya se observa en el éxito inicial con cero evaluaciones interiores. También falla para `lo=s`, `hi=4s`, donde `s=2⁻¹⁰⁷⁴`. La fórmula da `3s` y corresponde `2s`. [WG21 P0811R3, Floating-point types](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2019/p0811r3.html) advierte del doble redondeo. Para cerrar B1, definir una regla sin desbordamiento ni doble redondeo y comprobar ambos casos, extremos de igual signo próximos al máximo y extremos de signo opuesto. Para comprobar `Value` sirve redondear una sola vez la semisuma racional exacta de los dos extremos.

2. **El dominio de las cotas de error no separa el subdesbordamiento** (§§3.1 y 4, líneas 146 y 154–165). Para el producto de longitud uno con `a=2⁻⁵³⁸` y `b=2⁻⁵³⁷`, ambos datos son normales. El producto real es `2⁻¹⁰⁷⁵` y redondea a cero. Ante el producto real, el error excede en un factor `2⁴⁹` la cota `8ε·|ab|`. Frente a `math.fsum([a*b])` el error es cero. La elección de referencia cambia el veredicto. También `A=[2¹⁰²³]`, `b=[2⁻¹⁰⁰⁰]` tiene `κ₂=1`, pero la solución exacta `2⁻²⁰²³` redondea a cero, con residuo escalado 1 frente a `128ε`. Para cerrar B2, especificar qué compara cada oráculo. Aplicar las cotas relativas en el dominio que las justifica, separar los extremos con comprobaciones absolutas o de bits y fijar el resultado o error esperado de la resolución cuando la solución se pierde por escala. Conservar ambas regresiones.

3. **El diagnóstico de escape de una vista local no coincide con el negativo previsto** (§§2 y 4, líneas 28 y 144). Devolver un descriptor con una porción de una lista local da `NX-E1318`. La misma respuesta aparece al devolver `a.Read()` cuando `Read` lleva `from(self)` y `a` es local. La prueba con `// compile_fail NX-E1104` falla. Lo confirman `contrato/invalido/d16_vista_de_lo_que_acaba.n` y `src/loans.rs:793–795`. `NX-E1104` sí corresponde, por ejemplo, al escape de una función anónima con captura prestada en `contrato/invalido/d13_prestamo_escapa_por_metodo.n`. Para cerrar B3, exigir `NX-E1318` en el negativo de la vista y un positivo que tome prestado del llamante mediante `from`. Puede conservarse `NX-E1104` para un caso independiente que lo produzca.

4. **Los cocientes de LU y Cholesky carecen de una regla para comparar las validaciones** (§§3.4 y 5, líneas 103–106 y 179–192). Con Eigen 3.4.0, `LLT` sobre `[[4,55],[2,3]]` da `Success` y reconstruye aproximadamente `[[4,2],[2,3]]`. Nexo exige `NotSymmetric`. `PartialPivLU` resuelve `diag(1,ε)` con `b=[1,1]` y obtiene `[1,2⁵²]`, mientras Nexo exige `SmallPivot(1)`. Eigen documenta estos supuestos en `Eigen/src/Cholesky/LLT.h:37–62` y `Eigen/src/LU/PartialPivLU.h:51–58`. [Cholesky de nalgebra 0.34.1](https://docs.rs/nalgebra/0.34.1/nalgebra/linalg/struct.Cholesky.html#method.new) también presupone simetría. El banco válido evita los rechazos, pero la validación de Nexo sigue costando tiempo. Para cerrar B4, declarar si se mide la llamada pública con las garantías de cada biblioteca, enumerando las diferencias junto a los cocientes, o si se exige validación equivalente cronometrada. En ambos casos fijar qué copias, reservas y materialización de soluciones entran en cada serie, incluidas las 16 resoluciones. Evitar atribuir la diferencia exclusivamente a la factorización.

### Evidencia reproducible

Desde `Nexo.Libraries` se cargó `source ../entorno-local.sh`. Las pruebas se hicieron en un directorio aislado, sin cambios en Nexo o en la propuesta. Para repetir los resultados de coma flotante con la biblioteca implementada, guardar esta adaptación como `Nexo.Math/ejemplos/valores.n` y ejecutar las órdenes desde esa carpeta. La última línea muestra por defecto los bits de la norma de `[z, z]`. Con `abs` muestra los de `math.Abs(z)`.

```nexo
use std.cli;
use std.math;

fn Main() {
    let a = 1.0;
    let b = 10000000000000000.0;
    let s = math.FromBits(1);
    Print(a + (b - a) / 2.0);
    Print(math.Bits(s + (4.0 * s - s) / 2.0));
    Print(math.Bits(math.Pow(2.0, -538.0) * math.Pow(2.0, -537.0)));
    Print(math.Bits(math.Pow(2.0, -1000.0) / math.Pow(2.0, 1023.0)));
    let z = math.FromBits(9223372036854775808);
    AssertEq(math.Bits(z), 9223372036854775808);
    let absoluto = math.Abs(z);
    let bitsNorma = math.Bits(nexomath.numeric.Norm([z, z]));
    AssertEq(bitsNorma, 0);
    AssertEq(math.Bits(nexomath.numeric.Norm([z, absoluto])), 0);
    Print(if cli.Get(0) == Some("abs") then math.Bits(absoluto) else bitsNorma);
}
```

```salida
5000000000000001.0
3
0
0
0
```

Salida original de `b87b8031` con `abs`. En `4badaa41` solo cambia la última línea, de `9223372036854775808` a `0`.

```text
5000000000000001.0
3
0
0
9223372036854775808
```

```sh
nexo check valores.n --costs
nexo run --no-hot valores.n
nexo run --no-hot valores.n abs
nexo build --no-hot valores.n -o valores && ./valores && ./valores abs
nexo build --no-hot --debug valores.n -o valores-dbg && ./valores-dbg && ./valores-dbg abs
```

En la revisión inicial, los tres modos coincidieron con la salida original. La última línea muestra que `math.Abs(−0.0)` conservaba el signo en `b87b8031`. Está registrado en [Nexo#38](https://github.com/Hackerprod/Nexo/issues/38). Al calcular la norma del vector nulo se debe devolver expresamente +0 y verificar sus bits. Este comportamiento de `std` no impide implementar la propuesta.

Negativo mínimo para B3. Con `nexo check vista.n` el diagnóstico señala el valor de retorno. Con `nexo test vista.n` pasa la prueba indicada.

```nexo compile_fail NX-E1318
// compile_fail NX-E1318
struct Vista { datos: Slice<F64>; }
fn F() -> Vista {
    let xs = [1.0];
    return Vista(xs[0..<1]);
}
fn Main() {
    Print(F().datos[0]);
}
```

Para B4 se utilizó GCC 14.2.0 con `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -DEIGEN_DONT_PARALLELIZE`. Guardar el ejemplo como `eigen.cpp` y ejecutar `g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -DEIGEN_DONT_PARALLELIZE -I "$EIGEN_INCLUDE_DIR" eigen.cpp -o eigen && ./eigen`.

```cpp
#include <Eigen/Core>
#include <Eigen/LU>
#include <Eigen/Cholesky>
#include <iomanip>
#include <iostream>
#include <limits>
int main() {
    Eigen::MatrixXd a(2,2);
    a << 4,55,2,3;
    Eigen::LLT<Eigen::MatrixXd> ch(a);
    std::cout << std::setprecision(17) << (ch.info() == Eigen::Success)
              << "\n" << ch.reconstructedMatrix() << "\n";
    a << 1,0,0,std::numeric_limits<double>::epsilon();
    Eigen::PartialPivLU<Eigen::MatrixXd> lu(a);
    std::cout << lu.solve(Eigen::Vector2d::Ones()) << "\n";
}
```

### Resto de la revisión

| Requisito | Dictamen y evidencia |
|---|---|
| Encaje y alcance | **PASA**. La estructura separa geometría, matrices, factorizaciones y cálculo. `nexo doc std.math`, `std/core.n`, `std/prelude.n`, `std/time.n` y `ejemplos/calculo.n` respaldan la reutilización. No encontré en la API pública de `std` equivalentes de los algoritmos propuestos. |
| Tipos y coste | **PASA para las construcciones comprobadas**. Un paquete mínimo con alias local, módulo hijo que accede a un campo privado del padre, dos `impl Mul`, `Slice` en `Result` con `from`, `Call` público y `math.Abs/Max` especializados pasó `nexo check --costs`, `nexo lock --check`, ejecución y compilación normal y de depuración. El consumidor devolvió `Ok(21.0)` y `4.0` en los tres modos. Las cuatro pruebas negativas aisladas pasaron tras cambiar la de escape a `NX-E1318`. |
| Investigación primaria | **PASA**. Se consultaron en línea los enlaces técnicos de §§2 y 3.5. Las referencias de Eigen, GLM, glam, nalgebra, faer, NumPy, SciPy, BLAS/LAPACK, Julia, Gonum, Boost, Java y Python sustentan decisiones verificables. Las convenciones de escala, pivotes y tolerancias son decisiones propias de Nexo.Math. La aplicación de WG21 requiere B1. |
| Ejemplos y controles | **PASA para las cifras revisadas**. NumPy 2.3.5 y SciPy 1.17.0 confirmaron solución `[1,2]`, diagonal de Cholesky `[2,√2]`, ajuste `[7/6,1/2]`, permutación `[1,0]` y residuo cuadrático ≈ 1/6. El cociente de errores de Simpson fue 16,0553 y `logsumexp([0,−40])` dio 4,248354255291589·10⁻¹⁸. |
| Medición | **FALLA en B4**. Los casos, versiones y métodos existen. Se revisaron `nalgebra-0.34.1/src/base/blas.rs:342,729`, `src/toolchain.rs:120–121` y `nexo doc std.time.Ticks`. El protocolo distingue calentamiento, muestras, ruido y salidas. Quedan sin ejecutar los programas de medición de M6. |
| Entregas | **NO EVALUADO en ejecución**. La valoración es de diseño. La corrección de B1–B4 permite revalidarlo. La exactitud, el coste real, la distribución y el rendimiento se deberán demostrar con las entregas M1–M6. |
