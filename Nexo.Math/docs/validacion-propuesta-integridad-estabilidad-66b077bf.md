# Validación B de la propuesta de integridad del instrumento de estabilidad de Nexo.Math

**B-PASS documental · 2 de enero de 2027.** Aprobada la [segunda enmienda de A4](propuesta-integridad-estabilidad-66b077bf.md), SHA-256 `893ce5feaf72c1cb0cd67f329bb4a3b35998b2d1af29b5ea98a9f418692c0042`, verificado directamente sobre sus bytes. La revisión fue estática en CPU 4 sobre el árbol `77999fd50ab5a9a8864208eb9ed2cd9103c9b964`. El alcance de B es el plan de implementación del instrumento, las sondas sintéticas y la relectura. Sigue pendiente la validación técnica de la implementación en C y D. En esta revisión no se ejecutaron producto, banco ni pruebas.

## Cierre de la observación pendiente

Las líneas 75–76 sustituyen la igualdad imposible al 5 % con mediana semientera por dos vectores realizables. En ambos la mediana es `2000000001/2` ns. Las desviaciones centrales del primero, `1/2` y `199999999/2`, dan MAD de `50000000` ns y `20 × MAD = 1000000000`, por debajo de la mediana. Las del segundo, `1/2` y `200000001/2`, dan MAD de `100000001/2` ns y `20 × MAD = 1000000010`, por encima. La línea 74 conserva el caso de regresión de 30 duraciones, con 15 observaciones en cada extremo, que comprueba la igualdad exacta y el rechazo un ns de MAD por encima.

La prueba de la línea 67 comprueba el rango común como aritmética aislada. Para `t_fast=499999999`, el ajuste del lote par redondea hacia arriba al siguiente par el incremento `r/499999999`, comprendido entre 4 y 6 con los dos lotes dados. De `r=2147483640` resulta `2147483646`, el máximo común. De `r=2147483642` resulta `2147483648`, que se bloquea. Es viable sin invocar el banco ni acumular las sumas del lote. La línea 66 invierte en su redacción el objeto que se rechaza cuando dos lotes difieren. Las reglas de las líneas 35–37 fijan el resultado de forma inequívoca. El lote de la evidencia que difiere del recalculado se rechaza.

## Contrato conservado

| Control | Obligación verificada en la propuesta |
|---|---|
| Tiempo y cierres | Intervalos padre contenidos en el bloque, cronología secuencial sin solapamientos, cota individual y agregada de `ns`, cierre abortado cuando el padre o supervisor superviviente puede registrarlo y rechazo del expediente incompleto. |
| Identidad y códigos | Contraste de identidad al abrir y cerrar, afinidad singleton y `cpu.max` contra el ancla en cada límite de bloque, relectura de bytes crudos y recálculo del control binary64. El 143 de `wait4` conserva su ambigüedad y se distingue de una señal observada sobre el propio medidor. |
| Cobertura y orden | Positivo de piloto con 12 grupos, 64 calentamientos y 600 útiles. Positivo formal con 23 casos, tres QR, ocho programas, 69 grupos, 368 calentamientos y 3.450 útiles. Se preservan dos calentamientos por participante, 15 rondas, alternancia XYYX/YXXY y las rotaciones separadas de Eigen y nalgebra. El validador de campaña deriva la aptitud desde evidencia cruda con cobertura exacta y coteja el resumen. |
| Umbrales y prueba independiente | Lote par común y fijo tras la primera calibración apta, hasta cuatro intentos, mínimo de calibración de 500.000.000 ns, mínimo de 100.000.000 ns por útil y MAD/mediana ≤5 % por participante. C y D ejecutarán por separado todos los positivos y negativos en Python normal, `-O` y `-OO`, con comprobaciones de expectativas activas y evidencia propia. |

El D-FAIL de C3 permanece vinculado a la ejecución `57e39644368df666b63b86563c3f97c0ffc486cc` y al instrumento congelado en `8fdde58b6f75f4ded635c68c7150b9aeea3ee265`, SHA-256 `be0af88ca794d9b0f11587861d823d6b2a5087e70daa580e0482e160528de041`. En la relectura, el intervalo padre por invocación se marca `no evaluable por campo ausente`. El cotejo temporal agregado se limita a los bloques con apertura y cierre inequívocos. El trabajo sobre el instrumento se puede completar sin repetir piloto ni banco. La apertura de C formal requiere un piloto real apto en la misma configuración y una ventana autorizada. C y D conservan campañas independientes e íntegras y los controles funcionales y de memoria ya aprobados. [A3](propuesta-estabilidad-66b077bf.md) · [B de A3](validacion-propuesta-estabilidad-66b077bf.md#tercera-revisión--b-pass) · [D de C3](validacion-estabilidad-66b077bf-d.md)

## Dictámenes históricos

Las cuatro huellas de estos dos cortes se cotejaron. Los dictámenes B-FAIL siguen vinculados a las propuestas originales que evaluaron.

| Corte | SHA-256 de propuesta | SHA-256 de dictamen | Resultado histórico |
|---|---|---|---|
| A4 original | `c5cf134af7e7b20f8f43029fd4b46421742a8aff824422e5903ea69087fc18fa` | `fcfa3e6aa0a6926a530db7e494fbea1e38a9298f2bae4a952f8e82520ba42ea5` | B-FAIL por carencias en tiempo y calendario, identidad y controles, abortos, regresión MAD par y puerta de apertura formal. |
| Primera enmienda | `f0b9691cdb8ce1b469bd736d90502751552e7b28134873d371bf5477769947f7` | `eef6c176106e822e2e0389caec7e11b23c2e961b0bab96065e54f9fcb909abd9` | B-FAIL por exigir igualdad exacta al 5 % con mediana semientera. Los cinco puntos de la primera revisión quedaron resueltos en ese corte. |
