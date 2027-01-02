# Corte C: primera serie completa de Math (6113ee8)

## Resultado

La serie terminó íntegra el 2027-01-02 de 13:47:38 a 14:21:44 UTC (34 min 06 s). El lanzador terminó con estado `ejecutado` y `conteos_completos=true`. Quedaron 3.450 muestras útiles, 368 calentamientos y 239 calibraciones (55 adicionales a las 184 mínimas), total 4.057. Se conservaron todas las muestras, señales y controles. Los 4.057 retornos fueron 0. 0 controles difirieron. No se eliminaron puntos ni se repitió ningún bloque. CPU 2 quedó libre al terminar y no quedaron procesos del lanzador, los bancos de prueba ni wait4 activos.

La corrida **no es evidencia válida de rendimiento** porque incumple el umbral de la serie. 68 de 69 grupos caso×serie tienen MAD relativo >5%. 20 de 69 contienen al menos una muestra útil menor que 100 ms, con 123 muestras cortas en total. Solo QR-48/nalgebra pasó ambos criterios. Se publican los resultados íntegros con su estado de dispersión. los cocientes siguientes son señales para diagnóstico, no conclusiones de regresión.

## Definición reproducible

- X = b87 + GCC (`--cc gcc`). Y = Nexo 66 backend propio. El cociente principal es `t66/tb87 = mediana(Y)/mediana(X)`. También se conserva la mediana de cocientes pareados por ronda/orden. El orden fue XYYX o YXXY. En cada ronda se calculan razones con muestras de esa misma ronda y luego se resume por mediana. Eigen y nalgebra son familias comparativas separadas, no denominadores mezclados. Los nombres, unidades, hashes e invocaciones de la serie quedan en `resumen.json`, `muestras.jsonl` y `resumenes.jsonl`.
- Invocación exacta con el plan y el lanzador congelados. El SHA de `serie.py` es `67ffd536804d339c490c5fdce15ac9755824031e944773352ac12217d0c01807`. La configuración privada de preflight se validó antes de la ventana.

```sh
taskset -c 2,3 python3 -B "$D/serie.py" --config "$T/preflight-generic3/config.json" --wait4 "$T/resultados/preflight/wait4-66" --out "$T/medicion-C-attempt-01" --cpu 2
```

`$D` fue el directorio congelado `Nexo.Math/pruebas/medicion-66b077bf` en HEAD `6113ee8afe17e797563d935733c6368857f1b066`. `$T` representa cualquier directorio temporal de trabajo privado y limpio que contenga la configuración y el medidor verificados. No depende de un nombre ni ubicación específicos. Se usaron estas variables de entorno `NEXO_CACHE=no LC_ALL=C OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1`. Las rutas absolutas de configuración no se publican. El resumen conserva su SHA.

## Recreación de la configuración

`preflight.py` crea `config.json` y `preflight.json` a partir de los mismos corpus y binarios verificados. Para reconstruir una configuración equivalente con rutas locales nuevas, primero preparar `binaries.json` con dos mapas, `main` y `qr`, y las cuatro claves `b87`, `66`, `Eigen` y `nalgebra` en cada mapa. Cada valor debe ser la ruta al binario de esa familia. Ejecutar el preflight congelado con rutas privadas suministradas en el momento de repetir la preparación.

```sh
python3 -B "$D/preflight.py" \
  --package "$PKG" \
  --inputs-main "$INPUTS_MAIN" \
  --inputs-qr "$INPUTS_QR" \
  --binaries "$BINARIES_JSON" \
  --wait4 "$WAIT4" \
  --out "$PREFLIGHT_OUT"
```

El preflight comprueba las salidas de repetición cero y crea `$PREFLIGHT_OUT/config.json`. Los binarios, manifiestos y entradas deben tener las huellas documentadas en el plan y en el preflight publicado. Las rutas de esa nueva configuración son locales, así que sus bytes pueden diferir de los usados en esta primera serie aunque identifiquen los mismos insumos. No se necesita publicar rutas privadas.

## Lectura por caso

`MAD` muestra el máximo relativo entre b87 y 66 dentro de la serie compiladores. RSS son máximos observados en KiB, con el cociente 66/b87 entre paréntesis. Las razones con Eigen/nalgebra son medianas observadas y también están sujetas a los estados de serie. `short` cuenta muestras compiladores útiles <100 ms.

