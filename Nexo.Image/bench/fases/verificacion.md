# Verificar registros y contrastar dos ejecuciones

Para comprobar la [serie de C](results/) desde `Nexo.Image/` basta Python 3.12.14 con su biblioteca estándar y las fuentes del repositorio. Estas órdenes no ejecutan el banco.

```sh
python -B bench/fases/test_analysis.py
python -B bench/fases/verify.py
(cd bench/fases/results && sha256sum --check SHA256SUMS)
```

Después de la [ejecución independiente](ejecucion.md), con la misma variable `work`, se generan las tablas locales y se contrastan ambas series. La primera serie de la última orden es la de C.

```sh
python -B bench/fases/verify.py "$work/serie" --generar --bin "$work/bin"
python -B bench/fases/verify.py "$work/serie"
python -B bench/fases/verify.py --comparar "$work/serie" > "$work/contrastes.csv"
```

[verify.py](verify.py) valida los registros completos antes de calcular las tablas con [analysis.py](analysis.py). Comprueba los plazos, la secuencia de procesos, los argumentos, señales, relojes, tiempos internos, contadores, acumulados, capacidades, categorías y huellas. Las de los volcados se cotejan con las de la matriz. La comprobación byte a byte contra NumPy se realiza durante la ronda 0. Los archivos binarios de imagen son temporales. `--bin` coteja además los ejecutables de la primera serie y el C emitido con los archivos de esa compilación. Sus huellas pueden cambiar con la ruta de compilación.

El verificador regenera los resultados en memoria y exige coincidencia byte a byte. `--generar` escribe únicamente los derivados ausentes. La huella del archivo de sumas publicado queda fijada en el verificador. La comparación rechaza registros con señales idénticas en un mismo puesto. La independencia de las ejecuciones también requiere que cada operador haga su propia compilación y medición.

| Archivo | Contenido |
|---|---|
| [manifest.csv](results/manifest.csv) | Orden de las 252 filas `ronda,j,f,t,d,a,motor,ciclos`, sin cabecera. |
| [environment.json](results/environment.json) | Plataforma, afinidades, límites, concurrencia, versiones, opciones y huellas del instrumental, fuentes y ejecutables. |
| [status.json](results/status.json) | Estado, inicio UTC, límites, extremos del reloj monotónico y huellas, incluida la de los registros sin comprimir. |
| [records.jsonl.gz](results/records.jsonl.gz) | Una línea por hijo, en orden desde el índice 0. Incluye carga, PID, afinidad e hilos en A, señales, lecturas, salida, valores esperados y observados. |
| [samples.csv](results/samples.csv) | Una fila por proceso. Conserva descartes, relojes por tramo, intervalo interno, resolución, CPU por operación y memoria absoluta y diferencial. |
| [statistics.csv](results/statistics.csv) | 35 métricas por motor, trabajo y escala. `x1…x6` siguen el orden de `rounds`. Cuartiles inclusivos, mediana, MAD absoluta y, en CPU con mediana positiva, porcentaje de MAD. |
| [routes.csv](results/routes.csv) | 36 combinaciones de trabajo, motor y escala. Medianas, factor de crecimiento, incertidumbre y margen de RAM. L es biblioteca y C, control. |
| [pairs.csv](results/pairs.csv) | 54 filas para nueve pares L, tres métricas y dos escalas. `d1…d6` restan a Nexo la otra biblioteca dentro de cada bloque. Se conserva el signo bruto y el recuento aplicado el margen. |
| [totals.json](results/totals.json) | Duraciones, tamaños, procesos, lecturas, operaciones y avisos. |
| [SHA256SUMS](results/SHA256SUMS) | Huellas de los nueve archivos anteriores. |

En los relojes, `cpu_XY_ns` y `wall_XY_ns` significan llegada de Y menos salida de X. El tiempo exterior se toma con reloj monotónico. En la memoria, `XY_KiB` es `Anonymous` en X menos el mismo contador en Y. Los cambios se calculan antes de resumir. Por ello una mediana de cambios puede diferir de la resta de medianas absolutas.

Las decisiones se toman con enteros y fracciones exactas. Los CSV usan punto decimal. Los porcentajes y cocientes no diádicos se redondean a nueve decimales. Un campo de aviso vacío indica que se superaron los controles. En memoria, `base` incluye los dos extremos del margen. En los pares, `below`, `inside` y `above` cuentan respectivamente diferencias menores que el margen negativo, dentro del intervalo cerrado y mayores que el margen positivo. `valid` exige que las dos rutas pasen los controles en esa métrica y escala.

El CSV de `--comparar` contiene 27 filas. Cada una informa el signo admisible en las escalas n y 2n de cada ejecución. Para `reproduced` se exige el mismo signo fuera del margen en al menos cinco de seis pares en **cada una de las cuatro combinaciones** y controles válidos en todas ellas. Los resultados restantes son inconcluyentes. [test_analysis.py](test_analysis.py) cubre los límites de los controles, inversión de signos, ceros, valores negativos, registros alterados, recomputación y rechazo de duplicados.
