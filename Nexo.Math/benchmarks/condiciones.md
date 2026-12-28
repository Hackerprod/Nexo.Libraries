# Condiciones de las mediciones

Estas condiciones pertenecen a las campañas del commit `100e811`. La [revisión funcional de D5 y D6](../docs/verificacion.md) incluye compilación y validación de ambos bancos sin nuevas series de tiempos.

El 2026-12-28 se ejecutaron con intervalos de solapamiento el [banco principal](README.md) y el [ensayo de QR](qr/README.md). La máquina informaba de cinco CPU lógicas en núcleos distintos y una cuota compartida de 400.000 μs por cada período de 100.000 μs. Cada programa usa un solo hilo. Durante las series cronometradas, los dos bancos se fijaron en CPU distintas.

El banco principal comenzó con `python -B benchmarks/ejecutar.py "$OUT/banco"` y continuó para los pendientes con `python -B benchmarks/confirmar.py "$OUT/banco" --reanudar --cpu 1 2 3 0`. La orden de QR fue `taskset -c 0,3,4 python -B benchmarks/qr/comparar.py "$OUT/qr" --cpu 0 4 3`. Las listas de afinidad se refieren a esta máquina. Para reproducir los ensayos en otro equipo se pueden ejecutar uno después del otro con las opciones predeterminadas.

| Banco | Campaña | CPU | Intervalo UTC | Casos | Aceptados | Cortos | Dispersos | Carga de 1 min | Steal | Períodos limitados |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Principal | [inicial](resultados/resumen.json) | 1 | 04:11:44–04:29:13 | 20 | 5 | 1 | 31 | 1,09–3,05 | 5,13 % | 2 |
| Principal | [confirmación](resultados/confirmación/resumen.json) | 2 | 04:29:13–05:09:48 | 15 | 9 | 0 | 16 | 2,00–3,07 | 4,04 % | 2 |
| Principal | [ampliación](resultados/ampliación/resumen.json) | 3 | 05:09:48–05:35:44 | 6 | 3 | 0 | 6 | 1,04–2,06 | 4,54 % | 0 |
| Principal | [confirmación-larga](resultados/confirmación-larga/resumen.json) | 0 | 05:35:52–05:46:23 | 3 | 3 | 0 | 0 | 0,96–1,00 | 6,14 % | 0 |
| QR | [inicial](qr/resultados/resumen.json) | 0 | 04:16:12–04:34:49 | 3 | 0 | 0 | 6 | 1,98–3,03 | 4,38 % | 0 |
| QR | [confirmación](qr/resultados/confirmación/resumen.json) | 4 | 04:34:49–05:47:34 | 3 | 1 | 0 | 4 | 0,98–3,00 | 3,00 % | 8 |
| QR | [ampliación](qr/resultados/ampliación/resumen.json) | 3 | 05:47:34–06:19:29 | 2 | 2 | 0 | 0 | 0,98–1,01 | 7,70 % | 0 |

Cada enlace lleva al registro de los intentos de la fila. Para reconstruir la tabla, ejecuta `python -B benchmarks/carga.py` desde `Nexo.Math/`. El [comprobador](carga.py) rechaza intervalos simultáneos del banco y del ensayo de QR sobre la misma CPU.

- **Casos y aceptados** cuentan casos distintos en esa campaña. **Cortos** y **dispersos** cuentan intentos completos de 15 rondas. Un intento corto tiene alguna muestra inferior a 100 ms. Un intento disperso satisface la duración mínima pero supera el límite de MAD relativa del 5 % en al menos un programa. Un segundo exceso obliga a cambiar de campaña. Los intentos anteriores se conservan íntegros.
- **Carga** es el intervalo de valores del primer campo de `getloadavg` al comienzo y al final de cada intento. **Steal** indica el porcentaje de ticks sustraídos a la CPU virtual según `/proc/stat`. Para evitar contar dos veces los invitados se excluyen `guest` y `guest_nice` del total.
- **Períodos limitados** suma los incrementos de `nr_throttled` en el grupo de control durante los intentos. La cuota es compartida. Un mismo período puede aparecer en las dos campañas. Estos contadores indican carga de fondo y no permiten identificar la causa de la dispersión de una muestra concreta.

Desde las 05:29:00,614783 UTC hasta las 05:47:34,814104 UTC se suspendió el coordinador de QR para dar prioridad al banco principal. Todos los programas cronometrados continuaron hasta terminar su medición. La suspensión comenzó después de la muestra de Nexo de la ronda 15 de la segunda serie de orden 96 en la CPU 4. El proceso hijo que medía Eigen completó su reloj sin suspensión y devolvió 1.061.625.265 ns. La ventana UTC y los contadores externos de ese intento incluyen la pausa. Se conservan todas las muestras y el intento quedó inconcluso por dispersión.

Los controles auxiliares de [copias de arreglos](qr/copias/README.md) se ejecutaron al margen de las dos campañas. Hasta las 05:07 UTC se usaron las CPU 3, 1 y 0 durante la confirmación del banco principal en la CPU 2 y la de QR en la CPU 4. La preparación del último control de copias se detuvo a las 05:29:31 UTC, antes de cronometrar, y se reanudó a las 06:19:47 UTC, una vez acabada la medición de QR. La confirmación larga del banco principal se hizo sin ensayos auxiliares simultáneos. A partir de las 05:47:34 UTC se midió QR por separado.

La CPU 3 también se empleó en la primera fase para verificaciones de copia y exactitud. El perfil instrumentado se tomó de 04:30:45 a 04:31:12 UTC en esa CPU, tras un sondeo previo. Los diagnósticos de vectorización del banco principal usan la CPU 1. Los controles auxiliares de QR se fijan en la CPU que corresponde a cada serie aceptada. Todos los diagnósticos se contabilizan aparte de las 15 rondas.

## Dispersión de los diagnósticos cortos

La misma orden `python -B benchmarks/carga.py` devuelve `diagnósticos_cortos`. Agrupa los siete tiempos posteriores a los calentamientos por caso, programa y variante. Para cada grupo divide la mediana de las desviaciones absolutas de los tiempos por operación por la mediana de esos tiempos. Se conservan en sus respectivos CSV todos los turnos de [vectorización](resultados/diagnóstico/muestras.csv) y [QR](qr/resultados/diagnóstico/muestras.csv). Estos diagnósticos cuantifican el efecto conjunto de cambiar la compilación o la ruta de cálculo. Las 900 muestras del banco y las 135 de QR proceden exclusivamente de los grupos de 15 rondas de la tabla anterior.

## Control aislado de QR

Las [15 rondas adicionales](qr/variantes/condiciones.json) de las tres variantes de QR se hicieron de 06:24:24 a 06:32:34 UTC, después de terminar el control de copias. Se usó la CPU 1, distinta de las CPU 3 y 4 de las series seleccionadas de QR. Se conservaron todos los tiempos y las condiciones de comienzo y fin por orden.
