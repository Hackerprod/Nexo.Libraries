# Nexo.Math 0.1.0 · revisión independiente de la migración

**Dictamen B · PASS de diseño** sobre `7eab0afcacfd133e8e872efeee0e894b71120aa7` de Nexo.Libraries, 30 de diciembre de 2026. La [propuesta de A](propuesta-migracion.md) tiene SHA-256 `6f13a3e2ad269641364aac4dcf44f80aef9d8d6ea00c7b1ac036dbdb395160a5`. Las dos fases son viables y se pueden distinguir sus efectos. Mantengo la API, los errores, la precisión, los costes y todas las condiciones de [M1–M6](propuesta.md), [distribución](distribucion.md) y [D1–D6](validacion-implementacion.md). Quedan pendientes la comparación de C y la verificación de D. Este dictamen no acredita mejoras de tiempo o memoria.

## Qué debe permanecer fijo

1. C debe extraer dos copias de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`, árbol de Math `e90cee1804e935b4b62db79ace0d64a5e8b6e1d4`. Verifiqué también la identidad con el árbol de `4437aefc`. La comparación inicial usa **el mismo código, controladores, bloqueos y datos** en b87b8031 y 07ac8865. Debe poder comprobarse por archivo antes y después de ejecutar. Una incompatibilidad se publica con su comando y salida íntegra. Toda adaptación recibe su propia identidad y comparación.
2. Publicar ese corte y esperar la confirmación del coordinador. Después, con 07ac8865 fijo, comparar por separado cada cambio con el original, medir el conjunto elegido y contrastarlo directamente con la base si el ejecutable cambia. Identificar también los descartes. La única modificación previa de la biblioteca en los ensayos es la variante histórica de control de QR, idéntica en los dos compiladores, aislada y ajena a la pareja principal.
3. D debe verificar el candidato exacto con reconstrucción, controles y mediciones propios. Ninguna muestra se atribuye a otra combinación de binario, entrada y condiciones. Mantener el acceso a la distribución anterior e indicar la revisión mínima probada de la nueva.

## Compatibilidad que comprobé

Trabajé con tres extracciones independientes mediante `git archive`, fuera del repositorio, en Linux x86-64 con GCC 14.2.0, Python 3.12, NumPy 2.3.5 y SciPy 1.17.0. El formato `longdouble` local ofrece 64 bits significativos. Con `NEXO_CACHE=no`, directorios temporales separados y las rutas absolutas de las CLI contrasté la revisión de cada árbol, `sha256sum` del ejecutable y `nexo version --json`. Coinciden las tres identidades de [A](propuesta-migracion.md#qué-se-compara). Solo el destino devolvió en JSON la revisión completa y `dirty=false`.

Desde la raíz de cada copia, la siguiente orden produjo `3c4f4e5897cf8ea80f974df46b8b0192ac7c10a4b191722a53fc1ede9d22258f` para el inventario de 253 archivos. Volví a comprobar cada huella al acabar.

```sh
find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum
```

Ejecuté los cinco `lock --check` antes de cualquier comando que pueda escribir bloqueos. Pasaron `check`, el formato de 33 archivos, las 54 pruebas recursivas y las diez documentales, con los mismos nombres y multiplicidades. El intérprete de `ejemplos` devolvió `Nexo.Math 0.1.0` y un salto de línea. La [matriz completa de consumidores](../pruebas/comprobar.py) sigue siendo obligatoria, incluidas las copias mínima y hermana en los tres modos.

| Comprobación sobre las mismas fuentes | Resultado independiente |
|---|---|
| `nexo doc --json` y `nexo doc nm --json` desde contratos | Mismos bytes en las tres revisiones para cada comando. Huellas respectivas `98570e6a4bd6f01a6ebb5ed612f42cd5d90be7ff8b139f2340a2b173da907b8c` y `8ed8994cc0bec93f055129e831d7036618684aa0f3b0b9bf576caab002e29dbc`. Las dos estructuras coinciden tras normalizar prefijo y ruta. |
| Superficie y contratos | Seis módulos, 14 estructuras, 20 variantes de error, 27 implementaciones de operadores y 87 funciones y métodos. Las 70 promesas públicas de ausencia de reservas y las 17 excepciones coinciden por nombre y contrato con el [inventario](../pruebas/resultados/distribución.json). |
| `check --costs --json` | La raíz da `f27cbce9e3563ad060c8998b8f59ee71ca69ef1c02b74aebf93a1e945b450598`. Entre 253 funciones hay 111 promesas explícitas `no_alloc`, todas verificadas con máximo 0 y `allocates=never`. Hay **105 nombres distintos**. Cada `Mat2.Mul`, `Mat3.Mul` y `Mat4.Mul` se repite tres veces. Cruzar por declaración, tipo del argumento, `Output` y localización en [fixed.n](../fixed.n). Un diccionario por nombre perdería seis sobrecargas. |
| Costes y `check --trust --json` en raíz, cuatro consumidores y `qr.n` | En las dos revisiones posteriores se incorpora `std.math.Unsign` con símbolo `float_unsign`. En destino se pierde solo la inferencia `keeps.no_block` en una función de ejemplos, 19 del corpus y nueve del banco principal, coherente con [Nexo#79](https://github.com/Hackerprod/Nexo/issues/79). Los costes de contratos y QR coinciden por bytes. Mantener `Calcular`, `Controles`, `Escalares` y `Transformar` sin reservas. |

En [contratos](../pruebas/contratos/) exigí estado 1, un único diagnóstico JSON y el mismo archivo, línea, columna y código. Coincidieron incluso los mensajes. Ejecuté también cada positivo y `main.n` con `run --no-hot`.

| Negativo y positivo | Regla comprobada | Diagnóstico y posición |
|---|---|---|
| `privado` y `publico` | Constructor con campo privado frente a fábrica | NX-E1308 · 6, 13 |
| `alias` y `separado` | Escritura en el dueño de una vista viva frente a destino independiente | NX-E1105 · 9, 38 |
| `escapa` y `prestado` | Vista de un propietario local frente al préstamo `from(a)` | NX-E1318 · 7, 12 |
| `reserva` y `copia` | Materialización de una vista bajo `no_alloc` frente a copia permitida | NX-E0412 · 5, 58 |

**Bloqueos y salidas.** En copias desechables, una mutación por vez, `nexo lock ejemplos --check` terminó con 1 al añadir un comentario a `valores.n` o alterar la versión, la ruta o la huella en `ejemplos/nexo.lock`. Cambiar `[[package]]` por `[package]` o añadir `extra = 5` después de `format = 1` dio 0 en b87b8031 y 4badaa41, y 1 con NX-E0002 en 07ac8865. Los bytes del bloqueo quedaron intactos en los seis controles. Es la corrección de [Nexo#74](https://github.com/Hackerprod/Nexo/issues/74) en [d8a06ce](https://github.com/Hackerprod/Nexo/commit/d8a06ce4c2c797892fe2aa41460ef1c605208fbd). Exigir además la estructura TOML esperada y la huella de los cuatro archivos. En destino ejecuté [D6](../pruebas/destinos.py) con salida externa. Pasaron los 15 lanzadores y la regeneración externa de los 18 archivos, con el mismo [resultado](../pruebas/resultados/destinos.json). Todo nuevo lanzador debe demostrar que el rechazo se debe al destino y ocurre antes de escribir.

## Precisión y sustituciones

Comprobé la [biblioteca estándar de destino](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/math.n), la [guía](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md) y las operaciones de la biblioteca. Estas son mis comprobaciones de viabilidad y las condiciones para aceptar los ensayos.

- **Clasificación, signo y escala.** En 07ac8865 confronté con los campos binarios y [`math.frexp`](https://docs.python.org/3.12/library/math.html#math.frexp) los 16.384 patrones de A. Recorrí signo, exponente y fracción en ese orden. Emití en decimal la palabra, `IsFinite` como 0 o 1, los bits de mantisa, el exponente y los bits de la vuelta por `Ldexp`. Todos coincidieron, incluidos los ceros y especiales con exponente de salida 0. La especialización F64 cumplió los cuatro contratos. En los dos [programas históricos](validacion-propuesta.md) con y sin `abs` confirmé en intérprete que solo b87b8031 conserva el signo de −0 al tomar el absoluto. Las normas dieron +0 en todos. Mantener el control independiente de [Nexo#38](https://github.com/Hackerprod/Nexo/issues/38) y la prioridad de NaN sobre infinito en la norma, distinta de `Hypot`.
- **Reconstrucción.** Contrasté 132 escalados sobre ±0, ±s, ±N, ±M, ±0,5, 1 y 3 con exponentes mínimo y máximo de I64 y −1076, −1075, −1074, −1023, −1022, −1, 1, 1023 y 1024. Usé [fracciones del valor binario](https://docs.python.org/3.12/library/fractions.html#fractions.Fraction.from_float) y decisión por signo y magnitud en los dos extremos de I64. Coincidieron todos. Para `Split` sigue siendo necesaria la conversión de mantisa a [1,2) en magnitud y el trato separado del cero.
- **Enteros.** Fijé y = 2⁵³−1 e hice variar x entre 0, 1, 2²⁷−1, 2⁵³−1 y 2⁶⁴−1. Comprobé que `(MulHigh(x,y) << 64) + x.WrappingMul(y)` reconstruye el entero de Python. Los dos recuentos de ceros dieron 64 para 0. En [Highest](../limites.n) conservar el centinela −1. En [Divide](../dense/factor/pivots.n) el bit superior del divisor debe quedar en 26, de donde sale `LeadingZeros(d)−37`. Exigir los 4.096 pares adicionales, las 27 posiciones, los acarreos y los límites de arreglos de A antes de cambiar los productos. Conservar el redondeo único de [AtBoundary](../dense/factor/product.n).
- **Logaritmo.** Para las once distancias d de A comparé `Log1p(Exp(−d))` con dos referencias a 400 y 800 cifras mediante [Decimal](https://docs.python.org/3.12/library/decimal.html#decimal.Decimal.exp). Una empieza en la exponencial decimal y otra en el F64 devuelto por `Exp`. Las decisiones de redondeo fueron estables. Con d=1 el resultado quedó un paso por encima de la primera referencia y coincidió con la segunda. Con 40 dio la palabra 4346984719898581540 y con 744, 745 y 746 dio 2, 1 y 0. Separar ambas referencias evita atribuir al logaritmo el redondeo de un peso. En la API exigir además las filas, traslaciones y cancelaciones de A, el error relativo ≤ 16ε en [0,−40] y la comprobación separada de `SoftmaxInto`.
- **Otras operaciones.** Conservar los redondeos de producto y suma establecidos para cada reducción, sin introducir `Fma`. Usar `NextAfter` junto a un esperado externo por bits. En los intercambios incluir índices iguales. [EditTwo](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/prelude.n#L798-L807) exige dos índices distintos y no presta rangos. Se mantiene el préstamo único de [Nexo#85](https://github.com/Hackerprod/Nexo/issues/85). No reinterpretar un fallo de `TryReserve` como `SizeOverflow`.

En la sonda independiente de primitivas de destino coincidieron las 16.532 líneas de intérprete, compilación normal y depuración con GCC y `--no-hot`. Esta muestra prueba la viabilidad de los controles. C y D deben ejecutar las familias completas.

### Una división que detecta el doble redondeo

Tomar A = [3] y b = [2⁻¹⁰²¹], con s = 2⁻¹⁰⁷⁴. La solución en unidades de s es 2⁵³/3. El entero más cercano es **3002399751580331**. En intérprete, tanto en origen como en destino, obtuve ese valor con las dos interfaces de mínimos cuadrados y con LU. Para reproducirlo, guardar en `ejemplos/` de una copia externa y ejecutar allí `nexo run --no-hot cociente.n`.

```text
use std.math;
use std.test;
use nexomath.dense;
use nexomath.dense.factor;

