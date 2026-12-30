# Comprobaciones adicionales del corte de construcción

Desde la raíz de Nexo.Compression, con Python 3.12 sin optimización y el historial completo. La evidencia primaria de C está en `4af735098bca0db39669ff558ea7cc8e780eb672`. La [guía del banco](../correction/README.md) se conserva íntegra junto con los instrumentos del corte. En C hay que tener en cuenta el rechazo anómalo descrito a continuación.

## Reproducción del incidente de los negativos

El [verificador original](../verify_correction.py) valida la serie intacta y reproduce el dictamen. En una copia con la lista `control` vacía se interrumpe dentro de [sample](../verify_migration.py). El código accede al último elemento antes de comprobar la longitud. La alteración queda rechazada con `IndexError` y el [ensayo original](../test_verify_correction.py) solo recoge `AssertionError`. Los casos posteriores quedan sin ejecutar en esa invocación. También se debe comprobar la longitud de las listas antes de emparejarlas con `zip(strict=True)`.

El [complemento](../recheck_correction.py) comprueba primero el manifiesto, el dictamen y el fallo en la función original, incluidos el campo y la lista que lo provocan. Conserva la pila sin rutas de máquina. Después ejecuta las mismas instrucciones de alteración en un entorno en que cada auditoría empieza comprobando los tipos y las longitudes. Si pasa esa comprobación se llama al verificador original. Se exigen los 47 nombres en orden y se comprueban otros siete casos con booleanos, decimales, longitudes incorrectas y un escalar. Las series modificadas se encadenan de nuevo y se recalcula el manifiesto antes de cada ensayo. La copia restaurada debe superar la auditoría. Ningún archivo original se modifica.

```sh
set -eu
owner=C
base=bench/correction/results-c
additional=bench/correction-audit/results-c
(cd "$additional" && sha256sum --check --quiet SHA256SUMS && sha256sum SHA256SUMS)
(cd "$base" && sha256sum --check --quiet SHA256SUMS && sha256sum SHA256SUMS)
python3 -B bench/verify_correction.py "$base" --owner "$owner"
tmp=$(mktemp -d)
python3 -B bench/recheck_correction.py "$base" --owner "$owner" > "$tmp/negatives.json"
cmp "$tmp/negatives.json" "$additional/negatives.json"
```

[Resultado de C](results-c/negatives.json). El complemento conserva también el rechazo de identidades cambiadas, referencia clásica sustituida, familias incompletas, aperturas omitidas, direcciones o liberaciones alteradas, cambios de error, perfiles, tablas y decisiones. En D usar los dos directorios independientes del revisor y `--owner D`.

## Máximo residente del mismo hijo

La [sonda](../check_correction_memory.py) usa los mismos ocho ejecutables optimizados y el mismo [lanzador](../launch.c). Comprueba sus huellas contra el inventario de la campaña. El lanzador registra con `wait4` el máximo residente del trabajador, en KiB. Las entradas de la [selección](../correction/results-c/selection.json) se copian a una carpeta privada y se cotejan por SHA-256. Se usan exclusivamente los objetivos −1 (sin códec) y −2 (tres operaciones completas). El reloj de prestaciones queda inactivo. Se comprueban el resultado, los pasos y el acumulador.

En Linux x86-64, con `strace` sobre el lanzador y su hijo, se retiene al hijo brevemente al entrar en la llamada indicada. Se leen `/proc/<pid>/status` y `smaps` mientras el hilo sigue detenido en esa llamada. Los mapas guardan el nombre base, el tamaño y acceso de la región y sus campos `Rss`, `Private_Dirty` y `Anonymous`. Se comprueba el PID que espera el lanzador y el éxito de la operación. Las trazas conservan las llamadas a memoria, salida y espera, omitiendo el uso de CPU incidental impreso por `strace`.

| Fase | Momento |
|---|---|
| `index` | Primer `munmap` de los 528.384 B del índice de Fast vivo, al terminar de usarlo |
| `input` | `munmap` de los 1.052.672 B que contienen P sin comprimir para Store y Fast |
| `release` | `madvise` que devuelve las páginas de la pila del hilo del trabajador |
| `output` | `write` del resultado en el descriptor 1 |

