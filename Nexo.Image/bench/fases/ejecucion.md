# Medición de CPU y memoria por fases

La [propuesta](../../docs/propuesta-medicion.md) y su [revisión](../../docs/validacion-propuesta-medicion.md) fijan una serie de 252 procesos. El banco necesita Linux x86-64 con `taskset`, dos CPU disponibles, acceso al reloj de los hijos y a `/proc/PID/smaps_rollup`. Conviene dejar libre el equipo durante la medición.

Usa las [versiones del banco principal](../README.md#compilar-y-contrastar-todos-los-bytes) y NumPy 2.3.5 en Python 3.12.14 sin `-O`. En el PATH debe estar el ejecutable `nexo` compilado desde la revisión `4badaa41d921902731fe644de9a8f8d27aefe680`. Define `NEXO_REF` con la ruta de ese repositorio Git. Se comprueba su HEAD y se registra aparte la huella del compilador. La extracción de Nexo.Image puede carecer de Git.

Desde `Nexo.Image/`, usa una carpeta nueva y estas órdenes. Elige CPU distintas en las dos últimas órdenes si la 2 o la 0 no están disponibles. La primera corresponde a los hijos y la segunda al coordinador.

```sh
work=$(mktemp -d)
export CARGO_HOME="$work/cargo" CARGO_TARGET_DIR="$work/target"
export GOCACHE="$work/go-build" GOPATH="$work/gopath"
unset GOGC GOMEMLIMIT
cargo fetch --manifest-path bench/rust/Cargo.toml --locked
python -B bench/fases/design.py > "$work/plan.csv"
sha256sum "$work/plan.csv"
python -B bench/fases/instrument.py "$work/bin" "$NEXO_REF"
python -B bench/fases/test_instruments.py
python -B bench/fases/test_instruments.py "$work/bin" 2 0
python -B bench/fases/run.py "$work/bin" "$work/serie" --cpu 2 --coordinador 0
```

- [design.py](design.py) contrasta la matriz y genera el orden. Las 252 filas sin cabecera, ASCII con LF, tienen SHA-256 `82d7c1d64bec05fda4383edba9656ebc3f1622286867b1d7a37735d5c12ba087`. El ejecutor vuelve a comprobarlo antes de lanzar hijos.
- [instrument.py](instrument.py) exige las huellas de las fuentes del perfil completo. En `$work/bin/source` añade barreras en los tres puntos de entrada y conserva la biblioteca, los modelos, los bucles y los bloqueos. Usa una copia de [build.py](../build.py) con `--offline`. Deja los binarios, el C emitido y `build.json` en `$work/bin`. El lanzador del banco principal también se compila pero no participa en esta serie.
- [test_instruments.py](test_instruments.py) prueba orden, controles, reloj, memoria y fallos. Con los tres argumentos comprueba los programas reales en `6,3,0,1,1` de `TestJob`, fuera de la muestra. Exige rechazo de un acuse erróneo, las siete barreras, ambas lecturas de B a F, los acumulados y los dos volcados.
- [run.py](run.py) fija las afinidades y los tres límites de concurrencia a 1, sin provocar recolecciones. Ejecuta desde directorios temporales individuales bajo `$work/bin`. Los argumentos guardados parten de ese directorio. Los hijos esperan cada `GO` sin entrada adelantada. Nexo usa [la barrera de las aplicaciones](../apps/main.n), que vacía la salida al pedir entrada en esta revisión. Rust la vacía explícitamente.
- El plazo es de 180 s para la serie y 10 s por hijo. Un fallo deja `status.json` con el diagnóstico y el intento parcial, además de las muestras previas en `records.jsonl` si ya comenzó la ejecución. Conserva la carpeta, investiga la causa y no mezcles intentos. El programa rechaza directorios de salida existentes. La dispersión se informa en la única serie fijada, sin lanzar otra para sustituirla.
