# Banco de migración de Nexo.Math 0.1.0

Este banco identifica las entradas y ejecutables de la [comparación aprobada](validacion-propuesta-migracion.md) antes de medir. El [plan](../pruebas/resultados/migracion/series/compilador/plan.json) registra una pareja por caso y las huellas del controlador. El producto de ambos lados es el árbol `e90cee1804e935b4b62db79ace0d64a5e8b6e1d4` de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. La compilación de X usa b87b8031 y la de Y, 07ac8865, salvo en la prueba específica de ISA. El control 4badaa41 se ejecuta aparte para distinguir la corrección del signo de cero.

## Reproducir fuera del repositorio

Se requieren Linux x86-64 con x86-64-v3, GNU Binutils, Git, tar, GCC y G++ 14.2.0, Python 3.12 con [los requisitos](../pruebas/requirements.txt) y `longdouble` de al menos 64 bits significativos, [Eigen 3.4.0](../benchmarks/eigen.lock), rustc y Cargo 1.99.1 con las dependencias del [bloqueo](../benchmarks/rust/Cargo.lock) disponibles sin red. El SHA de la CLI, la revisión exacta y el árbol fuente de Nexo se comprueban por separado en [comun.py](../pruebas/migracion/comun.py). Las tres CLI informan de la versión 0.9.0. En destino también se exige un árbol limpio en `nexo version --json`.

Ejecutar desde `Nexo.Math/` en un repositorio con los objetos históricos descargados. Definir `EIGEN_INCLUDE_DIR` apuntando a la carpeta que contiene `Eigen/Core`. Para cada revisión, `NEXO_REF` es el directorio del árbol local de Nexo que contiene `compilador/`. Anteponer a `PATH` la carpeta del ejecutable correspondiente y usar una caché de Cargo con las dependencias disponibles. El controlador fija un hilo en OpenBLAS, OpenMP, MKL, BLIS y Rayon, desactiva la caché de Nexo y dirige las salidas de compilación a la carpeta temporal.

```sh
set -eu
OUT=$(mktemp -d)
DRIVER=pruebas/migracion/migrar.py
python -B "$DRIVER" "$OUT" extraer --fuente "$PWD"
```

En una shell para cada compilador, indicar su papel como `base`, `intermedio` o `destino` en la variable `ROL`. Reutilizar la ruta absoluta de `OUT`. El control intermedio se limita a la primera orden del bloque. Las otras fases se ejecutan en los dos extremos.

```sh
python -B "$DRIVER" "$OUT" compatibilidad --rol "$ROL"
if [ "$ROL" != intermedio ]
then
    for fase in verificación controles banco memoria
    do
        python -B "$DRIVER" "$OUT" "$fase" --rol "$ROL"
    done
fi
```

Verificar los resultados y escribir un plan nuevo antes de medir. Las CPU de la lista deben estar disponibles al iniciar la campaña. La afinidad de preparación que guarda el plan puede ser más restrictiva. Cada serie solo utiliza un núcleo.

```sh
python -B "$DRIVER" "$OUT" comprobar
python -B "$DRIVER" "$OUT" plan --cpu 3 2 1 4 0
sha256sum "$OUT/series/compilador/plan.json"
```

La orden de medición exige la huella del plan fijado antes de la campaña, en `PLAN`. Usar un intervalo sin otras compilaciones ni procesos cronometrados. Conservar cada intento en un directorio externo distinto. Se puede comprobar el registro sin lanzar los comparadores ni regenerar el banco.

```sh
python -B "$DRIVER" "$OUT" medir --huella "$PLAN"
python -B "$DRIVER" "$OUT" auditar
python -B "$DRIVER" "$OUT" exportar
```

Para una confirmación independiente, crear otro plan con `--serie confirmación --casos NOMBRE ... --cpu ...`. La primera CPU debe ser distinta de la elegida para cada caso anterior. Usar esa etiqueta en las órdenes de medición y auditoría, y la huella del plan correspondiente. La exportación se hace una sola vez, cuando hayan concluido todas las series.

## Cómo se mide

Los [20 casos principales](../benchmarks/README.md) y los [tres de QR](../benchmarks/qr/README.md) mantienen ambos bancos, los mismos programas de trabajo y el control de cada componente antes de medir. Se reconstruye la suma secuencial de cada proceso por bits. En LU-16 la unidad de trabajo es un lote de dieciséis soluciones propietarias independientes con un factor común y se informa también por solución.

