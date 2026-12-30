# Qué cambios justifican una comparación conjunta en Data

**Se eligen tres cambios internos del paquete y cinco de sus dos consumidores.** La lectura de registros, la representación columnar, el orden y la aplicación mixta mantienen sus rutas actuales. La [comparación de compiladores](comparacion-compiladores.md) se publicó primero en `e702b05c498ffc3904c110aea253cdbb5675c963`. Estas decisiones son de C, previas a aplicar los parches al producto. Falta probar la combinación completa y la réplica de D.

Los [ensayos individuales](alternativas-migracion.md) comparan extracciones de Data `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` en el mismo [Nexo 07ac8865](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0). El protocolo `5db41de3013241e0160267a37a871b22f686ca50` y las hipótesis `1b7b5434e632fd527949915d0a8e3ca41e28183e` preceden a las [18 series](../migration/evidence/studies/) de `a3b2185178c9521d8425f3a6c644464c243efe7a`. Los controles suplementarios de conversiones están en `1ab4ec1c0fd03193b4ec01daccfc685c3e48480d` y los perfiles e inspección nativa en `92115dce443f7557b2730c44590e7c310065e4d6`. El corpus es sintético. El ZIP privado sigue ausente.

## Composición elegida

| Ruta y variante | Evidencia que justifica incluirla | Límite de la decisión |
|---|---|---|
| `Batch.Select`, [select](../migration/studies/select.diff) | Comparar UTF-8 validado con el literal del plan elimina una conversión por texto. Razón de tiempos de 0,375 en el bloque corto. | En texto largo la mediana pareada subió a 1,117 y el resultado fue incierto. Un prefijo común largo puede exigir recorrer todos los bytes. |
| `EncodeCsv`, [encode](../migration/studies/encode.diff) | Emitir desde la vista evita la misma conversión y da 0,593 en texto largo. | El efecto en corto es incierto. Siguen el conteo previo de comillas, los límites antes del anexo, el formato de reales con 17 cifras y la propiedad de la salida. |
| Duplicados del plan, [lookup](../migration/studies/lookup.diff) | A 1.024 campos el tiempo de construir el lector y consultar su esquema baja a 0,076. Se conservan las comprobaciones de cuotas previas y la primera causa de error. | Se crea un mapa por secuencia que supere 64 elementos. Con 10 campos se conserva el bucle del caso pequeño y 1,060 es incierto. El umbral delimita la estrategia probada, sin afirmar que sea óptimo. |
| Ejemplo, [consumer](../migration/studies/consumer.diff) | `WriteBytes` recibe el informe ya codificado. `Flush` hace observable el error pendiente en tubería cerrada. | Se retiene el informe completo hasta que la lectura termina con éxito. La cuota de codificación rige cada llamada. |
| Salida C2, C3 y C4, [writer](../migration/studies/writer.diff) | Las trazas verifican un solo descriptor para los fragmentos y la terminación comprobada, incluso con errores. | La razón 1,033 de C3 es incierta. La corrección del cierre en `WriteBytes` ya venía del compilador nuevo. C1 continúa usando una sola escritura. |
| Capacidad en `Ids`, [reserve](../migration/studies/reserve.diff) | `TryReserve` permite propagar el error de reserva inicial por la vía de E/S. | No cambia las cuotas lógicas del paquete ni ofrece recuperación de cualquier agotamiento de memoria. |
| Combinación de C2 paralelo, [merge](../migration/studies/merge.diff) | `EditOr` evita copiar el valor previo de seis enteros con `Get` para enviarlo de nuevo con `Set`. El estado inicial y el acumulado previo pasan por la misma actualización. | El tiempo 1,052 es incierto. La cota de esta carga es 6.400.000 × 100.000.000, dentro de I64. No se reordenan las sumas del reductor público. |
| Diagnósticos de C, [cli](../migration/studies/cli.diff) | Desaparecen el tipo auxiliar `Failure` y la traducción final `Report`. Cada tarea adjunta su propia ruta y causa con `cli.Exit`. | El tiempo de C2 paralelo 1,054 es incierto. La simplificación depende de la revisión de destino y de la cota de errores de este consumidor. |

Se combinarán los ocho parches. `select` y `encode` comparten un único comparador en `engine/plan.n`. Las otras dos fuentes del paquete son `engine/table.n` y `engine/writer.n`. Los consumidores cambian `bench/main.n` y `examples/consumer/main.n`, cada uno con su `nexo.lock` regenerado. Permanecen la API, la versión 0.1.0, la frontera privada de `engine`, los contratos de las vistas, la interfaz de medición y los siete controles de dominio de M. Los ensayos de un cambio a la vez no permiten sumar efectos ni anticipar la respuesta del optimizador al conjunto.