fn Main() {
    let a = test.Value(dense.FromRows(1, 1, [3.0]));
    let b = [math.FromBits(9007199254740992)];
    let f = test.Value(factor.Qr(a.AsView()));
    Print(math.Bits(test.Value(f.LeastSquares(b)).Solution[0]));
    Print(math.Bits(test.Value(factor.LeastSquares(a.AsView(), b)).Solution[0]));
    Print(math.Bits(test.Value(factor.Solve(a.AsView(), b))[0]));
}
```

En un programa aparte del destino, `math.Bits(math.Ldexp(4.0 / 3.0, -1023))` dio **3002399751580330**. La división intermedia ya redondeó. Conservar la división final entre dos operandos normales de [DivideScaled](../dense/factor.n) y el rechazo de cocientes que pierden rango. Esta diferencia es aritmética y no identifica un fallo de Nexo.

## Oráculos y controles de QR

Para probar la sensibilidad de los oráculos preparé un subconjunto de 17 casos. Desde la raíz de cada copia, con `OUT` absoluto y externo, se reproduce así.

```sh
(cd pruebas/corpus && nexo build --cc gcc --no-hot -o "$OUT/corpus")
PYTHONPATH=pruebas python -B - "$OUT" <<'PY'
import hashlib, itertools, subprocess, sys
from pathlib import Path
import bloques, verificar as v
out = Path(sys.argv[1])
c = list(v.corpus())
casos = [next(x for x in c if x.op == n) for n in (18, 19, 20)]
casos += c[1777:1783] + [c[1867]] + list(itertools.islice(bloques.cases(), 7))
entrada, salida = out / "probe.bin", out / "result.txt"
entrada.write_bytes(b"".join(x.pack() for x in casos))
salida.write_bytes(subprocess.check_output([out / "corpus", entrada]))
v.compare(casos, salida)
for p in (entrada, salida):
    print(hashlib.sha256(p.read_bytes()).hexdigest())
