# Diagnóstico mínimo de dependencia `libm` en el generador propio

## Resultado

Una fuente Nexo pequeña que solo escribe `READY`, espera `GO`, escribe `WAITING` y vuelve a esperar no importa ninguna función de `libm`. Con el mismo archivo y el mismo perfil de ejecución, el generador propio 0.10 enlaza el ejecutable con `DT_NEEDED: libm.so.6`; 0.10 `--cc gcc` y bc58 no lo hacen.

El ejecutable del compilador 0.10 sí importa `sqrt` desde `libm.so.6`. El generador propio toma las dependencias dinámicas del ejecutable del compilador y las copia al nuevo ELF. El mapa adicional es `libm.so.6`, de 960 KiB virtuales, 136 KiB residentes, 18 KiB PSS y 8 KiB anónimos/privados sucios. No se observa crecimiento entre las barreras `READY` y `WAITING`.

## Identidades y reproducción

`space/idle_probe.n` tiene SHA-256 `2d5fead17e7f88fef984def661ed05099d3ebbcae69ade2e54dc9a72058743d9`. Los dos builds 0.10 usaron el ejecutable `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`, SHA-256 `7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7`; el build base usó `bc58b9b20bae1bdea09893579591d61b54f5f867`, SHA-256 `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910`. Los tres ejecutables resultantes, argv, salidas, códigos, revisiones y huellas constan en [idle-build-manifest.json](evidence/memory/idle-build-manifest.json).

Para reproducir, define `WORKTREE` como la raíz del checkout y `TMP` como una carpeta temporal nueva. Carga primero el entorno del pin elegido y ejecuta:

```sh
cd "$WORKTREE"
cd Nexo.Image/migration-66
mkdir -p "$TMP/idle-build"
export NEXO_CACHE=no PYTHONDONTWRITEBYTECODE=1
unset NEXO_PROPIO NEXO_UNIT
nexo version --json
sha256sum "$(command -v nexo)"
nexo build space/idle_probe.n --no-hot --stack 8 -o "$TMP/idle-own"
nexo build space/idle_probe.n --no-hot --stack 8 --cc gcc -o "$TMP/idle-gcc"
```

El build propio se hizo con el pin 0.10; para `idle-gcc` se repitió el mismo comando con `--cc gcc`. En una shell limpia se cargó bc58 y se ejecutó el primer build con salida `$TMP/idle-bc58`. En cada shell se comprobó la identidad real del compilador con `nexo version --json` y SHA-256. Para medir, desde el mismo directorio:

```sh
python space/idle_capture.py "$TMP/idle-results" \
  "own=$TMP/idle-own" "gcc=$TMP/idle-gcc" "bc58=$TMP/idle-bc58" \
  --cpu 0 --repetitions 3
```

La captura esperó `READY`, tomó `/proc/<pid>/smaps_rollup`, `status` y mapas, envió `GO`, repitió en `WAITING` y cerró con otro `GO`. Los 9 procesos terminaron con estado 0. No se usó Image ni ningún códec.

[elf_dynamic.py](space/elf_dynamic.py) lee `PT_DYNAMIC`, las cadenas y la tabla dinámica desde segmentos `PT_LOAD`; no depende de una sección `.dynamic`. También lee nombres/versiones de imports cuando el ELF expone `DT_HASH`. El primer control quitó cabeceras de sección de una copia del ELF propio, pero fue un no-op: `readelf -h` confirmó que el ELF de origen ya tenía `e_shoff=0` y cero secciones. Se conserva como intento inválido. El segundo control partió del ELF GCC con `e_shoff` no cero y 32 secciones, puso a cero esos campos y verificó cero secciones; el lector conservó `libc.so.6` en `DT_NEEDED`, y `readelf -Wd` leyó el segmento dinámico. Sus salidas están en `idle-gcc-no-sections-parser.json` y `idle-gcc-no-sections-readelf.out`. La salida comparativa está en [idle-elf-needed-v3.json](evidence/memory/idle-elf-needed-v3.json). El intento v1/v2 de atribución de versiones buscó por nombre y asignó mal `GLIBC_2.2.5`, compartido por libc y libm; la v3 usa el índice de `DT_VERSYM`. El control positivo sobre el propio compilador asigna `sqrt` y `GLIBC_2.2.5` a `libm.so.6`. El ELF mínimo enumera únicamente imports/versiones de libc y no depende de libm.

