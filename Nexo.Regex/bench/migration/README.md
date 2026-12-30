# Comparación entre compiladores

La [propuesta validada](../../docs/propuesta-migracion.md) fija dos preguntas distintas. Aquí se contrasta primero el mismo producto con dos compiladores. El control A es b87b8031 y B es 07ac8865. Las fuentes proceden de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. Para cada lado, la variante general modifica únicamente el valor de `Optimize` en su propia extracción. Las series de [la referencia histórica](../results/) y sus programas quedan intactos.

## Preparación

Ejecutar desde la raíz del paquete en una copia Git con la referencia histórica disponible, en Linux con Python 3.12, GCC, G++, RE2, PCRE2 de 8 bits con JIT y `taskset`. Configurar `PKG_CONFIG_PATH` y las bibliotecas nativas en el entorno. Definir `OLD`, `NEW` como las rutas absolutas a los ejecutables homónimos `nexo`, `OLD_TREE`, `NEW_TREE` como sus repositorios y `W` como una carpeta nueva fuera del proyecto. Elegir en `CPU` un procesador disponible. Cada orden debe acabar correctamente.

```sh
set -eu
T=bench/migration
export PYTHONDONTWRITEBYTECODE=1
python3 "$T/sources.py" "$W/old" "$OLD" "$OLD_TREE" --history
python3 "$T/sources.py" "$W/new" "$NEW" "$NEW_TREE"
python3 "$T/inventory.py" "$W/data"
python3 "$T/build.py" "$W/old" "$W/data"
python3 "$T/build.py" "$W/new" "$W/data"
```

- [sources.py](sources.py) extrae los árboles, coteja los diez archivos del motor y sus controladores, fija el ejecutable y aísla cachés. Conserva la ruta resuelta solo en el registro local. Contrasta API, efectos, módulos de confianza, ejemplos, consumidor, negativos, lotes, prefijos, estrés y métricas. `--history` ejecuta el verificador anterior en la extracción histórica. `--revision` admite un SHA completo de producto posterior.
- [inventory.py](inventory.py) crea una única colección compartida en lectura. Coteja 215 operaciones y 28 primitivas con los manifiestos publicados. Vuelve a comprobar tamaño y huella antes y después de las ejecuciones.
- [build.py](build.py) genera ejecutables ordinarios mediante `nexo build --no-hot`, ejecutables independientes de diagnóstico y los comparadores con las opciones históricas. Las dos variantes comprueban cada una de las 197 operaciones Nexo y los programas completos. En una copia funcional de plantilla se coteja también el contenido en cada vuelta. En el ejecutable ordinario se mantienen los controles originales de longitud en todas las vueltas y de contenido, recuento y DJB2 al final.
- [diagnostic.py](diagnostic.py) valida declaraciones Nexo, tipos emitidos y firmas antes de envolver la copia del C con las sondas históricas. Solo reconoce las dos asignaciones del reloj en `Batch`. Verifica equivalencia exacta con el instrumento original en b87b8031, rechazo de nueve mutaciones y detección de una reserva inyectada en cada búsqueda sobre tres cargas de control. Los tiempos de estos binarios carecen de uso estadístico.

## Serie inicial registrada antes de medir

El objetivo es detectar cualquier variación de latencia o memoria del motor al cambiar de compilador, incluidos deterioros pequeños persistentes. El umbral práctico es 5 %. Las comparaciones son B/A y reúnen solo observaciones actuales. Las 65 operaciones de [la selección](inventory.py) y las dos cargas grandes de LangArena por variante son controles de no regresión. Los tres tamaños excesivos de listas siguen en las comprobaciones de rechazo de `ranges`. Además se toman referencias contemporáneas de RE2 y PCRE2, con y sin JIT, donde esas referencias son aplicables. Diez controles separados de validación cubren sus sujetos. Se contrasta además la búsqueda acotada de 07ac8865 con el bucle y `memchr` en seis casos de 1 y 8 MiB. No se presupone que el resultado aislado se traslade al motor.

Con la máquina reservada para esta serie ejecutar la orden siguiente. Conserva un registro con SHA‑256 por serie completa. Para detenerse en el siguiente límite se puede crear el archivo vacío `$W/paired/STOP`. Una vez retirado, la misma orden continúa tras validar la configuración, binarios y registros ya terminados. Un error crea además un registro separado. Solo se reintenta la serie sin completar.

```sh
python3 "$T/pairs.py" "$W" "$W/paired" --cpu "$CPU"
```

[El controlador](pairs.py) alterna el orden de los participantes e invierte también quién empieza de una serie a la siguiente. En las operaciones la primera y la segunda entradas de cada intento son los calentamientos. Las diez siguientes son las parejas de tiempos, con repeticiones constantes por participante. La calibración inicial apunta a 140 ms. Si un calentamiento o medida dura menos de 100 ms se termina esa pareja, se registra e invalida todo el intento y se aumenta el número de repeticiones de cada participante corto. Los controles se verifican también durante la calibración y en los intentos descartados. Una fila de operación guarda repeticiones, nanosegundos y las tres sumas de control en ese orden. Cada trabajador da un único pico RSS. Para cada comparación principal hay además diez parejas de procesos nuevos con una operación por proceso, cuyo sexto campo son KiB de RSS. Estos tiempos no se usan para juzgar latencia. En LangArena cada muestra ya procede de un proceso nuevo con los calentamientos y las vueltas del programa original. Las vueltas internas no son muestras independientes. Se usan los topes de 90 s por respuesta y 300 s por programa completo.

La [regla de decisión](../../docs/propuesta-migracion.md#6-qué-medir-y-cómo-decidir) incluye los puestos segundo y noveno de diez cocientes, MAD, análisis de orden, tratamiento separado de los empates, diagnóstico de potencia y confirmaciones independientes. Los controles de validación de sujeto se publican sin cociente. Los límites de ejecución tampoco reciben un tiempo relativo.
