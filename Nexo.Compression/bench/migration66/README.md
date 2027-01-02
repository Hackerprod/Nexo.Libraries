# Comparación inicial con Nexo 66b077bf

Este directorio contiene instrumentos nuevos de C para la comparación de las fuentes intactas de Nexo.Compression 0.2.0. No modifica el códec, sus pruebas originales, los resultados históricos ni el ejemplo. La fuente que se mide es la extracción literal de `21d076782fa7366942353c1609618c8b67202fbd`, tree `ccfea930d10c9d0f1ac21b13c909d3853d2548ec`. El árbol de este worktree es `f4fa417ef3e863aabef2fdc69600f6123f7086aa`, que incluye documentación de la propuesta y su validación. No se confunden los dos árboles.

La revisión de la propuesta que autoriza C es **B-PASS `1d411ffe88a0dff6797bba55840214755254f037`**. La validación única de Nexo 0.10.0 y p05 ya está documentada en el [expediente inmutable](https://github.com/Hackerprod/Nexo.Libraries/blob/d63459e2bfce07ba56805c4d38772a7a5183b06c/Nexo.Compression/docs/compilador-66b077bf/informe.md), manifiesto SHA-256 `bf799dc53af3bdcc63faffa31f4e4bd2a450d81be34569ccc66a2de71e2dbd7b`. C no vuelve a ejecutar p05.

## Identidades

- Base del producto `21d076782fa7366942353c1609618c8b67202fbd`, tree `ccfea930d10c9d0f1ac21b13c909d3853d2548ec`.
- Base del compilador `bc58b9b20bae1bdea09893579591d61b54f5f867`, ejecutable SHA-256 `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910`.
- Objetivo `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`, ejecutable SHA-256 `7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7`.
- Entorno Linux x86-64, página de 4096 bytes. Las cargas funcionales usan afinidad CPU 4, `NEXO_CACHE=no`, `LC_ALL=C` y sin selectores de generador.

## Reproducción

Desde la raíz del repositorio, prepare una carpeta temporal fuera del worktree y extraiga el paquete original. Los ejecutables y referencias se pasan como argumentos para que los scripts no dependan de rutas personales.

```sh
mkdir -p "$WORK/source"
git archive 21d076782fa7366942353c1609618c8b67202fbd Nexo.Compression | tar -x -C "$WORK/source"
SCRIPTS=Nexo.Compression/bench/migration66
python3 "$SCRIPTS/freeze.py" \
  --package "$WORK/source/Nexo.Compression" \
  --output "$WORK/plan-verify.json"
cmp "$WORK/plan-verify.json" "$SCRIPTS/plan-66b077bf.json"
python3 "$SCRIPTS/controls.py" \
  --package "$WORK/source/Nexo.Compression" \
  --base-compiler "$NEXO_BC" --target-compiler "$NEXO_66" \
  --base-ref "$REF_BC" --target-ref "$REF_66" \
  --output "$WORK/controls" --cpu 4
python3 "$SCRIPTS/contracts.py" --package "$WORK/source/Nexo.Compression" --repository . --base-compiler "$NEXO_BC" --target-compiler "$NEXO_66" --base-ref "$REF_BC" --target-ref "$REF_66" --output "$WORK/contracts" --cpu 4
python3 "$SCRIPTS/target0.py" \
  --package "$WORK/source/Nexo.Compression" \
  --base-compiler "$NEXO_BC" --target-compiler "$NEXO_66" \
  --base-ref "$REF_BC" --target-ref "$REF_66" \
  --archives "$ARCHIVES" --output "$WORK/target0" --cpu 4
```

`controls.py` conserva stdout y stderr completos por orden y compilador. La construcción de la raíz es un rechazo deliberado `NX-E0112` por falta de `Main`; cada cliente tiene bloqueo, análisis, costes, confianza, pruebas, formato y build por separado. El JSON de documentación debe coincidir byte a byte. Para costes solo se eliminan las posiciones de fuente (`line`, `column`, `start`, `end`) al comparar; no se normalizan efectos, símbolos, certeza, máximo ni clasificación de reservas.

La batería del paquete se ejecuta sobre la misma extracción y archivos de oráculo. `differential.py` recibe la carpeta con `zlib.tar.gz` y `libdeflate.tar.gz`. Cargo usa un `CARGO_HOME` privado poblado con copias de registry, no la caché compartida.

```sh
cd "$WORK/source/Nexo.Compression"
NEXO_CACHE=no taskset -c 4 python3 -B tests/matrix.py
NEXO_CACHE=no taskset -c 4 python3 -B tests/readers.py
NEXO_CACHE=no taskset -c 4 python3 -B tests/differential.py "$ARCHIVES"
NEXO_CACHE=no taskset -c 4 python3 -B tests/writer.py
```

El manifiesto [plan-66b077bf.json](plan-66b077bf.json) fija 425 claves Nexo únicas, las entradas completas del plan, hashes de entrada, referencias históricas, argumentos target 0, límites por régimen y la selección temporal futura. Esa selección contiene 78 claves, 36 controles de constructores, 16 sumideros y tres ejemplos. La salida completa se conserva externamente en un directorio de trabajo por contenido, con índice por clave y ejecutable. El guardado deduplica solo después de comparar por bytes y verificar SHA-256. Los blobs grandes regenerables no se guardan en Git.

La ejecución completa target 0 tiene un manifiesto portable en [functional-target0-manifest.json](functional-target0-manifest.json), SHA-256 `1dd9e1f4b87573718556ac0eb5621041537a1de17fde6027b1613fa3e26b17be`. Contiene 425 resultados base y 425 target, la identidad de workers, entradas y salidas, oráculos y contadores. Las 425 salidas se compararon con `cmp` y SHA-256 antes de deduplicar; el manifiesto confirma tamaños y hashes idénticos en ambos lados. Los bytes se conservan fuera de Git. Los índices de controles [controls-index.json](controls-index.json) y contratos [contracts-index.json](contracts-index.json) registran códigos, tamaños y hashes de cada salida. Los registros crudos, salidas, oráculos, fallos del primer harness y controles EIO están en [raw-evidence-capsule.tar.gz](raw-evidence-capsule.tar.gz), SHA-256 `816fd25c5589938352adc5af5ab58ca8f43d120210ec9fdf74c8ec1f58ef0944` (493 ficheros). Reemplaza el archivo histórico de SHA-256 `aa669a300ee26c821dd3087464d348d8bea730a863e733eb36305037c4bdfe42`, que incluía `eio/close-hook.so` (ELF, SHA-256 `c6b1641889a138da4fa7361ce80bbdb839b2528c96cddc3fe8a4b84655425b7b`). Los otros 493 miembros conservan exactamente los mismos bytes. El índice deja constancia del artefacto excluido y su huella. Para reconstruir el ELF histórico exacto, copie `probes/close.c` a `$WORK/close-1508.c`, entre a `$WORK` y ejecute `gcc -shared -fPIC -O2 close-1508.c -o close-hook.so`; el SHA obtenido es `c6b1641889a138da4fa7361ce80bbdb839b2528c96cddc3fe8a4b84655425b7b`. Compilar directamente `probes/close.c` produce otro ELF, SHA `a7e10a35dce5386869e5db76a29b86aef46f65125fa72d165d0ef7658748b605`. No se archiva ninguno de los dos binarios. El índice registra SHA y tamaño originales y almacenados, y el mapa de normalización de rutas: prefijos específicos de repositorio, temporales, archivos y referencias se sustituyen por etiquetas; cualquier `/workspace/` restante por `<WORKSPACE>/` y `/home/agent` por `<HOME>`. Verifícalo con `python3 verify_capsule.py raw-evidence-capsule.tar.gz`; la comprobación valida cada miembro contra el índice.

La reproducción del primer cierre del ejemplo se mantiene separada del núcleo. Con el binario `consumer` ya compilado y `input` con `78 01 73 04 00 00 42 00 42`, estos mandatos separan el error del primer cierre, el del segundo cierre y el control de cierre real seguido por EIO en la misma llamada.

```sh
SCRIPTS=Nexo.Compression/bench/migration66
gcc -shared -fPIC -O2 "$SCRIPTS/probes/close.c" -o "$WORK/close.so"
cd "$WORK/source/Nexo.Compression/examples/consumer"
$NEXO_BC build --no-hot -o "$WORK/consumer-base"
$NEXO_66 build --no-hot -o "$WORK/consumer-own"
$NEXO_66 build --no-hot --cc gcc -o "$WORK/consumer-cc"
cp "$WORK/consumer-own" ./consumer
cp "$WORK/consumer-base" ./consumer-base
cp "$WORK/consumer-cc" ./consumer-cc
printf '\170\001\163\004\000\000\102\000\102' > input
strace -f -qq -y -o close-first.trace -e trace=close -P "$PWD/output.part" \
  -e inject=close:error=EIO:when=1 ./consumer zlib input output
rm -f input output output.part
printf '\170\001\163\004\000\000\102\000\102' > input
strace -f -qq -y -o close-second.trace -e trace=close -P "$PWD/output.part" \
  -e inject=close:error=EIO:when=2 ./consumer zlib input output
rm -f input output output.part
printf '\170\001\163\004\000\000\102\000\102' > input
TEST_OUTPUT="$PWD/output.part" TEST_ORDINAL=1 LD_PRELOAD="$WORK/close.so" \
  ./consumer zlib input output
```

Repite las tres ejecuciones reemplazando `consumer` por `consumer-base` y `consumer-cc`; conserva cada traza y directorio por separado.

El control `when=2` observa que el primer cierre tuvo éxito y luego impide el segundo; no prueba por sí solo que una llamada que sí cerró devuelva EIO. El control de `strace` simula el resultado de la llamada. El interposer adicional `bench/migration66/probes/close.c`, recuperado de `1508dba23c2ff70573c5caf6b9183baf99c4e994` y preservado byte por byte como interposer (SHA-256 `054bcfe473c4734220b6d3f542686f681d13bbcf721cbee5d421a3e298e461f6`), ejecuta primero `SYS_close` y después devuelve `EIO` en esa misma llamada. Sus marcadores `close ok` y `EIO` comprueban que actuó. El comportamiento esperado de 66 propaga `-9299`, deja el `.part` vacío y no publica el destino. No se cambia `examples/consumer` en esta fase.

## Estado y pendientes

La ejecución congelada de controles usó afinidad CPU 3; la receta reproducible usa CPU 4. La batería funcional completa y target 0 se ejecutaron con CPU 4. Los controles básicos, de API y costes, los contratos negativos y positivos de `OrErr`/`MapErr`, y los cruces deterministas se guardan con stdout, stderr, código y SHA. Los controles de edición de fuente sin cambio de versión muestran que `lock --check` rechaza la fuente cambiada sin modificar el lock; el `check` normal sigue pasando. Las diferencias conocidas de Go, Rust y libdeflate se mantienen clasificadas según los casos aprobados. Una discrepancia nueva se conserva y se repite de inmediato con el mismo caso y `--cc gcc` antes de atribuirla.

La comprobación de identidad de asignaciones del generador propio y las once posiciones de presión quedan pendientes hasta demostrar un observador de las ramas efectivas del runtime. `malloc`, `strace` de mapas y `smaps` no bastan para afirmar identidad de subasignaciones. No se han abierto mediciones formales; requieren autorización del coordinador. D independiente todavía no ha revisado estos resultados ni el SHA de esta adición.