| Control adicional | Qué incluye cada unidad |
|---|---|
| QR con `Ampliada` y `SinVectorizar` | Tres órdenes por variante. Solo se elimina el retorno del selector rápido o la directiva vectorizadora, con `-fno-tree-vectorize` en este último caso. El [lanzador original](../benchmarks/qr/comparar.py) genera las copias externas. |
| Bareiss de órdenes 16 y 32 | Los dos empates exactos de potencias 0 y 800 de los [bloques de D5](../pruebas/bloques.py). Pivotes, rango y solución se fijan antes de ejecutar. Una llamada factoriza, resuelve, consume y libera, igual que QR. |
| Determinante | Factorización LU, consulta del determinante y liberación sobre dos matrices de orden 16 de [D2](../pruebas/fronteras.py), ambas con determinante representable. Se verifica por fracciones. |
| Suma y LogSumExp | Dos bancos del caso IA. Cada repetición recorre 256 filas de 128 componentes. La unidad es una fila y la suma de control consume todos los escalares. |
| Pares | Cada repetición calcula el millón de construcciones del [control mínimo](../benchmarks/qr/copias/pair.n), con un bucle exterior para la calibración. Se divide por el número de construcciones. El programa intacto también debe devolver 5018156471. |
| Axpy | Prueba separada del destino con la misma CLI y opciones GNU, salvo `--cpu x86-64-v3` en Y. Cada repetición recorre 1.024 actualizaciones sobre 2.048 valores. La unidad es una actualización completa. Se verifican la suma analítica y el programa original de un millón de pasos. |

[parejas.py](../pruebas/migracion/parejas.py) resume doce bloques alternos XYYX e YXXY por caso. Cada bloque aporta la media geométrica de los dos cocientes Y/X, uno por orden. El intervalo usa el tercer y décimo valor entre doce. Para las confirmaciones independientes de 24 bloques se usan el séptimo y el decimoctavo. Las coberturas binomiales respectivas son 96,14 % y 97,73 % si los bloques son independientes y continuos con mediana común. Se publican también las mitades temporales, los dos órdenes y los empates para valorar deriva. La cobertura se refiere a cada caso, sin corregir la selección por reintentos o las comparaciones múltiples.

[cronometro.py](../pruebas/migracion/cronometro.py) guarda dos calentamientos por extremo, calibración común a un número par de repeticiones hacia 190 ms en el más rápido, y crecimiento al duplicar la carga. Si la primera razón de crecimiento sale de [1,5, 2,7], la mediana de tres debe caer en [1,35, 2,8]. Se recalibra el intento entero si hay una observación de serie inferior a 100 ms. Si alguna MAD relativa supera el 5 % se repite todo el intento apuntando al menos a 320 ms. El segundo exceso deja ese caso pendiente. Las siguientes CPU solo procesan pendientes, con factores 3,5, 7, 14 y 28 sobre ambos objetivos. Se escoge el primer intento válido y se conserva la cronología de los demás. Las medidas de CPU de usuario y sistema y el RSS máximo corresponden a todo el proceso. El reloj de Nexo abarca el intervalo de trabajo previsto en cada caso.

## Memoria y trazabilidad

[La sonda](../pruebas/migracion/sonda.c) se inserta exclusivamente en una copia del C para contar las operaciones de reserva con `NX_AUDIT`. También lee `/proc/self/status` y `smaps_rollup` antes y después de ese intervalo. La tabla triangular de Bareiss se cuenta justo antes de liberarla. Los bytes incluyen capacidad de la lista y de los dígitos todavía retenidos en cada entero. Se excluyen los temporales liberados durante la transformación y los metadatos del asignador. En una compilación independiente con `-fstack-usage` se inspeccionan tramas y se contrasta la salida. En los binarios originales se inspeccionan secciones, inmediatos del ajuste de pila y sitios de copia y llenado. No se atribuye un pico de toda la cadena a una sola trama ni se infiere tráfico dinámico del número de instrucciones.

La comprobación de las órdenes históricas se hace en extracciones sin adaptaciones. La revisión solicitada que imprimen sus lanzadores procede de una constante antigua. Para identificar cada ejecución deben utilizarse la huella de la CLI en el manifiesto de cada etapa, el registro de órdenes y el SHA de salida de cada comando. Las pruebas de distribución, corpus, variantes y oráculos se guardan separadas de las nuevas medidas de CPU. La auditoría reconstruye los controles, repeticiones, orden, selección y estadísticos, e inyecta errores en copias de las filas para detectar una huella de entrada alterada, una suma incorrecta, un par incompleto o un ejecutable ajeno.

Para revisar el expediente publicado desde una copia externa, la orden siguiente comprueba las identidades, los comandos, los catálogos y la serie principal. El inventario conserva la ruta esperada de cada archivo y permite que varios archivos idénticos compartan una sola copia por SHA-256.

