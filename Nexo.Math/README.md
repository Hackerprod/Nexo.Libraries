# Nexo.Math 0.1.0

Biblioteca de cálculo en `F64` para Nexo 0.9.0. Para un proyecto junto a esta carpeta, añade la entrada siguiente a su manifiesto.

```toml
[dependencies]
nexomath = { path = "../Nexo.Math", version = "0.1.0" }
```

Desde el proyecto, ejecuta `nexo lock` y guarda `nexo.lock`. Comprueba su vigencia con `nexo lock --check`. Consulta las firmas y contratos con `nexo doc nexomath`.

## Vectores y matrices fijas

```nexo
use nexomath.fixed.{Vec3, Identity3};
use std.math;
use std.test;

fn Main() {
    let x = Vec3(3.0, 4.0, 0.0);
    let y = test.Value(x.Normalize());
    AssertEq(Identity3() * x, x);
    Print(x.Norm());
    Print(y.Dot(Vec3(1.0, 0.0, 0.0)));
    Print(math.Sqrt(25.0));
}
```
```salida
5.0
0.6
5.0
```

En un programa que propague errores, usa `?` como en el ejemplo de geometría. `std.test.Value` facilita las comprobaciones de estos ejemplos porque convierte un fallo inesperado en una prueba fallida.

- `Vec2`, `Vec3` y `Vec4` ofrecen coordenadas `X`, `Y`, `Z`, `W` según la dimensión. Admiten suma, resta, negación, multiplicación por un escalar a la derecha, `Dot`, `Hadamard`, `Norm` y `Normalize`. En tres dimensiones, `Cross` sigue la regla de la mano derecha.
- `Mat2`, `Mat3` y `Mat4` admiten `+`, `-` y `*` por escalar, vector o matriz del mismo orden. Crea la identidad con `Identity2`, `Identity3` o `Identity4`. Usa `FromRows2`, `FromRows3` o `FromRows4` para dar todas las filas. `Get(i,j)` devuelve `None` fuera de límites. `Transpose()` devuelve una matriz fija y `ToArray()` copia los elementos por filas.
- Las operaciones fijas no reservan memoria dinámica. Los productos directos se acumulan desde +0 en orden creciente. `Norm` divide por la magnitud máxima antes de elevar al cuadrado. Cuando la estimación alcanza la mitad del máximo finito, se acumula la suma exacta de cuadrados en 164 dígitos locales de base 2²⁷. La raíz entera con redondeo al par permite distinguir el máximo finito del desbordamiento a infinito. Los vectores nulos dan norma +0. `Normalize` conserva la dirección aunque la longitud desborde. Rechaza la norma cero y los componentes no finitos.

## Geometría y cámara

Los vectores son columnas, las filas de la matriz son contiguas y la traslación ocupa la última columna. En `B * A * v` actúa primero `A`. Exporta `m.Transpose().ToArray()` cuando el receptor espere columnas contiguas. No se presupone alineación SIMD ni una representación binaria compartida con otro lenguaje.

```nexo
use nexomath.geometry;
use nexomath.fixed.Vec3;
use std.math;

fn Proyectar() -> Result<Vec3, nexomath.Error> with no_alloc, no_block, no_suspend, no_io {
    let ojo = Vec3(0.0, 0.0, 3.0);
    let centro = Vec3(0.0, 0.0, 0.0);
    let v = geometry.LookAtRh(ojo, centro, Vec3(0.0, 1.0, 0.0))?;
    let p = geometry.PerspectiveRhZo(math.Pi() / 2.0, 1.0, 1.0, 10.0)?;
    return geometry.Project(p * v, centro);
}

fn Main() {
    match Proyectar() {
        Ok(p) => { Print(p.Z >= 0.0 and p.Z <= 1.0); },
        Err(error) => { Print(error); }
    }
}
```
```salida
true
```

El sistema es diestro, con la cámara hacia −Z y +Y arriba. `LookAtRh` rechaza ojo y objetivo coincidentes, referencia vertical nula o un seno entre direcciones ≤ 32ε. `PerspectiveRhZo` exige un ángulo vertical en radianes entre 0 y π, aspecto positivo y distancias `0 < near < far`. Proyecta esos planos a profundidades 0 y 1. `Project` divide por la coordenada homogénea y deja la decisión de recorte al programa. `AffinePoint` y `AffineDirection` exigen la última fila `[0,0,0,1]` y aplican respectivamente `w=1` y `w=0`.

