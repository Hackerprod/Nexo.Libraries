# Nexo.Math 0.1.0 · instrumento de disponibilidad para CPU 3

**Estado de C pendiente de revisión independiente.** El [apéndice de A](propuesta-disponibilidad-migracion.md) y el [PASS de diseño de B](validacion-propuesta-disponibilidad-migracion.md) fijan una comprobación previa a la segunda ventana. El código y los controles se publican antes de fijar la reserva. No se ejecutó la sonda real, no se abrió otro tramo y no se modificaron el banco, el acta ni la biblioteca. Siguen pendientes los 36 casos.

[El cierre 0001](ventana-0001-migracion.md) conserva el primer cierre por presión. Durante sus cuatro intentos CPU 3 registró un 31,92 % de tiempo sustraído. En reposo entre 002 y 003 registró un 0,30 %, seguido por un 32,67 % en el tercer intento. Para acreditar otra oportunidad interesa la presión bajo carga en esa misma CPU.

| Registro | SHA-256 |
|---|---|
| [Plan del banco](../pruebas/resultados/migracion/series/compilador/plan.json) | `f3eca033899f59e1117797520f2148484e892b69eaf8ae90d7dc4cd96aabc6fa` |
| [Enmienda](../pruebas/resultados/reanudacion/enmienda/enmienda.json) | `10c916fa14f475fcdeeb818c120738c74aa5a46fc2b8ac831952e551926b7ef6` |
| [Cierre 0001](../pruebas/resultados/reanudacion/tramos/0001/cierre.json) | `7759ca045c1e0c389f9bc0d4c5f08e6f908f7d5594522f8a2746e5f19713f8aa` |
| [Instrumental, reglas y huellas por archivo](../pruebas/resultados/disponibilidad/instrumental.json) | `f24ae9af1095736fa7b011999e69655cb61e944fb2b5b8269ac21626db8f20ee` |
| [Pruebas con datos ficticios](../pruebas/resultados/disponibilidad/controles.json) | `5eebe57878d40a316f9d532a95a0d6d87327fb3fa946ed031c4b300e55c9e7b7` |

## Qué acredita una oportunidad

[La sonda](../pruebas/disponibilidad/sonda.py) fija un único hilo de CPython 3.12 en CPU 3. Suma los enteros de 1 a n módulo 2⁶⁴ en lotes de 4.096. El cálculo usa enteros y es independiente de las matrices, los ejecutables y los tiempos de Math. Cada intervalo termina en el primer lote en que `monotonic_ns` alcanza 30 segundos desde la captura anterior. Hay una frontera intermedia común. Se guardan el reloj, n y la suma de la frontera y del lote inmediatamente anterior.

[El lector](../pruebas/disponibilidad/expediente.py) recalcula la suma con `n × (n+1) // 2` módulo 2⁶⁴. Comprueba los pasos de lote, las dos marcas que delimitan cada umbral, UTC, CPU efectiva, afinidad, número de hilos y huellas de intérprete, equipo, grupo y arranque. La huella de arranque empieza en el manifiesto de reserva. La ventana 0001 carecía de esa huella. Se conservan en bruto la línea `cpu3` de `/proc/stat`, `cpu.max` y `cpu.stat`. `CLK_TCK` es el número de ticks por segundo que comunica el sistema.

[Las comparaciones](../pruebas/disponibilidad/criterios.py) utilizan enteros en cada intervalo por separado. D es su duración en ns y T suma las diferencias de los ocho contadores entre `user` y `steal`, sin duplicar invitados.

- La duración debe estar entre 30 y 31 segundos inclusive. T debe ser positivo y cumplir `20 × abs(T × 10⁹ − D × CLK_TCK) < D × CLK_TCK`.
- Se exige `4 × (Δuser + Δnice) ≥ 3T`, `100 × (Δidle + Δiowait) ≤ T` y `5 × Δsteal < T`. La igualdad en el último límite impide continuar.
- La cuota debe permanecer en `400000 100000`. Los incrementos de `nr_throttled` y `throttled_usec` deben ser cero. Los contadores completos no pueden retroceder.

Una oportunidad termina en cuanto falla un intervalo. La decisión nunca usa las operaciones por segundo, el signo del resultado, la dispersión de Math ni el comportamiento de otra CPU. Una captura no íntegra, un cambio de entorno o una suma inválida bloquean la continuación para revisión. La sonda solo caracteriza dos intervalos concretos. La afinidad no reserva un procesador físico y los contadores agregan toda la actividad de esa CPU.

## Controles previos sin sonda real