Se hacen ocho rondas por cada una de las nueve tareas, ocho ejecutables y dos modos, con una pareja de órdenes inversos por cada orden base. En la primera se observan todas las fases aplicables. En las otras siete solo se retiene la entrega de la pila. Los hijos de diagnóstico son distintos de los de las series medidas. Estas observaciones de mapas sirven para contrastar la explicación de una variación, sin corregir retroactivamente el máximo registrado en la campaña.

La [tabla](results-c/memory/status.tsv) compara el máximo de `wait4`, el máximo observado hasta ese punto (`VmHWM`), el contador actual (`VmRSS`) y la suma residente de los mapas. Por construcción, la diferencia entre el primer valor y el último es la suma de tres diferencias consecutivas, `end_minus_peak`, `peak_minus_current` y `current_minus_maps`. La última se descompone a su vez en `anon_gap` y `file_gap`. Se comprueban los campos anónimos, de archivos y compartidos y la ausencia de intercambio. Aparte se muestran la pila del hilo, la pila inicial, el montículo y las demás zonas anónimas, el programa y los demás mapas. Son dos formas de agrupar las páginas, por respaldo y por región.

Para auditar las capturas archivadas sin crear nuevos hijos se conservan los valores anteriores de `base`, `additional` y `owner`.

```sh
(cd "$additional/memory" && sha256sum --check --quiet SHA256SUMS && sha256sum SHA256SUMS)
python3 -B bench/check_correction_memory.py "$base" "$additional/memory" --owner "$owner"
```

Para observar una campaña propia, usar el mismo directorio privado de la preparación, una CPU permitida y una carpeta nueva para la salida. La holgura de la espera de `strace` ha de permitir leer los mapas íntegros. Si falta una fase, el intento queda guardado como incompleto. Se admite un máximo de cuatro intentos para obtener todas las fases de la misma ejecución. Si ninguno es completo, se interrumpe el diagnóstico. La elección depende exclusivamente de las fases capturadas y se conserva siempre la primera ejecución completa.

```sh
taskset -c "$cpu" python3 -B bench/check_correction_memory.py "$base" "$tmp/memory" --owner "$owner" --collect "$work"
python3 -B bench/check_correction_memory.py "$base" "$tmp/memory" --owner "$owner"
```

### Ensayos preliminares y alcance

El [registro de las pruebas de 30 ms](results-c/pilots.json) conserva el primer intento que no identificó al hijo por la lista de procesos, los [cuatro ejemplos de control](results-c/pilot-controls.json.gz) que lo identificaron en `wait4`, el fallo de lectura de `syscall` y la ejecución en que faltaron una salida y una captura al entregar la pila. Las trazas de error se limitaron al nombre de los archivos, la operación y los identificadores de proceso. Se omitieron rutas privadas, UID y consumo de CPU de la espera. Los dos intentos de recoger la matriz a 30 ms se interrumpieron antes de guardar una ronda completa. Los resultados preliminares quedan fuera de la tabla.

La [versión que capturó la matriz](results-c/memory/collector.py.gz) tenía un lector que solo reconocía `madvise` en una línea. Tras guardar las ocho rondas, su revisión se detuvo en una llamada del hilo 308919. La traza había intercalado otra actividad entre la entrada y la salida. El lector actualizado admite esa partición y exige tanto el mismo TID en los dos fragmentos como la dirección, el tamaño, la devolución de cero y la marca de retardo. Se conserva el SHA-256 del instrumento que obtuvo las muestras, `8c47cb45326989366024e437cd50689b167eec980878d8ef06c0b3c5c4f46c55`. Se coteja su código de captura byte a byte. Solo cambió la comprobación de lectura. Se conservaron los ocho registros sin volver a ejecutar los trabajadores.

La sonda final obtiene el PID que espera el lanzador y exige actividad de memoria del hijo. Cuando cambia el contenido de `/proc` durante el arranque o la retirada de los hilos, vuelve a comprobar la llamada. El contador `transient` recoge esas lecturas fallidas. Se conserva cada intento que no consiguió todas las fases en `incomplete` y se comprueban las respuestas y las fases observadas. Se amplió a 50 ms la espera diagnóstica. Con o sin ese retardo, se ejecutan las mismas tres operaciones o el mismo control sin códec. No se mide latencia en ninguna de estas pruebas.

