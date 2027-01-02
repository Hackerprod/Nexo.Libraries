# Contraste diagnóstico de compiladores para Math

## Repetición cero

Se compilaron los mismos `main.n` y `qr.n` con el compilador 66 de Nexo, usando el backend C con `--cc gcc`. El banco de repetición cero ejecutó los 23 casos con las mismas entradas, argumentos, controles de salida y códigos que el 66 propio. Las 23 salidas de cada par coincidieron byte por byte y todos los códigos fueron 0. Las salidas del 66 propio también coinciden con las huellas de oráculo congeladas en la configuración de C.

El argumento de repeticiones cero activa el modo oráculo. `main.n` y `qr.n` ejecutan dos repeticiones de la operación y exportan componentes numéricos para validación. Este modo valida operación, datos y resultados, pero **no reproduce el modo de reloj de la serie**, que calibra y alterna lotes más largos y suma resultados.

El índice `indice-salidas-rep0.csv` enumera los 46 registros de stdout/stderr con bytes, SHA-256, código y token final por programa y caso. Los stdout y stderr íntegros y el contraste están conservados en el temporal de trabajo. El tar.zst `medicion-C2-gcc-outputs.tar.zst` tiene SHA-256 `07fe243fd5d72e0edf697bf57704596889876fe9371a914676bbc44974901cac`. La configuración coincide con la de C por SHA `1701a9e4b5769c0a8098f17c5bcbd6ba3daf71409bceff0841fd45651fbeb035`. Los ejecutables, datos, fuentes y sumas están identificados en `identidades.json`.

## Conteo Callgrind

Callgrind ejecutó una repetición de cada uno de los mismos 23 casos con 66 propio y 66 GCC, sobre la misma entrada. Los 23 pares tuvieron el mismo token de control y código de salida 0. Se conservó el archivo de perfil, stdout y stderr de ambos binarios por caso. Se eligió `Ir` como evento de instrucciones de Callgrind. Los conteos cubren el proceso entero, incluida lectura, inicialización y salida. No son conteos exclusivos del núcleo de operación ni sustituyen tiempo ni RSS. No se calculó ni se usó ninguna métrica de tiempo.

`indice-callgrind.csv` enumera ambos `Ir` y su razón descriptiva. La cápsula pública `callgrind-capsule.tar.zst` conserva los 46 perfiles completos con rutas normalizadas y los stdout tokenizados y stderr con las rutas sustituidas. El tar íntegro privado conserva también los originales sin normalizar. Las razones solo indican diferencias de instrucciones totales en este modo de diagnóstico. No establecen regresión ni explican por sí mismas la diferencia cronometrada. En particular M4-MM registró 89.455.190 instrucciones para 66 propio y 35.327.461 para GCC. IA registró 18.185.134 y 8.346.098. QR-96 registró 154.614.871 y 90.469.814. El resultado de M4-MM tiene control igual. IA y QR-96 también conservaron sus controles iguales. Los casos restantes aparecen en el CSV.

El archivo completo de Callgrind y salidas tiene SHA-256 `ad06e840e19dbc1e673608db8e0598caa47e5200397000c443967696d6c59701` y está comprimido como `callgrind-C2-compilers-rep1-all.tar.zst` en el temporal de trabajo. El análisis usó Valgrind 3.24.0 y el directorio de símbolos indicado por coordinación. La autorización posterior de cualquier medida de tiempo sigue siendo necesaria.


## Mínimo autónomo de escala

Para separar el conteo del paquete y de la biblioteca se usó `minimo_nexo.n`, un programa Nexo sin dependencias de Math que suma `F64(i) * 0.25 + 1.125` en un bucle de longitud dinámica y publica los bits del resultado. Se compilaron el mismo archivo con backend propio y `--cc gcc`. Las dos entradas fueron N=8192 y N=16384. Cada pareja se instrumentó dos veces con Callgrind. Ambas réplicas de cada configuración dieron el mismo `Ir` y los mismos bits de salida.

|N|Ir propio|Ir GCC|cociente Ir propio/GCC|control propio y GCC|
|---:|---:|---:|---:|---|
|8192|287539|225025|1.278|4710769608276049920|
|16384|361267|290568|1.243|4719774608507535360|

Este mínimo sí elimina las llamadas y estructuras del paquete Math. Aún incluye el proceso, runtime y salida del programa y solo cuenta instrucciones. El resultado muestra una diferencia reproducible de instrucciones en este bucle. No estima ni declara una diferencia de tiempo de pared. Se preservan los ocho perfiles y sus stdout/stderr normalizados en `minimo-callgrind-capsule.tar.zst`. La fuente y huellas están en `minimo_nexo.n` e `identidades.json`.

El contraste de repetición uno de Callgrind tampoco equivale a la serie cronometrada, que calibra distintas cantidades de repeticiones y alterna grupos de ejecuciones. La igualdad de control comprueba resultados numéricos en ese modo. No sustituye la repetición íntegra de C2, no resuelve su interrupción ni autoriza una medición con `--cc gcc`.

## Receta de la comparación de salidas a repetición cero

```sh
nexo build "$PKG/benchmarks/nexo/main.n" --no-hot --cc gcc -o "$OUT/bench66-gcc"
nexo build "$PKG/benchmarks/nexo/qr.n" --no-hot --cc gcc -o "$OUT/qr66-gcc"
python3 -B diagnostico_compiladores.py --config "$CONFIG" \
  --gcc-main "$OUT/bench66-gcc" --gcc-qr "$OUT/qr66-gcc" --out "$ZERO_OUT"
```

El archivo `contraste.json` reporta 23 pares, cero diferencias de salida y cero diferencias de código. `indice-salidas-rep0.csv` enlaza los tokens numéricos y SHA de cada archivo. El proceso de comparación no usa `wait4` ni conserva estadísticas temporales.

## Receta

Compilar en directorios temporales nuevos desde los dos archivos de benchmark del commit de Math, con el Nexo 66 fijado. Luego usar repetición cero para controles.

```sh
nexo build "$PKG/benchmarks/nexo/main.n" --no-hot --cc gcc -o "$OUT/bench66-gcc"
nexo build "$PKG/benchmarks/nexo/qr.n" --no-hot --cc gcc -o "$OUT/qr66-gcc"
python3 -B diagnostico_compiladores.py --config "$CONFIG" \
  --gcc-main "$OUT/bench66-gcc" --gcc-qr "$OUT/qr66-gcc" --out "$ZERO_OUT"
```

Para reproducir Callgrind, activar el entorno privado de herramientas siguiendo su README, establecer `VALGRIND_LIB` y `PATH`, y ejecutar la herramienta versionada aquí.

```sh
python3 -B callgrind_compilers.py --config "$CONFIG" \
  --gcc-main "$OUT/bench66-gcc" --gcc-qr "$OUT/qr66-gcc" \
  --symbols "$SYMBOLS" --out "$CALLGRIND_OUT"
```

Ambas herramientas rechazan sobrescribir sus directorios de salida. Las salidas contienen rutas locales de ejecución, así que el archivo comprimido se conserva en el temporal privado. Este informe y los índices no incluyen esas rutas.
