# Revisión D de la estabilidad de Nexo.Math

El [dictamen D-FAIL](../../../docs/validacion-estabilidad-66b077bf-d.md) corresponde al corte C `57e39644368df666b63b86563c3f97c0ffc486cc` y a la configuración SHA-256 `1701a9e4b5769c0a8098f17c5bcbd6ba3daf71409bceff0841fd45651fbeb035`. La reconstrucción usa las muestras y snapshots originales, el preflight fijado, las huellas de supervisión y los archivos diagnósticos publicados. Los resúmenes de C se cotejan por huella. Las estadísticas, cobertura y decisión salen de las filas crudas.

## Reconstrucción de los crudos

Requiere Python 3.11 o posterior y `zstd`. `D` es la ruta de este directorio y `T` un directorio temporal. La ejecución independiente se hizo con Python 3.12.14 en CPU 2.

```sh
(cd "$D" && sha256sum -c SHA256SUMS)
taskset -c 2 python3 -B "$D/reconstruir.py" >"$T/reconstruccion-publica.json"
```

El programa compara sus tiempos con el intervalo monotónico de cada bloque y devuelve las estadísticas exactas como fracciones en texto. Las MAD en porcentaje se incluyen para lectura y la decisión se toma con la fracción. Las referencias de filas usan numeración desde 1 y las posiciones dentro de cada ronda desde 0. Los RSS se conservan como máximos observados por participante. El p90 descriptivo usa rango próximo. La auditoría de Callgrind verifica los manifiestos internos de las cápsulas, lee `Ir` y los controles archivados y reproduce las dos réplicas de cada mínimo. En repetición cero coteja las huellas del índice publicado, que son la evidencia disponible en este árbol.

La ejecución D registrada en `reconstruccion.json` cotejó además los archivos originales con estas dos opciones:

```sh
taskset -c 2 python3 -B "$D/reconstruir.py" \
  --privado "$CONFIG_ORIGINAL" "$WAIT4_FIJADO" "$SUPERVISION_ORIGINAL" "$PILOTO_ORIGINAL" \
  --compiladores "$COMPILADOR_B87" "$COMPILADOR_66" >"$T/reconstruccion-cotejada.json"
```

La salida de la receta pública coincide con las secciones de reconstrucción de ese JSON. `cotejo_privado_saneado` e `identidad_local` se añaden al verificar los originales y los binarios disponibles localmente. Estas dos secciones publican solo huellas, resultados de cotejo e información de plataforma. El directorio puede verificarse sin acceder a los binarios u originales privados.

## Sondas sintéticas

Los ensayos ejercitan el lanzador de C3 con salidas sintéticas y el medidor Linux con procesos triviales de salida ordinaria y terminación por señal. Las sondas con `--wait4` usaron el binario fijado. La alternativa portable compila `wait4.c.original` con `cc` dentro del temporal y también se verificó. Se conservan los tres registros completos. Las sondas que reproducen fallos verifican el comportamiento observado en la revisión fijada. Si se corrige ese comportamiento, se deben actualizar sus expectativas.

```sh
taskset -c 2 python3 -B "$D/sondas.py" --temporal "$T"
taskset -c 2 python3 -B -O "$D/sondas.py" --temporal "$T"
```

Estos comandos ejecutan la revisión de evidencia y las sondas. La ejecución de los bancos, P05 y las campañas de C y D queda fuera de esta revisión.