|Caso|66/b87|pareado|MAD max|short|RSS b87 / 66 (ratio)|66/Eigen|b87/Eigen|66/nalgebra|b87/nalgebra|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|IA|2.599|2.578|11.68%|5|2056 / 2212 (1.08)|1.288|0.511|1.227|0.475|
|LU-1-128|1.717|1.711|11.60%|0|1416 / 1700 (1.20)|3.110|1.722|3.426|2.031|
|LU-1-64|1.600|1.605|14.56%|0|904 / 1188 (1.31)|3.376|2.104|3.309|2.243|
|LU-16-128|0.980|1.018|13.17%|0|1672 / 1824 (1.09)|3.379|3.413|3.147|3.338|
|LU-16-64|1.025|1.001|6.24%|0|1032 / 1188 (1.15)|2.469|2.575|2.668|2.738|
|M4-MM|2.545|2.548|9.61%|0|9096 / 9252 (1.02)|2.321|0.883|2.162|0.866|
|M4-MV|1.638|1.592|11.35%|12|6024 / 6180 (1.03)|1.358|0.883|1.158|0.713|
|MM-128x128x128-nueva|1.196|1.179|6.33%|0|2056 / 2212 (1.08)|1.961|1.753|3.132|2.783|
|MM-128x128x128-reuso|1.132|1.027|17.86%|0|1928 / 2084 (1.08)|2.017|1.835|4.882|4.084|
|MM-256x256x256-nueva|1.098|1.116|10.63%|0|5896 / 6052 (1.03)|1.316|1.173|4.091|3.481|
|MM-256x256x256-reuso|1.140|1.119|10.13%|0|5384 / 5540 (1.03)|1.522|1.331|3.731|3.197|
|MM-32x32x32-nueva|1.403|1.471|8.06%|0|776 / 1056 (1.36)|2.895|1.991|4.638|3.220|
|MM-32x32x32-reuso|1.418|1.374|11.63%|0|776 / 1060 (1.37)|2.841|1.927|4.652|3.334|
|MM-63x97x31-nueva|1.316|1.302|7.81%|0|1032 / 1316 (1.28)|2.803|2.139|6.950|5.016|
|MM-63x97x31-reuso|1.259|1.275|9.44%|0|1032 / 1184 (1.15)|2.731|2.183|6.091|4.903|
|MV|1.000|0.992|14.02%|0|3848 / 4004 (1.04)|1.538|1.428|1.251|1.298|
|QR-16|1.413|1.428|10.66%|0|912 / 1060 (1.16)|49.865|36.490|53.666|39.671|
|QR-48|1.825|1.853|8.96%|0|1040 / 1064 (1.02)|66.712|36.655|40.483|23.472|
|QR-96|2.168|2.114|14.13%|0|1296 / 1320 (1.02)|72.107|33.830|31.417|13.857|
|SPD-1-128|1.341|1.298|9.82%|1|1416 / 1572 (1.11)|4.221|3.180|3.242|2.666|
|SPD-1-64|1.435|1.380|8.55%|0|904 / 1060 (1.17)|3.608|2.632|3.716|2.645|
|V3-cross|0.494|0.517|8.26%|0|13192 / 13348 (1.01)|0.492|0.965|0.928|2.038|
|V3-dot|1.012|0.986|9.13%|0|13192 / 13348 (1.01)|0.369|0.369|1.293|1.254|

## Ruido y costes de observación

El resumen **por caso y bloque de compiladores** conserva Δsteal/Δtotal ponderado, número de bloques con steal, bloqueos por throttling y medianas de wall/(user+system). No se sustrae esta razón de wall ni se descartan muestras.

|Caso|Δsteal/Δtotal|bloques con steal /15|throttled µs|wall/(user+system) b87|wall/(user+system) 66|
|---|---:|---:|---:|---:|---:|
|IA|28.71%|15/15|0|0.980|0.990|
|LU-1-128|31.37%|15/15|0|0.986|0.991|
|LU-1-64|29.56%|15/15|0|0.989|0.994|
|LU-16-128|33.84%|15/15|0|0.986|0.980|
|LU-16-64|28.49%|15/15|0|0.991|0.989|
|M4-MM|30.15%|15/15|0|0.944|0.972|
|M4-MV|34.39%|15/15|0|0.938|0.941|
|MM-128x128x128-nueva|23.96%|15/15|0|0.985|0.985|
|MM-128x128x128-reuso|37.21%|15/15|0|0.985|0.987|
|MM-256x256x256-nueva|25.39%|15/15|0|0.968|0.958|
|MM-256x256x256-reuso|32.43%|15/15|0|0.961|0.963|
|MM-32x32x32-nueva|35.91%|15/15|0|0.992|0.993|
|MM-32x32x32-reuso|30.87%|15/15|0|0.993|0.994|
|MM-63x97x31-nueva|29.27%|15/15|0|0.992|0.992|
|MM-63x97x31-reuso|29.64%|15/15|0|0.991|0.990|
|MV|36.15%|15/15|0|0.976|0.965|
|QR-16|29.79%|15/15|0|0.992|0.993|
|QR-48|28.99%|15/15|0|0.990|0.995|
|QR-96|33.65%|15/15|0|0.990|0.995|
|SPD-1-128|35.92%|15/15|0|0.986|0.988|
|SPD-1-64|22.48%|15/15|0|0.989|0.992|
|V3-cross|31.03%|15/15|0|0.963|0.906|
|V3-dot|29.39%|15/15|0|0.924|0.902|