## Qué se evita copiar

Los [contadores de selección y codificación](../migration/evidence/copies.json) se tomaron sin cronometrar, en copias de las mismas fuentes, instrumentando la llamada a `ToText` y el paso de la vista a la vía alternativa. Por operación y bloque se obtuvieron estos totales. Se contrastaron los bytes con el oráculo independiente, incluyendo los dos tamaños y las dos operaciones. Un contador de llamadas no mide asignaciones del sistema ni acredita cuánto se copió físicamente.

| Bloque | Conversiones anteriores | Bytes ofrecidos a `ToText` | Conversiones nuevas | Vistas nuevas | Bytes ofrecidos a las vistas |
|---|---:|---:|---:|---:|---:|
| 8.192 textos de 6 bytes | 8.192 | 49.152 | 0 | 8.192 | 49.152 |
| 8.192 textos de 196 bytes | 8.192 | 1.605.632 | 0 | 8.192 | 1.605.632 |

Las claves de agrupación y `Text` necesitan texto que sobreviva al bloque. También se mantiene `Compact` al retener los literales, nombres y token del plan. A 23 bytes, el pico observado con y sin compactar coincidió con el control del lanzador. A 24 bytes, al conservar los 128 recortes de cadenas independientes, la mediana sin compactar llegó a 33,40 MiB. Con `Compact` siguió al nivel del control, 8,88 MiB. Se omite por ello el cociente.

## Alternativas descartadas y diagnóstico

### Lectura directa de registros cerrados

Los [contadores del lector](../migration/evidence/routes.json) demuestran que el caso simple de `direct` valida una vez sin formar la cadena. La muestra con comillas duplicadas sí pasa por `ToText` y materializa una cadena. Si esa muestra tiene UTF-8 inválido, la conversión falla y la comprobación adicional recorre un registro de seis bytes para localizar el campo. En la muestra inválida simple se usa directamente el desplazamiento del error. Los cuatro casos coinciden en intérprete y binario. La sonda también procesó campos de 65.536 a 524.288 bytes uno a uno y una nota descartada de 1 MiB, con ocho listas, una validación directa y cero conversiones por registro.

Pese a evitar conversiones, **C1 empeoró en los seis pares**. La razón de duración interna fue 1,183 y la de CPU exterior 1,184. C2 a un trabajador quedó en 1,006 con signos opuestos por orden. En los perfiles posteriores se distinguieron las siguientes fracciones del total de muestras de CPU de cada programa. Se tomó un perfil por caso y variante, fuera de la campaña. Los porcentajes inclusivos pueden solaparse. Los tiempos que imprime el perfilador se excluyen de las series.

| Caso | Símbolo | Fracción exclusiva A → B | Fracción inclusiva A → B |
|---|---|---:|---:|
| C1 [base](../migration/evidence/profiles/base-C1-1.json) y [direct](../migration/evidence/profiles/direct-C1-1.json) | `Cursor.Scan` | 32,42 → 31,10 % | 32,42 → 31,10 % |
| C1 | `Decode` | 20,44 → 15,59 % | 36,02 → 25,63 % |
| C1 | `Reduce` | 5,01 → 19,62 % | 11,90 → 26,39 % |
| C2 [base](../migration/evidence/profiles/base-C2-1.json) y [direct](../migration/evidence/profiles/direct-C2-1.json) | `Cursor.Scan` | 48,69 → 47,33 % | 48,69 → 47,33 % |
| C2 | `Decode` | 8,30 → 9,17 % | 20,89 → 13,17 % |
| C3 [base](../migration/evidence/profiles/base-C3-1.json) y [sortby](../migration/evidence/profiles/sortby-C3-1.json) | `Ranker.Seal` | 25,55 → 45,76 % | 33,43 → 47,81 % |
| C3 | `Ranker.Next` | 29,81 → 22,54 % | 29,87 → 22,54 % |

