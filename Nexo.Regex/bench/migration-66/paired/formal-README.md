# Preparación y tramos de la campaña formal

La campaña formal compara el árbol de fuentes `062e14463a1a2f614f000d8031d3a6fb7f1a790c`, compilador base `b87b8031c08f1e1afec119aa438cf64d5ae7d989` y compilador candidato `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`. El calendario tiene exactamente 96 series de tiempo seguidas por 96 series RSS. El piloto es independiente y no aporta pares a la campaña.

## Rutas y pines

Define estas variables con rutas de tu entorno:

- `R`: checkout local de **Nexo.Libraries**, con el directorio `Nexo.Regex/bench/migration-66/paired` disponible.
- `T`: temporal nuevo y protegido para la extracción, artefactos y salida de campaña.
- `BASE_REF`, `PIN_REF`: checkouts locales de las fuentes de los compiladores base y candidato, cuando estén disponibles. No se consultan ramas remotas ni se reconstruyen los compiladores.
- `BASE_CC`, `PIN_CC`: rutas de los ejecutables exactos de esos dos compiladores.

Comprueba los refs si tienes los checkouts y verifica los binarios con las huellas aprobadas:

```bash
test "$(git -C "$BASE_REF" rev-parse HEAD)" = b87b8031c08f1e1afec119aa438cf64d5ae7d989
test "$(git -C "$PIN_REF" rev-parse HEAD)" = 66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024
test "$(sha256sum "$BASE_CC" | cut -d' ' -f1)" = 87f8b50026e370da41108a7a4265f82686685b05f261f0960e5e201db4515d68
test "$(sha256sum "$PIN_CC" | cut -d' ' -f1)" = 7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7
gcc --version | head -1
```

`BASE_REF` y `PIN_REF` sirven para confirmar procedencia de los ejecutables. El usuario debe proporcionar `BASE_CC` y `PIN_CC` ya fijados; esta receta no ejecuta `git fetch` ni reconstruye los compiladores. Los generadores efectivos son los defaults registrados: base C con GCC y candidato propio. En las seis compilaciones de workers, `NEXO_CACHE=no`; `NEXO_PROPIO`, `NEXO_UNIT` y `NEXO_CC` quedan unset. No fuerces `--cc gcc` en la compilación candidato.

## Extraer las fuentes y copiar los manifiestos

Desde el checkout de Nexo.Libraries, extrae el árbol de producto fijado sin cambiar de rama. Los cuatro JSON versionados mantienen la fuente, rutas de generador, identidades de binarios y calendario aprobado.

```bash
P="$R/Nexo.Regex/bench/migration-66/paired"
SRC="$T/clean-source-062e/Nexo.Regex"
B="$T/clean-build-062e"
E="$B/evidence"
mkdir -p "$T/clean-source-062e" "$E"
git -C "$R" archive abfc86cf20937765b556d5c750f87aaba596b0fd Nexo.Regex | tar -x -C "$T/clean-source-062e"
cp "$P/source-manifest-062e.json" "$E/source-manifest.json"
cp "$P/generator-routes-062e.json" "$E/generator-routes.json"
cp "$P/binary-identities-062e.json" "$E/binary-identities-062e.json"
cp "$P/calendar-062e.json" "$E/calendar-062e.json"
```

Antes de generar datos, comprueba que las 81 fuentes extraídas concuerdan con `source-manifest.json`. El calendario del paquete fija 215 operaciones funcionales: 197 Nexo y 18 solo PCRE; la selección de tiempo usa las 66 operaciones aprobadas, 28 primitivas y dos casos grandes de LangArena.

## Generar entradas y construir los workers

Usa el calendario versionado como oráculo y genera una copia nueva de sus datos a partir de la extracción limpia. `schedule.py` recorre `cases.py` y `primitives.py`, escribe `schedule-inputs.json` y el calendario completo. `cmp` confirma que la lista y orden coinciden byte por byte con `calendar-062e.json`.

```bash
python3 "$P/schedule.py" "$SRC" "$E/schedule.json"
cmp "$E/calendar-062e.json" "$E/schedule.json"
```

Construye el helper RSS con GCC y seis workers desde los mismos bytes de fuente. El par de cada fila usa el compilador y el default indicados en la tabla; el entorno se limpia antes de cada build.

| Archivo | Compilador | Fuente |
| --- | --- | --- |
| `base-operations` | `$BASE_CC`, `base-default` | `bench/operations.n` |
| `base-primitives` | `$BASE_CC`, `base-default` | `bench/primitives.n` |
| `base-langarena` | `$BASE_CC`, `base-default` | `bench/main.n` |
| `candidate-operations` | `$PIN_CC`, `own-default` | `bench/operations.n` |
| `candidate-primitives` | `$PIN_CC`, `own-default` | `bench/primitives.n` |
| `candidate-langarena` | `$PIN_CC`, `own-default` | `bench/main.n` |

```bash
mkdir -p "$B"
gcc -O2 "$SRC/bench/measure.c" -o "$B/measure"
build_worker() {
  out=$1 compiler=$2 source=$3
  (cd "$SRC" && env -u NEXO_PROPIO -u NEXO_UNIT -u NEXO_CC NEXO_CACHE=no \
    "$compiler" build --no-hot "$source" -o "$B/$out")
}
build_worker base-operations "$BASE_CC" bench/operations.n
build_worker base-primitives "$BASE_CC" bench/primitives.n
build_worker base-langarena "$BASE_CC" bench/main.n
build_worker candidate-operations "$PIN_CC" bench/operations.n
build_worker candidate-primitives "$PIN_CC" bench/primitives.n
build_worker candidate-langarena "$PIN_CC" bench/main.n
```

