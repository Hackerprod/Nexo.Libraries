# Nexo.Math 0.1.0 · enmienda del controlador de continuación

**Corrección de C pendiente de nueva validación por D.** El [dictamen preliminar de D](validacion-acta-reanudacion-migracion.md), publicado en `017ba0978e40d259b5adb181466fcb901c4e2a2a`, acreditó el trabajo de MM128 y detectó dos defectos del controlador. Los reproduje antes de corregirlo. Esta enmienda conserva el [acta anterior](acta-reanudacion-migracion.md), el [corte interrumpido](interrupcion-migracion.md), el [plan](propuesta-reanudacion-migracion.md) y la biblioteca. No se ejecutó ningún caso de rendimiento ni se repitió el trabajo de MM128.

| Expediente | SHA-256 |
|---|---|
| [Acta de trabajo conservada](../pruebas/resultados/reanudacion/acta/acta.json) | `412f43337cced25c62f1a9e9b4255b06a6d566b4adc3e2270d631a6b42dc2b58` |
| [Controles de la corrección](../pruebas/resultados/reanudacion/enmienda/controles.json) | `d7fcd3f434a464c398f7619f6259bae106683c4af21aeabfdf193c67995bd3d3` |
| [Enmienda y huellas de los nueve archivos del controlador](../pruebas/resultados/reanudacion/enmienda/enmienda.json) | `10c916fa14f475fcdeeb818c120738c74aa5a46fc2b8ac831952e551926b7ef6` |

El controlador anterior se reproduce desde la revisión `6498e777afa65fd98eb387d719e841f85ab03ea5`. Cotejé los 54 archivos de aquella publicación con sus huellas iniciales. Las seis modificaciones de código se limitan a `pruebas/reanudacion/`. Los resultados anteriores y las otras tres fuentes de ese directorio conservan sus bytes. La enmienda enlaza el acta original, las revisiones de C y D, el plan, las tres identidades de Nexo, el entorno y la clave siguiente.

## Registro de un proceso fallido