Los contextos guardan inicio/fin por cada bloque caso×serie×ronda. Δsteal/Δtotal se calculó con deltas de los ocho contadores CPU agregados user/nice/system/idle/iowait/irq/softirq/steal, excluyendo guest para no contar dos veces. El agregado ponderado por ticks de los 1.035 bloques es 30.81%. la mediana por bloque 30.66%. 1035 bloques tienen steal positivo. En compiladores, cada caso tiene 15 bloques y steal positivo en todos. Los contadores son de CPU 2 (afinidad fijada). esto documenta contexto, no autoriza a atribuir cocientes a steal.
El tiempo wall del medidor interno se conserva sin restas. Por separado, wait4 informa user+system del proceso, que incluye inicialización y actividad fuera del tramo interno. La mediana global de `wall/(user+system)` por programa en contextos está en `diagnostico.json`. por caso y serie están los 69 objetos `case_context`. Para compiladores, las medianas por caso se agrupan aproximadamente entre 0.924 y 0.993 para b87, y 0.902 y 0.995 para 66. No se resta CPU del wall ni se usa como corrección.
En la serie compiladores hubo cero throttles de cgroup (`nr_throttled` y `throttled_usec` suman cero). La señal steal alta y las MAD y duraciones mínimas acompañan el estado de invalidez estadística del corte. No se atribuye causalidad a un mecanismo particular. El valor de RSS es máximo por muestra wait4, no memoria residente del sistema ni huella de heap en exclusiva.

## Casos para siguiente diagnóstico (sin relojes nuevos)

- **M4-MM, IA y QR-96.** Los cocientes observados 66/b87 son 2.545, 2.599 y 2.168. Los pareados son 2.548, 2.578 y 2.114. Cada serie de compiladores incumple MAD y no demuestra una regresión repetible. En una ventana independiente autorizada, repetir exactamente cada caso, datos y control con 66 backend propio y 66 `--cc gcc` para separar compilador y código. Guardar las dos salidas y sus códigos. Si la diferencia persiste, medir el núcleo mínimo de multiplicación para M4-MM y el núcleo de IA y QR-96 con factorización y resolución por separado. Mantener identificados contrato, validación y copia.
- **Siguiente paso para C.** tras investigar esta dispersión, C debe repetir en otra ventana las 69 series completas, con la misma configuración, entradas, controles, orden y herramientas. La comparación D no sustituye esa repetición de C. Si la repetición completa continúa por encima de los umbrales de ruido, la comparación de rendimiento queda inconclusa. No se inicia esa ventana sin autorización nueva.
- **Diagnóstico de compiladores.** comparar 66 backend propio y 66 `--cc gcc` en los 23 casos, como una campaña separada de las 69 series comparativas. Priorizar M4-MM, IA y QR-96 por los cocientes observados sobre 2, además de cualquier otra anomalía que destaque en los datos. Validar las salidas y códigos de ambos compiladores, sin usar este contraste para reemplazar la réplica principal.
- **Resto de casos.** todos sus grupos compiladores también incumplen MAD >5% y tienen que repetirse completos en C. La réplica D debe contrastar los 23 mediante exactamente el protocolo principal emparejado y el mismo control. Después, priorizar diagnósticos de rendimiento para cocientes ≥2 observados frente a Eigen/nalgebra en multiplicación densa, LU/SPD y QR. La comparación de bibliotecas incluye diferencias de algoritmo, validación y asignación de memoria. Por sí sola no identifica una causa.
- **Lectura de bibliotecas.** el contrato completo de Math incluye validación de forma/finitud y gestión de salida. `QR` pivota columnas y comprueba rango y norma. `LeastSquares` acumula y vuelve a comprobar algunos casos. Esas diferencias hacen plausible un coste algorítmico mayor que bibliotecas especializadas, pero esta serie ruidosa no cuantifica ni demuestra esa explicación. Para multiplicaciones, los cocientes con nalgebra elevados (hasta 6.95) y con Eigen (hasta 2.89) ameritan sonda solo tras la réplica limpia. LU/SPD incluyen preparación, copia y asignaciones del benchmark. No mezclar tiempos de distintas fronteras.
- El hallazgo histórico #49/copia corresponde al artefacto/backend C de una revisión anterior. No hay evidencia de que explique este ejecutable de backend propio. Se conserva como antecedente y no se traslada su conclusión sin un instrumento actual.

## Índice de evidencia

Los archivos crudos se conservan aquí byte por byte desde el directorio de la corrida. `muestras.jsonl` (4.057 filas completas, stdout/stderr y hashes de salida), `contexto.jsonl` (2.070 snapshots), `resumenes.jsonl` (69 series) y `resumen.json`. `diagnostico.json` es cálculo derivado sin cambiar datos. `SHA256SUMS` fija cada archivo de este corte. No se publica `configuracion.json` porque contiene rutas locales/privadas. su huella está registrada en el resumen original. No se publica código de medición modificado ni se reejecuta cronometraje en este corte. `reconstruir.py` solo lee los tres JSONL y regenera `diagnostico.json` e `indice-casos.csv`.

El motivo preciso de repetición y diagnóstico es el umbral. `diagnostico.json` lista las rondas de las 68 series MAD>5% y las 20 series con muestras cortas. El grupo QR-48/nalgebra fue el único verificado. Los rechazos siguen conservados en las filas crudas.
