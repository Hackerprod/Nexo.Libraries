# Diagnóstico del primer corte de migración

Estos controles ayudan a interpretar el [fallo de la comparación](../../docs/comparacion-migracion.md). No sustituyen pares ni proporcionan muestras adicionales de velocidad. Se conservaron el [banco](../migration/README.md), los dos conjuntos de binarios, todas las entradas y las [series cerradas](../migration/results-c/SHA256SUMS).

## Recalcular los recuentos

Desde la raíz de `Nexo.Compression`, con Python 3.12 sin `-O`, se pueden contrastar las tablas con los perfiles, el desensamblado y las capturas de memoria publicados.

```sh
set -eu
d=bench/diagnostico
python3 -B "$d/counts.py" "$d/results-c/counts"
python3 -B "$d/pages.py" "$d/results-c/pages"
python3 -B "$d/pages.py" "$d/results-c/flow"
python3 -B "$d/layout.py" "$d/results-c/layout.json"
(cd "$d/results-c" && sha256sum --check SHA256SUMS)
```

El [manifiesto](results-c/SHA256SUMS) abarca 119 archivos. Su SHA-256 es `c16153cafe5dcb7ad70a9990c8d3461904ad6251e52b3168f733c7bdee3a20b1`. Los registros apuntan al SHA-256 del manifiesto de la comparación.

## Generar controles desde los binarios originales

