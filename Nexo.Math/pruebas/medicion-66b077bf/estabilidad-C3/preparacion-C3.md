# Preparación C3 para el piloto de estabilidad

La preparación aplica la propuesta A3 `a56c2044da09da105fc7184dcbf0a5005f00c90f`, ratificada por B-PASS `aae21ebc8985249dee569828bf4acb09c52035b7`. Los instrumentos de partida son `serie.py` blob `6aafdc146129657af16d8d79738072121eccc169` y `wait4.c` blob `ec26907d91f012eb85df52f343536d3fa1d4eb11` de C1 `6113ee8afe17e797563d935733c6368857f1b066`.

## Resultado de preparación

- La configuración C original conserva SHA-256 `1701a9e4b5769c0a8098f17c5bcbd6ba3daf71409bceff0841fd45651fbeb035`. El `wait4-66` original del preflight conserva SHA-256 `a9145918e9535879aec4b64313b4c2bed1a4f0892d213e3217d25a9552c05986`. Ambos se mantienen como copias de solo lectura fuera del árbol del paquete.
- El preflight de identidades no cronometrado verificó la huella de config y wait4, los ocho ELF declarados, las 23 entradas y los tres casos QR. No invocó los programas de banco ni leyó muestras ni resultados temporales.
- El piloto proyecta los cuatro nombres aprobados desde la configuración original completa de 23 casos. Mantiene 12 grupos, 600 muestras útiles, 64 calentamientos, 32 calibraciones mínimas y hasta 128 calibraciones. Su máximo es cuatro intentos completos conjuntos por grupo.
- El calendario sintético verificó la ruta positiva completa y el conteo 600/64/32, una calibración que pasa en el cuarto intento y otra agotada tras cuatro intentos sin útiles. También cubrió borde de 500 ms ±1 ns, lotes pares y límite común, MAD de 5 % y apenas superior, útil de 100 ms ±1 ns, errores y truncado de salida, control diferente, retorno 143 ambiguo según wait4, identidad ausente/corrupta y cambio de cuota entre bloques.
- Se ejecutaron 19 pruebas sintéticas en Python 3.12.14 normal y las mismas 19 con `-O`, en CPU 1. Ambas ejecuciones pasaron. Una primera versión de pruebas falló tres aserciones de expectativas de conteo/base64; sus salidas se conservaron. Se corrigieron y luego pasaron la revisión normal y la optimizada.
- La sintaxis se comprobó con `ast.parse`, sin compilar ni lanzar el piloto real. La verificación de espacio en blanco no encontró errores. No se lanzaron ELF de bancos, compilaciones, simulaciones con programas reales ni mediciones.

## Instrumentos congelables

Los archivos de este directorio quedan congelados para revisión y publicación antes de cualquier piloto. `serie_estabilidad.py` SHA-256 `be0af88ca794d9b0f11587861d823d6b2a5087e70daa580e0482e160528de041`; `test_serie_estabilidad.py` SHA-256 `60e75faea79fe0afcde7803780fe432d0ff194ac33cc3070ca59287befb94c67`; `wait4.c.original` SHA-256 `d04eda6d1c0004a76d682f8381dcb5418af9a84f61743ede20a721e19227adc7`.

`serie_estabilidad.py` rechaza config cuyo hash, forma de 23 casos, QR o mapa de ocho programas no coincida. El piloto selecciona los cuatro nombres por identidad y orden. Antes de la ejecución real se comprueban ELF, entradas y wait4. La afinidad inicial debe ser exactamente la CPU solicitada y se anclan afinidad y `cpu.max`. Cualquier cambio respecto de esa ancla se registra como fallo incluso cuando permanece estable en el siguiente bloque. Se vuelve a validar la identidad completa al cierre.

El medidor exige una sola línea completa en stdout con dos enteros ASCII y una única línea completa de wait4 en stderr con el formato original `rss_kib=... user_us=... system_us=...`. Los bytes íntegros quedan recuperables en base64 aunque sean inválidos. Se conserva el retorno de wait4 literalmente; los códigos de 128 o superiores se marcan ambiguos porque el envoltorio usa `128 + señal` y una salida ordinaria puede coincidir. No se atribuye una señal concreta sin estado de terminación separado.

Los resúmenes de piloto calculan MAD por participante y estratos de posición/orden. Las parejas compilador guardan referencias de filas, orden y posiciones; el piloto no produce cocientes ni diferencias comparativas de rendimiento. Un grupo solo queda estable con el total y las filas de cada participante presentes, MAD/mediana ≤5 % y ninguna fila menor de 100 ms. No se acepta un resultado con fallo, filas ausentes o evidencia incompleta.

## Reproducción de los ensayos sintéticos

Con `D` apuntando a este directorio y `T` a un temporal coordinado vacío, desde un shell ubicado en `D`, estos comandos solo crean fixtures sintéticos bajo `T`:

```sh
cd "$D"
NEXO_TEST_TMP="$T" taskset -c 1 python3 -B -m unittest -v test_serie_estabilidad
NEXO_TEST_TMP="$T" taskset -c 1 python3 -B -O -m unittest -v test_serie_estabilidad
```

Las salidas íntegras de primer ensayo, corrección y modo optimizado se conservaron en el temporal coordinado de C3 con SHA-256 registrados en su manifiesto de trabajo. El preflight de identidades también se conserva allí. Las salidas sintéticas y el JSON de preflight saneado están en `evidencia-sintetica/` con sus huellas en `evidencia-sintetica/SHA256SUMS`. Los registros originales de todos los intentos, incluidos los tres primeros fallos de aserción, permanecen en el temporal coordinado. Los ensayos sintéticos no autorizan ni sustituyen la aprobación separada para el piloto real.

## Ejecución real pendiente, parametrizada

Tras publicar el corte y recibir autorización explícita, se preparan primero las variables y el directorio de trabajo. El control y la salida son nombres únicos bajo `T` y se mantienen separados. La invocación sigue el protocolo vigente de C1/C2:

```sh
export LC_ALL=C NEXO_CACHE=no OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
unset NEXO_PROPIO NEXO_UNIT
cd "$D"
"$R/coordinacion/66/ventana.sh" "$T/control-estabilidad-C3-01" taskset -c 2,3 python3 -B serie_estabilidad.py --config "$T/configuracion-C2.json" --wait4 "$T/wait4-66" --out "$T/piloto-C3-01" --cpu 2
```

No se ha ejecutado este comando.

## Paso pendiente

La preparación está lista para revisión y publicación. El piloto real sigue pendiente de publicación de este corte, autorización explícita y ventana de CPU. No hay conclusiones de estabilidad de los participantes ni resultados de rendimiento.