```sh
REVISION=$(mktemp -d)
cp -R pruebas/resultados/migracion "$REVISION/expediente"
python -B pruebas/migracion/migrar.py "$REVISION/expediente" auditar
```

## Comprobaciones previas al reloj

El manifiesto de la extracción ordena las rutas por sus bytes UTF-8. Con los 253 archivos históricos, la suma SHA-256 de las líneas `huella  ./ruta` terminadas en salto de línea debe ser `3c4f4e5897cf8ea80f974df46b8b0192ac7c10a4b191722a53fc1ede9d22258f`. Cada etapa deja la hora, la afinidad, la identidad de la CLI y las huellas de los archivos presentes en la carpeta de controladores al comenzar. [lectura.py](../pruebas/migracion/lectura.py) verifica en cada etapa los módulos que intervienen efectivamente en ella. Las primeras verificaciones se realizaron mientras se preparaban, por separado, los módulos de medición y exportación. Esos módulos no intervienen en las verificaciones funcionales. El plan fija además las versiones utilizadas para cronometrar y auditar.

[compatibilidad.py](../pruebas/migracion/compatibilidad.py) coteja pruebas por nombre, contratos con y sin sobrecargas, documentación, el alias, los errores esperados y mutaciones de bloqueo. [verificaciones.py](../pruebas/migracion/verificaciones.py) ejecuta el auditor de `100e8116` y la reproducción histórica desde `142e0be` en X. En Y ejecuta las mismas pruebas funcionales y coteja cada archivo, distinguiendo los ejecutables de Nexo y las identidades que contienen sus huellas. [controles.py](../pruebas/migracion/controles.py) amplía el corpus con los controles independientes de D. [banco.py](../pruebas/migracion/banco.py) crea y comprueba los casos auxiliares en ambos extremos, y [memoria.py](../pruebas/migracion/memoria.py) verifica la instrumentación contra las salidas normales. Los tiempos internos de las invocaciones funcionales se descartan.

La auditoría de una serie adicional se ejecuta con `auditar --serie NOMBRE` sobre el mismo directorio externo. Si un resultado queda inconcluso, hay que registrar los intentos y la limitación antes de sacar conclusiones. Hace falta otro núcleo para confirmar los efectos que respalden una decisión. El [criterio de cierre](propuesta-migracion.md#nuevos-ensayos-de-tiempo-y-memoria) requiere que tanto C como D obtengan un extremo superior inferior a 1,05 para descartar un retraso del 5 % en un caso. Una diferencia menor que se reproduzca también se investiga.

## Corrección de la sonda antes de fijar el banco

Durante la preparación, la primera versión de [auxiliar.n.txt](../pruebas/migracion/auxiliar.n.txt) declaraba `let row = x[lo..<lo + width];`. El compilador infirió una lista propietaria. En X la sonda contó 512 reservas para dos repeticiones de 256 filas. El C mostraba `nx_array_room`, la copia y la liberación de cada segmento. Ese control falló y se descartó el consumidor antes de cualquier serie. Su SHA-256 era `3f29168f9ef2fcb703d5492755bf59b137ec26ea91fa8e119a1e2108fdbf1280`.

Para respetar el presupuesto de cero reservas, la versión congelada declara la [vista](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/GUIA.md#L403) como `let row: Slice<F64> = x[lo..<lo + width];`. Así el código de los dos compiladores toma la dirección y longitud del segmento. La única modificación fue esta anotación en la herramienta. Se regeneraron ambos bancos con el mismo archivo, SHA-256 `b266f63d32fc2ea325dbfeecc496bd71f9770e98142e275e1d80da2b0bd9a7d5`. El presupuesto exigido en el lector de memoria se mantuvo intacto.

## Presión de CPU y límites del entorno

El lanzador registra `cpu.max` y `cpu.stat` del grupo, carga media, tareas en ejecución y bloqueadas, contadores del núcleo seleccionado en `/proc/stat` y los tres valores de `/proc/self/schedstat` del controlador antes y después de cada intento. Usa PSI del grupo si existe, o el indicador global de `/proc/pressure/cpu`. En el entorno de C no existe ninguna de las dos interfaces PSI. El registro `cpu.pressure` queda en `null` para distinguir esa ausencia de una lectura igual a cero. Hay datos de espera y limitación del grupo, cambios de contexto de cada hijo y tiempo robado al núcleo virtual. Las colas y la espera del controlador son indicios de presión. No permiten reconstruir el porcentaje PSI de cada proceso.
