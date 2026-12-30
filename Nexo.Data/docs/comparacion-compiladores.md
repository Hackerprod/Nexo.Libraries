# Nexo.Data 0.1.0 al cambiar de compilador

**30 de diciembre de 2026.** Las mismas fuentes de Data, del ejemplo y de los dos programas mixtos compilaron y pasaron los controles funcionales con ambas versiones de Nexo. El compilador de destino comunica un fallo de cierre que antes daba éxito. Su intérprete conserva la reserva del búfer hasta el final de la entrada.

En la aplicación mixta con un trabajador por pseudoterminal se redujo el tiempo de carga en los seis pares. La mediana del cociente entre destino y origen fue 0,865. El total por tubería y las once series de CSV no ofrecen una dirección concluyente. Se cumplieron las cuotas de memoria y las doce metas de la aplicación mixta.

Esta comparación sigue la [propuesta](propuesta-migracion.md) y su [validación independiente](validacion-propuesta-migracion.md) en `2b0ea2bdace603b8bf25f8c21afe09ba500d0def`. Incluye el compilador, su entorno de ejecución y la biblioteca estándar. Las fuentes originales se mantuvieron intactas. Las pruebas de sustituciones de API y la réplica independiente corresponden a pasos posteriores.

## Qué se compiló

El [banco](banco-migracion.md) quedó fijado en `09a22523db82abf765a0b4d1850b8b477519039c`. Cada compilación partió de los mismos 59 ficheros de `Nexo.Data` en `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`, árbol `cb92ce787561a6ccf45d95bda7c4d96c670fcbd1`. Se comprobó cada huella antes y después. La integración M se generó una vez y se copió íntegra a la segunda compilación, incluidos `nexo.lock`, manifiesto, licencia y diferencia contra el original.

| Variante | Informe con órdenes y binarios | SHA-256 de Nexo |
|---|---|---|
| A | [4badaa41](../migration/evidence/compiler/A.json) | `42b99e4ad49159a7bf0f28cb6f775b11408a05d7eed3b063744931e225f43ea0` |
| B | [07ac8865](../migration/evidence/compiler/B.json) | `186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d` |

Ambos ejecutables dijeron `nexo 0.9.0`. Se comprobaron la ruta resuelta por la shell y Python, las revisiones completas de los árboles limpios y, en destino, `nexo version --json`. El [manifiesto](../migration/evidence/compiler/matrix/start.json) identifica los instrumentos, el equipo y las bibliotecas nativas de las referencias.

| Código de M | SHA-256 de los mismos bytes en A y B |
|---|---|
| [Control original](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones/otra.n) | `29a14acbb0d636b0318acf90d5220fc3160227ccc6f915c21857676f11f45040` |
| [Medidor](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/medidas/velocidad/transacciones/medir.py) | `354253c57c7c02b2af91e21bd31b72f62916d765e61223e68795136d89aad407` |
| [Integración](../bench/adapter.n.in) generada, 53.226 bytes | `24966aa2a07a6d80005a281262cfda452282123cf2046a05833ec50fe3ef90d6` |
| Diferencia contra el control, 4.440 bytes | `7d8a745f98eec4e1ace8da999b46a5412732927bdda85c76a2864f9965a17887` |

Se verificó el [histórico](../migration/evidence/history.json) en una extracción del paquete original. Se reprodujo el resumen byte a byte, los dos perfiles pasaron `--check` y se rechazaron 48 y 13 alteraciones de copias. Se conservan sus [muestras](../bench/results/) y [conclusiones](rendimiento.md). Todas las entradas actuales son sintéticas. Sigue sin disponerse del ZIP privado.

La [auditoría](../migration/evidence/corpus/) regeneró los 448 fragmentos, las consultas, los archivos únicos y las salidas de los oráculos. En [C grande](../migration/evidence/corpus/csv-6400000.json) el archivo con una sola cabecera ocupa 439.016.030 bytes. En [M grande](../migration/evidence/corpus/mixed-6400000.json) hay 3.200.000 filas por formato, 885.892.301 bytes CSV, 1.181.518.362 bytes JSONL y 95.588 bytes de consultas. Las huellas de los datos y las salidas se volvieron a contrastar al inicio y al [cierre](../migration/evidence/compiler/matrix/end.json) de la medición.