`Translation` y `Scaling` copian sus parámetros, incluso si son especiales IEEE. `FromQuaternion` normaliza `(x,y,z,w)`, con parte escalar `w`. `AxisAngle` normaliza el eje y usa radianes. Ambos constructores requieren datos finitos y norma positiva. `Components` devuelve las cuatro componentes. Los signos opuestos representan la misma rotación. `a.Compose(b)` aplica primero `b` y renormaliza el producto de Hamilton. `Rotate(v)` equivale al producto directo `ToMat3() * v`.

## Matrices rectangulares y préstamos

```nexo
use nexomath.dense;
use std.test;

fn Main() {
    let columnas = [1.0, 4.0, 2.0, 5.0, 3.0, 6.0];
    let vista = test.Value(dense.Borrow(3, 2, columnas));
    let a = vista.Transpose();
    let b = test.Value(dense.FromRows(3, 2, [7.0, 8.0, 9.0, 10.0, 11.0, 12.0]));
    var c = test.Value(dense.Zeros(2, 2));
    test.Value(dense.Gemm(a, b.AsView(), edit c));
    Print(c.Get(1, 1));
    let completa = c.AsView();
    let esquina = completa.Block(0, 0, 1, 1);
    Print(test.Value(esquina).Get(0, 0));
}
```
```salida
Some(154.0)
Some(58.0)
```

`Matrix` posee una `List<F64>`. `Zeros(m,n)` e `Identity(n)` reservan la salida. `FromRows(m,n,move datos)` consume la lista contigua sin duplicarla. `Borrow` admite listas, arreglos y porciones de longitud exacta. Una vista conserva los datos prestados. Si guardas una transpuesta o un bloque, guarda primero la vista que los originó. Termina su alcance o usa `Drop` en orden inverso antes de editar al propietario.

| Operación | Forma y coste |
|---|---|
| `Rows`, `Cols`, `Get`, `Set` | Tiempo y espacio constantes. Solo el propietario permite `edit a.Set(i,j,x)`. |
| `AsView`, `Transpose`, `Block(f,c,m,n)` | Metadatos de lectura en tiempo constante. El bloque incluye su inicio y excluye el final. Admite bordes vacíos. |
| `MatrixView.Copy()` | Matriz independiente en orden lógico, con una lista de m·n valores. |
| `AddInto`, `SubInto` | Formas idénticas en las tres matrices. O(mn), sin reservas ni difusión. |
| `GemvInto(a,x,edit y)` | Sobrescribe y con m componentes. Requiere que x tenga n. O(mn) sin reservas. |
| `Gemm(a,b,edit c,alpha:1.0,beta:0.0)` | A(m,k), B(k,n), C(m,n). Calcula αAB + βC sin reservar. O(mkn + mn). |
| `Multiply(a,b)` | Reserva m·n elementos nuevos y aplica `Gemm`. |

Si β es cero se omite la lectura de C. Si α es cero o k es cero se omite el producto. Si se omiten ambos términos se escribe +0. Se permiten dos vistas del mismo origen como entradas, por ejemplo en `Multiply(a.AsView(),a.AsView())`. El préstamo editable del destino debe ser independiente. Las formas 0×n, m×0 y 0×0 son distintas. Una salida sin elementos se resuelve en tiempo constante.

## Resolver sistemas y ajustar datos

```nexo
use nexomath.dense;
use nexomath.dense.factor;
use std.test;

fn Main() {
    let a = test.Value(dense.FromRows(2, 2, [0.0, 2.0, 1.0, 3.0]));
    let lu = test.Value(factor.Lu(a.AsView()));
    Print(test.Value(lu.Solve([4.0, 7.0])));
    Print(test.Value(lu.Solve([0.0, 1.0])));
    let diseno = test.Value(dense.FromRows(3, 2, [1.0, 0.0, 1.0, 1.0, 1.0, 2.0]));
    let ajuste = test.Value(factor.LeastSquares(diseno.AsView(), [1.0, 2.0, 2.0]));
    test.Near(ajuste.Solution[0], 7.0 / 6.0);
    test.Near(ajuste.Solution[1], 0.5);
    test.Near(ajuste.ResidualNorm * ajuste.ResidualNorm, 1.0 / 6.0);
}
```
```salida
[1.0, 2.0]
[1.0, 0.0]
```

