# Controles funcionales del banco Image

Este corte ejecutó `controls.py` en n0 para los 35 trabajos en bc58 y 66. No lanzó pilotos, no creó calendario formal ni empezó una serie. Los tiempos internos que aparecen en las salidas son campos del protocolo comprobados por el control funcional; no se usaron para calibrar ni comparar rendimiento.

## Identidades y resultados

El informe canónico [functional-controls-preflight.json](functional-controls-preflight.json) vincula el commit publicado `6fa84ec3ee00fbae2054c4f2af90668f12cd351a` con los hashes de `origin.py`, `jobs.py`, `instrument.py`, `controls.py`, `bank.py` y `sample.py`. `bank.runner()` cotejó sus bytes contra ese commit. Para cada lado, el informe incluye la revisión y SHA del compilador, SHA de los ejecutables A/T/F y launcher, SHA de fuentes y adaptador, los 17 hashes de entrada, retornos y huellas de stdout/stderr y resultados.

Los dos resultados completos son [controls-bc58-n0.json](controls-bc58-n0.json) y [controls-66-n0.json](controls-66-n0.json). Cada uno contiene las 35 claves; sus bytes y resultados son iguales entre lados. Los registros brutos de consola permanecen íntegros en el temporal de trabajo y sus hashes están en el informe.

## Calendario inviolable

El preflight estático verificó las 35 claves en el orden publicado por `jobs.py`, 26 rondas y 910 parejas con el digest `1a71fa289fac0c6b307c52463b6392ba8f9844c334d6f73172e528cc59443523`. No creó `calendar.json`, no derivó tamaños de calibración y no ejecutó ninguna fila de serie.

## Reproducción

Desde la raíz del checkout, sustituye `$R` por la raíz del repositorio y `$T` por una carpeta temporal privada que contenga las copias preparadas `preflight/L` y `preflight/R`. No reutilices una carpeta con resultados.

```sh
cd Nexo.Image/migration-66
source "$R/entorno-bc58b9b.sh"
export NEXO_CACHE=no PYTHONDONTWRITEBYTECODE=1 NEXO_STABLE_REV=bc58b9b20bae1bdea09893579591d61b54f5f867
unset NEXO_PROPIO NEXO_UNIT
nexo version --json
sha256sum "$(command -v nexo)"
python -B controls.py "$T/preflight/L" > "$T/controls-bc58.stdout" 2> "$T/controls-bc58.stderr"
```

Para el otro lado, inicia un shell limpio, usa `source "$R/entorno-66b077bf.sh"`, fija `NEXO_STABLE_REV=66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`, verifica versión y SHA y ejecuta el mismo comando con `"$T/preflight/R"`. El control valida las fuentes/exportación, banco, datos, resultados semánticos, archivos volcados y oráculos de cada trabajo.

Las huellas de scripts y salidas se verifican desde la raíz del checkout con [controls-preflight-SHA256SUMS](controls-preflight-SHA256SUMS).