El recorrido del código fuente del pin 0.10 concuerda con el ELF: `toolchain.n` (`Machine`, líneas 420–445) obtiene `HostOf(/proc/self/exe)` y las bibliotecas cargadas por el propio compilador; `own/link.n` (`HostOf`, líneas 241–263) lee los `DT_NEEDED`; `Link` los vuelve a emitir desde `host.Needed` (líneas 642–647 y la escritura de tags dinámica más abajo). Así, el `libm` que necesita `nexo` por su import real de `sqrt` pasa al ejecutable generado aunque el programa no use matemáticas. En la ruta C, `toolchain.n` añade `-lm` a la orden de GCC; el enlazador del sistema omite esa dependencia sin referencia sin resolver.

## Memoria en reposo

Medianas de tres procesos por variante y fase, en KiB. RSS subió 4 KiB en los tres builds entre fases; la mediana anónima no cambió y no hay crecimiento que demuestre una fuga. `VmSize` incluye un agregado de mapas anónimos de 67,182,956 KiB, igual en los tres builds; `[anon]` agrupa varios mapas anónimos y no representa un único mapeo. La diferencia de tamaño virtual no procede de ese agregado: el build propio mapea 960 KiB de `libm.so.6` y suma 44 KiB de RSS en los mapas `[exe]`. `VmExe` de `status` es otra métrica; en propio es 24 KiB y no se debe confundir con el RSS agregado de `[exe]`.

| Build | Fase | RSS | PSS | Anónimo | Privado sucio | `VmHWM` | `VmSize` |
|---|---|---:|---:|---:|---:|---:|---:|
| 0.10 propio | READY | 892 | 234 | 152 | 152 | 892 | 67,186,404 |
| 0.10 propio | WAITING | 896 | 235 | 152 | 152 | 896 | 67,186,404 |
| 0.10 `--cc gcc` | READY | 748 | 208 | 136 | 136 | 748 | 67,185,440 |
| 0.10 `--cc gcc` | WAITING | 752 | 208 | 136 | 136 | 752 | 67,185,440 |
| bc58 | READY | 740 | 200 | 140 | 140 | 740 | 67,185,436 |
| bc58 | WAITING | 744 | 200 | 140 | 140 | 744 | 67,185,436 |

En el build propio, el mapa de `libm.so.6` aporta RSS 136, PSS 18, anónimo 8 y privado sucio 8; sus asignaciones no crecen entre fases. El proceso completo, incluido el generador propio, sube 4 KiB RSS entre fases en las tres variantes. Los otros builds no tienen mapa de libm. La diferencia de reposo está aislada en este ejecutable mínimo; no se extrapola a las diferencias mayores de la batería de Image. Este mínimo se reportó en [Nexo issue 101](https://github.com/Hackerprod/Nexo/issues/101).

## Capturas

La captura completa sincronizada, con argv, huellas, afinidad, stdout/stderr, códigos de salida, rollup, status y agregados por mapa, está en [idle-capture.json](evidence/memory/idle-capture.json). Los estados de la auditoría de Image y las guardas `-O/-OO` están en [memory-attempt-status.json](evidence/memory/memory-attempt-status.json). Las capturas `smaps` íntegras quedan en el temporal, fuera del corte. Los `readelf` y registros de build se conservan en `evidence/memory/`. Los prefijos privados de capturas de fallos anteriores se reemplazaron en copias de evidencia; las brutas se guardan aparte en el temporal.
