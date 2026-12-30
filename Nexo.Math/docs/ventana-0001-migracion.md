# Nexo.Math 0.1.0 · primera ventana de continuación

**Dictamen provisional de C, 30 de diciembre de 2026.** La ventana se cerró por presión tras cuatro intentos completos en CPU 3. Los casos 9 y 10 agotaron la etapa 0 por dispersión. La comparación sigue inconclusa, con **0 de 36 casos seleccionados**. No se modificaron el producto, los ejecutables, las entradas, las reglas ni las observaciones anteriores.

La [revalidación de D](validacion-acta-reanudacion-migracion.md#revalidación-independiente-de-la-enmienda) en `8f84bb224d0a7538ac16b48ee2d78ff7b3871962` permitió reanudar con la [enmienda](enmienda-acta-reanudacion-migracion.md) sobre las mismas fuentes de `142e0be`. El [inicio](../pruebas/resultados/reanudacion/tramos/0001/inicio.json) conserva las tres identidades, el plan, el entorno, la máscara inicial 0–4 y la ausencia de plazo de reserva. Durante el cálculo se fijó CPU 3 y un hilo por biblioteca.

| Registro de la ventana | SHA-256 |
|---|---|
| [Inicio](../pruebas/resultados/reanudacion/tramos/0001/inicio.json) | `dc56f0304cc855eb1c439927304f7fad770e6aa1db0d8c3deec3e6e6dd57ac15` |
| [Pausa](../pruebas/resultados/reanudacion/tramos/0001/pausa-002.json) | `57b4acf5f9ce5023f214e8134ec672e453386c0cc936622ec316a13784ca90e3` |
| [Cierre y pendientes](../pruebas/resultados/reanudacion/tramos/0001/cierre.json) | `7759ca045c1e0c389f9bc0d4c5f08e6f908f7d5594522f8a2746e5f19713f8aa` |
| [Salida del controlador con las huellas de cada intento](../pruebas/resultados/reanudacion/diagnostico/0001/salida.txt) | `efaf1112359468a56b602bb72a43773020883eca5386df6083ed6a44bf6f0b2c` |

## Qué se ejecutó y por qué se descartó

X es b87b8031 e Y es 07ac8865. Cada directorio de intento conserva `muestras.csv`, las órdenes y flujos completos de `crudos.jsonl`, dos eventos en `condiciones.jsonl` y el sello enlazado a su predecesor. Los 240 procesos comprenden 16 calentamientos, 8 calibraciones, 24 controles de crecimiento y 192 procesos de serie. Pasaron las comprobaciones de identidad, control por bits, recursos y orden. Ningún mínimo de la serie bajó de 100 ms. En los cuatro intentos la desviación absoluta mediana relativa superó el 5 % en ambos lados.

| Sello | Operación | Objetivo en ms | Repeticiones | Hijos | Mínimo en ms | MAD X | MAD Y | Decisión |
|---|---|---:|---:|---:|---:|---:|---:|---|
| [001](../pruebas/resultados/reanudacion/tramos/0001/001/sello.json) | MM128 nueva | 190 | 312 | 58 | 157,90 | 13,50 % | 8,24 % | Repetir |
| [002](../pruebas/resultados/reanudacion/tramos/0001/002/sello.json) | MM128 nueva | 320 | 474 | 58 | 232,97 | 10,22 % | 10,05 % | Inconcluso en CPU 3 |
| [003](../pruebas/resultados/reanudacion/tramos/0001/003/sello.json) | MM256 con reuso | 190 | 30 | 58 | 109,59 | 14,26 % | 15,04 % | Repetir |
| [004](../pruebas/resultados/reanudacion/tramos/0001/004/sello.json) | MM256 con reuso | 320 | 78 | 66 | 282,26 | 8,77 % | 6,37 % | Inconcluso en CPU 3 |

En los tres primeros intentos el primer cociente de crecimiento bastó en cada lado. En [004](../pruebas/resultados/reanudacion/tramos/0001/004/muestras.csv) hubo tres pares de 78 y 156 productos en cada lado. Los cocientes de X fueron 1,2782, 1,4014 y 2,6862. Los de Y fueron 2,7130, 2,0385 y 2,0801. Las medianas 1,4014 y 2,0801 cumplieron la regla de crecimiento. El rechazo de este intento corresponde a la dispersión de los bloques.

## Presión de la CPU y pausa

Entre las 08:24:58,546 y las 08:27:23,773 UTC transcurrieron 145,227 s. Los intervalos de los cuatro intentos sumaron 85,127 s. La pausa duró 60,003 s según el reloj monotónico. Cada activación se produjo tras dos intentos consecutivos con al menos un 20 % de tiempo sustraído por el hipervisor. La segunda cerró la reserva según el [protocolo](propuesta-reanudacion-migracion.md#programar-ventanas-sin-seleccionar-resultados).

| Eventos | Duración en s | Ticks sustraídos | Fracción | Acción después del sello |
|---|---:|---:|---:|---|
| [001](../pruebas/resultados/reanudacion/tramos/0001/001/condiciones.jsonl) | 15,235 | 505 | 33,03 % | Continuar |
| [002](../pruebas/resultados/reanudacion/tramos/0001/002/condiciones.jsonl) | 22,100 | 706 | 31,89 % | Pausa y reinicio del contador de presión |
| [003](../pruebas/resultados/reanudacion/tramos/0001/003/condiciones.jsonl) | 13,451 | 443 | 32,67 % | Continuar |
| [004](../pruebas/resultados/reanudacion/tramos/0001/004/condiciones.jsonl) | 34,340 | 1.073 | 31,16 % | Cierre por presión |

Para CPU 3, la suma de los incrementos de los primeros ocho contadores de `/proc/stat` en los cuatro intervalos da **2.727 de 8.543 ticks sustraídos, el 31,92 %**, con cero ticks inactivos. El total incluye 5.530 de usuario, 131 de sistema, 144 de espera de E/S y 11 de interrupciones de software. En cambio, entre el fin de 002 y el comienzo de 003, incluyendo la pausa, hubo 18 de 6.013 ticks sustraídos, el 0,30 %, y 5.987 inactivos, el 99,57 %. La observación en reposo no anticipó las condiciones bajo carga. No se usó otra CPU como sustituta ni para elegir la secuencia.

La cuota del grupo fue `400000 100000` y `nr_throttled` permaneció en 5.910. PSI no estaba disponible. En las ocho lecturas hubo uno o dos procesos ejecutables y ninguno bloqueado. Los incrementos de espera del controlador en `schedstat` sumaron 79,983 ms en los intervalos de intento. Esa cifra solo caracteriza al controlador. Los tiempos de `Ticks` se conservaron íntegros.

## Diagnóstico de los cuatro rechazos

Las cifras siguientes describen los intentos descartados. No sustentan una estimación aceptada, una exclusión de retraso ni una decisión sobre el producto. El valor por bloque es la media geométrica de dos cocientes Y/X. Las columnas de posiciones 3 y 10 de 12 son descriptivas tras el rechazo. La cobertura binomial nominal del 96,14 % por caso presupone independencia, continuidad y mediana común. Hay reintentos y dependencia cronológica posible, sin garantía simultánea.

| Muestras | Y/X central | Posiciones 3 y 10 | Orden XY y YX | Mitades primera y segunda | Correlación a retardo 1 |
|---|---:|---|---|---|---:|
| [001](../pruebas/resultados/reanudacion/tramos/0001/001/muestras.csv) | 1,4435 | 1,2772 y 1,6132 | 1,4594 y 1,4054 | 1,4624 y 1,4353 | −0,467 |
| [002](../pruebas/resultados/reanudacion/tramos/0001/002/muestras.csv) | 1,5679 | 1,4522 y 1,7718 | 1,5746 y 1,5788 | 1,6482 y 1,5565 | 0,324 |
| [003](../pruebas/resultados/reanudacion/tramos/0001/003/muestras.csv) | 1,6851 | 1,3549 y 1,9102 | 1,5506 y 1,8143 | 1,4642 y 1,7949 | −0,416 |
| [004](../pruebas/resultados/reanudacion/tramos/0001/004/muestras.csv) | 1,6244 | 1,4901 y 1,8335 | 1,6129 y 1,5811 | 1,6875 y 1,5624 | −0,049 |

No hubo empates con 1. Solo un bloque de 003 quedó por debajo de 1. En 003 se observa la mayor diferencia de orden y de mitades. Los 48 bloques y las diferencias de RSS están en los cuatro sellos. También incluyen medianas, MAD, p90, costes unitarios y GFLOP/s por lado.

En MM256 hubo seis pares individuales por encima de 2 en 003 y cinco en 004. Dos bloques superaron 2. El bloque 4 de 003 dio 2,3791, con una pareja de 3,7005 y otra de aproximadamente 1,53. El bloque 7 de 004 dio 2,3806 y ambas parejas superaron 2. Al aplicar la misma media geométrica a la CPU del proceso entero, esos bloques dieron 2,3913 y 2,3502. Los ocho hijos de ambos bloques tuvieron entre 5.376 y 5.384 KiB de RSS y cero faltas mayores. La diferencia también aparece en el consumo de CPU. Con esta dispersión y presión no se puede aislar una causa, atribuirla solo a la espera ni corregir la duración del cálculo. El indicio de mayor coste en Y queda abierto para las contingencias y comprobaciones independientes previstas.

| Intento | CPU por producto X en µs, mediana y MAD | CPU por producto Y en µs, mediana y MAD | RSS mediano, p90 y máximo por lado en KiB |
|---|---|---|---:|
| 001 | 668,70 y 66,54 | 1.047,59 y 92,44 | 2.056 |
| 002 | 658,88 y 65,42 | 1.026,31 y 114,75 | 2.056 |
| 003 | 5.430,81 y 689,58 | 8.673,19 y 816,28 | 5.384 |
| 004 | 4.835,80 y 260,50 | 7.866,04 y 416,33 | 5.384 |

La última columna resume tres valores coincidentes en X e Y. En los cuatro intentos la mediana de las diferencias pareadas por bloque fue cero KiB. Las [reservas y la pila fuera del reloj](interrupcion-migracion.md) se conservan aparte. Los 240 hijos acumularon 79,640012 s de usuario y 0,875331 s de sistema, 245.725 faltas menores, ninguna mayor y 479 cambios voluntarios y 1.195 involuntarios de contexto. Estos datos de `wait4` incluyen la preparación y la salida. No reemplazan el reloj del cálculo.

## Reproducción y estado de la comparación

Se ejecutó la orden siguiente en la [reserva de C](acta-reanudacion-migracion.md#qué-se-autoriza-con-cada-ventana) con el [árbol externo ya preparado](enmienda-acta-reanudacion-migracion.md#reproducción-de-la-enmienda) y sin `--hasta`. Se muestra para identificar la ejecución cerrada. No debe repetirse.

```sh
RUTA=pruebas/reanudacion/reanudar.py
ACTA=10c916fa14f475fcdeeb818c120738c74aa5a46fc2b8ac831952e551926b7ef6
python -B "$RUTA" "$SALIDA" medir --acta "$ACTA" --último "$ACTA" --original "$ORIGINAL"
```

Para verificar exclusivamente este tramo desde `Nexo.Math/`, sin procesos del banco, usar un directorio temporal externo y el siguiente bloque. El lector verifica el historial anterior, las entradas, órdenes, bytes, controles, cierres, pausa y siguiente clave. Se obtuvo código 2 por obligaciones pendientes tanto al cierre como en una copia externa. [D6](../pruebas/resultados/reanudacion/destinos.json) y las [cinco guardas](../pruebas/resultados/reanudacion/guardas.json) volvieron a pasar en una copia con los registros y produjeron informes idénticos.

```sh
set -eu
RUTA=pruebas/reanudacion/reanudar.py
ACTA=10c916fa14f475fcdeeb818c120738c74aa5a46fc2b8ac831952e551926b7ef6
CIERRE=7759ca045c1e0c389f9bc0d4c5f08e6f908f7d5594522f8a2746e5f19713f8aa
DATOS=pruebas/resultados/reanudacion
LECTURA=$(mktemp -d)
mkdir "$LECTURA/tramos"
cp -R "$DATOS/acta" "$DATOS/enmienda" "$LECTURA/"
cp -R "$DATOS/tramos/0001" "$LECTURA/tramos/"
estado=0
python -B "$RUTA" "$LECTURA" auditar --acta "$ACTA" --último "$CIERRE" || estado=$?
test "$estado" = 2
```

**Estado al cierre.** La [interrupción inicial](interrupcion-migracion.md) conserva 846 hijos y 29 eventos. Esta continuación añade 240 hijos y ocho eventos de intento, sin modificar los anteriores. En la etapa 0 quedan nueve casos inconclusos por dispersión, un crecimiento fallido y 26 casos sin iniciar. Los diez primeros esperarán a la CPU 2 cuando corresponda. Los casos 11 a 36 continúan en CPU 3.

El siguiente intento de C sigue en la serie `compilador`, etapa 0, CPU 3, `MM-256x256x256-nueva`, intento 1, objetivo 190 ms y cero excesos. Este es el primer cierre por presión. Se requiere una nueva reserva de menor contención antes de continuar, con la misma enmienda y la huella del cierre 0001 en `--último`. Otro cierre consecutivo por presión obliga a publicar el balance inconcluso y esperar condiciones más estables. No se abrió una segunda ventana. Las confirmaciones, la réplica de D y los ensayos de sustituciones siguen sin ejecutar.