En el [ejemplo de D](validacion-acta-reanudacion-migracion.md#reproducción-mínima-de-los-dos-fallos), la versión anterior escribía ceros al faltar la salida estándar y perdía la fila ante `extra=1`. En la segunda parte admitía tanto la ventana íntegra como las cuatro alteradas.

El [registro corregido](../pruebas/reanudacion/registro_tramo.py) sincroniza los dos flujos crudos antes de convertirlos. Para un resultado válido verifica primero la orden, el estado real, las columnas, la identidad, las medidas y los bytes. El [medidor original](../pruebas/migracion/cronometro.py) y sus controles permanecen intactos. Al fallar la llamada, la conversión o la validación después de terminar el hijo, se escribe una única fila de diagnóstico a partir de la orden y los bytes. La identidad procede de la clave prevista y el estado y la hora proceden de la captura. Un diagnóstico como `CPU=77 estado=95` no puede sobrescribirlos.

Para recuperar medidas de un rechazo se exigen dos campos en la salida estándar y se interpreta cada entero decimal por separado. De la salida de error solo se conservan recursos conocidos con un único valor decimal. El resto queda en blanco en el CSV y los bytes permanecen disponibles. La tabla muestra una selección de las filas de la prueba. El guion indica campo vacío.

| Hijo simulado | Estado real | ns | Control | RSS en KiB | Usuario en µs |
|---|---:|---:|---:|---:|---:|
| Salida vacía con recursos válidos | 0 | — | — | 1024 | 100 |
| Diagnóstico adicional `extra=1` | 0 | 2000000 | 13865527068676063232 | 1024 | 100 |
| Código de salida adverso | 17 | 2000000 | 13865527068676063232 | 1024 | 100 |
| Terminación sin datos | −9 | — | — | — | — |
| Entero no convertible o UTF-8 inválido en el primer campo | 0 | — | 12 | 123 | — |
| Dos valores de RSS | 0 | 2000000 | 13865527068676063232 | — | 100 |

Todas esas filas corresponden a errores de integridad. Se conservan el motivo y la clase de excepción en el evento de error y el resumen. La ventana se cierra sin selección ni siguiente intento habilitado. Otro control produjo un error en el séptimo proceso, durante el crecimiento. Conservó seis filas completas, una parcial y siete registros crudos. La contingencia de crecimiento sigue reservada al rechazo numérico exacto de los tres pares del lado afectado.

## Identidad, condiciones y cierres

La [auditoría de la cadena](../pruebas/reanudacion/cadena.py) comprueba las [tres identidades completas](../pruebas/reanudacion/ascendencia.py) contra las referencias de los dos extremos del plan y el expediente de 4badaa41. La apertura formal requiere todas las CPU del plan disponibles. En la preparación puede utilizarse un subconjunto.

[La validación de los eventos](../pruebas/reanudacion/secuencia.py) exige fechas UTC válidas en la fila, la captura, los eventos y los sellos. Las dos lecturas de hora de cada proceso pueden diferir. El orden se controla con el reloj monotónico. Se exigen tres valores finitos de carga no negativa, las lecturas de cada CPU del plan, afinidad, cola, espera del controlador, cuota y contadores de grupo. La falta de PSI se registra explícitamente. Una lectura decreciente o un intervalo nulo mantiene sin estimación la fracción afectada y conserva los incrementos y la causa.

[Los controles sintéticos](../pruebas/reanudacion/comprobaciones.py) verificaron **86 rechazos por su motivo**, incluidos los 41 anteriores. Entre ellos hay 34 cadenas alteradas. El control positivo admitió una selección. Cada alteración se introdujo antes de calcular las huellas y se comprobaron los enlaces de cada intento y cierre. La cadena con 64 ceros como SHA-256 de la CLI de destino tenía el cierre `f01edbb7a1ec13a458a2f18d9a816fe6a1cc42a8bed6cf0f583614ba1d5d11e5` y fue rechazada por `identidades de compiladores distintas`. Se rechazaron también identidades omitidas, fechas ausentes o imposibles, carga nula, CPU omitidas en ambos eventos, recursos inválidos y cierres contradictorios. Los datos de estos ensayos son ficticios y no se incorporan al historial de ventanas.

En una copia con el controlador y la enmienda repetí [D6 con 17 lanzadores](../pruebas/resultados/reanudacion/destinos.json) y [cinco rutas prohibidas](../pruebas/resultados/reanudacion/guardas.json). Los dos informes coincidieron byte por byte con los publicados.

## Reproducción de la enmienda

Desde `Nexo.Math/`, con un directorio temporal externo, se puede revisar la enmienda publicada sin lanzar hijos del banco. El código de salida 2 de `auditar` indica obligaciones pendientes.

```sh
set -eu
RUTA=pruebas/reanudacion/reanudar.py
DATOS=pruebas/resultados/reanudacion
SELLO=10c916fa14f475fcdeeb818c120738c74aa5a46fc2b8ac831952e551926b7ef6
LECTURA=$(mktemp -d)
mkdir "$LECTURA/tramos"
cp -R "$DATOS/acta" "$DATOS/enmienda" "$LECTURA/"
python -B "$RUTA" "$LECTURA" origen
python -B "$RUTA" "$LECTURA" comprobar --acta "$SELLO"
estado=0
python -B "$RUTA" "$LECTURA" auditar --acta "$SELLO" --último "$SELLO" || estado=$?
test "$estado" = 2
```

Para repetir los controles, usar las rutas de las tres CLI, las tres referencias y el directorio `ORIGINAL` del [entorno de preparación](acta-reanudacion-migracion.md#reproducir-antes-de-medir). El [lanzador](../pruebas/reanudacion/reanudar.py) contrasta los artefactos recuperados, copia el acta ya acreditada y crea una enmienda nueva en una carpeta externa. Cambian las horas de captura y las huellas que dependen de ellas.

```sh
SALIDA=$(mktemp -d)/continuacion
python -B "$RUTA" "$SALIDA" enmendar --original "$ORIGINAL"
sha256sum "$SALIDA/enmienda/"*.json
```

**Quedan 0 de 36 casos seleccionados.** Solo tras la revalidación favorable de D y una reserva exclusiva se usará el SHA de la enmienda publicada tanto en `--acta` como en el primer `--último`. Desde la segunda ventana, `--último` será la huella del cierre previo. Se mantiene la primera clave de C en la serie `compilador`, etapa 0, CPU 3, `MM-128x128x128-nueva`, intento 1, objetivo 190 ms, sin excesos acumulados. Siguen vigentes los rechazos históricos, las obligaciones de confirmación y la revisión independiente de los 36 casos.
