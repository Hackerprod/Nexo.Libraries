# Serie de diagnóstico GCC

Esta serie compara explícitamente el ejecutable 66 con backend propio (`66`) y el ejecutable 66 generado con `--cc gcc` (`66_gcc`). No reutiliza los nombres de base histórica. La configuración contiene solo esos dos programas y sus dos ejecutables QR. No incluye Eigen ni nalgebra. En `medianas_dos_ordenes`, el lanzador agrupa posiciones 1 y 2 de pares, no XYYX/YXXY. Para examinar el orden XY frente a YX se combinan `razones_pareadas_por_bloque` con la paridad de ronda.

El plan fija la misma fórmula de mediana Y/X que C1. La razón pareada es la mediana de la media geométrica de los dos pares Y/X en cada bloque. Se conservan las 15 rondas y el orden alternado XYYX/YXXY, dos calentamientos por programa, calibración común a 125 ms, umbral de muestra de 100 ms y criterio de MAD máxima de 5 %. La ventana no se ha ejecutado.

`D` es el directorio que contiene este README. El generador `preparar_config_cc.py` exige igualdad de salida y código en los 23 contrastes de repetición cero y crea una configuración con cuatro claves explícitas `66_gcc`, `66`, `66_gcc_QR` y `66_QR`. La versión actual de esa configuración fue reconstruida y coincide con el SHA de `identidad.json`. La simulación de `serie_cc.py` conserva 1.380 muestras útiles, 92 calentamientos, 46 calibraciones mínimas y 1.518 invocaciones mínimas. No llama ejecutables reales ni toma tiempos.

El SHA Git completo del pin y el SHA-256 del ejecutable generador Nexo se registran por separado. Los hashes del driver GCC y `cc1` figuran en `plan-operativo.json`. Los SHA de los dos binarios propios y dos GCC y las 23 identidades de configuración figuran en `identidad.json`.

Para ejecutar más adelante, con autorización nueva, siga la receta de supervisión del wrapper `ventana.sh` en este documento. Use carpetas de control y salida nuevas. No reanude cortes anteriores.

```sh
python3 -B "$D/preparar_config_cc.py" \
  --base-config "$T/medicion-C-attempt-02-preparacion/configuracion.json" \
  --contrast-rep0 "$T/medicion-C2-gcc-outputs/contraste.json" \
  --gcc-main "$T/medicion-C-attempt-02-preparacion/bench66-gcc" \
  --gcc-qr "$T/medicion-C-attempt-02-preparacion/qr66-gcc" \
  --out "$T/medicion-C2-cc/configuracion.json"

source "$R/entorno-66b077bf.sh"
export NEXO_CACHE=no LC_ALL=C OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
"$R/coordinacion/66/ventana.sh" "$T/control-66cc-serie-UNICO" \
  taskset -c 2,3 python3 -B "$D/serie_cc.py" \
  --config "$T/medicion-C2-cc/configuracion.json" \
  --wait4 "$T/resultados/preflight/wait4-66" \
  --out "$T/medicion-C2-cc-serie-resultados" --cpu 2
```