| Método | Requisito y representación | Trabajo y almacenamiento |
|---|---|---|
| `factor.Lu(a)` | Cuadrada. Pivoteo parcial por filas, primer índice al empatar. `Row(i)` da la fila original en i. `A[p,:] = L·U`. | O(n³). Una copia n×n y permutación de n índices. `Lower` y `Upper` extraen copias n×n. L tiene diagonal unitaria. |
| `factor.Cholesky(a)` | Simetría exacta y radicandos positivos. `A = L·Lᵀ`. `Lower()` presta L. | O(n³). Una copia n×n. |
| `factor.Qr(a)` | m ≥ n > 0. Householder y pivoteo por mayor norma restante, primer índice al empatar. `Column(j)` da la columna original en j. `A[:,p] = Q·R`. | O(mn²) en el recorrido habitual. Una copia m×n, tres vectores de longitud n para reflectores, columnas y escalas y trabajo temporal O(m). Un desempate tras varios reflectores puede requerir una tabla triangular de enteros de precisión ampliada. `Orthogonal()` materializa Q delgada m×n. `Upper()` copia R de n×n. |

Si necesitas resolver Ax=b una sola vez, usa `factor.Solve`. Para varias cargas conserva el factor. Cada `Solve(b)` requiere O(n²) y devuelve una lista nueva de n soluciones. Reserva `LuFactor.Inverse()` para obtener todos los elementos de la inversa. Resuelve n columnas en O(n³) con una matriz de salida y una columna auxiliar. `Lu` prepara el producto de la diagonal de U mediante mantisa y exponente. Si la escala del producto se acerca al intervalo subnormal o al límite superior, multiplica las mantisas enteras y redondea una sola vez al par. Esa ruta requiere O(n²) operaciones adicionales y hasta 2n enteros temporales. `Determinant()` aplica el signo de la permutación en tiempo constante, sin reservar.

`factor.LeastSquares` y `QrFactor.LeastSquares` usan la cola de Qᵀb para la norma del residuo. Sobre el factor preparado el coste es O(mn), con m pares de mantisa y exponente, n soluciones en orden original y hasta m−n valores auxiliares para residuos cercanos al máximo. Se conserva el exponente de las columnas pequeñas y de cada entrada del segundo miembro. Cada reflector conserva además una escala local si la parte restante de la columna es subnormal. La proyección utiliza el producto escalar con la columna original del reflector para conservar componentes pequeñas. `Upper()` redondea R a la escala original de cada columna. En una diagonal subnormal recalcula la norma de la parte activa para redondear una sola vez, con coste adicional O(m) por diagonal. La resolución conserva internamente más precisión cuando una entrada de R es subnormal. `Rank()` cuenta el prefijo que satisface |Rᵢᵢ|/|R₀₀| > mε. Si R₀₀ es cero, el rango es cero. Cerca de un empate, el cociente calculado a partir de `Upper()` puede perder bits usados en la decisión. Una proyección casi ortogonal o una matriz mal condicionada pueden producir errores relativos grandes en componentes aisladas. Consulta [las decisiones de rango y los costes de QR](docs/qr.md).

## Reducciones y cálculo

```nexo
use nexomath.numeric;
use std.math;
use std.test;

fn Main() {
    let x = [1000.0, 1001.0, 999.0];
    var p = [0.0, 0.0, 0.0];
    test.Value(numeric.SoftmaxInto(x, edit p));
    test.Near(test.Value(numeric.Sum(p)), 1.0);
    let raiz = test.Value(numeric.Bisect(fn(x: view F64) -> F64 {
        return x * x - 2.0;
    }, 0.0, 2.0, 0.000000000001, 0.0, 50));
    test.Near(raiz.Value, math.Sqrt(2.0));
    let integral = test.Value(numeric.Simpson(fn(x: view F64) -> F64 {
        return x * x * x;
    }, 0.0, 1.0, 16));
    Print(integral);
}
```
```salida
0.25
```

`numeric` opera con `Slice<F64>` sin reservas. `Dot` y `Norm` siguen las reglas de `fixed`. `Sum` y `DotAccurate` exigen finitud y compensan la suma por el método de Neumaier. Los productos de `DotAccurate` ya están redondeados. Las cuatro reducciones admiten secuencias vacías y devuelven +0. Los productos exigen longitudes iguales.

`SoftmaxInto` escribe una sola fila en un destino de igual longitud. `LogSumExp` conserva una aparición del máximo aparte, incluso cuando sumar la contribución restante a 1 redondearía a 1. Ambas funciones requieren datos finitos y no vacíos. Al desplazar por el máximo se admiten diferencias que lleguen a −∞ y exponenciales que redondeen a cero.

