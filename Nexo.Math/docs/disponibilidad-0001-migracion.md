# Nexo.Math 0.1.0 · primer control de disponibilidad en CPU 3

**30 de diciembre de 2026 · oportunidad 1 de 2 agotada.** El primer intervalo registró un 67,03 % en modo usuario y un 32,57 % de tiempo sustraído. Incumplió ambos límites. Se selló la sonda y se liberó la reserva sin ejecutar el segundo intervalo ni abrir el tramo 0002 de Math. La comparación sigue inconclusa, con **0 de 36 casos seleccionados**.

El [instrumento](instrumental-disponibilidad-migracion.md) de `7b9b9c5e93cc4f80a89ceb4f91a0c77732521527` recibió el [PASS de D](validacion-instrumental-disponibilidad-migracion.md) en `8ef6f4eee104b0ff8b18ffe2d7a53f4cef5528e9`. El corte `01070053f1c3a6114bcd58601ae94283876d78ea` fijó las dos franjas antes de la primera oportunidad. La primera admitía aperturas de 10:16 a 11:00 UTC. El control comenzó a las 10:16:13,848 y cerró a las 10:16:44,014 UTC, bajo reserva exclusiva.

| Registro | SHA-256 |
|---|---|
| [Reserva](../pruebas/resultados/disponibilidad/reserva.json) | `b7e519a1d0d3900f2ca270c4d8d38875857b321fe6834e8eefbd306cd739df4d` |
| [Inicio y orden](../pruebas/resultados/disponibilidad/controles/0001/inicio.json) | `c414138719c70d6d841a7b57e77811f269102df9f855470099b1945e5d708708` |
| [Capturas originales](../pruebas/resultados/disponibilidad/controles/0001/capturas.jsonl) | `fcac5699b9af2bfe10a6e0516aba6d0ff306f7a390d783c4b3ababa9877ff682` |
| [Diagnóstico sellado](../pruebas/resultados/disponibilidad/controles/0001/sello.json) | `1c5fdfaf6c435c749c72a0cf2400ea2019a5f97abdd5cd3d33b89c9d3008ed9d` |
| [Salida](../pruebas/resultados/disponibilidad/controles/0001/salida.txt) | `2dae60b7a9e17a96217b85c7e1b1e21a5c6bb70408509ef68ed168f80d45f33c` |
| [Errores, archivo vacío](../pruebas/resultados/disponibilidad/controles/0001/error.txt) | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| [Cierre del control 0001](../pruebas/resultados/disponibilidad/controles/0001/cierre.json) | `b340bb7bfa5ec9be2a0d2a2c8783cd1843e99aa83527e43620b5608a0c991ea1` |

## Comprobaciones del primer intervalo

Las huellas de máquina, arranque, grupo, entorno e intérprete correspondieron a la reserva. Un hilo de CPython 3.12.14 quedó fijado a CPU 3 durante las dos capturas. La máscara inicial 0–4 se recuperó antes de sellar. Las sumas coincidieron con `n × (n+1) // 2` módulo 2⁶⁴. El lote precedente acabó 50.941 ns antes de los 30 s y el siguiente, de 4.096 enteros, 63.337 ns después.

| Lectura | Duración acumulada en ns | n | Suma acumulada |
|---|---:|---:|---:|
| Inicio | 0 | 0 | 0 |
| Lote anterior | 29.999.949.059 | 681.734.144 | 232.380.721.888.573.440 |
| Primer límite | 30.000.063.337 | 681.738.240 | 232.383.514.280.017.920 |

Los incrementos de `cpu3` en el orden de `/proc/stat` fueron `2013 0 11 0 0 0 1 978 0 0`. Los ocho primeros suman 3.003 ticks. El [apéndice de A](propuesta-disponibilidad-migracion.md) y su [validación de B](validacion-propuesta-disponibilidad-migracion.md) exigen cumplir todas las condiciones en cada intervalo por separado.