Conservar la carpeta `work` de la comparación de C, su entorno y los dos compiladores configurados. Definir `out` como una carpeta externa vacía. Usar la misma plataforma Linux x86-64 con páginas de 4096 y acceso a `/proc` para los hijos propios. Se usaron GCC 14.2.0, Binutils 2.44, strace 6.13 y [Valgrind 3.24.0](https://valgrind.org/docs/manual/cl-manual.html) con Callgrind. El paquete `valgrind_3.24.0-3_amd64.deb` de Debian 13, SHA-256 `0359e30820ccee7ee5c8d4c951ca276e3978b18f157d71bd77981de05b344907`, se verificó contra el índice firmado de la distribución y se extrajo en una carpeta privada. En ese caso se añaden `usr/bin` al PATH y `usr/libexec/valgrind` como `VALGRIND_LIB` de esa extracción. Las herramientas solo se usan para el diagnóstico.

```sh
set -eu
d=bench/diagnostico
python3 -B "$d/counts.py" "$out/counts" --work "$work"
python3 -B "$d/pages.py" "$out/pages" --work "$work"
python3 -B "$d/pages.py" "$out/flow" --work "$work" --flow
python3 -B "$d/layout.py" "$out/layout.json" --work "$work"
```

[El contador](counts.py) comprueba cada ejecutable y su C emitido antes de usarlo. Ejecuta tres operaciones del [trabajador de constructores](../init/worker.n.in) con objetivo `-2`, sin reloj. Verifica el texto íntegro, incluidos los pasos de avance y el acumulador módulo 2³². Se inspeccionan creación y vacío en Decoder, Store y Fast para ambas familias y compiladores. Las [filas](results-c/counts/counts.tsv) incluyen los tres ciclos de cada combinación.

Los archivos `.cg.gz` contienen el registro de Callgrind, con el PID y la ruta del programa normalizados. Los `.asm.gz` contienen el cuerpo de la función y su partición fría si existe. Se suman los eventos propios del símbolo indicado. Las filas con costes inclusivos de invocados se descartan para evitar duplicación. `ir`, `dr` y `dw` son instrucciones, lecturas y escrituras según la instrumentación. `frame` indica el primer decremento explícito del puntero de pila en el prólogo. `frame_dr` y `frame_dw` se limitan a operandos de memoria con desplazamiento negativo explícito desde `rbp`. Las columnas `xmm` son el subconjunto de 128 bits. Las dos últimas columnas indican sitios de `rep movs` ejecutados y bytes transferidos por ellos. Un acceso por registro indirecto puede usar también la pila y quedar fuera del primer subconjunto. No se deducen ciclos ni fallos de caché del equipo físico.

### Mínimo independiente

La [plantilla](pass.n.in) del [caso #87](https://github.com/Hackerprod/Nexo/issues/87) no requiere el paquete. En una carpeta privada, crear `pass.n` con ese contenido y `direct.n` con el cuerpo de `Pass` reemplazado por `return Make(n);`. Con cada compilador comprobado por revisión y huella, ejecutar en esa carpeta lo siguiente.

```sh
for v in pass direct; do
    nexo check "$v.n"
    nexo fmt "$v.n" --check
    nexo build --no-hot --emit-c "$v.n" -o "$v.c"
    nexo build --no-hot "$v.n" -o "$v"
    nexo run --no-hot "$v.n" -- x y
    "./$v" x y
    objdump -d -Mintel --no-show-raw-insn --disassemble=f63_Main "$v" | grep 'rep movs'
done
```

Ambas variantes devuelven `4 2` en el intérprete y `2 2` en nativo. La reserva garantiza espacio para dos elementos y admite la sobrecapacidad. El [registro](results-c/counts/records.json) distingue este detalle del cambio de código al extraer el éxito con `?` y devolverlo dentro de `Ok(move state)`. En bc58b9b se ejecutaron nueve sitios de copia frente a seis en el retorno directo. En 07ac8865 fueron ocho frente a cinco. Son tres transferencias adicionales de 51 palabras de ocho bytes en ambos casos. Se copia el valor en línea con su descriptor de lista. La memoria de los elementos no se duplica.

## Páginas residentes

[El control de páginas](pages.py) valida las huellas y ejecuta una operación por proceso. Se retrasa la entrada de `munmap` en strace para leer el mapa del propio hijo justo antes de liberar los 528.384 bytes que contienen el índice Fast. Se comprueba la devolución efectiva del mapa. Se separan la pila de trabajo, la inicial, la imagen nativa y los demás mapas anónimos. Las trazas y entradas de `smaps` conservan tamaños y RSS en KiB. La columna de otros mapas anónimos excluye el hilo de trabajo y las regiones con nombre. El total incluye también bibliotecas y las demás regiones. Una captura puntual y el máximo de toda la vida del proceso son medidas distintas.

- Las [66 capturas de comprobación](results-c/pages/pages.tsv) usan objetivo cero. Se ejecutaron tres por revisión en cada una de las diez claves de RSS persistente y el control de 128 MiB. Se comprueban los bytes completos contra SHA-256 y los campos de la respuesta sin usar el tiempo.
- Las [diez comprobaciones de flujo](results-c/flow/pages.tsv) evitan el archivo auxiliar de la captura. El argumento 1 del protocolo selecciona la ruta normal de sumidero y obliga a salir tras una única operación en este equipo. Se exige exactamente una llamada, los bytes previstos, FNV, cero aperturas de salida, cero copias y ausencia del archivo. Se descarta el campo temporal. Estas comprobaciones solo observan mapas.

Los [prólogos](results-c/pages/index.json) se obtuvieron con `objdump` sobre los mismos binarios. La pila de trabajo se identificó mediante la solicitud de `MAP_STACK` y la región habilitada de 256 MiB. Se diferencia del límite blando de pila de 8 MiB del proceso y de las pruebas de presión compiladas expresamente con `--stack 8`. La asignación de direcciones, la pila inicial, el cargador y la residencia de código pueden variar de una ejecución a otra. La huella completa de un registro nuevo puede cambiar aunque se mantengan los controles.

[La extracción de cuerpos](layout.py) contrasta las huellas de las funciones completas desde la declaración hasta la llave de cierre en el C emitido. Conserva las [huellas y llamadas directas](results-c/layout.json) a cinco funciones del trabajador. Se coteja la igualdad de doce cuerpos y la diferencia conocida en `Raw_Copy`. La forma de integrar cada función en el código máquina se observa sobre los ejecutables concretos mediante `objdump`.
