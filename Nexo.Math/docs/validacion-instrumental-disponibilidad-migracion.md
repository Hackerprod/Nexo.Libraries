# Nexo.Math 0.1.0 · validación independiente del instrumento de disponibilidad

**D · PASS sobre `7b9b9c5e93cc4f80a89ceb4f91a0c77732521527`, 30 de diciembre de 2026.** El [instrumento de C](instrumental-disponibilidad-migracion.md) cumple el [apéndice de A](propuesta-disponibilidad-migracion.md) y la [validación de B](validacion-propuesta-disponibilidad-migracion.md). Se puede preparar y publicar la reserva. **La disponibilidad de CPU 3 sigue sin acreditar y quedan 36 casos pendientes.** Hice la revisión en CPU 4 con copias externas, sin ejecutar la sonda real, medir ni abrir otra ventana de Math.

## Continuidad y reproducción

Verifiqué las 16 huellas del [corte del banco](../pruebas/resultados/interrupcion-migracion/corte-banco.sha256). El banco, los controladores de reanudación y sus resultados se conservan desde `62a9da25a473f341188d95df69f4dd434cbedee4`. Siguen vigentes el [FAIL inicial y la revalidación favorable de la enmienda](validacion-acta-reanudacion-migracion.md), las 846 filas y los 29 eventos de la [interrupción](interrupcion-migracion.md), incluido el inicio sin cierre.

