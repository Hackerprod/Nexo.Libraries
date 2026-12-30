# Avance de la confirmación de Nexo.Regex

**Tramo 0 completo. Una de 344 series, sin decisión sobre la migración.** D cerró las 210 parejas de `nexo/arena.log` el 30 de diciembre de 2026. Todas las parejas aportan tiempo y pico RSS del mismo programa. El siguiente tramo comienza en el índice 1 y termina antes del 9. Quedan 343 series en 25 tramos del calendario principal.

La comparación usa las mismas 81 fuentes de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` en las extracciones propias de D y los mismos datos del [piloto de C](migracion-comparacion.md). La variante de este tramo es la optimizada. A designa a `b87b8031` y B a `07ac8865`. Se conservan las opciones de compilación y la diferencia conocida de la ruta de `new/bin/index`, ajena a esta carga. El [dictamen preliminar](validacion-controlador-migracion.md#revalidación-de-d-tras-la-corrección-de-plazos) de `562cd17d8c89f60e07d396c53eb574c71a04b4bc` validó el instrumento de `f467172dcfa817e6ab6cdc25b5288e360a6b8333`. No cambiaron el instrumental ni los [planes congelados](evidencia-migracion/controlador-confirmacion-plazos/manifest.json) entre ambos cortes.

## Ventana y controles

La [bitácora](evidencia-migracion/prefijo-confirmacion-0001/attempts.jsonl) registra la apertura a las 07:23:07,602 UTC y el cierre a las 08:04:59,126 UTC. Transcurrieron 2 511,524 s frente a los 2 493,050 s previstos. La diferencia con el coste estimado es de 18,474 s de pared. La invocación terminó a las 08:05:02,389 UTC tras volver a comprobar la identidad y el prefijo. La máscara inicial era 0–4, con cuota equivalente a cuatro CPU y 16 GiB. El controlador fijó la CPU 3 durante la serie.

Se usaron 420 procesos nuevos, 210 por compilador, con 105 parejas AB y 105 BA en alternancia. Cada proceso ejecutó dos calentamientos y diez vueltas útiles. En total hubo 840 vueltas de calentamiento y 4 200 útiles. La unidad de comparación es la pareja de programas. Cada vuelta lee 7 152 839 bytes y ejecuta los trece recuentos de `Etc::LogParser`. Se comprobaron los valores de las doce vueltas de cada proceso, el total seleccionado, la suma de control, la huella del archivo, los dos relojes, las tasas y el pico de memoria. El único intento se completó. El [estado al terminar](evidencia-migracion/prefijo-confirmacion-0001/ejecucion/estado.json) registra seis entradas en la bitácora, una ventana y cero fallos. No hubo descartes ni repeticiones.

## Estadística descriptiva de las 210 parejas

Se dividió el tiempo interno de cada proceso por sus diez vueltas útiles. MAD es la mediana de las desviaciones absolutas respecto de la mediana, sin reescalar. Las tasas emplean el tiempo mediano de cada lado. La última columna cuenta por separado las trece lecturas del documento.

| Compilador | Mediana por vuelta (ms) | MAD (ms) | RSS mediana (KiB) | MAD de RSS (KiB) | RSS máximo (KiB) | Entrada (MiB/s) | Trece lecturas (MiB/s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · `b87b8031` | 485,243 | 24,475 | 10 424 | 8 | 10 504 | 14,058 | 182,752 |
| B · `07ac8865` | 490,916 | 22,535 | 10 430 | 10 | 10 496 | 13,895 | 180,640 |

Los cocientes se calcularon dentro de cada pareja como B/A. El [resumen exacto](evidencia-migracion/prefijo-confirmacion-0001/resumen.json) conserva las fracciones y los desgloses por orden. Las tablas redondean solo para la presentación.

| Orden | Parejas | Tiempo B/A mediano | MAD | RSS B/A mediano | MAD |
|---|---:|---:|---:|---:|---:|
| Ambos | 210 | 1,005345 | 0,052257 | 1,000384 | 0,001533 |
| AB | 105 | 1,005641 | 0,057711 | 1,000384 | 0,001152 |
| BA | 105 | 1,000865 | 0,044918 | 1,000384 | 0,001534 |

El [plan de confirmación](propuesta-confirmacion-migracion.md) mantiene el orden, los tamaños y las reglas de decisión. Las comparaciones con C, los intervalos, la potencia, los diagnósticos de dependencia y la lista de suplementos quedan pendientes del sellado de D. Estas cifras no cambian la serie siguiente ni autorizan a repetir una válida.

## Qué queda sellado

La [serie comprimida](evidencia-migracion/prefijo-confirmacion-0001/records/0000.json.gz) es una copia idéntica del archivo cerrado, con SHA‑256 `35d1705e73877a90a7710e984b3fb7793082d97495780db32792fc09ebd457a2`. La [cabeza de la primera ventana](evidencia-migracion/prefijo-confirmacion-0001/prefixes/0001.json) enlaza las seis entradas de la bitácora con la [identidad inicial](evidencia-migracion/validacion-controlador/f467172/preparacion.json), SHA‑256 `9fa31ad9ba7d357920b1e60df0ec19a1b5ca591ef0b30e0db81da9247a226314`. El [índice de huellas](evidencia-migracion/prefijo-confirmacion-0001/huellas.sha256) cubre las muestras, los registros de ejecución, las comprobaciones y sus resultados.

Este prefijo público está separado del directorio privado de trabajo. En este último se mantienen sin cambios la preparación, los ejecutables, las entradas y los archivos de la ventana. El [controlador](../bench/migration/blockctl.py) contrasta la identidad completa y revisa la cadena antes y después de cada tramo. La apertura siguiente debe enlazar la entrada sexta y continuar en el cursor 1. Cualquier cambio de identidad se conserva para revisión y detiene la combinación. El sello global `raw-seal.json` solo se creará al completar las 344 series.

### Diagnóstico separado de la salida de Bash

La orden del controlador devolvió [código 0](evidencia-migracion/prefijo-confirmacion-0001/ejecucion/salida.txt), guardado inmediatamente después de la ejecución. Su archivo tiene SHA‑256 `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa`. La [salida del controlador](evidencia-migracion/prefijo-confirmacion-0001/ejecucion/run.txt) y la consulta posterior de estado coinciden. El proceso exterior de Bash devolvió 1 al cerrar la sesión.

El [diagnóstico sin banco](evidencia-migracion/prefijo-confirmacion-0001/diagnostico-bash.json) reproduce ese 1 con Bash 5.2.37 de inicio de sesión, `SHLVL=1`, sin terminal, `set -e` y `exit 0` explícito. La traza muestra la llamada a `clear_console -q` durante el cierre. También se obtuvo 0 en dos controles, uno con salida implícita y otro al ejecutar Bash sin la opción de inicio de sesión. Desactivar `errexit` únicamente después de guardar el estado y antes de la salida explícita conservó tanto el código 0 como el 7 en controles separados. No se modificaron los ajustes globales ni la captura original. La serie se mantuvo íntegra.

## Comprobación sin medir

Desde la raíz del paquete, usar Python 3.12 con aserciones. El [verificador independiente](evidencia-migracion/prefijo-confirmacion-0001/verificar.py) comprueba la cadena, los dos lados y las 420 respuestas y reconstruye las tablas sin importar el controlador. Los [controles adicionales](evidencia-migracion/prefijo-confirmacion-0001/controles.py) contrastan el resultado con `Replay`, catorce campos y seis grupos de cocientes. En copias temporales detectaron [doce alteraciones](evidencia-migracion/prefijo-confirmacion-0001/controles.json), incluidas cinco en el enlace con una séptima entrada sintética.

```sh
set -eu
F=docs/evidencia-migracion/prefijo-confirmacion-0001
(cd "$F" && sha256sum --check huellas.sha256)
python3 -B "$F/verificar.py" | cmp - "$F/resumen.json"
python3 -B "$F/controles.py" | cmp - "$F/controles.json"
```

Si se dispone de la campaña en pausa o cerrada, la orden siguiente coteja además la identidad y el calendario, los bytes de la serie y su prefijo y el enlace de la apertura posterior si ya existe. `D` designa el directorio de confirmación completo. La reanudación futura seguirá el [protocolo de ventanas](../bench/migration/BLOQUES.md#durante-una-ventana-autorizada) sobre ese directorio, sin repetir la preparación.

```sh
python3 -B "$F/verificar.py" --campana "$D" | cmp - "$F/resumen.json"
```
