# Inicialización de arreglos en QR

**Referencia de los tiempos.** Las mediciones y los comandos de comparación sobre el QR de la biblioteca corresponden al commit `100e8116db4e9efee190b48b4a743cc26a5c68f6`, previo a la corrección de D5. Las secciones de código de QR cambiaron en la revisión corregida. Las cifras de este estudio solo describen las copias de C indicadas aquí. El reproductor mínimo de [Nexo#49](https://github.com/Hackerprod/Nexo/issues/49) es independiente de la biblioteca.

En el [perfil de QR](../README.md) se observa el coste de la aritmética de proyección. El estudio previo de `100e811` aisló un componente de ese coste en el C emitido por Nexo 0.9.0 con GCC 14.2.0 para Linux x86-64. Los dos ensayos trabajan en directorios externos. No cambian la biblioteca ni los ejecutables de las mediciones principales.

## Reproducción mínima

El programa [pair.n](pair.n) solo importa `std.core` y `std.time`. Construye dos arreglos de 210 palabras, modifica una posición de cada uno y lee posiciones variables. El contrato `no_alloc` de `Empty` se cumple. El problema de [Nexo#49](https://github.com/Hackerprod/Nexo/issues/49) es el tráfico de memoria en la pila.

Desde `Nexo.Math/`, con Nexo, Python 3, GCC y GNU Binutils, las órdenes siguientes permiten examinar el resultado original.

```sh
OUT=$(mktemp -d)
cp benchmarks/qr/copias/pair.n "$OUT/"
(
  cd "$OUT"
  nexo check pair.n --costs
  nexo build --no-hot --cc gcc pair.n -o pair
  nexo build --no-hot --emit-c pair.n -o pair.c
  ./pair
  objdump -d -Mintel --no-show-raw-insn pair
)
```

La segunda cifra debe ser 5018156471 para un millón de iteraciones. En el sondeo de la CPU 3 se obtuvieron 233.396.582 ns en el binario de Nexo, 170.498.568 ns al recompilar el C intacto y 126.776.026 y 66.037.219 ns con las variantes `fields` y `zero` descritas abajo. Son invocaciones sueltas de inspección, sin uso en los estadísticos. Coincidieron la suma de control de las cuatro invocaciones y la sección `.text` de los dos primeros ejecutables.

El [controlador mínimo](repro.py) genera copias del C en un directorio nuevo y confirma la igualdad de `.text` entre Nexo y GCC antes de medir. Las tres versiones usan las mismas opciones. El comprobador de pila, el marcador de la llamada, las operaciones y los controles de índices y desbordamiento se conservan en el C.

| Variante | Construcción de un valor de 3.360 bytes | Llenados | Copias | Bytes copiados por iteración | Inmediato de `sub rsp` |
|---|---|---:|---:|---:|---:|
| `normal` | Código emitido con `l1=l0`, `l2=l0`, `l3.f0=l1`, `l3.f1=l2` y devolución de l3 | 2 | 5 | 10.080 | 11.880 |
| `fields` | Se conserva `FillArray` y se asigna l0 directamente a ambos campos de l3 | 2 | 3 | 6.720 | 8.536 |
| `zero` | Se sustituye el llenado y la construcción por `return (nx_t_Pair){0};` | 1 | 0 | 0 | 3.576 |

Se cuentan las instrucciones `rep stosq` y `rep movsq` entre las dos lecturas de reloj del bucle optimizado. Las cinco copias mueven cuatro veces 210 palabras y una vez 420 palabras. En `fields` son dos veces 210 y una de 420. El conteo es una propiedad del ensamblador observado, independiente de las duraciones. Los arreglos siguen siendo dos valores independientes.

## Coste en QR

El [segundo controlador](coste.py) tomó una copia de la emisión de QR de `100e811` y, por separado, la de su oráculo. Para reproducir esta sección hay que ejecutar los comandos desde `Nexo.Math/` de esa revisión, como explica la [guía del banco](../../README.md). El [QR actual](../README.md) se midió por separado. Requiere las dependencias y versiones de la [reproducción completa](../../../pruebas/README.md). La primera orden produce también el directorio de referencia de la segunda.

```sh
python -B pruebas/reproducir.py "$OUT/replica" --binarios --qr
python -B benchmarks/qr/copias/coste.py "$OUT/copias" --referencia "$OUT/replica/qr"
```

Las variantes `normal`, `fields` y `zero` se aplican a [Zero en limites.n](../../../limites.n). El control `direct` parte de `zero` y reemplaza además la inicialización de un arreglo local de 210 palabras en `Difference` por un único `memset` en destino. Cada cambio se limita a un agregado de enteros que debe comenzar a cero. Para aplicar la idea a otros tipos o expresiones, el compilador tendría que comprobar restricciones de vida, orden de evaluación y observabilidad de las copias.

Se verifica por SHA-256 la sección `.text` de las recompilaciones sin cambios frente a los dos binarios originales. En las cuatro versiones correspondientes a `100e811` se compararon por bits las salidas completas de las 15.867 regresiones y los 126 bloques con hasta 32 columnas. En cada orden cronometrado se comprueban las dos soluciones y la suma de control de todas las repeticiones. Estos registros auxiliares no intervienen en los cocientes frente a Eigen o nalgebra.

## Operaciones de enteros y mejoras posibles

La biblioteca calcula la posición del bit más alto mediante desplazamientos y forma los productos exactos de mantisas por partes. El preámbulo de Nexo contiene operaciones para contar ceros iniciales y finales y obtener la mitad alta del producto de dos U64. Son privadas. El siguiente programa, guardado en un archivo externo y comprobado con `nexo check`, produce tres diagnósticos NX-E1308 en la revisión usada.

```text
use std.prelude;

fn Main() {
    let x = U64(5);
    Print(prelude.LeadingZeros(x));
    Print(prelude.TrailingZeros(x));
    Print(prelude.HighOf(x, x));
}
```

La [solicitud de API Nexo#48](https://github.com/Hackerprod/Nexo/issues/48) permitiría explorar esas primitivas sin depender de funciones internas. No se midió ningún ahorro atribuible a ellas. Otra mejora posible en la biblioteca es representar las diferencias de dos productos con menos dígitos cuando sus exponentes son cercanos, conservando la vía completa en caso de cancelación o escalas extremas. Habría que verificar de nuevo el redondeo, los pivotes, los rangos y los dos métodos de ajuste. Ninguno de esos cambios forma parte de los ejecutables entregados.

## Muestras de los controles

Se conservan también las repeticiones por ruido. Cada ensayo usa dos calentamientos por programa y después rota el orden a cada ronda en la misma CPU. Las celdas de tiempo muestran la mediana y la MAD relativa en porcentaje. El criterio de dispersión se comprueba con la precisión completa del registro. Un ensayo con al menos un exceso del 5 % o alguna muestra inferior a 100 ms se identifica como inconcluso. La dispersión limita la interpretación de sus tiempos, aunque las comprobaciones por bits y los conteos de instrucciones sean reproducibles.

### Programa mínimo

Se hicieron 15 rondas después de los calentamientos. Los tiempos se expresan en ms por muestra. Las repeticiones de la tabla corresponden al argumento `--iterations`. El directorio de salida, por ejemplo `"$OUT/pair4"`, debe ser nuevo o estar vacío.

```sh
python -B benchmarks/qr/copias/repro.py "$OUT/pair4" --iterations 4000000 --cpu 3
python -B benchmarks/qr/copias/repro.py "$OUT/pair12" --iterations 12000000 --cpu 3
python -B benchmarks/qr/copias/repro.py "$OUT/pair12b" --iterations 12000000 --cpu 1
python -B benchmarks/qr/copias/repro.py "$OUT/pair24" --iterations 24000000 --cpu 0
```

| Registros | CPU | Iteraciones | normal | fields | zero | Resultado |
|---|---:|---:|---:|---:|---:|---|
| [pair4](pair4/result.json) · [CSV](pair4/samples.csv) | 3 | 4.000.000 | 856,69 · 6,02 % | 580,13 · 9,80 % | 190,95 · 6,19 % | inconcluso |
| [pair12](pair12/result.json) · [CSV](pair12/samples.csv) | 3 | 12.000.000 | 2.691,13 · 4,94 % | 2.091,23 · 4,18 % | 637,90 · 6,79 % | inconcluso |
| [pair12b](pair12b/result.json) · [CSV](pair12b/samples.csv) | 1 | 12.000.000 | 2.552,22 · 5,63 % | 1.747,40 · 6,69 % | 535,21 · 5,02 % | inconcluso |
| [pair24](pair24/result.json) · [CSV](pair24/samples.csv) | 0 | 24.000.000 | 4.451,79 · 2,80 % | 3.225,43 · 2,79 % | 959,65 · 4,90 % | dentro del límite |

En cada directorio se guardan también los extractos de ensamblador de las variantes [normal](pair4/normal.txt), [fields](pair4/fields.txt) y [zero](pair4/zero.txt). Todas las ejecuciones dieron el control esperado para su número de iteraciones.

### QR denso

Las cuatro versiones rotan durante 16 rondas tras los calentamientos. Cada programa ocupa cuatro veces cada posición. Los tiempos se expresan en μs por factorización y resolución. Las dos primeras series se obtuvieron mediante las órdenes siguientes, con la referencia preparada como se indicó arriba. En el tercer ensayo se repitió solo el orden 16, que seguía por encima del límite de dispersión.

```sh
python -B benchmarks/qr/copias/coste.py "$OUT/copias1" --referencia "$OUT/replica/qr" --cpu 3 --escala 1
python -B benchmarks/qr/copias/coste.py "$OUT/copias2" --referencia "$OUT/replica/qr" --cpu 1 --escala 4
python -B - "$OUT" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, "benchmarks/qr/copias")
import coste
out = Path(sys.argv[1]).resolve()
coste.SIZES = {16: coste.SIZES[16]}
coste.compare(out/"copias3", out/"replica/qr", 0, 8)
PY
```

| Registros | Orden | Repeticiones | normal | fields | zero | direct | Resultado |
|---|---:|---:|---:|---:|---:|---:|---|
| [copias1](copias1/resumen.json) · [CSV](copias1/muestras.csv) | 16 | 3.500 | 137,78 · 6,23 % | 132,52 · 7,77 % | 116,38 · 6,56 % | 99,02 · 5,89 % | inconcluso |
| [copias1](copias1/resumen.json) · [CSV](copias1/muestras.csv) | 48 | 440 | 1.367,43 · 4,31 % | 1.309,28 · 5,53 % | 1.026,73 · 4,33 % | 1.042,74 · 7,38 % | inconcluso |
| [copias1](copias1/resumen.json) · [CSV](copias1/muestras.csv) | 96 | 84 | 6.165,15 · 4,42 % | 5.811,32 · 5,66 % | 5.677,21 · 9,27 % | 5.285,30 · 7,97 % | inconcluso |
| [copias2](copias2/resumen.json) · [CSV](copias2/muestras.csv) | 16 | 14.000 | 140,83 · 6,33 % | 126,35 · 5,24 % | 106,92 · 4,34 % | 100,59 · 3,14 % | inconcluso |
| [copias2](copias2/resumen.json) · [CSV](copias2/muestras.csv) | 48 | 1.760 | 1.257,33 · 2,80 % | 1.227,71 · 3,34 % | 1.059,52 · 2,68 % | 964,16 · 2,31 % | dentro del límite |
| [copias2](copias2/resumen.json) · [CSV](copias2/muestras.csv) | 96 | 336 | 6.044,50 · 2,35 % | 5.790,56 · 2,67 % | 5.193,78 · 4,41 % | 5.070,47 · 3,88 % | dentro del límite |
| [copias3](copias3/resumen.json) · [CSV](copias3/muestras.csv) | 16 | 28.000 | 140,89 · 1,88 % | 132,92 · 2,54 % | 111,43 · 2,68 % | 102,89 · 3,49 % | dentro del límite |

### Qué cambia en el código de QR

Los cuatro binarios mantuvieron las salidas exactas de los controles para las dos cargas de cada orden y las 15.993 matrices de regresión. La suma de comprobación se verificó en los 504 registros, incluidos los calentamientos.

| Rutina | Variante | Inmediato de `sub rsp`, bytes | Instrucciones `rep movsq` | Instrucciones `rep stosq` |
|---|---|---:|---:|---:|
| Apply | normal | 25.384 | 8 | 2 |
| Apply | fields | 18.696 | 12 | 6 |
| Apply | zero | 10.328 | 0 | 3 |
| Apply | direct | 10.328 | 0 | 3 |
| Difference | normal | 3.368 | 1 | 2 |
| Difference | fields | 3.368 | 1 | 2 |
| Difference | zero | 3.368 | 1 | 2 |
| Difference | direct | 1.688 | 0 | 1 |

Son recuentos estáticos del símbolo, sin multiplicar por el número de iteraciones ni sumar sus llamadas. En `fields` GCC integra más llamadas a `Zero` en `Apply`. El aumento de instrucciones en ese símbolo no implica más transferencias durante una ejecución. En `zero` y `direct` desaparecen las copias explícitas de `Apply`. Solo en `direct` se retira también una copia de `Difference`.

El bucle sigue trabajando sobre los dígitos y redondeando el resultado de la proyección. La inicialización directa libera espacio de pila y elimina copias redundantes. Este ensayo no aísla todos los costes del ajuste ni permite deducir la mejora que produciría otra versión del compilador. Las comparaciones de la distribución se hacen con el código original de Nexo.

En la segunda serie, la inicialización de los dos arreglos en destino redujo la mediana un 15,73 % en orden 48 y un 14,07 % en orden 96 respecto del C original. Al retirar también la copia en `Difference`, las reducciones fueron del 23,32 % y el 16,11 %. Todas las series superaron los controles de salida. Solo la segunda quedó dentro del límite de dispersión en ambos tamaños.

En la tercera serie para el orden 16, con MAD relativa máxima de 3,493 %, las reducciones correspondientes fueron del 20,91 % y el 26,97 %. El coste de las llamadas públicas de la distribución sigue siendo el medido sin sustituciones en el [banco de QR](../README.md).