## Atribución del máximo al proceso concreto

El [segundo control](../check_correction_identity.py) comprueba 32 hijos distintos con el lanzador de la campaña. Usa las ocho variantes de F-P, S-P, Fast vacío y Store vacío. En cada hijo se comprueban tres ciclos completos y tiempo interno cero. La captura se toma en la entrega de la entrada P para los dos primeros casos, en la del índice para Fast vacío y en la de las páginas de pila para Store vacío. Se retiene la llamada durante 200 ms para poder leer los datos del padre y del hijo antes de liberarla. Se hacen las comprobaciones siguientes.

1. Identificar al hijo por la espera del lanzador. Comprobar los dos `/proc/<pid>/exe` por identidad de archivo y SHA-256 frente a las huellas de preparación. Verificar los argumentos de ambos en `cmdline`. Conservar los nombres base.
2. Con la llamada del hilo todavía detenida, obtener `Name`, `Pid`, `PPid`, `Tgid` y `Threads` de padre, hijo e hilo. Verificar que los identificadores del proceso y del hilo apuntan al mismo grupo, que su padre es el lanzador, que el hilo ejecutó la llamada retenida y que se capturó la operación con los argumentos previstos. Leer memoria como en el control anterior.
3. Comprobar los dos `write`, el PID devuelto por `wait4`, la salida normal y la igualdad del campo `ru_maxrss` de la espera detallada con el número escrito por el lanzador. Las cantidades de Linux se expresan en KiB. En `/proc` se exige la marca `kB` y las longitudes de los mapas se dividen entre 1024. La [tabla](results-c/identity/identity.tsv) conserva cada comparación, con el padre, hijo y TID usados. En las [trazas](results-c/identity/processes.json.gz) se conserva el campo completo `ru_maxrss` y se omiten los demás campos de `rusage`.

Para auditar el registro o generarlo con los binarios propios se usan las mismas variables del diagnóstico anterior. El primer par de órdenes realiza la lectura del corte publicado. Las dos últimas son para una ejecución propia.

```sh
(cd "$additional/identity" && sha256sum --check --quiet SHA256SUMS && sha256sum SHA256SUMS)
python3 -B bench/check_correction_identity.py "$base" "$additional/identity" --owner "$owner"
taskset -c "$cpu" python3 -B bench/check_correction_identity.py "$base" "$tmp/identity" --owner "$owner" --collect "$work"
python3 -B bench/check_correction_identity.py "$base" "$tmp/identity" --owner "$owner"
```

## Segmentos de los trabajadores

Los [informes de ELF](results-c/elf) contienen la huella del binario, los tamaños que da `size`, las secciones y los segmentos que carga Linux. Cotejar el primer valor de cada informe con el `init-build.json` de producto y compilador, en `classic/worker` para L y `checked/worker` para R. Se generaron con Bash y GNU Binutils 2.44. La carpeta de destino está fuera del repositorio.

```bash
dest="$tmp/elf"
set -eu -o pipefail
mkdir -p "$dest"
for family in L R; do
    case "$family" in L) directory=classic ;; R) directory=checked ;; esac
    for product in O K; do
        for side in A B; do
            exe="$work/$product/$side/$directory/worker"
            ident="$family$product$side"
            (
                cd "$(dirname "$exe")"
                sha256sum worker
                LC_ALL=C size worker
                LC_ALL=C readelf -lWS worker
            ) | gzip -n > "$dest/$ident.txt.gz"
        done
    done
done
```

### Contraste de los binarios clásicos

Conservar en `work` las cuatro extracciones y los ejecutables preparados para la campaña. El siguiente control compara la sección `.text` completa entre O y K dentro de cada compilador. Comprueba la posición de origen de cada instrucción diferente en el C emitido y en la línea Nexo. Admite el prefijo de visibilidad interna `pub ` en las declaraciones. Solo pone a cero la copia de cada posición en un vector de Python tras comprobar el operando exacto. Los ejecutables se abren exclusivamente para lectura.

El [resultado de C](results-c/classic.txt) contiene el compilador, los bytes de la sección, el número de direcciones de instrucción en el desensamblado, los bytes distintos antes de normalizar, el número de posiciones y su desglose por comprobación. El formato de posición se comprueba en el C emitido con el índice de archivo en los 16 bits altos, la línea en los 28 siguientes y la columna en los 20 restantes.

