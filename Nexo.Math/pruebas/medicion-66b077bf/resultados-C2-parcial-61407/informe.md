# Corte parcial C2 de Math

## Estado

La segunda ventana comenzó el 2027-01-02 a las 15:09:41 UTC con el lanzador congelado de SHA `67ffd536804d339c490c5fdce15ac9755824031e944773352ac12217d0c01807`, configuración idéntica a C1 y ejecución en CPU 2 con afinidad 2,3. El proceso no escribió `resumen.json` ni cerró la matriz. El estado observado al corte fue 68 de 69 grupos caso y serie con resumen, 4.044 filas de muestra, 2.040 snapshots de contexto y 0 PASS. No se añadió, borró, fusionó ni rellenó ninguna muestra.

La última escritura de muestras fue a las 15:45:22.802186145 UTC. A las 15:45:48 UTC el lanzador ya no estaba activo. El intervalo entre apertura y última escritura fue de 35 min 41.9 s. El proceso auxiliar wait4 PID 74372 quedó zombi con estado 9 y PPID 1. Esa evidencia identifica la señal del auxiliar, pero no atribuye su causa al lanzador ni a Nexo. El registro del sistema informa cero eventos OOM. No se pudo recuperar el código de salida del lanzador ni la salida terminal de la sesión 11893. El último registro es una calibración de QR-96/nalgebra, programa b87, repetición 264, 2.250.753.180 ns, código 0, control correcto, RSS 1.296 KiB y user 2.237.734 µs. No hay evidencia de cierre para esa calibración ni muestras útiles de la serie final.

## Integridad de la parte observada

Las 4.044 filas tuvieron código de salida 0 y control correcto. Se guardaron 368 calentamientos, 271 calibraciones y 3.405 muestras útiles. De los 68 grupos cerrados, 67 excedieron MAD relativo de 5 por ciento y 17 tuvieron al menos una muestra útil menor que 100 ms, con 104 muestras útiles cortas. Los 68 estados son `repetir serie completa`. El grupo inconcluso no tiene resumen. No hay grupo PASS, y este corte no determina rendimiento.

## Identidad y reproducción

HEAD publicado al abrir la ventana fue `4cd9cc17dd13cdfe929dabcf3355339a2bb827e1`. El SHA de la configuración conservada en el temporal privado es `1701a9e4b5769c0a8098f17c5bcbd6ba3daf71409bceff0841fd45651fbeb035`. Los hashes de los ocho ejecutables y el medidor están en `identidades-ejecutables.json`, sin sus rutas absolutas. La configuración completa queda en el temporal privado y no se incluye en este corte para evitar publicar rutas locales.

Invocación exacta con rutas parametrizadas

```sh
env NEXO_CACHE=no LC_ALL=C OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  taskset -c 2,3 python3 -B "$D/serie.py" \
  --config "$T/medicion-C-attempt-02-preparacion/configuracion.json" \
  --wait4 "$T/resultados/preflight/wait4-66" \
  --out "$T/medicion-C-attempt-02" --cpu 2
```

No se ejecutó recuperación ni continuación de la serie. Se conserva este intento parcial sin convertirlo en un resultado completo.
