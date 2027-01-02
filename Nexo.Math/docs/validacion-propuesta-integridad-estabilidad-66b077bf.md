# Validación B de la propuesta de integridad del instrumento de estabilidad de Nexo.Math

**B-FAIL · 2 de enero de 2027.** Dictamen documental independiente sobre la [A4 enmendada](propuesta-integridad-estabilidad-66b077bf.md), SHA-256 `f0b9691cdb8ce1b469bd736d90502751552e7b28134873d371bf5477769947f7`, verificado sobre sus bytes. La enmienda cierra los cinco puntos de la primera revisión. La matriz obligatoria sigue bloqueada por un caso matemáticamente imposible en la línea 74. La revisión fue estática en CPU 4, sin ejecutar producto, banco ni pruebas.

## Historial y base de comparación

El primer dictamen B-FAIL conserva su alcance sobre A4 original, SHA-256 `c5cf134af7e7b20f8f43029fd4b46421742a8aff824422e5903ea69087fc18fa`. El documento anterior se conserva en su corte con SHA-256 `fcfa3e6aa0a6926a530db7e494fbea1e38a9298f2bae4a952f8e82520ba42ea5`, también cotejado en esta revisión.

El árbol examinado tiene revisión `77999fd50ab5a9a8864208eb9ed2cd9103c9b964`. El protocolo vigente corresponde a A3 `a56c2044da09da105fc7184dcbf0a5005f00c90f` con B-PASS `aae21ebc8985249dee569828bf4acb09c52035b7`. La ejecución C3 corresponde a `57e39644368df666b63b86563c3f97c0ffc486cc` y su fuente congelado a `8fdde58b6f75f4ded635c68c7150b9aeea3ee265`, con SHA-256 `be0af88ca794d9b0f11587861d823d6b2a5087e70daa580e0482e160528de041`, verificado en la primera revisión. Se conserva el D-FAIL de C3. [A3](propuesta-estabilidad-66b077bf.md) · [B de A3](validacion-propuesta-estabilidad-66b077bf.md#tercera-revisión--b-pass) · [D de C3](validacion-estabilidad-66b077bf-d.md)

## Cierre de los cinco puntos anteriores

1. **Tiempo y calendario.** Las líneas 17–19, 31–37 y 65–66 exigen contener cada intervalo padre en su bloque, comprobar `ns` individual y agregado y rechazar bloques e invocaciones fuera del orden o solapados. Los calentamientos conservan las dos invocaciones de dos repeticiones por participante. Los intentos consecutivos usan el lote par exacto calculado con enteros, con hasta cuatro intentos y mínimo confirmado de 500.000.000 ns. Cada lote aceptado queda fijo para 15 rondas, con XYYX/YXXY y las rotaciones separadas de Eigen y nalgebra.
2. **Identidad y controles.** Las líneas 11–13, 39 y 67–68 contrastan afinidad y cuota con el ancla inicial en ambos límites de bloque y al cierre, fijan la identidad de los ocho programas, entradas, configuración y medidor, y exigen volver a parsear los registros crudos y recalcular el control binary64. Una palabra de control divergente bloquea aptitud aunque el retorno sea cero. Se conservan preflight sin reloj, RSS, tiempos de CPU y contexto de cada bloque.
3. **Abortos.** Las líneas 21–27, 57–60 y 69 hacen explícitas la parada antes de otra invocación, la conservación de la fila inválida y la responsabilidad del padre o supervisor superviviente. La relectura rechaza el expediente si falta un cierre o manifiesto. El estado de ejecución y la aptitud se deciden por separado. El 143 de `wait4` sigue siendo ambiguo y se distingue de una señal observada directamente sobre el medidor.
4. **Regresión de MAD.** Las líneas 43–45, 72–75 y 83 fijan aritmética racional y recuperan el caso par de D con 30 duraciones, tanto al 5 % exacto como un ns de MAD por encima. Se mantienen los casos impares, el mínimo por útil de 100.000.000 ns y el compromiso de C y D de ejecutar la matriz por separado en Python normal, `-O` y `-OO`, con expectativas activas en los tres modos. El nuevo caso de mediana fraccionaria de la línea 74 requiere la corrección indicada abajo.
5. **Aptitud y apertura formal.** Las líneas 31–39, 53–55 y 79–87 reservan la aptitud al validador de campaña y mantienen los positivos de cobertura completa. El piloto sintético cubre 12 grupos, 64 calentamientos y 600 útiles. El formal cubre 23 casos, tres QR, 69 grupos, 368 calentamientos y 3.450 útiles. La implementación y relectura quedan acotadas al instrumento y se completan sin repetir piloto ni banco. C formal exige un piloto real apto bajo la misma configuración y autorización de ventana. C y D conservan campañas completas e independientes, con el mismo SHA y configuración y los controles funcionales y de memoria del protocolo vigente.

## Cambio requerido para volver a B

En la línea 74 de la propuesta, la matriz pide un vector par de duraciones enteras con mediana fraccionaria cuya MAD quede exactamente en el límite. Para tales duraciones, la mediana fraccionaria es un semientero. Las desviaciones absolutas son semienteras y su mediana pertenece a `(1/2)ℤ`. Por tanto, `20 × MAD` es entero y no puede igualar una mediana semientera. La exigencia de ejecutar todos los casos en cada modo, línea 83, convierte esta contradicción en un bloqueo de la matriz.

El cierre consiste en conservar la igualdad exacta en el vector par de centro entero de la línea 73 y sustituir el vector imposible por dos casos de mediana fraccionaria a ambos lados del umbral. Los siguientes enteros dan resultados exactos sin cambiar la medida ni su criterio.

| Duraciones en ns | Mediana en ns | MAD en ns | Resultado |
|---|---:|---:|---|
| `[900000001, 1000000000, 1000000001, 1100000000]` | `2000000001/2` | `50000000` | Pasa |
| `[900000000, 1000000000, 1000000001, 1100000001]` | `2000000001/2` | `100000001/2` | Falla |

El borde de repeticiones de la línea 66 se verifica de forma aislada en el calibrador, antes de la invocación o el cálculo de la palabra de control. Con objetivo de 500.000.000 ns, un lote previo de `2147483640` y un mínimo de `499999999` calculan `2147483646`, el máximo común. Con lote previo de `2147483642` y el mismo mínimo se obtiene `2147483648`, que debe bloquearse. Estos casos solo necesitan comprobaciones aritméticas.

La relectura de C3 conserva su D-FAIL y sus registros. El intervalo padre por invocación sigue como `no evaluable por campo ausente`. La comprobación agregada se limita a los bloques con un par inequívoco de apertura y cierre. [D de C3](validacion-estabilidad-66b077bf-d.md)