Repetí [las pruebas sintéticas y la comprobación del entorno](instrumental-disponibilidad-migracion.md#controles-previos-sin-sonda-real) con `taskset -c 4`. Comprobé por separado las huellas de los ocho módulos, los dos documentos de diseño, el plan, la enmienda y el último cierre. Los dos archivos regenerados coincidieron byte a byte.

| Registro | SHA-256 |
|---|---|
| [Instrumental](../pruebas/resultados/disponibilidad/instrumental.json) | `f24ae9af1095736fa7b011999e69655cb61e944fb2b5b8269ac21626db8f20ee` |
| [Controles sintéticos](../pruebas/resultados/disponibilidad/controles.json) | `5eebe57878d40a316f9d532a95a0d6d87327fb3fa946ed031c4b300e55c9e7b7` |
| [Cierre 0001](../pruebas/resultados/reanudacion/tramos/0001/cierre.json) | `7759ca045c1e0c389f9bc0d4c5f08e6f908f7d5594522f8a2746e5f19713f8aa` |

`comprobar` releyó la cadena y cotejó las tres identidades, fuentes y 72 extremos del plan con los artefactos originales. El entorno dio `dfbc1f8f54a16a5808bb54a1c36fc5090e8d9f23c83806cf6f4d71d44535dbdb`. La comprobación formal con la misma máscara reducida se detuvo por afinidad insuficiente. La huella de arranque se fija desde la reserva, pues [0001](ventana-0001-migracion.md) carece de ella.

Recalculé desde los cuatro CSV la MAD relativa de las 24 duraciones de serie por lado e intento. Releí también los ocho eventos y resté los contadores de CPU 3 desde `user` hasta `steal` inclusive.

| Intento | Hijos | MAD X | MAD Y | Ticks sustraídos / total |
|---|---:|---:|---:|---:|
| 001 | 58 | 13,50 % | 8,24 % | 505 / 1.529 |
| 002 | 58 | 10,22 % | 10,05 % | 706 / 2.214 |
| 003 | 58 | 14,26 % | 15,04 % | 443 / 1.356 |
| 004 | 66 | 8,77 % | 6,37 % | 1.073 / 3.444 |

Se mantienen los cuatro descartes, un cierre por presión y la investigación de los cocientes superiores a 2. Entre 002 y 003 conté 18 ticks sustraídos y 5.987 inactivos de 6.013. La baja presión en reposo precedió a un 32,67 % de tiempo sustraído bajo carga.

## Contadores y límites

Reproduje los 18 casos de umbral, 67 rechazos y cuatro pruebas de caducidad de C. En particular, a 100 ticks/s y 30 s, 599 de 3.000 pasó en ambos intervalos y 600 falló en cualquiera. El primer rechazo termina el control. También se rechazaron el segundo escritor, la reutilización y una cadena incompleta. Dos oportunidades agotadas impidieron una tercera.

Contrasté el [lector de intervalos](../pruebas/disponibilidad/criterios.py) con un oráculo propio de fracciones exactas. Coincidieron el total, la lista completa de causas y el dictamen en **3.645 combinaciones**, con 272 parejas válidas y 3.373 rechazadas. Para reproducir el barrido con [`simular`](../pruebas/disponibilidad/sinteticos.py) y `evaluar` usé el siguiente producto cartesiano.

1. Fijar `CLK_TCK` en 100, 250 o 1.000 tanto en la identidad como en cada captura. Usar `n_paso=2**34`. El primer intervalo acumula 30 s de usuario. El segundo dura 30 s, 30 s más 1 ns, 30,5 s, 31 s o 31 s más 1 ns.
2. Multiplicar la duración exacta en segundos por `CLK_TCK` y por 19/20, 1 o 21/20. Tomar la parte entera y añadir −1, 0 o 1 para obtener T. Hacer lo mismo por separado con las partes enteras de 3T/4, T/100 y T/5 para obtener ocupación, reposo y tiempo sustraído.
3. Reservar 103 ticks de la ocupación para `nice` y uno del reposo para `iowait`. Asignar lo restante de T a `system`. Añadir 73 y 31 ticks de invitados sin contarlos dos veces. Comparar las fracciones con sus límites por intervalo. El margen de ±5 % y el 20 % sustraído son estrictos. El 75 % de ocupación, el 1 % de reposo y los 31 s admiten igualdad.

Otros **88 controles negativos** se rechazaron por el motivo esperado. Incluí alteraciones de los seis campos de identidad en cada extremo y la captura común, booleanos o decimales donde se exigen enteros, cuota distinta, línea truncada o duplicada, campos de grupo cambiantes, retroceso individual de los diez contadores de CPU, reloj previo en el umbral, rutas solapadas o enlazadas, agenda sin separación y revisión nula. La apertura admitió el instante inicial y el último microsegundo anterior al límite. Rechazó el límite exacto. Un aumento simultáneo de `nr_throttled` y `throttled_usec` produjo las dos causas.

Revisé en [la sonda](../pruebas/disponibilidad/sonda.py) el bucle de 4.096 sumandos, la reducción módulo 2⁶⁴, la consulta del reloj tras cada lote, la captura compartida y la restauración de afinidad en `finally`. Con un solo lote por intervalo simulado el lector exigió como referencia previa el instante de partida. Con varios exigió el lote inmediatamente anterior al cruce de 30 s. El trabajo acumulado sirve para comprobar la suma y la secuencia. La decisión prescinde de la velocidad.

## Entrega única y cierre por presión

Ejercité [`operacion.ejecutar`](../pruebas/disponibilidad/operacion.py) y [el lector](../pruebas/disponibilidad/expediente.py) sobre otra copia de `acta`, `enmienda` y `tramos/0001`. Sustituí la sonda, el reloj, el contexto y el cuerpo del medidor por datos ficticios. Conservé la entrega mediante el evento de llamada de CPython, la escritura, los sellos y las auditorías. Usé `agenda()` con la huella del instrumental y dos aperturas separadas por una hora. Cada control empezó en la apertura, con primera captura un segundo después.

- En la primera oportunidad, 2.400 ticks de usuario y 600 sustraídos terminaron el control tras dos capturas. Quedó habilitada solo la segunda oportunidad, sin recibo ni intento del banco.
- En la segunda usé 2.250 de usuario, 599 sustraídos, 20 inactivos, 10 de espera y 121 de interrupción. El intervalo siguiente dio 2.200 de usuario, 200 de `nice`, 599 sustraídos y uno de interrupción. Ambos duraron 30 s. Tras verificar el sello, la entrada a 119.999.999.999 ns de la última captura dejó un solo recibo y una llamada, ya sin observador en el cuerpo. En pruebas separadas a 120.000.000.000 y 120.000.000.001 ns, el plazo venció entre la comprobación previa y la llamada. Quedó constancia de la caducidad sin ejecutar el cuerpo.
- Comprobé el rechazo de otro consumo, de una marca anterior al sello y de un primer evento del banco anterior al recibo. [`tramo_ficticio`](../pruebas/disponibilidad/transicion_simulada.py) conservó cuatro selecciones sintéticas y la pausa de 60 s. El segundo cierre por presión dejó `secuencia.clave` en `None`. La clave que figura en el cierre es informativa.

La orden `auditar` sobre esta última simulación devolvió 2, `presión persistente` y `siguiente=null`. El campo `bloqueo=false` del registro de disponibilidad indica que hubo entrega. **El banco permanece bloqueado** por los dos cierres. El registro rechazó cualquier otra oportunidad. Ningún dato ficticio se incorpora a la comparación.

## Condiciones de uso

C debe [publicar la reserva](instrumental-disponibilidad-migracion.md#cómo-fijar-y-publicar-la-reserva-después-de-d) y su SHA-256 antes del primer control. Corresponde a coordinación cotejar el identificador de este PASS, las dos franjas previstas y la exclusividad del control y del tramo completo. El programa comprueba el formato de esa revisión y la coincidencia del manifiesto publicado. La afinidad y los contadores agregados de la CPU no certifican una reserva física ni predicen la estabilidad posterior.

Con autorización expresa y la primera pareja vigente, la única continuación parte de C, `compilador`, etapa 0, CPU 3, `MM-256x256x256-nueva`, intento 1, 190 ms y cero excesos. Mantener el orden de los 26 inicios restantes y después solo pendientes en CPU 2, 1, 4 y 0. Siguen vigentes la primera selección válida, las confirmaciones y las [obligaciones de D](acta-reanudacion-migracion.md#obligaciones-independientes).

Un fallo de integridad exige detener y revisar. Agotadas ambas oportunidades, suspender los sondeos hasta nueva autorización y evidencia externa de mejora efectiva en la misma máquina, arranque, CPU, entorno y cuota. Un segundo cierre real por presión exige además un acta nueva con ambos cierres auditados y validación independiente de la transición, conservando selecciones, descartes, objetivos y contadores.