Comprueba los seis SHA contra `binaries_sha256` de `binary-identities-062e.json`, y conserva la versión de GCC y la ruta efectiva de cada compilador en los registros de identidad. La medición usa el helper `measure` compilado con GCC y su `wait4` de Linux; los procesos medidos siguen siendo los seis workers fijados.

## Crear una identidad formal nueva

Genera identidad una vez que estén disponibles CPU 2, todas las entradas y los artefactos verificados. La ejecución del generador de identidad no abre un reloj. Usa los manifests del paso anterior, no los de la identidad del piloto.

```bash
I="$T/formal-identity-20270102-a.json"
export R T P SRC B E I BASE_CC PIN_CC
taskset -c 2 bash -c '
  export NEXO_CACHE=no
  unset NEXO_PROPIO NEXO_UNIT NEXO_CC
  python3 "$P/identity.py" \
    --source-manifest "$E/source-manifest.json" --schedule "$E/schedule.json" \
    --data-manifest "$E/schedule-inputs.json" --routes-manifest "$E/generator-routes.json" --output "$I" \
    --binary base_ops="$B/base-operations" --binary candidate_ops="$B/candidate-operations" \
    --binary base_primitives="$B/base-primitives" --binary candidate_primitives="$B/candidate-primitives" \
    --binary base_langarena="$B/base-langarena" --binary candidate_langarena="$B/candidate-langarena" \
    --binary compiler_base="$BASE_CC" --binary compiler_candidate="$PIN_CC" \
    --tool worker="$P/worker.py" --tool collect="$P/collect.py" --tool schedule="$P/schedule.py" \
    --tool journal="$P/journal.py" --tool recover="$P/recover.py" --tool verify="$P/verify_records.py" \
    --tool campaign="$P/campaign.py" --tool confirm="$P/confirm.py" --tool stats="$P/stats.py" \
    --tool identity="$P/identity.py" --tool seal="$P/seal.py" --tool pilot="$P/pilot.py" \
    --tool launch_pilot="$P/launch-pilot.sh" --tool measure="$B/measure"
'
```

La identidad contiene los hashes de fuente, calendario, entradas, rutas de generador, compiladores, seis workers, helper wait4, controladores y afinidad. `formal_tranche.py` crea además `formal-controller.json` para anclar los instrumentos nuevos de tramos sin cambiar ningún archivo de identidad o bitácora del piloto.

## Ejecutar los tramos autorizados

El plan propone ocho tramos de 24 series. Cada ejecución necesita autorización y una ventana nueva con CPU 2 aislada. Conserva el mismo directorio de salida en todos los tramos; no reutilices un directorio que ya exista de otra campaña.

```bash
RUN="$T/formal-run-20270102-a"
export RUN
taskset -c 2 bash -c '
  export NEXO_CACHE=no
  unset NEXO_PROPIO NEXO_UNIT NEXO_CC
  python3 "$P/formal_tranche.py" --folder "$RUN" --package "$SRC" \
    --schedule "$E/schedule.json" --identity "$I" --source-manifest "$E/source-manifest.json" \
    --routes-manifest "$E/generator-routes.json" --compiler-base "$BASE_CC" \
    --compiler-candidate "$PIN_CC" --measure "$B/measure" --max-series 24 \
    --binary "A:operations:$B/base-operations" --binary "B:operations:$B/candidate-operations" \
    --binary "A:primitives:$B/base-primitives" --binary "B:primitives:$B/candidate-primitives" \
    --binary "A:langarena:$B/base-langarena" --binary "B:langarena:$B/candidate-langarena"
'
```

Los cursores esperados después de cada tramo son 24, 48, 72, 96, 120, 144, 168 y 192. Después de cada cierre, conserva el recibo inmutable `tranches/<cursor>.json` y el sello, y libera la ventana para las otras bibliotecas. Si hay un fallo que deja una serie abierta, conserva todos los crudos y detente: no reintentes ni continúes dentro del tramo parcial. En cursor 192, `verify_records.py` ejecuta el cierre general completo. `-O` y `-OO` se rechazan antes de crear salida.

## Dictamen del piloto y paquete portátil

El piloto de plazo terminó con estado 0 en 15:57.091. Contó 40 pares de tiempo válidos, 10 pares de tiempo inválidos por lotes demasiado cortos, 40 pares RSS y 7 calibraciones. No se registraron lados fallidos. Es evidencia de duración para planificar ventanas, no una conclusión de rendimiento; el plan provisional del calendario formal sigue en 2,5–4,5 horas. `STATUS.md` contiene las rutas y huellas de ese dictamen.

`pilot-portable-20270102-a` conserva identidad, bitácora, manifiestos, inventario original, sello de crudos y mapa de salidas. El mapa cubre las 120 rutas originales con tres anclas verificadas. `portable_verify.py BUNDLE` comprueba los siete archivos de evidencia no asociados a outputs contra `sha256.json`, el mapa completo y las anclas. `portable_verify.py BUNDLE --restore-to NUEVO_DIRECTORIO` copia las anclas a un destino nuevo antes de crear enlaces a las salidas reconstruidas y verifica cada SHA. El directorio completo original del piloto permanece preservado por separado.

## Preflight

`formal-preflight-report.json` registra PASS sintético del calendario exacto 96+96, tramos de prueba, orden de parejas, calibración, calentamientos, decisión de reintentos y capturas crudas. Rechazó un calendario de 191 series, un calendario reordenado, una alteración de stdout con journal e inventario exterior re-sellados, `-O`, `-OO` y recuperación dentro de una serie parcial. Completó ocho tramos sintéticos y cerró en cursor 192. No ejecutó binarios de producto ni abrió relojes de la campaña.