```sh
export work
python3 -B - <<'PY'
from collections import Counter
from pathlib import Path
import gzip
import hashlib
import json
import os
import re
import subprocess

base = Path('bench/correction/results-c/preparation')
work = Path(os.environ['work'])
for side in 'AB':
    assembly, references, binary, paths, origins, starts = [], [], [], [], [], []
    for product in 'OK':
        folder = base / product / 'report' / side
        origins.append(json.loads((folder / 'sources.json').read_bytes()))
        builds = json.loads((folder / 'init-build.json').read_bytes())
        source = work / product / side / 'classic/worker.c'
        code = source.read_bytes()
        program = source.with_suffix('').read_bytes()
        assert hashlib.sha256(code).hexdigest() == builds['classic/worker.c']
        assert hashlib.sha256(program).hexdigest() == builds['classic/worker']
        files = re.search(rb'nx_files\[\]=\{([^}]+)\}', code)[1]
        paths.append(json.loads(b'[' + files + b']'))
        refs = re.findall(rb'(nx_fail(?:_index|_cast_i|_str)?\(|nx_caller=)UINT64_C\((\d+)\)', code)
        references.append({int(n): name.decode() for name, n in refs})
        section = subprocess.check_output(['readelf', '-SW', source.with_suffix('')], text=True)
        values = re.search(r'\]\s+\.text\s+\S+\s+(\S+)\s+(\S+)\s+(\S+)', section)
        start, offset, length = [int(n, 16) for n in values.groups()]
        assert start == offset
        starts.append(start)
        binary.append(bytearray(program[offset:offset+length]))
        path = base / 'mechanism' / side / (product + side + 'L.asm.gz')
        lines = gzip.decompress(path.read_bytes()).decode().splitlines()
        by_pc = {}
        for line in lines:
            hit = re.match(r'^\s*([0-9a-f]+):\s+(.+)$', line)
            if hit:
                by_pc[int(hit[1], 16)] = hit[2].split('#')[0].split('<')[0].strip()
        assembly.append(by_pc)
    old, new = assembly
    assert old.keys() == new.keys() and paths[0] == paths[1] and starts[0] == starts[1]
    nbytes = sum(x != y for x, y in zip(*binary, strict=True))
    sites = Counter()
    for pc, initial in old.items():
        if initial == new[pc]:
            continue
        operands = [re.fullmatch(r'movabs (\w+),0x([a-f0-9]+)', line) for line in (initial, new[pc])]
        assert all(operands) and operands[0][1] == operands[1][1]
        x, y = [int(match[2], 16) for match in operands]
        assert x >> 48 == y >> 48 and (x & 0xfffff) == (y & 0xfffff)
        assert references[0][x] == references[1][y]
        sites[references[0][x]] += 1
        lines = []
        for product, number, data, source_hashes in zip('OK', [x, y], binary, origins, strict=True):
            path = paths[0][number >> 48].removeprefix('../../')
            item = work / product / side / 'Nexo.Compression' / path
            assert hashlib.sha256(item.read_bytes()).hexdigest() == source_hashes[path]
            row = (number >> 20) & 0xfffffff
            lines.append(item.read_text().splitlines()[row-1].removeprefix('pub '))
            i = pc - start + 2
            assert data[i:i+8] == number.to_bytes(8, 'little')
            data[i:i+8] = bytes(8)
        assert lines[0] == lines[1], lines
    assert binary[0] == binary[1]
    print(side, len(binary[0]), len(old), nbytes, sum(sites.values()), sorted(sites.items()))
PY
```

## Recálculo de los contrastes de memoria

Con Python 3.12, a partir de los datos de C ya verificados, se pueden obtener las diferencias por par sin usar el planificador. La última cifra de cada fila se obtiene de la ronda detallada de la primera sonda, al observar la misma fase. Las dos cifras anteriores explican la diferencia de mapas del control de identidad. No se suman ni se descuentan del máximo de la campaña.

