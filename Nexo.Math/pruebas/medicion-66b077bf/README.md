# Lanzador de medición de Math para 66

Este corte complementa la evidencia funcional publicada en `5f373768b5347aa6f25dbca7ec315109b87c2b7a`. Mantiene sus archivos intactos. [plan-operativo.json](plan-operativo.json) fija el orden, denominadores, número de muestras y criterio de repetición. [preflight.json](preflight.json) guarda las huellas de ocho ejecutables, los 23 casos y las salidas completas de cero repeticiones validadas contra sus oráculos.

`X` es b87 con GCC y `Y` es 66 con el generador propio. La razón principal es `t66/tb87 = mediana(Y)/mediana(X)`. Cada uno de los 15 bloques usa `XYYX` o `YXXY`. Se publican los dos cocientes `Y/X` observados en el bloque, las medianas por posición, la media geométrica de cada bloque y la mediana de los 15 resultados. En las series independientes de Eigen y nalgebra, el denominador es el comparador de esa serie; se conservan las razones por ronda de ambos ejecutables Nexo.

[preflight.py](preflight.py) ejecuta los 23 casos con cero repeticiones en los cuatro programas de cada familia. Contrasta productos, soluciones, residuos, sumas de control y salida íntegra. Escribe un `config.json` externo que vincula entradas, ejecutables, sumas esperadas y huellas de los resultados de control. Ese archivo incluye rutas de ejecución privadas y se mantiene fuera de este paquete.

[serie.py](serie.py) valida todas las huellas antes de medir, fija el proceso en la CPU indicada, registra dos calentamientos por programa y calcula una cantidad par común de repeticiones por caso y serie. Conserva cada stdout y stderr completos con sus SHA-256, interpreta `ns` y la palabra de control, y rechaza un fallo, salida mal formada o control diferente. Toma `/proc/stat`, `steal`, carga, afinidad, contadores cgroup y PSI antes y después de cada bloque. `wait4.c` agrega RSS máximo, tiempo de usuario y tiempo de sistema de cada proceso.

La simulación ejecutada, sin llamar al medidor ni dormir, completó 4.002 llamadas sintéticas. El comprobador confirmó 3.450 muestras útiles, 368 calentamientos, al menos 184 calibraciones y 69 resúmenes, con controles, conteos y salida capturada válidos. La [simulación](simulacion.json) incluye SHA-256 de los registros. La duración prevista mínima de las muestras es 5 min 45 s, más las calibraciones y los controles. Reserva de 10 a 12 minutos por ejecución C o D.

## Uso después de recibir ventana

Compila `wait4.c` con `gcc -std=gnu11 -O2 -Wall -Wextra`. Genera las entradas exactas con `benchmarks/datos.py` y `benchmarks/qr/comparar.py --solo-validar` o usa las copias cuyas huellas aparecen en `preflight.json`. Ejecuta `preflight.py` con las rutas de los ocho binarios ya construidos y comprueba su `preflight.json`. Luego ejecuta `serie.py --config CONFIG --wait4 WAIT4 --out SALIDA --cpu 2` bajo `taskset -c 2,3`. La salida debe ser un directorio nuevo. No uses la opción de simulación para registrar evidencia real.

Una muestra menor de 100 ms o MAD superior al 5 % deja la serie marcada para repetición completa. Repite el conjunto con el mismo `config.json` en una carpeta nueva y conserva la primera carpeta íntegra. No se filtran filas ni se sustituye una observación aislada.
