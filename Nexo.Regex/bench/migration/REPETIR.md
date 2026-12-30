# Memoria, publicación y ejecución por el revisor

Partir de las [extracciones, datos y binarios](README.md#preparación) y de los [controles complementarios](CONTROLES.md#reproducción-funcional). Todas las órdenes se ejecutan desde la raíz de Nexo.Regex con las aserciones activas. Los controles se prueban antes de reservar la máquina para las mediciones. El [protocolo de potencia y decisión](CONTROLES.md) se aplica por métrica y caso.

## Memoria de programas y textos

[storage.py](storage.py) prepara dos ejecutables por compilador a partir de [storage.n.in](storage.n.in). El ordinario se usa para RSS. En otro, generado con `--emit-c`, se leen capacidades de texto y se intercala [requests.h](requests.h) tras las definiciones del asignador. Este último se compila con `gcc -std=gnu11 -O3 -DNX_AUDIT` y las opciones de enlace del registro. Se excluye del análisis de duración.

- Para cada nombre, escape sin cambios, sustitución sin coincidencia, límite cero, sustitución literal y cierre sin coincidencia se usan textos de 23, 24 y 64 bytes visibles. En `ordinary` se crean diez valores originales pequeños. En `retain` se crean diez padres independientes con 2 MiB de relleno o de texto fuente y se conservan solo los diez programas o resultados. En `release` se sueltan también los diez programas o resultados tras comprobarlos individualmente. Los padres y cortes se crean en funciones que ya han vuelto cuando se examinan los resultados retenidos.
- Se añaden once producciones de salida. Se prueban texto pequeño, escape máximo de 65 536 bytes, expansiones por plantilla, literal y cierre hasta 67 108 864 bytes, y las tres contracciones. Se comprueban los bytes y las longitudes. Además se compilan tres expresiones que representan byte obligatorio, alternativas y delimitador tras una racha. La construcción de documentos y el control de contenido quedan fuera de la región de contabilidad de la API. El pico total incluye esos pasos.
- La capacidad es la suma del campo `cap` de los búferes vistos en los valores vivos. Una dirección compartida se cuenta una vez. Una cadena corta sin búfer aporta cero. Los campos `filter_bytes` y `program_bytes` miden la representación directa con `sizeof`. Se excluye el contenido al que apuntan las estructuras. En los nombres se inspecciona la lista de nombres del programa tras comprobar el esquema emitido.
- Las peticiones exitosas de `nx_get`, `nx_get_zero` y `nx_get_more` se siguen por dirección hasta su liberación o redimensión. En cada llamada medida, el número de peticiones debe coincidir con el aumento de `nx_allocs`. La redimensión sustituye el tamaño anterior al volver del asignador. Se excluyen el espacio transitorio interno del asignador, el redondeo de tamaño, las arenas libres, las cabeceras privadas del asignador y la pila. Las cabeceras que Nexo pide explícitamente sí entran en los bytes solicitados.
- El RSS se captura por proceso en KiB mediante `wait4` en Linux. Se alterna el orden durante diez parejas iniciales de procesos nuevos por caso, verificando también código de salida y valores. Las muestras miden máximos del proceso completo. En particular incluyen la creación de los padres y la página de código, y no dan una lectura instantánea después de liberar las fuentes.

El archivo `requests.csv` permite distinguir cantidades que tienen distintas unidades o intervalos de observación.

| Campo | Definición |
|---|---|
| `calls`, `allocations` | Número de llamadas medidas y de reservas exitosas durante ellas |
| `first_live` | Bytes solicitados vivos al entrar en la primera llamada |
| `api_peak` | Máximo de bytes solicitados vivos alcanzado dentro de alguna llamada |
| `api_extra` | Mayor incremento de esos bytes respecto al comienzo de la misma llamada |
| `largest` | Petición individual mayor dentro de una llamada |
| `peak`, `live` | Máximo global y bytes vivos al observar el resultado, respectivamente |
| `values`, `buffers` | Valores examinados y búferes distintos |
| `visible`, `capacity` | Bytes visibles y capacidad total, contando cada búfer una vez |

## Primer corte

Con la máquina reservada y después de los controles, el responsable de la implementación ejecuta por separado el [piloto principal](README.md#serie-inicial-registrada-antes-de-medir) y la serie de memoria. No se ejecutan en paralelo.

```sh
python3 "$T/storage.py" measure "$W" --output "$W/storage" --names old new --cpu "$CPU"
```

Fuera de la ventana se crea `C`, una ruta nueva, y se prueba el verificador. La opción `--history` verifica las series antiguas desde una extracción limpia del SHA original. La opción `--mutations` comprueba el rechazo de once alteraciones en copias desechables. Se requiere un repositorio con las revisiones de la referencia y del banco. Los ficheros publicados se cotejan de nuevo sin `--collect`.

```sh
python3 "$T/verify_migration.py" "$C" --collect "$W" --history --mutations
python3 "$T/verify_migration.py" "$C" --history --mutations
python3 "$T/projection.py" "$C"
```

La evidencia incluye las entradas y sus huellas, controles de cada compilador, registros de órdenes, configuración, series completas, tablas derivadas y un manifiesto SHA‑256. La reconstrucción regenera las entradas y vuelve a calcular el orden, controles, calentamientos, intentos, muestras, cocientes, potencia y planes. En `derived` se encuentran los siguientes resultados.

- `summary.csv` contiene latencia, MAD, tasas y picos. La tasa usa el tamaño del patrón en compilaciones y el del documento en búsquedas y sustituciones. Una búsqueda temprana no lee el documento completo y se interpreta por latencia. La segunda tasa de registros multiplica por trece la tasa del documento.
- `ratios.csv`, `storage.csv` y `sensitivity.csv` contienen cocientes, orden, objetivos y precisión, junto con los tamaños para la confirmación. En las comparaciones con `memchr` solo se diagnostica la primitiva. `native.csv` divide las medianas de la ruta optimizada entre la general y las de cada referencia aplicable. `investigate.csv` separa las diferencias entre motores de más de 5× en ambos sentidos para documentos de al menos 1 MiB.
- `estimates.csv` proyecta el coste de las comparaciones principales a partir de los lotes útiles. Supone un lote equivalente de calibración, dos de calentamiento por trabajador y 25 ms de preparación por proceso. `time-plan.json`, `memory-plan.json` y `storage-plan.json` son la entrada de la campaña independiente. Una vez publicado el corte se conservan sin cambios.

Para organizar las ventanas, [projection.py](projection.py) calcula también dos estimaciones en segundos con el coste observado de preparación y la serie de almacenamiento. Se descuenta de la duración completa de cada serie de operaciones la suma de los tiempos internos de todos sus lotes y se divide el resto entre los procesos arrancados. Ese resto incluye comprobaciones, lectura, comunicación y esperas. Se aplica el coste medio por proceso al número previsto de arranques, y las duraciones observadas de calibración y lotes al volumen planeado. LangArena y el almacenamiento usan el tiempo completo por pareja. El campo `seconds` supone que ningún intento falla. El campo `with_discards` añade la misma proporción de rondas descartadas de cada piloto. Son proyecciones de planificación. El ruido puede variar, en especial al aumentar el número de rondas en que es posible invalidar la serie.

## Confirmación en otra extracción

El revisor trabaja sobre el SHA publicado y vuelve a ejecutar la preparación y los controles con su propio `W` vacío, los mismos compiladores y la misma configuración de máquina. Verifica primero `C`, la evidencia publicada. El piloto del implementador y su serie de memoria no se vuelven a empezar. Para la confirmación se reserva la máquina y se ejecutan las órdenes siguientes en serie. La presencia de un archivo vacío `STOP` en el destino correspondiente detiene la ejecución al terminar la serie en curso. Tras quitarlo, la misma orden verifica y conserva las series completas.

```sh
P="$C/derived"
python3 "$T/confirm.py" "$W" "$W/confirm-time" "$P/time-plan.json" --cpu "$CPU"
python3 "$T/followups.py" "$W" "$W/confirm-memory" "$P/memory-plan.json" --cpu "$CPU"
python3 "$T/storage.py" measure "$W" --output "$W/confirm-storage" --names old new --cpu "$CPU" --plan "$P/storage-plan.json"
```

En las series de tiempo con `fresh=true` la calibración se efectúa con dos trabajadores que se cierran antes de los intentos. Cada pareja posterior abre dos nuevos, alterna dos calentamientos y mide una vez. El intento almacena ternas de rondas. La primera y segunda son calentamientos y la tercera es útil. En las series persistentes el intento comienza con dos calentamientos y continúa con las rondas útiles. En ambas se invalida todo el intento si un lote de calentamiento o medición baja de 100 ms. En las de memoria solo se ejecuta una operación por proceso y se conserva su pico por separado. La duración de ese lote no sirve para la comparación temporal.

Fuera de la ventana, con `D` como destino inexistente, se reconstruye la evidencia del revisor. Se verifican los programas de ambas extracciones y las identidades de los compiladores. Las diferencias de huellas entre binarios reconstruidos se registran en `binaries-changed.csv` para revisión, incluso si coinciden los resultados. Los intervalos y diagnósticos de las dos campañas se presentan por separado en `both.csv`.

```sh
python3 "$T/verify_confirmation.py" "$C" "$D" --collect "$W"
python3 "$T/verify_confirmation.py" "$C" "$D"
```
