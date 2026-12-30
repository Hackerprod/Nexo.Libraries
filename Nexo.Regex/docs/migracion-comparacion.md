# Dos compiladores sobre Nexo.Regex 0.1.0

**Corte previo a los cambios de producto.** El motor, el consumidor y los datos son idénticos a ambos lados. Con b87b8031 y 07ac8865 se obtuvieron los mismos resultados funcionales, controles de trabajo y reservas de búsqueda. En la ruta optimizada, la mediana del tiempo por pareja de registros de LangArena fue 1,012 veces la anterior y la de plantilla 0,972. Los intervalos descriptivos de ambas incluyen 1,05. No se puede atribuir aún una ganancia de velocidad ni descartar una regresión del 5 % con estos dos pilotos.

Se mantienen separados el [plan aprobado](propuesta-migracion.md), su [revisión](validacion-propuesta-migracion.md), la [medición histórica](rendimiento.md), este piloto y la futura evaluación de las APIs. El revisor independiente deberá usar el [plan de confirmación](../bench/migration/CONTROLES.md) fijado con las muestras de este corte.

## Qué se comparó

La base del producto es `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`, árbol de paquete `062e14463a1a2f614f000d8031d3a6fb7f1a790c`. El banco pareado se fijó en `06c6dc7114d382a926e768dbec7fd32418e59c0d`. El protocolo de análisis se fijó en `bf46ebd28702569c547e1f18e81b6d9f50197ef3` y los controles adicionales en `a67f37cb1379444373db9a4f8e77accbbb638b36`. Los documentos de planificación y el banco se añadieron sin tocar las diez fuentes del motor ni los programas cronometrados.

| Lado | Árbol del compilador | SHA‑256 del ejecutable |
|---|---|---|
| A | `b87b8031c08f1e1afec119aa438cf64d5ae7d989` | `87f8b50026e370da41108a7a4265f82686685b05f261f0960e5e201db4515d68` |
| B | `07ac8865adada732f82f264d90a5fce9d33709a0` | `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` |

Ambos dicen Nexo 0.9.0. El segundo confirma su revisión y `dirty=false` con `version --json`. Se usaron extracciones independientes y cachés separadas. La variante general desactiva solo `Optimize` en otras dos copias. Los [insumos](evidencia-migracion/compiladores/inputs.json) se generaron una vez y se contrastaron antes y después. Suman 107 archivos y 162 706 154 bytes, con los manifiestos de las 215 operaciones y las 28 primitivas históricas. Las fuentes y huellas de cada compilación están en [A](evidencia-migracion/compiladores/old/) y [B](evidencia-migracion/compiladores/new/).

## Compatibilidad y oráculos