| Condición | Observación | Resultado |
|---|---|---|
| Duración entre 30 y 31 s | 30,000063337 s | Cumple |
| Total a menos del 5 % del esperado | 3.003 frente a 3.000,0063337 a 100 ticks/s | Cumple |
| Usuario más `nice` al menos 75 % | 4 × 2.013 = 8.052, inferior a 3 × 3.003 = 9.009 | Falla |
| Inactividad más espera hasta 1 % | 0 ticks | Cumple |
| Tiempo sustraído inferior al 20 % | 5 × 978 = 4.890, superior a 3.003 | Falla |
| Cuota fija sin limitación adicional | `cpu.max` en `400000 100000`, `nr_throttled` en 8.261 y `throttled_usec` en 218.089.462 | Cumple |

## Relectura sin carga y estado pendiente

Desde `Nexo.Math/` se reprodujo la decisión sobre una copia externa de los registros. Estas órdenes solo auditan la primera oportunidad. El lector vuelve a calcular el diagnóstico y lo contrasta con el [cierre de Math 0001](../pruebas/resultados/reanudacion/tramos/0001/cierre.json).

```sh
set -eu
C=pruebas/resultados/disponibilidad
A=pruebas/resultados/reanudacion
L=$(mktemp -d)
mkdir -p "$L/registro/controles" "$L/banco/tramos"
cp "$C/reserva.json" "$L/registro/"
cp -a "$C/controles/0001" "$L/registro/controles/"
cp -a "$A/acta" "$A/enmienda" "$L/banco/"
cp -a "$A/tramos/0001" "$L/banco/tramos/"
estado=0
python -B pruebas/disponibilidad/disponibilidad.py "$L/registro" auditar \
  --banco "$L/banco" \
  --reserva b7e519a1d0d3900f2ca270c4d8d38875857b321fe6834e8eefbd306cd739df4d \
  --último b340bb7bfa5ec9be2a0d2a2c8783cd1843e99aa83527e43620b5608a0c991ea1 || estado=$?
test "$estado" = 2
```

El código 2 indica trabajo pendiente. El lector devolvió el mismo estado que la ejecución real, sin error de integridad.

```json
{
  "último": "b340bb7bfa5ec9be2a0d2a2c8783cd1843e99aa83527e43620b5608a0c991ea1",
  "previo_ns": 28255078659074,
  "acción": "sin disponibilidad",
  "tramo": null,
  "siguiente": 2,
  "bloqueo": false
}
```

La [primera ventana de Math](ventana-0001-migracion.md) conserva un cierre por presión, con SHA-256 `7759ca045c1e0c389f9bc0d4c5f08e6f908f7d5594522f8a2746e5f19713f8aa`. Siguen pendientes 26 inicios en CPU 3 y se conservan los diez casos anteriores para las contingencias. La próxima clave sigue siendo C, `compilador`, etapa 0, CPU 3, `MM-256x256x256-nueva`, intento 1, 190 ms y cero excesos. No se ha modificado el producto.

Al cierre queda pendiente repetir D6 en una copia con este registro, incluidos los 18 lanzadores, las siete guardas y el cotejo con los dos informes del instrumental. La segunda y última oportunidad exige terminar esas comprobaciones, publicar el primer control y obtener otra autorización exclusiva tras el trabajo intermedio de Compression. La apertura debe ocurrir el 30 de diciembre de 2026 a partir de las 13:30 UTC y antes de las 15:30 UTC. Para `--último` se usará el cierre de **disponibilidad** de la tabla inicial.

Solo dos intervalos válidos permitirían entregar el control a Math una vez, antes de 120 s desde la última captura. Si tampoco se habilita el segundo tramo, se suspenderán las sondas hasta acreditar un cambio efectivo de contención en el mismo entorno y obtener nueva autorización. Si el tramo se abre y termina por presión, la cadena de Math quedará bloqueada según el [protocolo de continuación](propuesta-reanudacion-migracion.md).
