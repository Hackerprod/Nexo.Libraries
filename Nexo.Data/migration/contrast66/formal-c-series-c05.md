# C05: serie formal C y auditor versionado

Este corte documenta la única serie formal C autorizada con `Data-C-546862c-20270102-01`. Terminó con estado 0 y salida `PASS: 33 paired cells recorded`. La serie contiene 33 celdas: 17 CSV (C1=3, C2=6, C2one=2, C3=3, C4=3) y 16 M (8 original y 8 integrated). Cada celda conserva dos calentamientos, seis parejas equilibradas AB/BA, dos controles (A y B) antes y dos después: 396 muestras útiles, 66 calentamientos y 132 controles, 594 procesos en total. No hubo reinicio ni segunda ejecución.

El manifest de la captura tiene SHA-256 `590e554e97698bfc9eab81daecce9db9c84b6f51726381292182a212cbeeccb8`. El medidor usado fue `Nexo-actual/compilador/medidas/velocidad/transacciones/medir.py`, SHA-256 `354253c57c7c02b2af91e21bd31b72f62916d765e61223e68795136d89aad407`, correspondiente a la revisión certificada `4badaa41d921902731fe644de9a8f8d27aefe680`. Se fijó afinidad 0–3, timeout de 300 s para cada invocación de producto, locale C.UTF-8, caché Nexo desactivada y variables `NEXO_CC`, `NEXO_PROPIO` y `NEXO_UNIT` desactivadas. No se usó traza ni instrumentación. Los SHA de compilador y generadores son los de C01, enlazados mediante `evidence-binaries-c01.json`; esta serie usó el generador propio en ambos lados. Cualquier diagnóstico con `--cc gcc` será otra serie y no reemplazará estas cifras.

El auditor `verify_measurement_series_c04fixed.py` valida el esquema real `program=original|integrated` para M y traduce de forma explícita los nombres del plan `M-original|M-integrated`. Exige las 33 claves únicas en su orden exacto, coteja en ese mismo orden el plan con el runner, fija identidades C01, entradas C01, muestras, capturas de controles, límites RSS, oráculos y compresión. Se comprobó sobre la serie real en Python normal, `-O` y `-OO`. Los preflights sintéticos aceptaron las matrices positivas C y D y rechazaron 38 mutaciones en los tres modos; el adversarial sobre evidencia real rechazó ocho manipulaciones en los tres modos, incluidas reordenación, duplicación, nombre M inválido, daño o falta de captura y desajuste de oráculo.

Este auditor admite solo la autorización real C indicada arriba, más el fixture sintético nombrado expresamente por el preflight. No valida D real. Sol debe usar un auditor D diferenciado con la autorización, inventario ELF y huellas de D correspondientes. No se declara aprobada ninguna migración D.

## Verificación

El paquete publicado se debe extraer en una carpeta nueva. Pasar como `--inputs` la raíz de los datos originales inmutables reconstruidos o conservados según `evidence-inputs-c01/README.md`; no se incluyen copias grandes del corpus en este paquete. Las referencias de plan y binarios C01 están junto al auditor. El verificador no necesita ejecutables Nexo: comprueba las identidades registradas y las salidas conservadas.

```sh
python3 verify_measurement_series_c04fixed.py \
  --inputs "$DATA_INPUTS" \
  --evidence "$C_EVIDENCE" \
  --input-reference evidence-inputs-c01/inputs-before.json \
  --binary-reference evidence-binaries-c01.json \
  --plan-source measurement_plan.py
```

Para defensa de byte a byte, el auditor recorre las salidas completas capturadas y los testigos gzip C; para M por tubería conserva el resumen del medidor, y enlaza las verificaciones de bytes completas de C02 (`evidence-transport-c02/README.md`). Las salidas y estados de todos los controles se conservan en la evidencia empaquetada.

## Diagnóstico posterior 66 propio / 66 `--cc gcc`

No ejecutado ni autorizado en este corte. En una ventana separada, comparar solo el backend del compilador fijado de 66 y mantener igual árbol, cwd, argumentos, locale, entradas, opciones y recursos. Crear binarios nuevos identificados por SHA, nunca sustituir los binarios de C01. CSV va primero; incluir solo celdas que crucen la unidad en C o sean necesarias como controles cercanos, con seis parejas balanceadas AB/BA por lado, calentamientos y controles iguales. Luego M, manteniendo `original` e `integrated`, pipe y PTY separados. Guardar comandos, stdout, stderr y estados originales, y resumir por compilador y celda con mínimo, máximo, mediana y MAD; informar por separado tiempo de carga/respuesta, operación, wall y RSS. Cero/no resuelto se conserva y se excluye de cocientes según el plan. No atribuir a #102 toda diferencia de Data. El resultado de C con generador propio permanece como contraste principal.

Las métricas por celda permanecen en `series/manifest.json` y en cada `series/<cell>/series.json`, con valores absolutos, parejas y resúmenes del propio medidor. La verificación conserva las cifras primarias tal como se registraron; no sustituye las muestras con medianas de una ejecución de diagnóstico.

## Receta de empaquetado

Tras liberar la ventana funcional, ejecutar el empaquetador una vez con salida nueva. El destino se niega a sobrescribir. Los datos originales se pasan como parámetro al auditor y no se copian al paquete.

```sh
python3 package_formal_c_series_c05.py \
  --series "$FORMAL_C_SERIES" \
  --inputs "$DATA_INPUTS" \
  --preflight-synthetic-results "$SYNTHETIC_PREFLIGHT/results.json" \
  --preflight-real-results "$REAL_PREFLIGHT/results.json" \
  --output evidence-formal-c05
```

El empaquetador crea un `.tar.zst` reproducible con miembros ordenados, metadatos normalizados, captura completa, referencias C01/C02 y herramientas; no crea una copia de trabajo del árbol de 132 MiB. Conserva fuera del archivo el manifest, una tabla humana de las 33 celdas, parámetros de ejecución, resultados de preflight saneados e `integrity.json` con tamaño y SHA-256. Comprueba la extracción en un directorio temporal vacío y vuelve a ejecutar el auditor contra los datos pasados por parámetro. Los archivos fuente de entrada y los ELF no se duplican; `evidence-inputs-c01/README.md` define cómo proporcionar el corpus y `evidence-binaries-c01.json` acredita los ejecutables usados.