- Pasaron las 21 pruebas de cada variante, los cinco casos documentales, formato, comprobación del paquete, consumidor compilado e interpretado y comprobación del lock. El consumidor produjo `hola $1`. Los negativos mantuvieron los errores de privacidad y efectos, versión incompatible y lock manipulado. Los comandos y diagnósticos se conservan en [A](evidencia-migracion/compiladores/old/contracts.json) y [B](evidencia-migracion/compiladores/new/contracts.json).
- `doc --json` coincidió byte por byte, SHA‑256 `312c1986c132eb33d9a90d911784d13979f04ba62823017617c8cc580fe95bcf`. También coincidieron los [costes de 98 funciones](evidencia-migracion/compiladores/new/costs.json). Se conservan las promesas de los métodos de búsqueda y la restricción genérica del cierre. Los [ocho símbolos de confianza](evidencia-migracion/compiladores/new/trust.json) siguen siendo de memoria en `std.prelude`. Cambian posiciones en ese módulo, la firma privada de `text_find_byte` y la explicación de `text_slice` y `text_append`.
- Coincidieron las huellas de los seis lotes diferenciales originales y las 51 de prefijos. Se cubrieron 12 525 parejas del generador 2, 10 440 válidas y 2 085 rechazadas, 114 regresiones, diez controles de dialecto y 42 432 parejas de prefijos. Los cuatro límites externos de los casos 12212 y 12410 mantienen el tratamiento publicado. La [evidencia anterior](evidencia/) y sus programas se conservan.
- Las [pruebas complementarias](../bench/migration/CONTROLES.md#reproducción-funcional) reconstruyen las familias del dictamen anterior con nuevos generadores públicos. Se compararon **272 140** parejas adicionales por variante y compilador. Frente a RE2 se cotejaron los inicios desde 1 306 501 fronteras. Se rechazaron 653 205 posiciones interiores y los orígenes fuera del documento. La familia mixta produjo 8 625 éxitos de compilación. La comprobación de operadores encontró los 800 rechazos y aceptó las 60 formas literales.
- Se recorrieron los 1 112 064 escalares válidos. Se comprobaron escape, literales, clases, `Alphabetic`, su complemento, plegado ASCII, avance y cierre. Los [umbrales de la ruta optimizada](evidencia-migracion/compiladores/new/nexo-thresholds.txt) y los [de la general](evidencia-migracion/compiladores/new/general-thresholds.txt) coinciden por variante entre A y B. Se probaron los dos lados y el punto exacto de cada umbral, incluidos los presupuestos que terminan dentro de un escalar.
- [Las sondas de biblioteca estándar](evidencia-migracion/compiladores/new/supplement-build.json) verifican las nuevas firmas y anotaciones de coste. Hubo 16 335 búsquedas por byte en intérprete y 278 784 en nativo, con resultados absolutos, extremos de I64 y corte superior exclusivo.

## Diagnóstico interno

La única incompatibilidad observada en el instrumento histórico se debe a una lectura adicional de `nx_time_ticks` en `nx_vm_time_ticks`. El [adaptador](../bench/migration/diagnostic.py) exige las dos lecturas dentro de la única definición de `Batch`, comprueba firmas, declaraciones y disposición, reproduce el C del transformador anterior en A y rechaza nueve mutaciones por variante y compilador. El control con una reserva inyectada detecta 1, 513 y 25 reservas en tres operaciones de distinta intensidad. Los tiempos proceden de ejecutables ordinarios.

Las cuatro ejecuciones de [métricas](evidencia-migracion/compiladores/new/nexo-verified.json) reproducen `verified.json` histórico. Se mantienen los 44 controles lineales y el máximo de 2,1 veces al doblar desde 64 KiB. El adverso cuadrático se detiene dos veces en 100 000 unidades, 24 982 fronteras, 75 018 visitas y posición 681. Las [394 filas de visitas](evidencia-migracion/compiladores/new/visits.csv) coinciden enteras por compilador con las [históricas](../bench/results/visits.csv), SHA‑256 `1fae7a4b4bb8965454b5888a31d43d7c165bbe5b6eb8972e41e4b8d2c9aa883a`. Por compilador suman 53 495 486 búsquedas sin reservas dentro de la búsqueda y 22 filas de agotamiento exacto sin cociente de velocidad.

El espacio lógico de trabajo se mantiene en `8 × (12 + 7M + (2M + 2) × 2G)` bytes para M instrucciones y G grupos solicitados. Son 264 bytes con tres instrucciones sin grupos, tanto a 64 KiB como a 8 MiB, y 17 695 840 para 16 384 instrucciones y 32 grupos. La vía directa sigue respetando ese límite aunque evite los bancos. Los [controles de ambos motores](evidencia-migracion/compiladores/new/controls.csv) cubren 197 operaciones por variante.

## Memoria observada

Se contrastaron [68 perfiles por compilador](evidencia-migracion/compiladores/new/requests.csv) con las [sondas directas](../bench/migration/REPETIR.md#memoria-de-programas-y-textos). Las dos tablas completas coincidieron, SHA‑256 `c403c264bac079269ab243d1d9feabcc59dafd55a1942c5b788a671c00c84752`. Las estructuras directas de `Filter` y `Program` ocuparon 96 y 280 bytes. Compilar `abc`, `abc|xyz` y `[a-z]+@` necesitó 10, 15 y 7 reservas, respectivamente.

Al conservar diez nombres de 24 bytes con padres independientes de varios MiB, **240 bytes visibles retuvieron 20 972 140 bytes de capacidad**. Con 64 bytes por nombre, 20 972 940. Los diez resultados de escape o sustitución que devolvían intacto un corte de 24 o 64 bytes mantuvieron 20 971 520 bytes. Con 23 bytes visibles, la capacidad externa de cada grupo fue cero. Los diez nombres ordinarios de 24 y 64 bytes retuvieron 560 y 1 360 bytes y los diez textos ordinarios, 240 y 640. Se contó una sola vez cada búfer. Las capturas se describen por posiciones.

El [RSS de los 1 360 procesos](evidencia-migracion/compiladores/storage/raw.jsonl) confirma que la vida de los padres afecta al pico. Se muestra la mediana del máximo en KiB de diez procesos por columna. El control de liberación crea y suelta cada resultado antes del siguiente.

| Diez valores de 24 bytes | A ordinario | B ordinario | A retenido | B retenido | A liberado | B liberado |
|---|---:|---:|---:|---:|---:|---:|
| Nombre de grupo | 920 | 920 | 23 372 | 23 372 | 4 972 | 4 972 |
| Sustitución sin coincidencia | 920 | 918 | 21 272 | 21 272 | 3 036 | 3 034 |

En el segundo caso la plantilla contiene `$$` y las diez llamadas reservan diez veces, igual que con el límite cero. Con el texto devuelto intacto, `Escape` y la vía literal no reservaron, y la vía de cierre reservó diez veces en las diez llamadas. La magnitud retenida justifica probar la propiedad de los resultados de vida larga en un corte posterior, con su coste de copia medido aparte.

Se contrastaron salidas de hasta 67 108 864 bytes. En esta tabla la capacidad corresponde al búfer devuelto y el pico a la suma de peticiones vivas dentro de la llamada, incluidas sus entradas. Se excluye el uso interno del asignador durante una redimensión. Los picos RSS proceden de otros ejecutables, sin instrumentación. Reservar una capacidad no supone haber escrito todas sus páginas.

| Sustitución a 64 MiB | Reservas | Capacidad en bytes | Pico de peticiones en bytes | Máximo RSS A / B en KiB |
|---|---:|---:|---:|---:|
| Plantilla | 15 | 98 566 144 | 147 851 880 | 97 148 / 97 148 |
| Literal | 9 | 100 532 224 | 150 799 872 | 99 028 / 99 028 |
| Cierre | 10 | 100 532 224 | 150 799 888 | 99 028 / 99 028 |

Las [68 comparaciones de RSS](evidencia-migracion/compiladores/derived/storage.csv) incluyen mediana, MAD, máximo por lado, cocientes, empates y control por orden. En todos los perfiles se mantuvieron el contenido esperado y los límites.

## Tiempo y RSS de la comparación

El [entorno registrado](evidencia-migracion/compiladores/paired/environment.json) fue Linux x86‑64 con AMD EPYC 9V74, CPU 3, cuota de cuatro núcleos y 16 GiB de límite de memoria. Se usaron GCC y G++ 14.2.0, RE2 11.0.0 según `pkg-config` y PCRE2 10.46 con JIT disponible. Cada binario de Nexo se construyó con `nexo build --no-hot`, sin especialización para la CPU ni instrumentación. Se reservó la misma máquina para las muestras, con variación de carga del anfitrión compartido.

Se guardaron [150 series](evidencia-migracion/compiladores/paired/raw.jsonl), con diez parejas alternadas por comparación. Son 65 operaciones en dos variantes, cuatro programas completos, diez controles de validación de sujetos de PCRE2 y seis sondas de byte. Las operaciones incluyeron 985 lotes de calibración, 950 calentamientos válidos y 4 750 muestras de tiempo individuales válidas, incluidos los comparadores. Hubo **111 intentos descartados completos** por un lote inferior a 100 ms. Se conservaron sus 672 calentamientos y 744 medidas. Los 2 720 procesos adicionales de una operación dan máximos RSS independientes. No se usa su tiempo para comparar velocidad.

En LangArena cada muestra procede de un proceso nuevo, 80 en total. Se controlaron las cuatro sumas de los programas, las seis huellas de entrada y salida y los 26 recuentos por patrón, incluidas las vueltas de calentamiento. El control externo de intervalos incluye los 203 286 aciertos grandes de registros y las 150 001 sustituciones de plantilla con la captura 1. Se comprobó el resultado completo de cada vuelta en otra ejecución funcional. Las vueltas internas no aumentan el tamaño de la muestra.

Las columnas A y B muestran mediana y MAD de los milisegundos por documento. El cociente es la mediana del tiempo de B dividido por el de A **dentro de cada pareja**, con sus puestos segundo y noveno entre corchetes. Las dos últimas columnas separan las medianas por primer turno.

| Variante y caso | A ms ± MAD | B ms ± MAD | B/A e intervalo | AB | BA |
|---|---:|---:|---:|---:|---:|
| Optimizada, registros | 465,20 ± 27,68 | 482,50 ± 17,36 | 1,012 [0,926–1,135] | 0,994 | 1,081 |
| Optimizada, plantilla | 180,57 ± 4,97 | 177,88 ± 8,83 | 0,972 [0,930–1,070] | 0,942 | 0,978 |
| General, registros | 2 196,58 ± 51,94 | 2 188,20 ± 57,60 | 1,012 [0,955–1,043] | 0,977 | 1,030 |
| General, plantilla | 192,61 ± 3,96 | 201,51 ± 5,74 | 1,034 [0,986–1,119] | 1,086 | 1,011 |

Las medianas de RSS en KiB de A y B fueron 10 426 y 10 428 en registros optimizados, 33 336 y 33 366 en plantilla optimizada, 10 418 y 10 420 en registros generales y 33 320 y 33 370 en plantilla general. El [resumen por participante](evidencia-migracion/compiladores/derived/summary.csv) recoge también máximos, MAD, repeticiones, bytes efectivos y MiB/s. En registros optimizados se midieron 14,66 y 14,14 MiB/s por documento, o 190,63 y 183,79 MiB/s si se cuentan los trece recorridos.

En las [comparaciones principales](evidencia-migracion/compiladores/derived/ratios.csv), 98 intervalos temporales incluyeron 1,05 y 90 tuvieron una separación de al menos 5 % entre las medianas por orden. Tres intervalos de la ruta optimizada quedaron enteros por encima de la igualdad.

| Caso | B/A | Intervalo descriptivo |
|---|---:|---:|
| `find.begin.8388608` | 1,073 | 1,021–1,126 |
| `list.dot.4096` | 1,089 | 1,053–1,276 |
| `count.dot.8388608` | 1,237 | 1,035–1,527 |

Estos casos requieren confirmación e investigación, incluida la separación entre turnos y la comparación de la ruta directa con la general. Hay también 23 señales favorables de tiempo, incluidas las seis primitivas. El piloto por sí solo no permite atribuirlas ni responsabilizar al compilador de los tres deterioros aparentes.

### Byte obligatorio

En 07ac8865 se comparó el bucle con `IndexOfByte` en una copia de la sonda de primitivas. Esta es una operación aislada. El motor de la comparación mantiene el código original. Los tiempos son medianas en microsegundos por operación y la última columna es la mediana de los cocientes emparejados de la nueva primitiva respecto al bucle.

| Sonda | Bucle | `IndexOfByte` | `memchr` | Cociente |
|---|---:|---:|---:|---:|
| Reinicio, 1 MiB | 763,13 | 15,94 | 18,41 | 0,0245 |
| Tramo acotado, 1 MiB | 565,53 | 15,43 | 14,38 | 0,0270 |
| Dispersos, 1 MiB | 619,76 | 24,24 | 24,34 | 0,0387 |
| Reinicio, 8 MiB | 4 658,78 | 131,90 | 141,20 | 0,0288 |
| Tramo acotado, 8 MiB | 5 255,65 | 138,12 | 130,78 | 0,0254 |
| Dispersos, 8 MiB | 4 987,16 | 199,20 | 191,82 | 0,0383 |

Los resultados justifican contrastar la primitiva en `SkipByte`, en particular al reiniciar o agotar parte del presupuesto. La búsqueda desde cero hasta el final ya dispone de `IndexOf` y requiere un control distinto. El caso de rachas completas mantiene otras condiciones de aceptación.

## Diferencias con las referencias nativas

Se verificaron desde el SHA de la base las campañas históricas de 12 y 36 series de LangArena, el piloto de 197 controles, 1 024 series de operaciones, 394 filas de visitas y 56 series de primitivas. Se conservan publicados sus [cocientes y datos](../bench/results/). En la comparación actual se intercalaron solo las referencias aplicables a la selección de operaciones con la ruta optimizada. Los [cocientes actuales](evidencia-migracion/compiladores/derived/native.csv) dividen medianas contemporáneas por participante. El histórico sirve para identificar los casos que conviene investigar.

PCRE2 ordinario y PCRE2 JIT se ejecutaron por separado y con los documentos ya validados. Se controló aparte la validación del sujeto. Las medianas fueron 5,94 ms en el documento de búsqueda de 8 MiB, 7,73 ms en el UTF‑8 de 8 388 600 bytes, 6,96 ms en los registros y 5,56 ms en la plantilla. No se suman a una búsqueda sobre un texto ya validado. Un límite o un motor no aplicable queda fuera de los cocientes.

Hay [62 comparaciones fuera del factor cinco](evidencia-migracion/compiladores/derived/investigate.csv) en ambos sentidos, 32 en A y 30 en B. Se incluyen por prudencia las listas nominales de 1 MiB cuyos bloques UTF‑8 ocupan 1 048 572 bytes. Los contadores siguientes son observaciones del motor de Nexo. Ayudan a distinguir costes de preparación y de recorrido sin inferir el mecanismo interno de las referencias a partir de sus tiempos.

| Familia | A / B, casos fuera del factor cinco | Observaciones de los controles |
|---|---:|---|
| Primer acierto | 2 / 2 | En B, `exists.begin` y `find.begin` tardan 189 y 224 ns frente a 35 y 36 ns de PCRE2 JIT. La búsqueda termina tras diez visitas, con una preparación y tres reservas. La vía general también debe preparar el espacio. En este caso la latencia informa mejor que la tasa sobre los 8 MiB. |
| Átomo único | 6 / 5 | La vía directa del punto evita los bancos y procesa 4 194 300 coincidencias en 8 388 600 bytes sin reservas en `Count`. La general hace tres en la preparación. En B, los tiempos relativos a RE2 fueron 0,095 para punto y 0,162 para palabras. |
| Parejas densas | 2 / 1 | `captures.pairs.8388608` prepara 1 398 102 veces, hace 6 990 510 reservas y 32 156 325 visitas. En B tarda 5,94 veces lo medido con PCRE2 JIT. No quedan tramos largos sin candidatos que el prefiltro pueda saltar. |
| Candidatos de prefijo | 11 / 11 | En `api_calls`, 392 723 bytes tienen el primer valor buscado y hay 2 157 234 visitas. El tiempo de B llega a 19,92 veces el de PCRE2 JIT. Entre candidatos interesa el coste del reinicio. Un salto más rápido no elimina el trabajo al verificar cada rama. |
| Alternativas | 2 / 2 | En B, `bots` y `tokens` tardan 5,15 y 27,73 veces lo medido con PCRE2 JIT. Ambos usan despacho de 128 entradas pero carecen de byte inicial único. Aún ejecutan 6 211 132 y 1 563 127 visitas. |
| Rachas con delimitador | 2 / 2 | En B, `emails` tarda 0,186 veces lo medido en PCRE2 ordinario e `ips`, 6,04 veces lo de PCRE2 JIT. Hay 17 334 arrobas y 348 276 puntos y se realizan 1 557 028 y 5 080 325 visitas. Localizar solo el delimitador no recuperaría el comienzo de la racha. |
| Plantilla | 3 / 3 | Las cuatro operaciones realizan 13 583 403 visitas. Pedir capturas por separado provoca 750 010 reservas, frente a 18 en sustitución literal, 20 en cierre constante y 21 al consultar el mapa. Las tres primeras quedan fuera del factor cinco respecto a PCRE2 JIT en ambos compiladores. |
| Rechazos adversos | 4 / 4 | Se recorren 1 048 578 fronteras en las dos rutas, con entre 6 291 460 y 9 437 190 visitas según el patrón. Se conserva la prioridad al rechazar al final. En B los tiempos están entre 16,19 y 19,65 veces los de RE2 y los controles lineales siguen satisfechos. |

## Qué queda por confirmar

El [dimensionado](evidencia-migracion/compiladores/derived/sensitivity.csv) examina los tamaños pares de 20 a 500. Se calcula la potencia exacta del criterio que incluye los empates en el intervalo. Se contrasta con 16 384 réplicas por distribución, semilla 20261231, y se registra la sensibilidad al orden y a bloques de dos y cuatro rondas. Diez parejas proporcionan solo cinco bloques de dos. La carga compartida y la persistencia de los trabajadores limitan la interpretación. Los intervalos son descriptivos y no garantizan cobertura conjunta para la matriz.

El [plan fijado con este piloto](evidencia-migracion/compiladores/derived/counts.json) incluye 21 032 parejas de tiempo en 140 series. Las cuatro series completas de LangArena aportan a la vez RSS. Se prevén 4 298 parejas adicionales para RSS de operaciones en 136 series y 1 034 para los 68 perfiles de almacenamiento. En catorce tiempos el modelo empírico no identifica el tamaño para detectar ni excluir una variación del 5 %. Las veinte parejas de esos casos tienen alcance diagnóstico y se conserva el resultado indeterminado para las sustituciones opcionales.

La proyección del protocolo de esta revisión con el coste observado de preparación es 9 h 08 min sin intentos cortos, o 10 h 36 min si se mantiene su proporción. Son estimaciones para reservar la máquina. El supuesto de dos calentamientos por pareja de procesos nuevos se activa en todas las operaciones por la sensibilidad inicial a bloques de cuatro. La preparación, los procesos de memoria y los tiempos totales de LangArena se incluyen en esa proyección. Se conservan el [plan de tiempo](evidencia-migracion/compiladores/derived/time-plan.json), el [plan de memoria](evidencia-migracion/compiladores/derived/memory-plan.json) y el [de almacenamiento](evidencia-migracion/compiladores/derived/storage-plan.json).

Este corte conserva el producto original. La revisión independiente y la aceptación del candidato siguen pendientes. Las diferencias del piloto se mantendrán visibles junto a los nuevos resultados.

## Reproducción

Usar la [preparación del banco](../bench/migration/README.md), las [pruebas complementarias](../bench/migration/CONTROLES.md) y las [órdenes de almacenamiento, verificación y revisión](../bench/migration/REPETIR.md). La reconstrucción sin ejecutar los binarios de medida se realiza desde la raíz del paquete con Python 3.12. Se requiere que Git disponga de los SHA de la base y del banco.

```sh
export PYTHONDONTWRITEBYTECODE=1
C=docs/evidencia-migracion/compiladores
python3 bench/migration/check_design.py --simulate
python3 bench/migration/verify_migration.py "$C" --history --mutations
python3 bench/migration/projection.py "$C"
```

El verificador rechaza las once alteraciones deliberadas, incluidas una huella modificada, una fila omitida o duplicada, órdenes y repeticiones incorrectos, errores de control y una reserva interior. El [manifiesto](evidencia-migracion/compiladores/sha256.json) cubre la configuración, las muestras, los controles y las tablas publicadas.
