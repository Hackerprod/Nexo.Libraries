# Serie diagnóstica cronometrada 66 y 66 con GCC

## Resultado

La ejecución autorizada del 2 de enero de 2027 terminó con estado 0. Duró 318,656 s, desde 16:17:01.866090378 UTC hasta 16:22:20.521670884 UTC. Se completaron los 23 casos y las 15 rondas, con 1.380 muestras útiles, 92 calentamientos, 46 calibraciones y 1.518 invocaciones. Los 1.518 códigos de salida fueron cero y no hubo controles incorrectos.

La serie está completa como diagnóstico de `66` frente a `66_gcc`, pero es inconclusa para tiempos. Las 23 series excedieron el MAD relativo máximo de 5 % y todas quedaron con estado `repetir serie completa`. Se contaron 80 muestras útiles menores de 100 ms en seis casos: V3-dot, M4-MV, MV, MM-256x256x256-reuso, LU-1-128 y QR-48. El umbral de muestra corta es 100 ms. No se declara una regresión temporal a partir de esta serie.

Esto es distinto de C2 nativa frente a b87, que quedó interrumpida e incompleta en 68 de 69 grupos. La presente serie GCC sí cerró sus 23 grupos y sus datos están íntegros, pero su MAD impide una lectura concluyente de tiempos. Ninguna de las dos series acredita aptitud de C3.

## Protocolo e identidad

El lanzador es el publicado en `dd83538febbd7d6ce3fabac4b7f5b5cfd5fbab09`, con SHA-256 `b3aba36b1cec4711fa0eb46ed7e4544de396d1a73902b23b0650687e26ef0bdd`. La entrada de configuración autorizada tiene SHA-256 `a71c66b31eb1a2cb57a8f8226847b041a8f7fb3579a33bd6e60d6fe8df817b36`. Se comparó X=`66_gcc` con Y=`66`, y la razón es mediana(ns de Y) / mediana(ns de X). La razón pareada es la mediana de la media geométrica de los dos cocientes Y/X por bloque. El orden alternó XYYX/YXXY. La identidad completa de ejecutables, generador y compilador está en `identidad-herramientas.json` y `identidad-serie.json`.

Se usó `taskset -c 2,3`, el cargador fijó CPU 2, `NEXO_CACHE=no`, `LC_ALL=C` y los límites de hilos a uno para OMP, MKL y OpenBLAS. `NEXO_PROPIO` y `NEXO_UNIT` estuvieron sin definir. La orden conservada por el wrapper no incluye `env` ni guarda un volcado del entorno. Por eso los metadatos identifican `NEXO_PROPIO` y `NEXO_UNIT` como variables comprobadas sin definir antes de lanzar, y consignan las variables de control exportadas en la preparación. No hubo carga concurrente autorizada.

Comando parametrizado ejecutado:

```sh
"$R/coordinacion/66/ventana.sh" "$T/control-66cc-serie-01" \
  taskset -c 2,3 python3 -B "$D/serie_cc.py" \
  --config "$T/medicion-C2-cc-serie-preparacion/configuracion.json" \
  --wait4 "$T/resultados/preflight/wait4-66" \
  --out "$T/medicion-C2-cc-serie-resultados-01" --cpu 2
```

La entrada autorizada y la configuración materializada tienen las mismas rutas privadas y representan el mismo objeto JSON. Se comprobó que `json.loads(entrada_autorizada) == json.loads(configuracion_materializada)`. El lanzador vuelve a serializar el objeto con `json.dumps(..., ensure_ascii=False, sort_keys=True, separators=(",", ":"))`; el SHA-256 de esos bytes es `e7956fe6e9fe1c327b7d1398e331fccfa86afe0bcd5bd0123328db1268791dfd`, que aparece en `resumen.json`. La huella `a71c66b3...` es la entrada autorizada, y `e7956fe6...` es la serialización del lanzador. No se atribuye la diferencia a cambios de rutas. Las rutas no se imprimen ni publican. Los crudos publicados no contienen las rutas temporales privadas.

## Resultados por caso

Las razones siguientes son descriptivas y no concluyentes por MAD. El campo heredado `medianas_dos_ordenes` agrupa posición 1 y posición 2 de los pares, no órdenes XY/YX. Para inspeccionar XY/YX se conservan `razones_pareadas_por_bloque` junto a la paridad de ronda en `resumenes.jsonl`.