En C1, `CheckUtf8` aparece con el 2,97 % exclusivo de B. Aumenta sobre todo la fracción de `Reduce`, que recorre además tres columnas de texto por cada una de las 6.400.000 filas. La [inspección de C y de los binarios medidos](../migration/evidence/native.json) da las mismas huellas de `Reduce`, `Batch_TextBytes` y `Column_View` tras normalizar solo los prefijos numéricos de función del C emitido por Nexo. En el ejecutable, `Reduce` ocupa 2.560 bytes en A y 2.361 en B. Al desensamblarlo se observa en B una llamada a `Column_View` en el bucle y ninguna en A. Esto es compatible con decisiones distintas de inserción en línea al compilar C. El recuento de instrucciones de llamada es estático. Ni el muestreo ni esa diferencia permiten cuantificar por separado el coste de la llamada o atribuir la pérdida a `CheckUtf8`. Se conserva el lector previo completo, incluidos el autómata y la conversión numérica.

### Orden y estructuras

Se mantiene el paso estable con pares para la clave entera. `SortBy` redujo la mediana del pico en C3 de 344,70 a 295,94 MiB. También elevó la duración de la consulta entre 1,550 y 2,008 veces y la mediana de los cocientes de CPU a 1,689. El perfil concentra una mayor fracción de muestras en sellar el orden. El [mínimo independiente](../migration/order.n.in) comprueba la estabilidad de ambas vías con 65.536 identificadores y 10.007 claves. La oportunidad de mejora está registrada en [Nexo #92](https://github.com/Hackerprod/Nexo/issues/92). Los tiempos de este informe corresponden a la consulta entera.

Tampoco se adopta `Table` para la proyección fija. Frente a la lista de pares, las razones de duración de llenado y reducción juntos fueron 1,253 para AoS y 3,644 para SoA. La [inspección](../migration/evidence/native.json) muestra una rama de ampliación en `Push` para AoS y dos para SoA. Es un recuento de sitios en el código y no de ampliaciones ejecutadas. Las dos disposiciones rechazan `Reserve` y `TryReserve` con NX-E1402 en esta revisión, véase [Nexo #91](https://github.com/Hackerprod/Nexo/issues/91). El diseño no permite separar el coste de escritura del de lectura ni extrapolar a otros esquemas. En mapas, [Nexo #84](https://github.com/Hackerprod/Nexo/issues/84) se cerró después en la rama principal. La falta de `Map.TryReserve` sigue siendo relevante para el destino fijado.

### Instrumentación y aplicación mixta

Se mantienen `time.Ticks` y `wait4` en el protocolo principal. El efecto de añadir `CpuTicks` fue incierto a uno y cuatro trabajadores, con razones de 0,995 y 1,052. La diferencia mediana pareada entre CPU de `wait4` y CPU interna fue 2,080 y 2,960 ms respectivamente. Incluye trabajo fuera del intervalo interno y resolución de ambos relojes. La CPU del proceso suma todos sus hilos, de modo que puede superar la duración de pared al trabajar en paralelo. Se conserva el control separado de tubería y FIFO sin alterar la entrega de `ready` en M.

## Evidencia funcional por separado

En las 14 extracciones se comprobó la procedencia de la base. Las diferencias se aplicaron sin tolerancia y se reconstruyeron de forma independiente, incluyendo el desplazamiento exacto de cada alta y baja. Los controles de motor exigieron las 21 pruebas originales, el ejemplo ejecutable de la documentación, la misma API y el rechazo de los dos bloqueos antiguos antes de regenerarlos en las copias. Los [registros por variante](../migration/evidence/studies/checks/) identifican las órdenes, fuentes, programas y resultados. Los tiempos que imprimen algunos comandos durante estas comprobaciones quedan fuera del análisis.

- El [lector](../migration/evidence/studies/checks/direct.json) coincidió con la referencia en 55.987 entradas exhaustivas, 29.952 léxicas, 36.350 numéricas y 5.100 de enteros. La muestra interpretada sigue el mismo generador. Se conserva el comienzo del campo incluso cuando se identificó un escalar inválido varios bytes después, tras la comilla, o en una columna que se iba a descartar.
- El cliente externo coincidió al cambiar por separado [selección](../migration/evidence/studies/checks/select.json), [escritura CSV](../migration/evidence/studies/checks/encode.json), [orden](../migration/evidence/studies/checks/sortby.json) y [búsqueda de duplicados](../migration/evidence/studies/checks/lookup.json). Incluye los patrones F64 tras escribir y releer, 298 resultados sobre 257 filas y 50 bloques, las ocho operaciones de predicado sobre cuatro tipos de campo y los controles de enteros y cuotas. La [prueba de la base](../migration/evidence/studies/base-guard.json) y la [variante con mapas](../migration/evidence/studies/lookup-guard.json) devolvieron las mismas columnas en orden inverso y los errores completos previstos a ambos lados del umbral 64/65 y para 1.024 campos. Una columna desconocida precede al duplicado y una cuota de esquema insuficiente precede a ambos.
- [EditOr](../migration/evidence/studies/checks/merge.json) produjo exactamente 65 productos en el caso añadido. El acumulador nuevo arranca con cuentas y suma cero, pero toma mínimo y máximo del primer subtotal. Al editarlo se suma ese subtotal una sola vez. Solo se combinan subtotales de la carga acotada del banco. En el paquete, la cuota de grupos y bytes sigue comprobándose antes de insertar y un desbordamiento intermedio sigue siendo definitivo.
- La [salida con escritor único](../migration/evidence/studies/checks/writer.json) pasó las doce trazas de 0, 3, 8.192 y 8.195 identificadores. Al fallar la segunda escritura quedaron los 65.536 bytes de la primera. El fallo de cierre de la salida vacía se notificó aunque el archivo ya estaba truncado. Cada traza mostró una apertura, un cierre y el estado esperado. El cierre comprobado permite detectar errores de E/S y no garantiza atomicidad ni persistencia física.
- La [reserva explícita](../migration/evidence/studies/checks/reserve.json) produjo los mismos archivos. La [sonda de desbordamiento](../migration/evidence/studies/checks/types.json) obtuvo −9901 sin perder longitud, capacidad ni contenido al solicitar el máximo I64 sobre tres bytes. Al pedir después 65.536 bytes adicionales se alcanzaron 65.539 tanto en intérprete como en binario. Este control evita depender de un fallo físico de memoria. Tampoco permite atribuir una mejora de velocidad a una petición que ocurre una sola vez por salida binaria.
- El [ejemplo](../migration/evidence/studies/checks/consumer.json) produjo el informe exacto y devolvió estado 1 con el error −9002 ante una tubería cerrada, en los dos modos. La [primera comparación](comparacion-compiladores.md) muestra por qué se necesitan las dos comprobaciones. El fallo puede aparecer tanto al escribir como al vaciar el búfer.
- [cli.Exit por tarea](../migration/evidence/studies/checks/cli.json) conservó los diagnósticos en 256 pruebas históricas y 522 adicionales. Se mantuvieron los estados, rutas y coordenadas, el orden de los archivos y la parada en el primer error. [La interfaz de Nexo](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/cli.n#L59-L80) conserva 256 mensajes. El lote abre una ventana de cuatro sobre un total de 64 archivos y cada tarea devuelve a lo sumo un error. No se construye un código por anticipado en la vía que extrae una tarea de la cola.
- Las ocho combinaciones de [tubería y FIFO](../migration/evidence/studies/checks/fifo.json) devolvieron los mismos 76 bytes. Con uno y cuatro trabajadores, tanto en la aplicación original como en la integración, el vaciado explícito hizo visible la primera línea antes de enviar la consulta. En las cuatro configuraciones originales no se observó entonces una línea disponible. La carga de M seguirá midiéndose por pseudoterminal. Se mantienen las versiones de lote sin añadir un vaciado unilateral.

## Costes que no se deducen del cronómetro

Para ordenar una clave I64 desordenada, la vía de pares guarda 16 bytes lógicos por fila además de la permutación. [Sort](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/prelude.n#L819-L881) ordena primero tramos de ocho y, si debe mezclarlos, crea una lista auxiliar del mismo tamaño. Para 6.400.000 filas la suma de los dos vectores de pares es 204.800.000 bytes. [SortBy](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/prelude.n#L883-L923) construye una clave por elemento, los índices de orden y los de mezcla. En esta llamada son tres listas de I64, 153.600.000 bytes lógicos. Compara mediante índices y termina aplicando los ciclos de la permutación. La comprobación de orden previo evita ambas operaciones para la clave identificador ya ordenada. Los dos tamaños excluyen las columnas, la permutación de entrada, la capacidad sobrante y el resto del proceso. El pico de RSS se mide aparte.

Una tabla de pares fijos solo modela el tamaño conocido y una reducción sobre dos columnas. El esquema público acepta columnas en número y orden determinados en ejecución, nulos por bits y texto con desplazamientos y centinela. No hay correspondencia general con esa fila de tipo fijo. Las claves de grupo mixtas requieren datos que sobrevivan a la destrucción del bloque. Por ello se conserva el texto propio al crear la clave, y el índice entero independiente en el caso de un único I64. En el montículo de prefijos, copiar solo al aceptar un candidato sigue siendo necesario para respetar el límite incluso cuando se descartan casi todas las filas.

## Cómo leer los resultados

La ventana exclusiva del 30 de diciembre de 2026 duró desde las 08:42:36 UTC hasta las 08:50:40 UTC. El [manifiesto](../migration/evidence/studies/manifest.json) y el [cierre](../migration/evidence/studies/end.json) identifican entradas, fuentes y entorno. Se usó AMD EPYC 9V74, afinidad de un núcleo o cuatro según la serie, cuota de cuatro CPU y 16 GiB de memoria. Hubo 18 intentos válidos, 66 observaciones de calibración y 252 observaciones formales incluidas las 36 de calentamiento. El menor lote cronometrado duró 203,311 ms. Los 36 controles de lanzamiento marcaron 9.088 KiB. El espacio del banco llegó a 2,962 GiB en los puntos de control y el mínimo libre observado fue de 6,057 GiB. El [verificador](../migration/study_verify.py) rechazó 216 alteraciones.

En cada fila A es la base y B su alternativa. El [resumen completo](../migration/evidence/studies/summary.json) contiene los valores sin redondear, los seis pares por serie, sus diferencias B menos A, razones B/A, distribuciones y separación por orden AB y BA. Las columnas A y B dan las medianas individuales en milisegundos del lote entero o de la consulta. Δ es la mediana de las diferencias pareadas y B/A la mediana de los cocientes pareados. Pueden tener sentido distinto al de restar o dividir las dos medianas de columna. MAD es la desviación absoluta mediana de los cocientes. Para el rendimiento, M significa millones y los MiB usan 2²⁰ bytes.

Los extremos delimitan los seis cocientes observados. Bajo independencia y una distribución continua común sin deriva, cubren su mediana poblacional con probabilidad del 96,875 %. No se ha corregido por comparaciones múltiples. Se marca como incierto, o con `?`, el resultado que incluye la unidad, cambia de signo por orden o cuya MAD alcanza la distancia de la mediana a la unidad. Ese resultado no asegura equivalencia. Cada fila se interpreta dentro de su propia ventana, sin mezclar bases tomadas en momentos diferentes.

Para C se mide desde el plan hasta el cierre. Los lotes de selección y escritura acumulan solo las operaciones sobre el bloque, los de lector incluyen la consulta del esquema y los de disposición incluyen llenado y suma. La duración de proceso del anfitrión añade preparación, arranque y espera final, además de las comprobaciones que se realizan dentro del ejecutable. La CPU exterior procede de `wait4`. Las medianas de RSS excluyen calentamientos y los máximos los incluyen. El rótulo *control* señala que al menos un pico quedó a 2 MiB o menos sobre el mayor control. Se conservan los valores absolutos sin restar el coste del lanzador.

## Efectos en C

| Serie | Operaciones | A, ms | B, ms | Δ, ms | B/A | MAD | Extremos | AB | BA | Interpretación |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| [direct C1 ×1](../migration/evidence/studies/series/direct-C1-1.1.json) | 1 | 2.919,00 | 3.525,80 | 545,48 | 1,183 | 0,058 | 1,077–1,289 | 1,193 | 1,166 | mayor en B |
| [direct C2 ×1](../migration/evidence/studies/series/direct-C2-1.1.json) | 1 | 1.905,47 | 1.940,23 | 11,54 | 1,006 | 0,130 | 0,737–1,173 | 0,979 | 1,119 | incierto |
| [writer C3 ×1](../migration/evidence/studies/series/writer-C3-1.1.json) | 1 | 4.915,88 | 5.163,66 | 165,12 | 1,033 | 0,098 | 0,887–1,313 | 1,215 | 1,019 | incierto |
| [sortby C3 ×1](../migration/evidence/studies/series/sortby-C3-1.1.json) | 1 | 5.445,08 | 8.710,01 | 3.569,80 | 1,689 | 0,115 | 1,550–2,008 | 1,773 | 1,558 | mayor en B |
| [merge C2 ×4](../migration/evidence/studies/series/merge-C2-4.1.json) | 1 | 1.471,78 | 1.557,96 | 66,94 | 1,052 | 0,105 | 0,615–1,789 | 0,966 | 1,110 | incierto |
| [cli C2 ×4](../migration/evidence/studies/series/cli-C2-4.1.json) | 1 | 884,41 | 970,91 | 47,15 | 1,054 | 0,167 | 0,780–1,268 | 0,866 | 1,200 | incierto |
| [clock C2 ×1](../migration/evidence/studies/series/clock-C2-1.1.json) | 1 | 2.068,89 | 2.146,85 | -10,73 | 0,995 | 0,106 | 0,806–1,357 | 0,980 | 1,235 | incierto |
| [clock C2 ×4](../migration/evidence/studies/series/clock-C2-4.1.json) | 1 | 1.005,72 | 914,16 | 45,94 | 1,052 | 0,090 | 0,617–1,214 | 1,044 | 1,059 | incierto |

| Serie | A, M filas/s | B, M filas/s | A, MiB/s | B, MiB/s |
|---|---:|---:|---:|---:|
| [direct C1 ×1](../migration/evidence/studies/series/direct-C1-1.1.json) | 2,19 | 1,82 | 143,45 | 118,75 |
| [direct C2 ×1](../migration/evidence/studies/series/direct-C2-1.1.json) | 3,36 | 3,30 | 219,74 | 215,79 |
| [writer C3 ×1](../migration/evidence/studies/series/writer-C3-1.1.json) | 1,30 | 1,24 | 85,17 | 81,08 |
| [sortby C3 ×1](../migration/evidence/studies/series/sortby-C3-1.1.json) | 1,18 | 0,73 | 76,91 | 48,07 |
| [merge C2 ×4](../migration/evidence/studies/series/merge-C2-4.1.json) | 4,39 | 4,11 | 287,26 | 268,74 |
| [cli C2 ×4](../migration/evidence/studies/series/cli-C2-4.1.json) | 7,24 | 6,59 | 473,49 | 431,28 |
| [clock C2 ×1](../migration/evidence/studies/series/clock-C2-1.1.json) | 3,09 | 2,98 | 202,45 | 195,06 |
| [clock C2 ×4](../migration/evidence/studies/series/clock-C2-4.1.json) | 6,37 | 7,01 | 416,41 | 458,75 |

## Lotes

| Serie | Operaciones | A, ms | B, ms | Δ, ms | B/A | MAD | Extremos | AB | BA | Interpretación |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| [select corto](../migration/evidence/studies/series/select-short-1.1.json) | 2.048 | 699,07 | 261,32 | -435,65 | 0,375 | 0,030 | 0,320–0,463 | 0,364 | 0,424 | menor en B |
| [select largo](../migration/evidence/studies/series/select-long-1.1.json) | 162 | 268,54 | 259,47 | 27,22 | 1,117 | 0,168 | 0,823–1,436 | 1,215 | 0,878 | incierto |
| [encode corto](../migration/evidence/studies/series/encode-short-1.1.json) | 492 | 452,19 | 408,69 | -38,93 | 0,919 | 0,085 | 0,672–1,043 | 0,898 | 0,965 | incierto |
| [encode largo](../migration/evidence/studies/series/encode-long-1.1.json) | 128 | 859,10 | 523,01 | -359,07 | 0,593 | 0,007 | 0,461–0,784 | 0,593 | 0,593 | menor en B |
| [lookup 10](../migration/evidence/studies/series/lookup-narrow-1.1.json) | 244.436 | 258,87 | 270,51 | 12,80 | 1,060 | 0,077 | 0,840–1,369 | 1,065 | 1,054 | incierto |
| [lookup 1.024](../migration/evidence/studies/series/lookup-wide-1.1.json) | 4.426 | 6.830,41 | 555,34 | -6.231,98 | 0,076 | 0,005 | 0,070–0,102 | 0,072 | 0,081 | menor en B |
| [layout AoS](../migration/evidence/studies/series/layout-aos-1.1.json) | 2.048 | 402,83 | 546,30 | 101,36 | 1,253 | 0,126 | 1,056–1,628 | 1,298 | 1,207 | mayor en B |
| [layout SoA](../migration/evidence/studies/series/layout-soa-1.1.json) | 1.292 | 291,07 | 978,78 | 714,91 | 3,644 | 0,233 | 2,178–4,804 | 3,735 | 3,268 | mayor en B |

## Proceso y CPU

| Serie | Proceso A, ms | B, ms | B/A y extremos | CPU A, ms | B, ms | B/A y extremos |
|---|---:|---:|---:|---:|---:|---:|
| [direct C1 ×1](../migration/evidence/studies/series/direct-C1-1.1.json) | 2.921,59 | 3.529,31 | 1,183 (1,077–1,289) | 2.915,77 | 3.523,40 | 1,184 (1,074–1,293) |
| [direct C2 ×1](../migration/evidence/studies/series/direct-C2-1.1.json) | 1.908,17 | 1.942,83 | 1,007 (0,738–1,174) ? | 1.906,57 | 1.937,15 | 1,001 (0,748–1,167) ? |
| [writer C3 ×1](../migration/evidence/studies/series/writer-C3-1.1.json) | 4.921,18 | 5.170,68 | 1,033 (0,887–1,313) ? | 4.893,70 | 5.138,90 | 1,033 (0,888–1,306) ? |
| [sortby C3 ×1](../migration/evidence/studies/series/sortby-C3-1.1.json) | 5.455,78 | 8.717,19 | 1,687 (1,551–2,009) | 5.425,58 | 8.679,17 | 1,689 (1,543–2,000) |
| [merge C2 ×4](../migration/evidence/studies/series/merge-C2-4.1.json) | 1.482,34 | 1.563,76 | 1,050 (0,615–1,789) ? | 4.661,32 | 4.827,84 | 1,075 (0,603–1,705) ? |
| [cli C2 ×4](../migration/evidence/studies/series/cli-C2-4.1.json) | 887,71 | 973,28 | 1,053 (0,778–1,273) ? | 2.806,97 | 3.050,57 | 1,034 (0,845–1,220) ? |
| [clock C2 ×1](../migration/evidence/studies/series/clock-C2-1.1.json) | 2.076,03 | 2.150,86 | 0,994 (0,811–1,358) ? | 2.048,52 | 2.136,49 | 0,996 (0,806–1,346) ? |
| [clock C2 ×4](../migration/evidence/studies/series/clock-C2-4.1.json) | 1.008,40 | 921,06 | 1,053 (0,613–1,221) ? | 3.124,51 | 2.795,56 | 1,020 (0,625–1,139) ? |
| [select corto](../migration/evidence/studies/series/select-short-1.1.json) | 717,94 | 278,14 | 0,389 (0,323–0,470) | 710,24 | 268,79 | 0,384 (0,331–0,470) |
| [select largo](../migration/evidence/studies/series/select-long-1.1.json) | 281,73 | 275,14 | 1,112 (0,806–1,384) ? | 280,81 | 270,07 | 1,102 (0,805–1,385) ? |
| [encode corto](../migration/evidence/studies/series/encode-short-1.1.json) | 458,70 | 420,43 | 0,916 (0,674–1,050) ? | 457,98 | 412,31 | 0,913 (0,672–1,027) ? |
| [encode largo](../migration/evidence/studies/series/encode-long-1.1.json) | 874,50 | 535,91 | 0,598 (0,464–0,781) | 867,74 | 527,90 | 0,593 (0,470–0,772) |
| [lookup 10](../migration/evidence/studies/series/lookup-narrow-1.1.json) | 261,65 | 273,19 | 1,057 (0,846–1,367) ? | 251,86 | 272,45 | 1,058 (0,887–1,367) ? |
| [lookup 1.024](../migration/evidence/studies/series/lookup-wide-1.1.json) | 6.833,43 | 563,96 | 0,077 (0,070–0,103) | 6.831,20 | 554,12 | 0,076 (0,070–0,102) |
| [layout AoS](../migration/evidence/studies/series/layout-aos-1.1.json) | 405,93 | 548,32 | 1,249 (1,055–1,626) | 405,35 | 547,64 | 1,249 (1,055–1,627) |
| [layout SoA](../migration/evidence/studies/series/layout-soa-1.1.json) | 294,83 | 981,89 | 3,526 (2,151–4,752) | 293,93 | 981,22 | 3,708 (2,153–4,776) |

| Serie | CPU interna, ms | CPU wait4, ms | Diferencia mediana, ms | Mínimo | Máximo |
|---|---:|---:|---:|---:|---:|
| [clock C2 ×1](../migration/evidence/studies/series/clock-C2-1.1.json) | 2.134,412 | 2.136,492 | 2,080 | 1,507 | 2,934 |
| [clock C2 ×4](../migration/evidence/studies/series/clock-C2-4.1.json) | 2.790,824 | 2.795,555 | 2,960 | 1,718 | 5,152 |

## RSS

| Serie | A, MiB | Máximo A | B, MiB | Máximo B | B/A | Extremos | Control mayor |
|---|---:|---:|---:|---:|---:|---:|---:|
| [direct C1 ×1](../migration/evidence/studies/series/direct-C1-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [direct C2 ×1](../migration/evidence/studies/series/direct-C2-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [writer C3 ×1](../migration/evidence/studies/series/writer-C3-1.1.json) | 344,69 | 344,75 | 344,69 | 344,70 | 1,000 ? | 1,000–1,000 | 8,88 |
| [sortby C3 ×1](../migration/evidence/studies/series/sortby-C3-1.1.json) | 344,70 | 344,70 | 295,94 | 296,00 | 0,859 | 0,859–0,859 | 8,88 |
| [merge C2 ×4](../migration/evidence/studies/series/merge-C2-4.1.json) | 10,96 | 11,70 | 10,89 | 11,08 | control | — | 8,88 |
| [cli C2 ×4](../migration/evidence/studies/series/cli-C2-4.1.json) | 10,49 | 11,01 | 10,81 | 11,02 | control | — | 8,88 |
| [clock C2 ×1](../migration/evidence/studies/series/clock-C2-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [clock C2 ×4](../migration/evidence/studies/series/clock-C2-4.1.json) | 10,90 | 11,51 | 10,74 | 10,99 | control | — | 8,88 |
| [select corto](../migration/evidence/studies/series/select-short-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [select largo](../migration/evidence/studies/series/select-long-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [encode corto](../migration/evidence/studies/series/encode-short-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [encode largo](../migration/evidence/studies/series/encode-long-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [lookup 10](../migration/evidence/studies/series/lookup-narrow-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [lookup 1.024](../migration/evidence/studies/series/lookup-wide-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [layout AoS](../migration/evidence/studies/series/layout-aos-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [layout SoA](../migration/evidence/studies/series/layout-soa-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [compact 23](../migration/evidence/studies/series/compact-23-1.1.json) | 8,88 | 8,88 | 8,88 | 8,88 | control | — | 8,88 |
| [compact 24](../migration/evidence/studies/series/compact-24-1.1.json) | 33,40 | 33,41 | 8,88 | 8,88 | control | — | 8,88 |

## Reproducción de los diagnósticos y pasos pendientes

Seguir [la preparación de los ensayos](alternativas-migracion.md#reproducción) y conservar los mismos directorios privados. Tras el control de las series, con GNU binutils y gprofng, se pueden instrumentar copias, inspeccionar el código generado y muestrear las funciones. Los perfiles comprueban la identidad del ejecutable contra la construcción de su variante, vuelven a comprobar las entradas y comparan la salida completa con la referencia. Se necesita espacio de trabajo privado para las capturas. Los perfiles se ejecutan de uno en uno en la primera CPU permitida, que para estos diagnósticos fue la CPU 2.

```sh
python3 -B migration/study_routes.py
python3 -B migration/study_copies.py
python3 -B migration/study_native.py
for case in C1 C2 C3
do
    python3 -B migration/profile_migration.py --case "$case" --variant base
    if [ "$case" = C3 ]
    then
        variant=sortby
    else
        variant=direct
    fi
    python3 -B migration/profile_migration.py --case "$case" --variant "$variant"
done
```

Para revisar el archivo publicado sin construir programas, añadir `--check migration/evidence` a cada invocación de Python del bloque anterior. Así se comprueban las referencias, la coherencia de los registros y las invariantes comprobables a partir de las muestras. Reproducir directamente la cuenta de llamadas o las huellas del C emitido requiere los ejecutables o una nueva construcción con el mismo entorno.

En una carpeta vacía, copiar [order.n.in](../migration/order.n.in) como `order.n` y ejecutar las siguientes órdenes. Ambas modalidades deben terminar con estado cero e imprimir `1 69744`.

```sh
nexo build --no-hot order.n -o order
./order sortby 65536 1
./order pairs 65536 1
```

La aceptación exige repetir la batería funcional, los errores, precisión, préstamos, visibilidad, bloqueos, cuotas y contadores del [banco](banco-migracion.md) en el candidato publicado. Se deberá trazar en C3 grande la apertura única con 781 escrituras completas, 16.384 bytes finales y un cierre. La comparación conjunta incluye todas las escalas C, la rotación de control e integraciones M y la calibración contemporánea con los motores externos. Se conservarán también los resultados desfavorables y las discrepancias. Rigen las [condiciones de decisión](propuesta-migracion.md#recursos-incertidumbre-y-decisión) y la [validación de B](validacion-propuesta-migracion.md#criterios-para-aceptar-o-descartar-alternativas).