Dos ejecuciones independientes produjeron archivos de controles e instrumental idénticos byte por byte. Se probaron 18 casos de límites y 67 rechazos por su causa específica. En una primera preparación, el ejemplo de 31 s colocaba el reloj del lote precedente a 30,998 s. El lector lo rechazó por haber pasado ya la primera frontera. Se corrigió el ejemplo a 29,998 s y se conservó el requisito de la primera frontera.

| Prueba a 100 ticks por segundo | Resultado |
|---|---|
| 30 s, 599 sustraídos y 2.401 de usuario en ambos intervalos | Disponibilidad en ambos |
| 30 s, 600 sustraídos y 2.400 de usuario en el primero o en el segundo | Rechazo inmediato en el intervalo afectado |
| Totales de 2.851 y 3.149 en 30 s | Admitidos |
| Totales de 2.850 o 3.150 en 30 s | Rechazados |
| 2.250 de usuario más `nice`, 30 de inactividad más espera, 3.000 en total | Admitidos en los límites inclusivos |
| Un tick menos de ocupación o uno más de inactividad | Rechazados |
| Aumento de cualquiera de los dos contadores de limitación en cualquier intervalo | Rechazado |

Los cuatro ensayos de caducidad usaron una función ficticia y un reloj simulado. Hubo una única entrada al cuerpo a 119.999.999.999 ns desde la última captura. A 120.000.000.000 ns, a 120.000.000.001 ns y al cruzar el límite entre la comprobación previa y la entrada, no se ejecutó el cuerpo. Se rechazaron un segundo consumo y un segundo escritor.

La [transición simulada](../pruebas/disponibilidad/transicion_simulada.py) construyó cuatro intentos ficticios en una copia de lectura de la cadena hasta 0001. El lector congelado conservó sus cuatro selecciones ficticias, aplicó la pausa simulada y bloqueó la continuación al segundo cierre por presión. Ninguna de esas selecciones pertenece a la comparación real. Otra cadena agotó las dos oportunidades al caducar la primera y fallar el primer intervalo de la segunda.

Se volvió a auditar el cierre real 0001 con sus 240 hijos y ocho eventos, y se cotejó el entorno con las tres identidades y los 72 extremos del plan. La huella de entorno excluye la afinidad de la comprobación previa, restringida a CPU 4. [D6](../pruebas/resultados/disponibilidad/destinos.json) verificó 18 lanzadores, la reproducción externa y el rechazo del bloqueo obsoleto. [Siete guardas adicionales](../pruebas/resultados/disponibilidad/guardas.json) rechazaron rutas internas, relativas, ascendentes y con enlaces, incluso en los argumentos de banco y de originales. La copia del proyecto conservó contenido y fechas de modificación.

Desde `Nexo.Math/`, con el mismo CPython y un directorio temporal externo, se pueden reproducir [las pruebas sintéticas](../pruebas/disponibilidad/sinteticos.py). Se emplean instantes y recursos ficticios. El ensayo de entrega copia los registros de 0001 a un destino temporal y construye allí filas sintéticas. El programa de pruebas no importa el módulo de la sonda real ni llama a `cadena.medir`.

```sh
set -eu
RUTA=pruebas/disponibilidad/disponibilidad.py
DATOS=pruebas/resultados/disponibilidad
PRUEBAS=$(mktemp -d)/pruebas
python -B "$RUTA" "$PRUEBAS" pruebas
cmp "$PRUEBAS/controles.json" "$DATOS/controles.json"
cmp "$PRUEBAS/instrumental.json" "$DATOS/instrumental.json"
```

## Cómo fijar y publicar la reserva después de D