PY
```

En ambos extremos obtuve `07ed9072bbcccbf027eb65d3a167af7581ed65517fdf1fe726bf81bb650a2727` de entrada y `8385c00c7b5685a0c658e24ebaa6290587d9fd248c927a152183ae848ee9e658` de salida. Sobre copias de esa salida alteré un valor por prueba y repetí `v.compare`. Se rechazaron los ocho cambios. Los índices siguientes empiezan en cero y los desplazamientos se cuentan desde la primera línea de cada caso, localizable mediante `Reader.position` antes de `check_case`.

| Caso local | Alteraciones rechazadas por separado |
|---|---|
| 1 · determinante | Reemplazar la respuesta por la palabra 0. |
| 3 · rango y pivote | Rango 1, permutación [1,1], permutación válida pero errónea [1,0], o palabra 9221120237041090561 en la primera componente de Q. |
| 9 · cola subnormal | Cambiar la palabra de la diagonal en la posición 12 de 9223372036854775809 a 0 o a 9223372036854775810, o el último `RankDeficient(1)` a `OutOfRange`. |

El [manual de LAPACK](https://www.netlib.org/lapack/lug/node42.html) aclara que la factorización con pivoteo no determina por sí sola el rango. [SciPy 1.17](https://docs.scipy.org/doc/scipy-1.17.0/reference/generated/scipy.linalg.qr.html) fija la reconstrucción como `A[:,P] = Q @ R`. Para el contrato de Nexo siguen haciendo falta el primer máximo actual y la desigualdad estricta por cuadrados de [qr.py](../pruebas/qr.py), el contraste de Schur de [colas.py](../pruebas/colas.py) y la decisión por puntos medios racionales de [fronteras.py](../pruebas/fronteras.py).

Exigir los 1.887 y 21.361 casos completos, los 774 y 1.942 de tres modos, las 18.471 regresiones por selector y los 126 bloques por variante, incluidas las 1.903 direcciones con diagonal comprobada por bits en los corpus. La coincidencia de modos se exige para la misma implementación. Cada selector debe pasar su oráculo aunque sus salidas difieran entre sí. Mantener las [cotas originales](propuesta.md#umbrales-de-aceptación), el acuerdo de las interfaces de ajuste, los nueve casos de bisección y los controles históricos de 741 semisumas, 10.500 giros, 120 productos IEEE y colas adicionales. Ningún error de clase, signo exigido, pivote, índice, componente perdida o escritura indebida se compensa con un buen residuo.

## Evidencia de memoria y rendimiento

**Históricos.** Con b87b8031 ejecuté `python -B benchmarks/confirmar.py --auditar` en la extracción de `100e8116db4e9efee190b48b4a743cc26a5c68f6`. Verificó 4.460 registros y 672 controles de diagnóstico. En el árbol original de la migración, `python -B benchmarks/qr/comparar.py --auditar` verificó 180 registros, 135 seleccionados y 81 auxiliares. Pasó también `python -B benchmarks/qr/variantes.py --auditar`. Cotejé la [identidad de QR](../pruebas/resultados/identidad-qr.json) con el entorno registrado y regeneré los 13 archivos principales y los tres de QR. Coincidieron sus huellas. La [política de NumPy](https://numpy.org/doc/2.3/reference/random/compatibility.html) limita la reproducibilidad de una semilla al entorno y la secuencia de llamadas. Conservar la huella de cada archivo que contiene los dos bancos de un caso.

**Sonda de QR.** Recompilé [qr.n](../benchmarks/nexo/qr.n) desde su directorio con los comandos de A y las opciones GNU comunes. Los SHA-256 de los ejecutables fueron `23f01d98e726ab745e876ce3c285ed69e8f863bd2e0a53ee343e99123ff752ca` y `1c30ce472522a1acb1860fa22234cb0d68d535d281691b3127b2677c4a6ccaa4`. Con cero repeticiones ambas versiones reprodujeron las [salidas completas históricas](../benchmarks/qr/resultados/validación.json). Para medir reservas tomé una copia del C de cada una. Justo antes de `l72=nx_time_ticks()` guardé `nx_allocs` y leí la diferencia inmediatamente después de `l92=nx_time_ticks()`. Compilé con `gcc -std=gnu11 -w -fno-strict-aliasing -ffp-contract=off -O3 -DNDEBUG -DNX_AUDIT audit.c -pthread -lm -ldl -o aud`. Las dos repeticiones recorren ambos bancos sin imprimir componentes en el intervalo.

| Orden | Palabra de control reconstruida desde las componentes | Operaciones de reserva en dos llamadas, base y destino |
|---|---:|---:|
| 16 | 13827071202817998869 | 16 y 16 |
| 48 | 4612200589869187082 | 16 y 16 |
| 96 | 4613574979403907058 | 16 y 16 |

- Coincidieron los controles del ejecutable normal, el instrumentado y el recompilado con [`-fstack-usage`](https://gcc.gnu.org/onlinedocs/gcc-14.2.0/gcc/Developer-Options.html) en vez de `-DNX_AUDIT` sobre el C intacto. En `Apply`, GCC declara tramas de 25.440 y 18.736 bytes. En el desensamblado los inmediatos de `sub rsp` son 25.384 y 18.680. Conté los 8 y 12 sitios de copia y los 2 y 6 llenados indicados por A. En `Difference` hay dos símbolos. El de 210 palabras es el clon `constprop`, con trama de 3.392 e inmediato 3.368 en ambos. Separar el tamaño por función, el tráfico dinámico, el [contador del runtime](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/rt/nx_core.h#L421-L430) y el [RSS máximo del hijo en KiB](https://man7.org/linux/man-pages/man2/getrusage.2.html). No se deduce el pico de la cadena a partir de una trama.
- Mantener los controles de [Nexo#49](https://github.com/Hackerprod/Nexo/issues/49), `pair.n` con total 5018156471, QR habitual, `Ampliada`, `SinVectorizar` y las matrices con desempate de Bareiss. Medir también el crecimiento de memoria de MM, LU y QR y las reservas de las llamadas propietarias. Mantener cero reservas en los núcleos que lo prometen. Aislar [la selección de ISA](../benchmarks/isa/README.md) de las parejas con ISA base.

**Criterio para las nuevas mediciones.** Los 20 casos principales y tres de QR requieren entradas, órdenes, trabajo, controles por bits y liberaciones equivalentes, incluidos los 16 vectores propietarios por lote de LU-16. Conservar los comparadores funcionales de Eigen y nalgebra. Exigir revisión y binario reales en el manifiesto externo porque los lanzadores históricos solo contrastan `--version`. Conservar las [condiciones de confirmación](../benchmarks/README.md#relojes-y-ruido), los dos calentamientos, el control de crecimiento, el mínimo de 100 ms, MAD relativa ≤ 5 % y los intentos rechazados. Si se repite por dispersión, recalibrar la serie íntegra con objetivo de al menos 320 ms. Nunca combinar intentos ni seleccionar por rapidez.

En 12 bloques de cuatro procesos hay 24 pares y **12 observaciones para el intervalo**. Recalculé la cobertura con la [distribución binomial](https://docs.scipy.org/doc/scipy-1.17.0/reference/generated/scipy.stats.binomtest.html). Entre el tercer y el décimo valor ordenado es `1−2·(1+12+66)/4096 = 96,142578125 %` si los bloques son independientes, continuos y comparten mediana. Diez o más signos en una dirección prefijada tienen probabilidad 55,83 % para p=0,8 y 88,91 % para p=0,9. Examinar orden, deriva, empates y selección tras reintentos. Prefijar cualquier ampliación y recalcular los índices para el nuevo tamaño. Las cifras son por caso.

**Cierre.** Para descartar un retraso del 5 % exigir límite superior menor que 1,05 tanto en C como en D. Investigar también degradaciones menores, diferencias de orden y costes adicionales. Confirmar los efectos decisivos en otro núcleo. Dejar como inconcluso lo que carezca de resolución. Rechazar una sustitución opcional dudosa y conservar sus mediciones. Un control obligatorio fallido o pendiente impide integrar. Esta revisión no repitió campañas, ni ejecutó los corpus completos, ni ensayó parches del producto.