| Caso | Mediana Y/X | Pareada | MAD 66_gcc | MAD 66 | Estado |
|---|---:|---:|---:|---:|---|
| IA | 2.3711 | 2.3457 | 13.6 % | 15.0 % | repetir |
| LU-1-128 | 1.7552 | 1.7351 | 21.1 % | 13.0 % | repetir, corta |
| LU-1-64 | 1.7169 | 1.7773 | 10.3 % | 12.7 % | repetir |
| LU-16-128 | 1.0024 | 1.0409 | 10.3 % | 16.6 % | repetir |
| LU-16-64 | 1.0168 | 0.9951 | 14.5 % | 14.1 % | repetir |
| M4-MM | 2.2721 | 2.2614 | 12.2 % | 9.5 % | repetir |
| M4-MV | 1.3801 | 1.3628 | 15.0 % | 12.1 % | repetir, corta |
| MM-128x128x128-nueva | 0.7017 | 0.6943 | 17.7 % | 12.4 % | repetir |
| MM-128x128x128-reuso | 0.6738 | 0.7036 | 14.3 % | 10.7 % | repetir |
| MM-256x256x256-nueva | 0.6986 | 0.7162 | 14.0 % | 10.5 % | repetir |
| MM-256x256x256-reuso | 0.5985 | 0.6084 | 11.6 % | 20.0 % | repetir, corta |
| MM-32x32x32-nueva | 1.1405 | 1.1378 | 16.1 % | 12.6 % | repetir |
| MM-32x32x32-reuso | 0.9869 | 1.0133 | 18.4 % | 16.0 % | repetir |
| MM-63x97x31-nueva | 1.0749 | 1.0464 | 13.7 % | 9.5 % | repetir |
| MM-63x97x31-reuso | 1.2652 | 1.1359 | 17.7 % | 18.5 % | repetir |
| MV | 1.0252 | 1.0675 | 18.3 % | 14.3 % | repetir, corta |
| QR-16 | 1.4844 | 1.4176 | 10.2 % | 14.7 % | repetir |
| QR-48 | 1.6047 | 1.5929 | 14.2 % | 9.8 % | repetir, corta |
| QR-96 | 1.7940 | 1.7818 | 6.8 % | 8.6 % | repetir |
| SPD-1-128 | 1.2834 | 1.2795 | 6.6 % | 6.6 % | repetir |
| SPD-1-64 | 1.3005 | 1.3375 | 16.9 % | 11.9 % | repetir |
| V3-cross | 1.0981 | 0.9616 | 14.9 % | 24.5 % | repetir |
| V3-dot | 1.3439 | 1.3383 | 7.9 % | 10.1 % | repetir, corta |

El diagnóstico de M4-MM se relaciona con la investigación de coste del generador de Mat4 documentada en [issue #99](https://github.com/Hackerprod/Nexo/issues/99). Los contadores Callgrind previos son una evidencia independiente de instrucciones y no convierten estas razones ruidosas en una regresión temporal.

## Integridad y reconstrucción

`muestras.jsonl`, `contexto.jsonl`, `resumenes.jsonl` y `resumen.json` son copias íntegras del resultado local. `diagnostico.json` y `indice-casos.csv` se derivan con el script publicado:

```sh
cd "$(git rev-parse --show-toplevel)"
python3 -B "$D/reconstruir.py" --input-dir "$D" --output-dir "$D"
```

La reconstrucción cuenta 1.518 filas, 1.380 útiles, 690 snapshots que forman 345 bloques, 23 casos, 23 MAD fuera del límite, seis casos con muestra corta y cero controles malos. `diagnostico.json` conserva por bloque y caso las diferencias de steal frente al total de ticks, throttling, y wall frente a user+system. Esos valores son descriptivos y no se restan de tiempos ni se usan para atribuir causa.

`SHA256SUMS` cubre todos los archivos de esta carpeta salvo el propio manifiesto. El directorio de trabajo de reconstrucción es la raíz Git del worktree (`.`). Desde esa raíz se verifica con `sha256sum -c Nexo.Math/pruebas/medicion-66b077bf/resultados-serie-cc-01/SHA256SUMS`. No se incluye configuración materializada con rutas personales. Las fuentes de producto, manifiestos e históricos originales no se modificaron.

Para comprobar las dos huellas de configuración sin mostrar sus contenidos ni rutas, compare los objetos JSON con `json.load` y calcule la segunda huella sobre `json.dumps(objeto, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()`. El resultado debe ser igualdad de objetos, SHA de entrada autorizada `a71c66b31eb1a2cb57a8f8226847b041a8f7fb3579a33bd6e60d6fe8df817b36` y SHA de serialización del lanzador `e7956fe6e9fe1c327b7d1398e331fccfa86afe0bcd5bd0123328db1268791dfd`.
