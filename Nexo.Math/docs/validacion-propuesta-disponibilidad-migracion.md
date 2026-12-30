# Nexo.Math 0.1.0 · validación de la disponibilidad de CPU 3

**B · PASS de diseño sobre `eeefc74489cc7bdcfe2ddba724cb02fb335eae77`, 30 de diciembre de 2026.** El [apéndice](propuesta-disponibilidad-migracion.md) permite preparar una comprobación de disponibilidad sin elegir por resultados del banco. **La reserva sigue por acreditar y quedan 0 de 36 casos seleccionados.** Revisión estática de registros, fuentes y huellas, sin ejecutar sondas, lectores ni campañas.

## Continuidad con el corte

Recalculé con `sha256sum` estas huellas. Sigue vigente la [validación de B](validacion-propuesta-reanudacion-migracion.md). Se conservan el [FAIL de D sobre 6498e777 y su PASS sobre 140e9b84](validacion-acta-reanudacion-migracion.md).

| Archivo | SHA-256 |
|---|---|
| [Propuesta revisada](propuesta-disponibilidad-migracion.md) | `656b49791500194b38ec0d5e518d59500de1de3ce68c31131596338aa4a4432c` |
| [Plan](../pruebas/resultados/migracion/series/compilador/plan.json) | `f3eca033899f59e1117797520f2148484e892b69eaf8ae90d7dc4cd96aabc6fa` |
| [Enmienda para `--acta`](../pruebas/resultados/reanudacion/enmienda/enmienda.json) | `10c916fa14f475fcdeeb818c120738c74aa5a46fc2b8ac831952e551926b7ef6` |
| [Cierre 0001 para `--último`](../pruebas/resultados/reanudacion/tramos/0001/cierre.json) | `7759ca045c1e0c389f9bc0d4c5f08e6f908f7d5594522f8a2746e5f19713f8aa` |

En el [corte 62a9da2](ventana-0001-migracion.md) conté 58 + 58 + 58 + 66 hijos y ocho eventos, aparte de las 846 filas y 29 eventos anteriores. En los cuatro intentos la MAD relativa superó el 5 % en ambos extremos. Por diferencias de los ocho primeros contadores de CPU 3 obtuve 505/1.529, 706/2.214, 443/1.356 y 1.073/3.444 ticks sustraídos. Entre [002](../pruebas/resultados/reanudacion/tramos/0001/002/condiciones.jsonl) y [003](../pruebas/resultados/reanudacion/tramos/0001/003/condiciones.jsonl) hubo 18/6.013 y 5.987 inactivos. El 0,30 % en reposo precedió al 32,67 % bajo carga. Persisten los cuatro descartes, la investigación de razones superiores a 2 y **un cierre por presión**.

## Aceptación de la sonda

- Prefijar como máximo dos oportunidades en reservas distintas. Publicar antes de la primera el orden, los horarios previstos, las órdenes y las huellas. Auditar primero [0001](ventana-0001-migracion.md#reproducción-y-estado-de-la-comparación). Usar un hilo de CPython 3.12 en CPU 3 y reserva exclusiva. La suma comprueba el resultado del bucle. Los contadores agregan el trabajo de toda la CPU, sin aislar el hilo ni garantizar estabilidad futura.
- Exigir dos intervalos contiguos de 30 a 31 s con captura intermedia única. Guardar también el lote y reloj inmediatamente anteriores a cada umbral para comprobar la primera frontera. Desde cero, `n` debe avanzar en múltiplos de 4.096 y la suma coincidir con `(n × (n+1) // 2) mod 2⁶⁴`. Nunca elegir por velocidad ni promediar. Sellar y parar al primer incumplimiento.
- Con 30 s y 100 ticks/s, el margen estricto del 5 % admite totales de 2.851 a 3.149. Con 3.000 ticks exigir al menos 2.250 de usuario más `nice`, como máximo 30 de inactividad más espera y menos de 600 sustraídos (`5 × Δsteal < T`). Así 599 con 2.401 de usuario pasa y 600 con 2.400 falla en cualquier intervalo. Probar ambos órdenes, límites, retrocesos y omisiones. Exigir cuota `400000 100000` e incrementos nulos de `nr_throttled` y `throttled_usec`.
- Conservar todos los controles enlazados, incluso fallidos, fuera del árbol congelado y con [protección D6](validacion-implementacion.md). El [inicio 0001](../pruebas/resultados/reanudacion/tramos/0001/inicio.json) identifica el entorno sin huella de arranque. Fijarla desde el nuevo manifiesto sin atribuirla al pasado. El lector debe rechazar identidades ajenas, sumas erróneas, cambios de afinidad o cuota y controles caducados o reutilizados. Un fallo de integridad obliga a detener y revisar.

## Decisión y límites

Consumir la primera pareja válida una sola vez. Restaurar CPU 0–4 y acreditar el lanzamiento efectivo de `medir` en la misma reserva dentro de 120 s monotónicos de la última captura. Si caduca, registrar la oportunidad perdida sin medir. Solo con control vigente seguir con C, `compilador`, etapa 0, CPU 3, `MM-256x256x256-nueva`, intento 1, 190 ms y cero excesos. Mantener los 26 inicios en orden y después solo pendientes. Conservar íntegros los intentos y la primera selección válida aunque sea desfavorable. Rigen las [reglas de selección y confirmación](propuesta-reanudacion-migracion.md) y las [obligaciones de D](acta-reanudacion-migracion.md#obligaciones-independientes).

Si ambas oportunidades fallan, publicar el bloqueo. Otra requiere autorización y evidencia externa verificable, por ejemplo una constancia fechada del operador que identifique por huella la máquina, la vCPU 3, el cambio efectivo de capacidad física y su vigencia durante la reserva. Conservar arranque, entorno y cuota. Esperar otra hora u observar menos actividad en reposo resulta insuficiente.

La sonda deja intactos los contadores del banco. Sin fraccionar reservas, mantener pausa de 60 s y cierre al segundo disparo. Ante otro cierre consecutivo por presión, publicar el balance inconcluso. La [cadena](../pruebas/reanudacion/cadena.py) calcula `siguiente` antes de [bloquear el estado](../pruebas/reanudacion/secuencia.py). Esa clave es informativa. Reabrir exige acta adicional, ambos cierres auditados, reserva, mejora documentada y validación independiente favorable de la transición sin perder selecciones, descartes, objetivos ni contadores.
