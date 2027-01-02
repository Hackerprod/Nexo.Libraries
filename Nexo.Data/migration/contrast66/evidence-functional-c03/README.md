# Evidencia funcional C03: precisión, API y E/S

Este corte contiene controles funcionales, separados de cualquier serie de tiempos. C01 fija las identidades de compiladores y ejecutables; el contraste de transporte M está en [`../evidence-transport-c02/`](../evidence-transport-c02/). `integrity.json` enumera los 607 miembros del archivo con tamaño y SHA-256 y registra los hashes de los instrumentos. `verify_functional_c03.py` verifica el archivo sin extraerlo.

## Precisión

`precision-differential-v2` conserva cuatro ejecuciones de dos peticiones deterministas: una de 2.073 vectores compilados y otra de los 2.069 cuerpos cortos interpretados. Las peticiones se vuelven a generar desde `tests/differential.py` con semilla `6400000` y `--count 1000`; no se guardaron como archivos, pero el manifest conserva bytes y SHA-256 para ambas formas. El manifest fija tamaño/SHA-256 de cada petición y la huella de las dos fuentes. Los resultados son 2.073 vectores compilados y 2.069 cuerpos cortos interpretados por cada lado, sin diferencias ni stderr. Receta:

```sh
python3 -B Nexo.Data/migration/contrast66/run_precision_vectors.py \
  --vectors Nexo.Data/tests/differential.py \
  --base-binary "$BASE_DIALECT_INTACT" --pin-binary "$PIN_DIALECT_INTACT" \
  --base-nexo "$BASE_NEXO" --pin-nexo "$PIN_NEXO" \
  --seed 6400000 --count 1000 --output "$AGENT_TMP/precision-v2"
```

`precision-legacy-aux-v2` recupera el corpus de `fb39b453feb8851b25e12489e96e5413fc1da5ba:Nexo.Data/migration/vectors.py`: alfabeto exhaustivo (55.987), léxico (29.952), conversiones (36.350) y enteros I64 (5.100), por binario base y pin. Conserva literalmente las 16 peticiones `.input` y salidas `.stdout`/`.stderr`. Los cuatro oráculos completos (`legacy-oracles/*.oracle`) se congelan por separado. Para regenerar fuente, entradas y oráculos:

```sh
git show fb39b453feb8851b25e12489e96e5413fc1da5ba:Nexo.Data/migration/vectors.py \
  > "$AGENT_TMP/vectors_fb39.py"
python3 -B Nexo.Data/migration/contrast66/run_legacy_precision_corpus.py \
  --vectors "$AGENT_TMP/vectors_fb39.py" --worktree "$DATA_WORKTREE/Nexo.Data" \
  --client "$DATA_COPY/Nexo.Data/migration/contrast66/evidence-functional-c03/client" \
  --base-nexo "$BASE_NEXO" --pin-nexo "$PIN_NEXO" \
  --base-dialect "$DATA_COPY/Nexo.Data/migration/contrast66/evidence-functional-c03/client/base-dialect" \
  --pin-dialect "$DATA_COPY/Nexo.Data/migration/contrast66/evidence-functional-c03/client/pin-dialect" \
  --evidence "$AGENT_TMP/precision-legacy-v2"
```

El cliente auxiliar portable está en `client/`: `main.n`, `nexo.toml` y `nexo.lock`. `client-build.json` enlaza sus hashes usados, hashes de las copias portables, identidad de la dependencia Data y hashes de los ejecutables resultantes. Los builds auxiliares se reproducen en la misma carpeta con `NEXO_CACHE=no`, `"$BASE_NEXO" build --no-hot -o base-dialect` y `"$PIN_NEXO" build --no-hot -o pin-dialect`. Son binarios distintos de `$BASE_DIALECT_INTACT` y `$PIN_DIALECT_INTACT`, que se construyeron directamente desde `tests/dialect.n` para los vectores diferenciales. Se validó en una extracción independiente con esta jerarquía, sin escribir en el producto vivo: `COPY/Nexo.Data/migration/contrast66/evidence-functional-c03/client/`, donde `COPY/Nexo.Data` es una copia del producto y `client/` es la carpeta del paquete extraído. Allí se ejecutaron `"$BASE_NEXO" lock --check`, `"$PIN_NEXO" lock --check`, `"$BASE_NEXO" build --no-hot -o base-portable-check` y `"$PIN_NEXO" build --no-hot -o pin-portable-check`; los cuatro dieron estado 0 y el lock quedó idéntico. El manifest de esos cuatro controles está en `portable-check-v2.json`. El helper `dialect_source` del mismo commit histórico mantiene la comprobación del detalle de error y restablece límites por defecto antes de releer la forma canónica. La copia portátil fija el campo de ruta de dependencia como `../../../..`, relativo a `client/` dentro de esta evidencia; este valor canónico resuelve a la raíz de Data en la extracción temporal exacta del protocolo. `portable-check-v1.json` conserva el primer rechazo por la barra final de `../../../../`; `portable-check-v2.json` conserva el check y build corregidos. El producto permanece intacto.

`precision-legacy-intact-v1` conserva separadamente el fallo de la sonda sin adaptar: en el caso 4.135, el campo de entrada tiene límite 3 y contiene el **BOM de tres bytes**; su forma canónica entre comillas mide cinco bytes y no cabe al releer con el mismo límite. `precision-first-assert` conserva la entrada, oráculo, stdout, stderr y estados de base, pin propio y pin `--cc gcc`; los tres dan estado 101 y el mismo diagnóstico del cliente. Es un límite del test auxiliar, no un fallo de Nexo. `precision-differential-v1`, el intento inicial con M-originales mal asignados como dialectos y el smoke de 77 casos quedan en secciones v1 separadas. No se usan para dictaminar equivalencia.

## API y E/S

`contracts/manifest.json` registra `doc --json`, `check --trust --json` y `check --costs --json` para ambos compiladores con estados, stdout/stderr completos y hashes de ejecutables antes y después.

`io-base-v2`, `io-pin-v2` e `io-pin-cc-gcc` conservan un control limpio y cinco inyecciones. Cada traza confirma syscall, ordinal, descriptor del destino y marca `INJECTED`. El control escribe 65.536 y 24 bytes y cierra ambos descriptores con éxito. `write1-enospc-close-eio` mantiene como primer error ENOSPC y salida vacía; `write2-eio` conserva el prefijo exacto de 65.536 bytes; `close2-eio` deja 65.560 bytes completos. El cierre final y el cierre simultáneo con el segundo write están separados. Estado y huella de salida coinciden entre pin propio y `--cc gcc`; sus stdout JSON incluyen `ns`, así que se preservan completos y se contrastan por estado/campos funcionales/salida.

`io-*-v1` conserva la primera etiqueta, que marcaba incorrectamente `control_complete=true` en casos inyectados. C04 la corrige a `null` y limita `true` al control limpio. El pin `--cc gcc` se repitió con C04.

## Verificación

```sh
python3 -B Nexo.Data/migration/contrast66/verify_functional_c03.py \
  --evidence Nexo.Data/migration/contrast66/evidence-functional-c03
```

Los controles textuales sustituyen prefijos privados por variables; los flujos `.input` conservados son byte por byte. Los insumos generados se reconstruyen desde las fuentes y semillas declaradas, y su identidad se coteja con el manifest.