`Bisect` exige una función continua, extremos finitos ordenados de forma estricta, tolerancias finitas `absTol ≥ 0`, `0 ≤ relTol < 1`, al menos una positiva, y presupuesto positivo. Prueba primero el extremo inferior y después el superior. Un cero exacto colapsa el intervalo. En otro caso, `Value` es la semisuma de `Low` y `High` redondeada una vez. La parada exige que la mayor distancia a los extremos sea como máximo `max(absTol,relTol·abs(Value))`. `Iterations` cuenta evaluaciones interiores. La parada se revisa incluso tras la última evaluación permitida.

`Simpson` exige un número par de paneles entre 2 y 2⁵³. Con límites iguales devuelve +0 sin evaluar. Con límites invertidos cambia el signo. Evalúa los nodos crecientes una sola vez y compensa la suma ponderada. El usuario debe proporcionar a ambos métodos una función determinista que termine, sin reservas, E/S, suspensión ni bloqueo.

## Errores y precisión

Los índices y tamaños son `I64` desde cero. Se comprueba que el recuento y el tamaño en bytes quepan antes de reservar. La memoria física disponible depende del proceso. Toda función pública declara `no_io`, `no_block` y `no_suspend`. Los fallos recuperables usan `Result<T,nexomath.Error>`. Ante un `Err`, el estado de los destinos `edit` se conserva. Se validan formas y controles antes de calcular.

| Error | Significado |
|---|---|
| `InvalidShape`, `SizeOverflow` | Dimensión negativa o tamaño irrepresentable. |
| `LengthMismatch`, `ShapeMismatch`, `OutOfBounds`, `Empty` | Longitud incorrecta, formas incompatibles, índice o bloque fuera de límites, o ausencia de datos requeridos. |
| `InvalidParameter`, `NonFinite`, `OutOfRange` | Control fuera del dominio, dato o evaluación no finitos, o intermedio o resultado fuera de rango. |
| `ZeroNorm`, `Degenerate` | Dirección nula, base de cámara inválida o división homogénea por cero. |
| `NotSquare`, `Singular(i)`, `SmallPivot(i)` | Se exige una matriz cuadrada. En LU el pivote i es cero o su magnitud relativa al máximo original es ≤ nε. |
| `NotSymmetric`, `NotPositiveDefinite(i)`, `RankDeficient(r)` | Asimetría, radicando no positivo en la etapa i o rango estimado insuficiente r. |
| `NoBracket`, `Stagnation`, `NoConvergence(i)` | Faltó cambio de signo, el redondeo impide avanzar o se agotaron i iteraciones. |

Se usa IEEE 754 binary64 con ε = 2⁻⁵² y redondeo al más próximo con empates al par. Los operadores, productos directos y combinaciones matriciales permiten infinitos, NaN, ceros con signo y subnormales. Los demás cálculos con validación requieren datos finitos. El subdesbordamiento gradual se conserva. Un determinante que redondea a cero y una división de sustitución cuyo numerador calculado es no nulo y cuyo cociente redondea a cero devuelven `OutOfRange`. Este control no puede recuperar información perdida antes de la división.

## Comprobar la distribución

La carpeta `Nexo.Math/` contiene el paquete, los [ejemplos](ejemplos/main.n), las [pruebas](pruebas/README.md), el [banco de rendimiento](benchmarks/README.md) y la [verificación](docs/verificacion.md). El paquete solo necesita Nexo y su biblioteca estándar. Para instalar una copia mínima conserva `nexo.toml`, los archivos `.n` de esta carpeta, `dense/` y este manual. Puedes incluir `ejemplos/` sin cambiar su bloqueo.

En la distribución completa, desde `Nexo.Math/`, comprueba los bloqueos antes de ejecutar las demás órdenes.

```sh
set -eu
for p in ejemplos pruebas/contratos pruebas/corpus benchmarks/nexo
do
    nexo lock "$p" --check
done
nexo lock --check
nexo check
nexo check --costs
nexo check --trust
nexo fmt . --check
nexo test
nexo test --doc
nexo doc --json
(cd ejemplos && nexo run --no-hot)
```

La suite recursiva incluye proyectos anidados. Para probar solo la biblioteca usa `nexo test nexomath.n` y `nexo test --doc README.md`. El consumidor comprueba la cámara, el paso de partículas, las cargas de equilibrio, la recta ajustada y la clase máxima de cada fila.