```sh
python3 -B - <<'PY'
import csv
from pathlib import Path


def read(name):
    with Path('bench', name).open() as stream:
        return list(csv.DictReader(stream, delimiter='\t'))


identity = read('correction-audit/results-c/identity/identity.tsv')
maps = read('correction-audit/results-c/memory/status.tsv')
raw = read('correction/results-c/memory.tsv')


def increases(series):
    return {
        (r['key'][7:], r['variant'], r['reference']): int(float(r['difference']))
        for r in raw if r['metric'] == 'rss' and r['series'] == series and float(r['difference']) > 0
    }


def display(x):
    return f'{x:+d}' if x else '0'


def subtract(pair):
    keys = ('wait4', 'resident', 'main', 'program', 'heap', 'thread', 'libraries')
    values = [int(pair[0][key]) - int(pair[1][key]) for key in keys]
    assert values[1] == sum(values[2:]) and not any(values[4:])
    return values


a, b = increases('main'), increases('repeat')
for tag in sorted(a.keys() & b.keys()):
    task, x, y = tag
    current = [next(r for r in identity if r['task'] == task and r['variant'] == name)
               for name in (x, y)]
    earlier = [next(r for r in maps if r['task'] == task and r['variant'] == name
                    and r['round'] == '0' and r['stage'] == current[0]['phase'] and r['mode'] == 'three')
               for name in (x, y)]
    values = (a[tag], b[tag], *subtract(current)[:4], subtract(earlier)[1])
    print('| ' + ' | '.join([task, x + '/' + y, *map(display, values)]) + ' |')
PY
```

## Alteraciones de las trazas adicionales

En copias privadas de C, el siguiente control altera la primera observación de cada archivo y rehace el manifiesto antes de comprobarla. Debe rechazar once alteraciones de identidad y siete de mapas. Luego restaura la copia. El [registro](results-c/map-tests.txt) identifica cada campo.

```sh
PYTHONPATH=bench python3 -P -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
import gzip
import json
import shutil
import check_correction_identity as identity
import check_correction_memory as maps
import verify_migration as v

base = Path('bench/correction/results-c')
audit = Path('bench/correction-audit/results-c')
identity_cases = [
    (('worker', 'program'), '0' * 64), (('worker', 'identity', 'Pid'), 0),
    (('worker', 'identity', 'PPid'), 0), (('thread', 'Tgid'), 0), (('thread', 'Pid'), 0),
    (('launcher', 'identity', 'Tgid'), 0), (('worker', 'command', 3), '0'),
    (('stage',), 'release'), (('trace',), ''), (('wait4',), 99999), (('answer',), '0 3 0 0 0 0 0'),
]
map_cases = [
    (('pid',), 0), (('trace',), ''), (('args', 2), '1000'),
    (('captures', 'release', 'syscall', 1), '0x00'),
    (('captures', 'release', 'status', 'VmRSS'), 0),
    (('captures', 'release', 'maps', 0, 'Size'), 0), (('variant',), 'bogus'),
]


def test(module, name, record, cases):
    with TemporaryDirectory() as tmp:
        copy = Path(tmp) / name
        shutil.copytree(audit / name, copy)
        src = copy / record
        data = src.read_bytes()
        manifest = (copy / 'SHA256SUMS').read_bytes()
        print(name, 'base', module.verify(base, copy, 'C'))
        for keys, replacement in cases:
            rows = json.loads(gzip.decompress(data))
            item = rows[0]
            for k in keys[:-1]:
                item = item[k]
            assert item[keys[-1]] != replacement
            item[keys[-1]] = replacement
            changed = json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()
            src.write_bytes(gzip.compress(changed, mtime=0))
            (copy / 'SHA256SUMS').write_text(v.sums(copy))
            assert (copy / 'SHA256SUMS').read_bytes() != manifest
            try:
                module.verify(base, copy, 'C')
            except AssertionError:
                print(name, keys, 'rechazado')
            else:
                raise AssertionError((name, keys))
        src.write_bytes(data)
        (copy / 'SHA256SUMS').write_bytes(manifest)
        print(name, 'restaurado', module.verify(base, copy, 'C'))


test(identity, 'identity', 'processes.json.gz', identity_cases)
test(maps, 'memory', 'round-0.json.gz', map_cases)
PY
```

El [informe del corte](../../docs/correccion-constructores.md) recoge las diferencias de ambas series y el alcance de estas comprobaciones.