## Contratos y pruebas

Las dos variantes pasaron el formato, 21 pruebas de Nexo, una de documentación, las pruebas del ejemplo, `TestDataOffsets`, los pilotos de 6.400 filas y el oráculo histórico de 2.073 entradas compiladas y 2.069 interpretadas. Los cuatro proyectos tuvieron documentación y costes idénticos. En la biblioteca coinciden los 23.007 bytes de documentación, 79.556 bytes de costes, 124 funciones analizadas y 17 primitivas de confianza. El ejemplo produjo los mismos bytes por archivo, tubería y memoria. Se mantuvo la versión 0.1.0.

- Los dos compiladores rechazaron acceso al módulo o al campo privados, uso después de entregar el bloque, devolución sin declarar el préstamo, versión incorrecta y huella de dependencia alterada. El cambio de `[[package]]` por `[package]` en un lock de control pasó en A y dio `NX-E0002` en B ([#74](https://github.com/Hackerprod/Nexo/issues/74)). Los locks reales pasaron sin cambios.
- Tras construir dos errores con estados 17 y 23, `cli.Status` devolvió 23 y 23 en A y 17 y 23 en B, tanto en binario como en intérprete ([#63](https://github.com/Hackerprod/Nexo/issues/63)). En las aplicaciones, los errores de datos conservaron estado 2 y los de E/S estado 1.
- En el informe de confianza de la biblioteca cambia la explicación de `std.prelude.Cut` sobre el límite de memoria de `Compact`. En los clientes cambia también el texto de `std.cli.RawExit`. Aparece `std.fs.RawFinish` en el ejemplo y en el banco, con 32 → 33 y 50 → 51 primitivas respectivamente. La integración conserva 57. Se declara el efecto de bloqueo de `std.console.RawWrite`, `std.task.RawNext` y `std.task.RawSettle` donde se usan.

### Exactitud y límites

Se cotejaron todas las respuestas con los [oráculos](../migration/vectors.py), incluidos el primer error y sus coordenadas. Los [registros de A](../migration/evidence/compiler/functional-A.json) y [B](../migration/evidence/compiler/functional-B.json) guardan las huellas de las solicitudes y respuestas. La columna de cortes cuenta las entradas de hasta 512 bytes comprobadas también con todos los cortes en dos, un byte por paso y particiones pseudoaleatorias. El intérprete volvió a recorrer una muestra sistemática.

| Prueba adicional por variante | Compiladas | Con cortes | Rechazos previstos en binario | Interpretadas |
|---|---:|---:|---:|---:|
| Alfabeto exhaustivo de seis bytes | 55.987 | 55.987 | 54.788 | 578 |
| Léxico CSV | 29.952 | 29.952 | 28.856 | 309 |
| Conversiones | 36.350 | 36.347 | 6.710 | 375 |
| Enteros I64 | 5.100 | 5.096 | 1.759 | 53 |

El [consumidor externo](../migration/client.n.in) comprobó 298 respuestas con 257 filas repartidas en 50 bloques, incluidos nulos, filtros, propiedad al sobrescribir la entrada, agrupación y orden. Comparó también los bits de 1.034 valores `F64` finitos al leer y volver a escribir. La huella de las respuestas de precisión fue `2a0489cc89e0a78d823c05a6f17202e8f8933e0318a8f400d5308104ad522efe`. Se comprobaron además 308 órdenes por bloques de enteros y 132 errores de cuota en binario.

### Entradas concurrentes y fallos al escribir

En cada variante pasaron los [256 controles de lectura](../tests/parallel_errors.py) con uno y cuatro trabajadores y otros [522 rechazos](../migration/faults.py) con comparación del diagnóstico completo, incluidas rutas Unicode. Se verificó que el error de lectura conserva el fichero previo y que una operación vacía correcta trunca la salida. La inyección de EIO se hizo con `strace`, fuera de la medición.

| Prueba | Resultado en A | Resultado en B |
|---|---|---|
| Primera escritura fallida | 0 bytes y `-9299` | Igual |
| Segunda escritura fallida | Prefijo de 65.536 bytes y `-9299` | Igual |
| Cierre fallido tras 24 bytes | **Estado 0 y mensaje de éxito incorrecto** | Estado 1 y `-9299`, sin éxito ([#81](https://github.com/Hackerprod/Nexo/issues/81)) |
| Disco lleno | Estado 1 y `-9207` | Igual |
| Ejemplo con stdout sin lector | SIGPIPE, sin diagnóstico | Igual, el ejemplo original no vacía la consola explícitamente |

La [sonda de salida de B](banco-migracion.md#salida-por-una-tubería-cerrada) distingue ese último caso. Entre las 96 combinaciones ensayadas, la propagación de `Result` de `std.console` con `Flush()` permitió comunicar `-9002` y estado 1 a todos los tamaños. Sin vaciado explícito, 65.536 bytes de `console.Print` o `console.WriteBytes` permanecieron en el búfer del ejecutable hasta la salida de `Main`. En el intérprete ya habían provocado el error. El umbral exacto depende de la ejecución.

Con una reserva de 131.072 bytes y peticiones de 65.536, el binario conservó la reserva por archivo y tubería, incluso en EOF. En A el intérprete redujo la capacidad a los bytes leídos y a cero al final. En B la conservó en las cuatro lecturas de archivo y las dieciocho de tubería, incluido EOF ([#82](https://github.com/Hackerprod/Nexo/issues/82)).

Las trazas grandes coincidieron en A y B. C2 sobre un solo archivo hizo 6.700 lecturas, una apertura y un cierre. M abrió y cerró los 64 CSV una vez cada uno y leyó sus bytes completos en 13.621 llamadas. C3 escribió 51.200.000 bytes en 781 partes de 65.536 y una de 16.384, con **782 aperturas y 782 cierres**. El control instrumentado de C4 reprodujo los 800 bytes de las cien primeras filas de C3 sobre 6.400.000 entradas.

## Cómo leer los resultados

C1 analiza las diez columnas y acumula recuentos, sumas y longitudes. C2 filtra y agrupa, C3 ordena todos los pares y C4 conserva los cien primeros. En las tablas, «C2 único» identifica la entrada con una sola cabecera. M compara por separado el programa de referencia y su integración con Data. El término «control» de M identifica el programa original recompilado con el mismo compilador que su integración.

Las 19 [series grandes](../migration/evidence/compiler/matrix/) contienen un calentamiento por ejecutable y seis pares medidos. Se alternó el orden AB y BA. Los tiempos de C incluyen desde la creación del plan hasta el cierre de la salida. En M se informa del total por tubería y, en otra serie, de la carga hasta el primer salto de línea y de las consultas hasta el último por pseudoterminal. Ambos programas emitieron 1.201 líneas. Se comprobaron aparte los bytes completos, los siete controles de dominio y la señal de disponibilidad antes de enviar la primera consulta por FIFO.

En las dos primeras tablas de tiempos, las columnas con dos valores muestran **mediana ± desviación absoluta mediana (MAD)**, en segundos. B/A es la mediana de seis cocientes dentro de pares. «Extremos» abarca desde el menor al mayor de esos cocientes. «AB / BA» separa las medianas según el orden. El [resumen](../migration/evidence/compiler/summary.json) contiene los seis valores, las diferencias absolutas B−A y los detalles de operación, proceso, CPU, tasas, fases y memoria. En la tabla de memoria se comparan los máximos de cada lado, incluido el calentamiento. Los cocientes de memoria proceden de los pares medidos.

El efecto se marca incierto si los extremos abarcan la unidad, si cambia el sentido entre órdenes o si la MAD del cociente alcanza la distancia entre su mediana y la unidad. Con una distribución continua común, pares independientes y ausencia de deriva, los extremos cubren la mediana poblacional con una probabilidad del 96,875 %. La potencia es limitada. Incluso con probabilidad de mejora de 0,8 por par, obtener seis mejoras tiene una probabilidad del 26,2 %. No hay ajuste por comparaciones múltiples. Un resultado incierto es compatible con cambios en ambas direcciones.

La ventana de la matriz fue de 05:20:00 a 05:52:23 UTC. Las sondas de recursos se ejecutaron a continuación hasta las 05:55:59. En Linux 6.18.64, AMD EPYC 9V74, se usaron CPU 0 o 0–3, cuota de cuatro CPU y 16 GiB, GCC 14.2.0 y CPython 3.12.14. Se leyeron las entradas al verificarlas y se mantuvo la caché caliente. La carga media de un minuto en los extremos de las series varió de 0,53 a 2,68. La cuota del grupo limitó la ejecución en 780 de 19.435 periodos durante la matriz. El contador del grupo acumuló 5,85 s de limitación. Atribuir esos segundos a una variante concreta excedería la resolución de la comprobación.

Se cerraron 14 pilotos y 19 series grandes en el primer intento. Las 358 ejecuciones incluyeron 92 de piloto y 266 de las series grandes. Se registraron aparte los controles iniciales y finales, las [pruebas adicionales](../migration/evidence/compiler/matrix/extras.json) y las [62 mutaciones rechazadas](../migration/evidence/compiler/rejections.json). El archivo de datos se publicó en `81fede29eed65bd3686f24350a0643c63ab16015`.

## Efectos sobre los tiempos de C

| Caso · hilos · filas | Operación A → B en s | B/A | Extremos | AB / BA | Tiempo de B |
|---|---:|---:|---:|---:|---:|
| C1 · 1 · 640.000 | 0,226 ± 0,022 → 0,214 ± 0,017 | 0,971 | 0,641–1,102 | 0,942 / 0,999 | incierto |
| C2 · 1 · 640.000 | 0,203 ± 0,009 → 0,183 ± 0,005 | 0,912 | 0,883–1,302 | 0,931 / 0,892 | incierto |
| C3 · 1 · 640.000 | 0,388 ± 0,029 → 0,387 ± 0,040 | 1,025 | 0,763–1,410 | 1,042 / 0,860 | incierto |
| C4 · 1 · 640.000 | 0,213 ± 0,042 → 0,162 ± 0,022 | 0,937 | 0,548–1,253 | 0,845 / 1,029 | incierto |
| C2 · 4 · 640.000 | 0,176 ± 0,016 → 0,165 ± 0,013 | 1,008 | 0,593–1,228 | 1,030 / 0,867 | incierto |
| C1 · 1 · 6,4 M | 2,851 ± 0,128 → 2,897 ± 0,128 | 1,053 | 0,901–1,122 | 1,073 / 0,974 | incierto |
| C2 · 1 · 6,4 M | 1,808 ± 0,080 → 1,700 ± 0,088 | 0,976 | 0,836–1,075 | 0,962 / 0,989 | incierto |
| C3 · 1 · 6,4 M | 4,566 ± 0,251 → 4,939 ± 0,285 | 1,031 | 0,893–1,186 | 1,032 / 0,998 | incierto |
| C4 · 1 · 6,4 M | 1,887 ± 0,017 → 1,857 ± 0,191 | 0,985 | 0,878–1,410 | 1,074 / 0,896 | incierto |
| C2 · 4 · 6,4 M | 1,184 ± 0,041 → 1,272 ± 0,078 | 1,065 | 0,662–1,507 | 1,130 / 1,000 | incierto |
| C2 único · 1 · 6,4 M | 1,789 ± 0,124 → 1,760 ± 0,059 | 0,979 | 0,836–1,200 | 0,975 / 0,983 | incierto |

## Efectos sobre los tiempos de M

| Consumidor · hilos | Intervalo | A → B en s | B/A | Extremos | AB / BA | Tiempo de B |
|---|---:|---:|---:|---:|---:|---:|
| M control · 1 | Total por tubería | 13,734 ± 1,212 → 13,928 ± 0,381 | 0,995 | 0,897–1,171 | 1,027 / 0,963 | incierto |
| M Data · 1 | Total por tubería | 19,726 ± 1,038 → 19,715 ± 1,127 | 0,977 | 0,920–1,067 | 1,031 / 0,945 | incierto |
| M control · 4 | Total por tubería | 7,228 ± 1,253 → 6,455 ± 0,443 | 0,957 | 0,671–1,159 | 0,894 / 1,019 | incierto |
| M Data · 4 | Total por tubería | 8,998 ± 1,409 → 8,539 ± 0,053 | 0,998 | 0,790–1,268 | 1,090 / 0,859 | incierto |
| M control · 1 | Carga | 17,711 ± 1,505 → 17,511 ± 0,970 | 0,912 | 0,886–1,236 | 0,900 / 1,136 | incierto |
| M Data · 1 | Carga | 22,067 ± 0,857 → 19,616 ± 0,194 | 0,865 | 0,810–0,940 | 0,906 / 0,865 | menor |
| M control · 4 | Carga | 7,511 ± 0,581 → 7,796 ± 0,649 | 1,042 | 0,815–1,640 | 1,282 / 1,033 | incierto |
| M Data · 4 | Carga | 7,383 ± 1,045 → 7,574 ± 1,714 | 0,925 | 0,675–1,335 | 0,856 / 1,026 | incierto |
| M control · 1 | Consultas | 0,566 ± 0,044 → 0,591 ± 0,137 | 1,102 | 0,735–1,364 | 1,119 / 1,085 | incierto |
| M Data · 1 | Consultas | 0,561 ± 0,126 → 0,485 ± 0,048 | 0,927 | 0,497–1,053 | 0,708 / 0,965 | incierto |
| M control · 4 | Consultas | 0,298 ± 0,053 → 0,211 ± 0,026 | 0,783 | 0,458–1,629 | 0,707 / 1,047 | incierto |
| M Data · 4 | Consultas | 0,275 ± 0,088 → 0,202 ± 0,035 | 0,901 | 0,422–1,968 | 0,510 / 1,770 | incierto |

**El único efecto temporal que mantuvo el signo en ambos órdenes y en los seis pares fue el de M Data con un trabajador por terminal.** En [esa serie](../migration/evidence/compiler/matrix/6400000-tty-1-integrated.1.json) el tiempo hasta `ready` bajó una mediana de 2,959 s por par. Las razones B/A fueron 0,940, 0,865, 0,906, 0,810, 0,865 y 0,865. La MAD de las razones fue 0,021. El tiempo incluye lectura de ambos formatos, validación, almacenamiento, índices y salida inicial. La [serie por tubería](../migration/evidence/compiler/matrix/6400000-pipe-1-integrated.1.json) no confirmó una reducción del tiempo total. La diferencia por par de esa serie fue de −0,449 s de mediana, con dos pares de signo opuesto a los otros cuatro.

Se observaron costes mayores al recompilar algunos casos. Con 6,4 millones de filas, la mediana de las diferencias en C3 fue de +0,139 s. C2 con cuatro trabajadores sumó +0,076 s y la razón temporal llegó a 1,507 en un par. En ambos casos hubo también pares favorables a B. No se puede concluir que el compilador haya provocado un retroceso repetible. Los extremos de los once contrastes de C incluyen la unidad.

## Duración observada y CPU consumida

En C, [el programa](../bench/main.n) llama a `time.Ticks()` antes de preparar el trabajo y después de cerrar la salida. El [lanzador](../bench/launch.py) mide además el tiempo monotónico transcurrido desde antes de iniciar el proceso hasta su recogida. Por tubería, M usa `perf_counter()` en el medidor original. Estos relojes de duración incluyen las esperas.

La CPU de cada proceso hijo procede de sumar usuario y sistema con `wait4`. Incluye sus trabajadores y puede exceder el tiempo transcurrido con varios hilos. La serie por tubería de M redondea ese dato a 0,01 s y la duración a 0,001 s. Esta tabla resume las medianas sobre 6,4 millones de registros. Los cocientes y Δ CPU se obtuvieron dentro de cada par. Por eso pueden tener signo distinto al comparar las dos medianas marginales, como ocurre con la CPU de C1.

| Caso · hilos · salida | Duración del proceso A → B (s) | B/A | CPU A → B (s) | B/A | Δ CPU (s) |
|---|---:|---:|---:|---:|---:|
| C1 · 1 | 2,854 → 2,913 | 1,054 | 2,849 → 2,844 | 1,049 | 0,135 |
| C2 · 1 | 1,810 → 1,705 | 0,975 | 1,806 → 1,703 | 0,976 | -0,041 |
| C3 · 1 | 4,569 → 4,945 | 1,031 | 4,550 → 4,905 | 1,029 | 0,129 |
| C4 · 1 | 1,897 → 1,868 | 0,985 | 1,857 → 1,824 | 0,971 | -0,053 |
| C2 · 4 | 1,187 → 1,274 | 1,065 | 3,621 → 4,091 | 1,085 | 0,307 |
| C2 único · 1 | 1,791 → 1,763 | 0,979 | 1,779 → 1,754 | 0,983 | -0,031 |
| Original · 1 · tubería | 13,734 → 13,928 | 0,995 | 13,585 → 13,730 | 0,992 | -0,130 |
| Data · 1 · tubería | 19,726 → 19,715 | 0,977 | 19,355 → 19,375 | 0,976 | -0,445 |
| Original · 1 · terminal | 18,357 → 18,260 | 0,916 | 17,931 → 17,808 | 0,920 | -1,418 |
| Data · 1 · terminal | 22,678 → 20,200 | 0,869 | 22,030 → 19,617 | 0,869 | -2,872 |
| Original · 4 · tubería | 7,228 → 6,455 | 0,957 | 18,770 → 16,780 | 0,932 | -1,300 |
| Data · 4 · tubería | 8,998 → 8,539 | 0,998 | 22,980 → 21,700 | 1,019 | 0,140 |
| Original · 4 · terminal | 7,851 → 8,236 | 1,047 | 18,436 → 20,953 | 1,104 | 1,942 |
| Data · 4 · terminal | 7,899 → 7,844 | 0,942 | 19,447 → 20,949 | 0,935 | -1,161 |

En el proceso completo de M Data con un trabajador por terminal, la razón temporal fue 0,869 y la de CPU 0,869. Los seis cocientes de CPU estuvieron entre 0,811 y 0,931. También se redujo la duración hasta EOF, con razón 0,869. Se trata de distintas lecturas de los mismos procesos. Tampoco aquí se puede separar la CPU de la carga de la empleada en las consultas. En la tubería, la razón de CPU fue 0,976 y varió de 0,923 a 1,058. La dirección en las demás series de proceso y CPU es incierta.

### Tasas sobre 6,4 millones de registros

En C las tasas se calculan sobre el tiempo de operación. En M se usan los dos formatos durante la carga por terminal y 1.200 consultas durante la fase de respuestas. Cada cifra es la mediana de las tasas calculadas por ejecución.

| Caso · hilos | Millones de filas/s A → B | MiB/s A → B | Consultas/s A → B |
|---|---:|---:|---:|
| C1 · 1 | 2,245 → 2,210 | 146,9 → 144,6 | — |
| C2 · 1 | 3,541 → 3,767 | 231,6 → 246,4 | — |
| C3 · 1 | 1,402 → 1,296 | 91,7 → 84,8 | — |
| C4 · 1 | 3,392 → 3,472 | 221,9 → 227,1 | — |
| C2 · 4 | 5,408 → 5,039 | 353,8 → 329,6 | — |
| C2 único · 1 | 3,581 → 3,637 | 234,3 → 237,9 | — |
| Original · 1 · terminal | 0,362 → 0,366 | 111,4 → 112,6 | 2.119 → 2.033 |
| Data · 1 · terminal | 0,290 → 0,326 | 89,4 → 100,5 | 2.138 → 2.489 |
| Original · 4 · terminal | 0,853 → 0,821 | 262,8 → 253,1 | 4.038 → 5.710 |
| Data · 4 · terminal | 0,869 → 0,847 | 267,7 → 260,9 | 4.361 → 6.011 |

## Máximos de memoria, incluidos los calentamientos

| Caso · hilos · filas | RSS máximo A → B en MiB | B/A | Extremos | AB / BA | RSS de B |
|---|---:|---:|---:|---:|---:|
| C1 · 1 · 640.000 | 8,88† → 8,88† | — | — | — | — |
| C2 · 1 · 640.000 | 8,88† → 8,88† | — | — | — | — |
| C3 · 1 · 640.000 | 35,80 → 35,80 | 1,0007 | 0,9989–1,0013 | 1,0001 / 1,0012 | incierto |
| C4 · 1 · 640.000 | 8,88† → 8,88† | — | — | — | — |
| C2 · 4 · 640.000 | 8,88† → 8,88† | — | — | — | — |
| C1 · 1 · 6,4 M | 8,88† → 8,88† | — | — | — | — |
| C2 · 1 · 6,4 M | 8,88† → 8,88† | — | — | — | — |
| C3 · 1 · 6,4 M | 344,76 → 344,76 | 1,0000 | 0,9997–1,0002 | 1,0000 / 1,0000 | incierto |
| C4 · 1 · 6,4 M | 8,88† → 8,88† | — | — | — | — |
| C2 · 4 · 6,4 M | 10,99† → 11,55† | — | — | — | — |
| C2 único · 1 · 6,4 M | 8,88† → 8,88† | — | — | — | — |
| M control · 1 | 3.002,37 → 3.002,37 | 1,0000 | 1,0000–1,0000 | 1,0000 / 1,0000 | incierto |
| M Data · 1 | 2.949,12 → 2.949,12 | 1,0000 | 1,0000–1,0000 | 1,0000 / 1,0000 | incierto |
| M control · 4 | 3.301,38 → 3.323,90 | 1,0098 | 0,9777–1,0270 | 1,0192 / 1,0063 | incierto |
| M Data · 4 | 3.113,98 → 3.086,34 | 0,9932 | 0,9612–1,0091 | 0,9953 / 0,9897 | incierto |

† Al menos un pico quedó a 2 MiB o menos del mayor control de arranque de su serie. Se conserva el máximo absoluto y se omite el cociente afectado. Los controles de las series estuvieron entre 9.088 y 12.583 KiB, sin diferencia entre entrada y salida de cada serie. Los máximos de C1, C2 y C4 a un trabajador variaron 0 KiB entre escalas, bajo el umbral de 64 MiB, con la limitación del arranque indicada. Se respetaron los límites de 256 MiB para esos casos y 1,5 GiB para C3.

En M la tabla usa el RSS del medidor por tubería, redondeado a 0,001 GiB. Por terminal, con un trabajador, el control mostró +12 KiB de mediana pareada y la integración −104 KiB, con el mismo signo en los seis pares de cada caso. Son diferencias inferiores al 0,004 % del RSS respectivo. En la tubería las medianas de memoria apenas se distinguen a esa resolución.

El mayor uso de archivos anotado hasta el cierre de la matriz, incluidos los datos, fue de 3.131.291.714 bytes, bajo el límite de 8 GiB. Al final quedaban 9.471.574.016 bytes libres. Los cuatro planes de Polars en cada escala conservaron la lectura CSV en flujo. Las diez muestras piloto de DuckDB usaron entre 659.456 y 5.394.432 bytes de búfer, con cero bytes de temporales y de volcado. Los pilotos comprobaron también las salidas de Arrow y pandas.

### Capacidad, copias y reserva en grupos

Los [controles de A](../migration/evidence/compiler/resources-A.json) y [de B](../migration/evidence/compiler/resources-B.json) coinciden. Las cuatro formas de entregar 4.096 pares usaron 66.560 bytes antes de sellar y 99.328 después, incluidos los bloques unitarios con reserva excesiva. En la selección de cuatro filas, la capacidad de textos vivos bajó de un máximo de 1.048.576 a 4 bytes. En el recorrido inverso se mantuvo en 4. El RSS del lanzador dominó las sondas, por lo que estos conteos internos son la referencia útil.

En los campos de 64, 128, 256 y 512 KiB entregados de uno en uno, para N bytes se examinaron N+1, se acumularon y validaron N y se conservaron N. En la nota descartada de 1 MiB fueron N+3, N+2, N+2 y 1, respectivamente. Hubo ocho listas incluidas las copias y una materialización a texto por caso. No hubo crecimiento fuera de las cuotas. El búfer observado al leer los CSV grandes tenía 65.536 bytes de capacidad.

La sonda histórica de reserva produjo diez tiempos por lado y cardinalidad. Para contrastar el efecto con más trabajo por muestra se midieron también [lotes de 8.192 filas por operación](../migration/evidence/compiler/aggregates.json). Cada medida duró al menos 184,96 ms en A y 201,26 ms en B. Cada par compara la variante **sin reserva dividida por la variante con reserva**, dentro del mismo compilador y con igual número de iteraciones. Un valor mayor de uno favorece reservar. Los recuentos de iteraciones se calibraron por separado para A y B.

| Claves | Grupos | Iteraciones por lote A / B | A sin / con, extremos | B sin / con, extremos |
|---|---:|---:|---:|---:|
| Un entero | 1 | 2.619 / 3.049 | 1,008 (0,660–1,383) | 0,982 (0,565–1,132) |
| 256 enteros | 256 | 1.977 / 1.807 | 1,296 (0,806–1,762) | 0,986 (0,581–1,522) |
| 8.192 enteros | 8.192 | 297 / 238 | 0,932 (0,773–1,229) | 1,022 (0,640–1,511) |
| Nulo al principio | 258 | 2.276 / 1.759 | 0,914 (0,882–1,757) | 1,196 (0,883–1,380) |
| Nulo a continuación | 258 | 2.663 / 2.288 | 1,039 (0,708–1,190) | 1,108 (0,872–1,517) |
| Distribución sesgada | 82 | 2.895 / 2.933 | 0,933 (0,878–1,048) | 0,966 (0,877–1,436) |
| Entero y texto | 112 | 373 / 361 | 0,862 (0,808–1,305) | 0,988 (0,756–1,664) |
| Texto repetido | 31 | 101 / 146 | 1,024 (0,763–1,380) | 0,909 (0,814–1,214) |
| Texto único | 8.192 | 67 / 62 | 1,057 (0,623–1,257) | 1,054 (0,843–1,885) |

En las nueve distribuciones, los extremos de ambas variantes abarcan uno. Por ejemplo, en 256 claves el ensayo corto de B dio 89,14 µs con reserva y 90,21 µs sin ella. Los lotes dieron una razón mediana de 0,986 con extremos 0,581–1,523. Esta evidencia no basta para justificar retirar la reserva acotada de enteros.

## Metas de ingeniería de la aplicación mixta

Se divide la mediana de la integración por la del programa original correspondiente, con el mismo compilador y número de trabajadores. Los programas se midieron en series separadas. Este control sirve para comparar las metas de ingeniería y está expuesto a deriva entre series.

| Trabajadores | Compilador | Carga ≤ 1,5 | Consultas ≤ 1,1 | RSS ≤ 1,1 |
|---:|---|---:|---:|---:|
| 1 | A | 1,246 | 0,991 | 0,982 |
| 1 | B | 1,120 | 0,820 | 0,982 |
| 4 | A | 0,983 | 0,923 | 0,945 |
| 4 | B | 0,972 | 0,956 | 0,932 |

Los doce controles cumplieron sus umbrales. Aun así, en la carga de un trabajador el coste de Data sobre el programa original quedó en un 24,6 % con A y un 12,0 % con B. Los límites de C2 y C3 frente al motor externo más rápido se evaluarán en la calibración contemporánea de la segunda comparación. Se conservan las [15 series externas históricas](rendimiento.md) con sus oráculos. No se han combinado sus tiempos con esta campaña.

## Verificar el corte

Desde `Nexo.Data`, con el entorno del [banco](banco-migracion.md), se pueden recalcular los resultados sin lanzar otra campaña.

```sh
python3 -B migration/verify.py compiler --folder migration/evidence
python3 -B migration/verify_probes.py compiler --folder migration/evidence
```

Ambos verificadores pasaron sobre la copia publicada. Para reconstruir la campaña en un espacio privado nuevo, fijar `BANK=09a22523db82abf765a0b4d1850b8b477519039c` y seguir las órdenes de la fase `compiler` en el banco. Esta evidencia corresponde a C y queda pendiente la réplica de D.