[El lanzador](../pruebas/disponibilidad/disponibilidad.py) trabaja con tres directorios externos separados. `ORIGINAL` conserva los artefactos y extracciones del [banco](acta-reanudacion-migracion.md#reproducir-antes-de-medir). `BANCO` conserva `acta/`, `enmienda/` y `tramos/0001/` de la continuación. `REGISTRO` será el directorio nuevo y exclusivo de disponibilidad. Para la preparación y la operación real se utilizan las seis variables `MATH_CLI_*` y `MATH_REF_*` del entorno original. El modo `comprobar` coteja los artefactos y vuelve a auditar la cadena sin observar la presión ni iniciar el banco.

```sh
REGISTRO=$(mktemp -d)/registro
python -B "$RUTA" "$REGISTRO" comprobar --banco "$BANCO" --original "$ORIGINAL"
```

Después de la revisión favorable se fijará `PASS_D` en el identificador completo de la revisión independiente. El coordinador proporcionará por anticipado las dos franjas distintas, en orden, con marcas UTC ISO 8601. En cada franja se admite iniciar el control desde su comienzo inclusive hasta el final exclusivo. Los límites son de apertura. La reserva exclusiva cubre la sonda y todo el tramo que llegue a abrirse, sin tope artificial ni otras cargas.

```sh
python -B "$RUTA" "$REGISTRO" reservar --banco "$BANCO" --original "$ORIGINAL" \
  --revisión "$PASS_D" --primera "$DESDE_1" "$HASTA_1" --segunda "$DESDE_2" "$HASTA_2"
sha256sum "$REGISTRO/reserva.json"
```

[El manifiesto](../pruebas/disponibilidad/entorno_sonda.py) enlaza código, reglas, plan, enmienda, cierre anterior, siguiente clave, revisión independiente y agenda. Registra por huella los tres directorios originales y las identidades sin publicar sus rutas locales. Se publicará una copia exacta de `reserva.json` en `pruebas/resultados/disponibilidad/` y su SHA-256 antes de la primera oportunidad. La preparación no ejecuta la sonda. La identidad del arranque se fija en este paso y se exige en todas las capturas.

## Única orden para la sonda y la entrega

Solo con la publicación, la autorización expresa para control y medición y la reserva en vigor, se podrá usar la siguiente orden con la máscara inicial 0–4. En la primera oportunidad `N` vale 1 y `ULTIMO` es la huella `RESERVA` del manifiesto publicado. Si la primera no habilita el tramo, se libera la reserva. La segunda, en la franja distinta ya prefijada y tras nueva autorización, usa `N=2` y el SHA-256 del primer `cierre.json` de disponibilidad.

```sh
python -B "$RUTA" "$REGISTRO" usar --banco "$BANCO" --original "$ORIGINAL" \
  --reserva "$RESERVA" --último "$ULTIMO" --número "$N"
```

[La operación](../pruebas/disponibilidad/operacion.py) toma un bloqueo exclusivo sobre ambos registros, verifica la continuidad y crea un subdirectorio nuevo en `controles/`. Guarda la orden, la identidad y cada captura antes de evaluarla. Sincroniza archivos y directorios. Restaura la máscara completa y verifica el sello antes de consumir una pareja favorable. No se repite un control cerrado ni se acepta una copia del directorio para iniciar otra oportunidad. Una interrupción sin cierre o un fallo de integridad exige detener y revisar.

La primera pareja favorable solo puede usarse una vez. El recibo `consumo.json` conserva el instante monotónico efectivo de entrada a la [función original](../pruebas/reanudacion/cadena.py) mediante el evento de llamada de CPython. Se desactiva el observador en la propia entrada, antes del cuerpo del medidor. Si ya han transcurrido 120 s desde la última captura, la oportunidad caduca sin iniciar mediciones. El lector comprueba el vínculo del recibo con el sello y, cuando corresponde, con los registros y la salida del tramo 0002.

Se conserva la clave C, `compilador`, etapa 0, CPU 3, `MM-256x256x256-nueva`, intento 1, 190 ms y cero excesos. El control de disponibilidad no consume intentos de Math ni reinicia el contador de presión. Siguen vigentes todos los rechazos y el [protocolo de las series](propuesta-reanudacion-migracion.md), incluida la pausa de 60 s. Un segundo cierre por presión deja la cadena de Math bloqueada aunque el cierre muestre una clave informativa. Reabrir exigiría un acta distinta con evidencia de mejora, validación independiente y autorización.

## Leer los controles sin ejecutar la sonda

Para auditar, usar una copia externa de la reserva y los controles en `REGISTRO`, y del acta, la enmienda y los tramos correspondientes en `BANCO`. `ULTIMO` es el SHA-256 del último cierre de disponibilidad. Antes del primer control se usa la huella de reserva. El lector consume los archivos en orden, vuelve a calcular cada intervalo y contrasta el estado final con la cadena de Math.

```sh
estado=0
python -B "$RUTA" "$REGISTRO" auditar --banco "$BANCO" \
  --reserva "$RESERVA" --último "$ULTIMO" || estado=$?
printf '%s\n' "$estado"
```

El código 2 indica pendientes o bloqueo. El 1 indica fallo de integridad o diagnóstico necesario. Ningún control favorable por sí solo cierra la comparación. Si se agotan ambas oportunidades se suspenderán los sondeos hasta disponer de autorización nueva y evidencia externa de un cambio efectivo de contención en la misma máquina, arranque, CPU, entorno y cuota. Esperar otro horario o ver poco tiempo sustraído en reposo resulta insuficiente.
