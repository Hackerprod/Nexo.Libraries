# Banco de Nexo.Image 0.1.0

Los motores en [Nexo](nexo/), [Rust](rust/) y [Go](go/) son consumidores separados. El núcleo de imagen no los enlaza. La [propuesta, §6](../docs/propuesta.md) fija qué hace cada operación y cómo se seleccionan y comparan las rutas. Ejecución reproducible en Linux x86-64.

## Compilar y contrastar todos los bytes

Usa el mismo entorno Python 3.12.14 de [las pruebas funcionales](../tests/README.md), Nexo 0.9.0 revisión 4badaa41, GCC 14.2.0, Go 1.27.5 y Rust 1.99.1. Desde `Nexo.Image/` y una carpeta temporal de tu elección, con los programas en PATH, ejecuta lo siguiente.

```sh
work=$(mktemp -d)
export CARGO_TARGET_DIR="$work/target"
python -B bench/build.py "$work/bin"
python -B bench/correct.py "$work/bin" "$work/matriz"
```

Se puede añadir `--offline` a `build.py` tras descargar la versión fijada por Cargo con `cargo fetch --manifest-path bench/rust/Cargo.toml --locked`. La compilación usa `nexo build --no-hot`, `cargo build --release --locked` con `image 0.25.10` sin características opcionales y `go build` con CGO deshabilitado. El lanzador Linux de las medidas usa GCC. Se guardan huellas de los ejecutables y sus fuentes en `bin/build.json`. La comprobación de Nexo incluye contratos, confianza, formato, pruebas, JSON público y bloqueo local del consumidor. El archivo C emitido en el directorio temporal sirve para inspeccionar el código compilado.

[spec.py](spec.py) regenera los identificadores y sus huellas, comprueba la inclusión de perfiles y el número de procesos y verifica las reglas de redondeo. [reference.py](reference.py) ejecuta un ciclo de cada identificador sobre arreglos NumPy con offset y paso. En los traslados usa una copia explícita. Su suma coincide con otro cálculo por punto. Los ejecutables aplican un calentamiento, restauran los píxeles y ejecutan **dos ciclos completos**. Las lecturas cambian de posición inicial en cada ciclo. Los cambios del segundo ciclo dejan la misma imagen final que el primero. En particular, en el traslado de ida y vuelta solo cambian la esquina con el marcador y las franjas exteriores que la vuelta no sobrescribe.

La pasada de corrección compara cada respaldo final con el generado en Python, incluidos huecos y extremos. La prueba procesa 1.296 identificadores, tres motores por identificador y 72 controles adicionales de copia directa RGBA. El verificador también requiere que Rust produzca los bytes de 320 recortes mediante `FlatSamples` y que Go entregue los 160 correspondientes a Gray y NRGBA con `SubImage`. Conserva hasta dos archivos temporales de un solo caso. Una divergencia guarda la orden y el diagnóstico en `failure.txt`. Tras inspeccionarla, la misma orden reanuda desde la primera fila pendiente si coinciden los ejecutables y las fuentes.

`matriz/correction.csv` guarda una fila por ruta con suma esperada y observada, longitudes y capacidades, además de SHA-256 de los dos respaldos comprobados. El proceso de medición no escribe estos respaldos. Cada motor usa un comprobador en memoria que recorre todos los bytes con una fila de 16.384 bytes y una tabla de 17.408. La tabla periódica permite obtener el primer píxel de la fila y desde la fase `213 × y mod 256`, dado que `17 × 213 mod 256 = 37`. Se aplican las modificaciones esperadas a esa fila. La comprobación ocurre fuera del intervalo interno y forma parte del coste de proceso.

En [la ejecución funcional de C](results/correction/manifest.json) coincidieron los 1.296 trabajos y sus 3.960 rutas, sin diferencias de suma ni bytes. El [registro de corrección](results/correction/correction.csv) tiene SHA-256 `3079b18dc16b334c9e2e109c1e6c53811a6cd240e0ba1e7eff45b030b6890ff2`. Cada motor se ejecutó en un proceso nuevo, con dos ciclos y un calentamiento previo. Se fijó `GOMAXPROCS=1`. Las salidas en disco sirven únicamente para esta comprobación funcional.
