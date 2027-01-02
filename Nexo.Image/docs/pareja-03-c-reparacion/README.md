# Corrección C de Image 0.3 con Compression 0.2

Este expediente registra la reparación posterior al dictamen D · FAIL para C `7c7c908e1205d160f69fa81c9592359880dc6f7e`. El código corregido quedó publicado en `1961817daebfd4502bbe628ae51549f2cbb4783e`. Los resultados aquí corresponden a ese SHA y solo cubren los tres puntos señalados por D.

## Verificador físico y solo lectura

La entrada exacta es `../../codecs/pair_verify.py`. Desde la raíz de un checkout de C, la pareja se verifica con `python3 -B codecs/pair_verify.py --profile pair --root <pareja>/Nexo.Image`; para la extracción histórica de Image 0.3 con Compression 0.1 se usa `python3 -B codecs/pair_verify.py --profile historical --root <historica>/Nexo.Image`. `--root` designa la raíz del paquete Image, no `codecs`. La ruta efectiva es `Nexo.Image/codecs/pair_verify.py`, invocada desde `Nexo.Image/codecs`. A conservó sus verificadores históricos en `codecs/tests/gate.py` y `codecs/bench/build.py`; C mantiene esos puntos históricos y añade este verificador acotado junto a la raíz de `codecs`, como establece la receta A. No se movió ni sustituyó `gate.py`.

Cada una de las seis raíces comprueba el TOML esperado y el TOML del lock, y ejecuta físicamente `nexo lock --check` desde esa raíz antes de imprimir PASS. Los registros incluyen salida, retorno y SHA-256 de todos los locks antes y después. Los positivos del perfil `pair` y `historical` pasan tanto con Python normal como con `python3 -O -B`. Los negativos comprueban versión equivocada, carpeta Compression ausente y código Compression alterado conservando 0.2.0. En los seis casos el verificador rechaza el perfil con Python normal y `-O`, manteniendo byte por byte los seis locks.

La ruta de los resultados válidos y negativos aparece en `verifier-valid-runs.json` y `verifier-negative-runs.json`. En el primer registro solo se normalizó el argumento absoluto de `--root` a `<pareja>` o `<historica>`; la salida y los códigos se conservaron. Los negativos parten de la raíz temporal `<caso>/Nexo.Image`, misma ubicación funcional para la opción `--root`. Los errores físicos observados incluyen `NX-E1311`, `NX-E1321` y el fallo de huella para código modificado.

## Guardas y matriz nativa

`pair.n` mantiene los cinco casos públicos Q1, Q2 y B1–B3 en un solo módulo y ofrece `RunPairMatrix()` para un consumidor temporal. Los respaldos de éxito tienen 16 bytes de guarda a ambos lados. Las entradas de cada prefijo Q2/B3 también se vuelven a envolver con 16+16 bytes antes de la llamada. Las comprobaciones cubren bytes del destino completo y las guardas, y los rechazos comparan el respaldo completo.

El cliente nativo temporal incluye `native-main.n.in`, que importa el módulo `pair` y llama una vez a la matriz pública. `pair.n` no declara `Main()`, así que convive con `codecs/tests/external/main.n`, que sí conserva su consumidor habitual. `native-nexo.toml.in` es plantilla: se copia como `nexo.toml` solo bajo una raíz de prueba temporal y `<raiz>` se reemplaza por el árbol Image del grafo. El mismo archivo `pair.n` se copia para ambas configuraciones. Se ejecutó la matriz en ambos binarios; ambos salieron con código 0. Los cuatro `PT_LOAD`, sus encabezados, bytes, y el punto de entrada se cotejan en `native-matrix-elf.json`. La comparación es estructural para estos artefactos.

`matrix-runs.json` conserva los comandos y salidas de formato, las cinco pruebas de pareja, el `TestBlue` preexistente y el doctest activo. De las respuestas JSON se quitaron solo los campos automáticos `ms`, sin usar ni comparar tiempos. `native-commands.json` conserva los pasos de lock/check/build y la ejecución de ambos clientes nativos. `native-matrix-elf.json` conserva huellas ELF completas y SHA-256 por segmento cargable.

## Expediente C anterior y reproducción

El expediente anterior se conserva intacto en `../pareja-03-c` y pertenece al SHA `7c7c908e1205d160f69fa81c9592359880dc6f7e`. Para verificarlo en su árbol histórico, ejecutar desde un clon que contenga ese objeto:

```sh
tmp=$(mktemp -d)
git archive 7c7c908e1205d160f69fa81c9592359880dc6f7e Nexo.Image | tar -x -C "$tmp"
(cd "$tmp/Nexo.Image/docs/pareja-03-c" && sha256sum -c SHA256SUMS)
rm -rf "$tmp"
```

Esa suma verifica el expediente de C anterior como fue publicado. No representa las correcciones de D. Para ellas, esta carpeta `pareja-03-c-reparacion` es el suplemento vigente y reemplaza únicamente los resultados previos de los tres controles físicos, guardas y cliente ELF. Los motores, los resultados funcionales originales y los dictámenes D se mantienen como registro histórico.

Para reproducir nuevos controles se usa Nexo `bc58b9b20bae1bdea09893579591d61b54f5f867`, `NEXO_CACHE=no`, y `taskset -c 0,1` en pruebas funcionales y builds. Las extracciones y negativos deben ser copias temporales fuera del árbol publicado. Los archivos `.in` en este expediente son plantillas, no manifiestos activos. No se añadieron relojes ni campañas de rendimiento.
