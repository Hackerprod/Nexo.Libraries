# Cómo aislar el efecto de cada cambio en Nexo.Data

La [comparación de compiladores](comparacion-compiladores.md) mantuvo fijas las fuentes. En este estudio, todas las variantes usan [Nexo 07ac8865](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0) con la misma configuración. La base es `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. El [constructor](../migration/study_build.py) extrae el árbol de referencia en una carpeta privada por ensayo y aplica un parche cada vez. Las variantes son experimentales. La decisión de llevar un cambio al paquete requiere una ventaja comprobable y superar las puertas de la [propuesta](propuesta-migracion.md#6-nueva-comparación-pareada) y la [validación técnica](validacion-propuesta-migracion.md#criterios-para-aceptar-o-descartar-alternativas). El resultado de combinar cambios se medirá aparte. Los datos son sintéticos.

## Cambios ensayados

Los enlaces conducen a diferencias completas respecto de la base. Cuando cambia el paquete se exige el rechazo de los dos bloqueos antiguos y se generan otros únicamente en la copia. Se repiten las 21 pruebas con sus nombres, el ejemplo de documentación y la comparación de la API normalizada.

| Variante | Hipótesis y prueba de control | Comparación temporal |
|---|---|---|
| [direct](../migration/studies/direct.diff) | Validar el registro cerrado con `text.CheckUtf8` y copiar solo el texto necesario. Si hay cabecera, token nulo, texto con escapes, filtro que recibe texto o una conversión dudosa se conserva la conversión del registro. Los errores de UTF-8 marcan el comienzo del campo original. Se contrasta con el oráculo extra de 127.389 entradas y su muestra interpretada. | C1 y C2, un trabajador |
| [writer](../migration/studies/writer.diff) | Un descriptor hasta `Finish`, con apertura tardía y truncado también para una salida vacía. Doce trazas de 0, 3, 8.192 y 8.195 identificadores incluyen errores de escritura, segunda escritura y cierre. Se exigen cierre único, prefijo correcto y primer diagnóstico. | C3, un trabajador |
| [sortby](../migration/studies/sortby.diff) | Orden estable de índices con clave por vista en vez de construir pares propios. Se conservan la detección de tiradas ordenadas, las vías mixtas y el montículo acotado. Se comprueban los empates, la salida completa y las cuotas también mediante el cliente adicional. | C3, un trabajador |
| [merge](../migration/studies/merge.diff) | Una edición del acumulador por subtotal. El caso adicional reparte 65 productos entre 64 archivos y contrasta el primer subtotal y ambos extremos. La cota de los importes del banco permite sumar subtotales. Los grupos públicos deben detectar cada suma intermedia fuera de I64. | C2, cuatro trabajadores |
| [cli](../migration/studies/cli.diff) | Propagar el código de `cli.Exit` con ruta y causa propias desde cada tarea. Se mantienen la ventana de cuatro, el orden de consumo y los 256 fallos y 522 conflictos de la primera comparación. | C2, cuatro trabajadores |
| [clock](../migration/studies/clock.diff) | Observar la CPU interna del proceso con todos sus hilos. Se compara con la CPU de `wait4` y se comprueba por separado si las lecturas introducen un coste detectable. | C2, uno y cuatro trabajadores |
| [select](../migration/studies/select.diff) | Comparar una vista de la columna con el literal UTF-8 por bytes. Los nulos siguen las reglas del plan. | Texto corto y largo |
| [encode](../migration/studies/encode.diff) | Emitir texto validado desde la vista. Se cuentan primero las comillas duplicadas y se mantienen los desempates entre las tres cuotas de escritura. | Texto corto y largo |
| [lookup](../migration/studies/lookup.diff) | Buscar duplicados con mapas solo al superar 64 nombres o índices. La [sonda de límites](../migration/guard.n.in) verifica proyección inversa, campos e índices repetidos y orden respecto de nombres desconocidos y cuotas con 64 y 65 columnas en ambos modos y 1.024 en binario. | 10 y 1.024 campos |
| [layout](../migration/studies/layout.n.in) | Comparar una lista de pares I64 con las dos disposiciones de `Table` en una proyección fija. Se llenan 65.536 pares y se reducen importes, conservando el último identificador en el resultado. Los esquemas dinámicos y la validez de las columnas quedan fuera de esta prueba. | Lista frente a AoS y lista frente a SoA |

Los restantes controles contestan preguntas concretas sin estimar una aceleración.

- [consumer](../migration/studies/consumer.diff) envía los bytes producidos con `console.WriteBytes` y comprueba `console.Flush`. Se verifican los mismos bytes por memoria, archivo y entrada estándar y el error de tubería cerrada tanto en intérprete como en binario.
- [reserve](../migration/studies/reserve.diff) reserva capacidad para los 65.536 bytes de la salida binaria de identificadores y propaga el fallo por la vía de E/S del consumidor. La [prueba auxiliar](../migration/studies/reserve.n.in) pide el máximo I64 sobre tres bytes ya presentes, verifica el error −9901 sin pérdida de contenido ni de capacidad y después solicita 65.536 bytes **adicionales**. No garantiza la recuperación ante cualquier falta de memoria posterior.
- [compact](../migration/studies/compact.n.in) conserva 128 recortes de textos independientes de más de 256 KiB. Se compara el pico de memoria con y sin `Compact` por separado para 23 y 24 bytes. Se comprueba todo el contenido de los recortes.
- La sonda de M se limita a copias privadas del original y la integración. Para cada binario se preparan dos versiones que difieren en un vaciado de salida tras anunciar `ready` en los modos de lote. Al abrir para escritura la FIFO de consultas se comprueba que el lector ya llegó a ese punto. Con la salida dirigida a otra tubería se observa durante 250 ms si hay una línea disponible antes de enviar la consulta. Tras enviarla se exigen exactamente los 76 bytes de referencia. El servidor queda intacto. Ningún cambio de vaciado se traslada a las medidas de M.

## Tamaños, relojes y criterio

Las ocho series del banco C usan 6.400.000 filas en 64 archivos y bloques de 8.192 filas. Cada proceso vuelve a abrir sus entradas. El tiempo interno abarca el plan, la lectura, el cálculo y el cierre. Se comprueba la salida byte a byte fuera del reloj. La duración exterior incluye el arranque y la última espera del lanzador. La CPU exterior suma usuario y sistema mediante `wait4`. La diferencia entre esta CPU y la leída con `CpuTicks` incluye los extremos no instrumentados y la resolución de los dos relojes. No se interpreta como tiempo de espera de disco.

Las ocho series de operaciones breves usan la [sonda de tabla](../migration/studies/layout.n.in) o la [de operaciones públicas](../migration/studies/operations.n.in). En los planes se crea el lector y se consulta su esquema en cada vuelta. En selección y escritura se reutiliza un bloque inmutable de 8.192 filas con un campo de texto y un entero. Los textos tienen una o 96 letras á seguidas de coma, LF, comilla y un último byte que alterna entre cero y uno. Se seleccionan las 4.096 filas impares proyectando solo el entero. Para escribir se esperan 121.770 o 1.678.250 bytes, calculados con el módulo CSV de Python. Se comprueba el contenido de la primera y la última salida del lote y se acumula la longitud de cada una. La preparación y la verificación de los bytes quedan fuera del tiempo interno. El tiempo exterior las incluye.

El número de repeticiones se calibra aparte en cada contraste hasta que ambas variantes alcanzan 220 ms de operación. Después se fija el mismo número para ambas y se exigen al menos 100 ms por lote. Las dos series de recortes completan las 18 comparaciones. Se aplican [las reglas del banco](banco-migracion.md) para control de lanzamiento, memoria, afinidad, cuota y conservación de los intentos. Cada serie incluye un calentamiento por variante y seis pares alternados. Los calentamientos cuentan para los máximos absolutos de memoria. Si algún pico de una serie queda a 2 MiB o menos sobre el mayor de los controles, se omite el cociente de memoria.

Los contadores y las trazas se toman por separado de los tiempos. Las duraciones que puedan escribir los programas durante la construcción y las comprobaciones funcionales carecen de valor comparativo. Solo se analizan los datos de las series con controles válidos. Un efecto con signos opuestos en los dos órdenes, con la unidad entre los cocientes extremos o con una MAD que alcanza la distancia de la mediana a la unidad se considera incierto. La muestra de seis pares tiene baja potencia y estos contrastes carecen de corrección por comparaciones múltiples. Se publicarán también los efectos adversos.


## Reproducción

Partir del [entorno y los datos del banco](banco-migracion.md#entorno-y-datos) y de una carpeta privada que aún no tenga la subcarpeta `studies`. Se requieren también GNU `patch` y las referencias de la primera comparación. La referencia de las herramientas es `5db41de3013241e0160267a37a871b22f686ca50`, que contiene los [once parches y cuatro programas auxiliares](../migration/studies/) y [la prueba del plan](../migration/guard.n.in).

```sh
export NEXO_DATA_STUDIES=5db41de3013241e0160267a37a871b22f686ca50
python3 -B migration/study_build.py all
python3 -B migration/study_guard.py
```

El [constructor](../migration/study_build.py) y [la prueba de duplicados](../migration/study_guard.py) generan los controles de funcionamiento. El [lanzador](../migration/study_measure.py) comprueba sus huellas y las de las herramientas antes y después de la campaña. Para la orden siguiente se necesita una ventana exclusiva con la afinidad y cuotas de la primera comparación.

```sh
python3 -B migration/study_measure.py
```

La opción `--reverse` invierte los pares para una réplica independiente. Cada intento se escribe por separado. En un reinicio se omiten las series válidas y se preservan los intentos incompletos. Se archivan controles y calentamientos. Una interrupción o un control de memoria inválido obligan a repetir la serie afectada entera. Se conserva el límite de tres intentos.

El [verificador](../migration/study_verify.py) reconstruye en memoria la aplicación exacta de cada diferencia, comprueba órdenes, tiempos, trabajadores, entradas y salidas y recalcula las distribuciones con sus cocientes y diferencias. Se alteran copias de cada serie después del control positivo. Debe rechazar 216 modificaciones en total, entre ellas cambios de ejecutable, orden, RSS, contenido o número de muestras, marca de arranque, duración insuficiente y calibración omitida.

```sh
python3 -B migration/study_verify.py --write
python3 -B migration/study_verify.py
```

Al verificar una copia publicada se omite `--write` y se pasa `--folder` con la ruta de los datos de atribución que contiene `manifest.json`. Los registros acreditan la identidad comprobada de los binarios. Para cotejar sus archivos físicos hay que conservar además los directorios de construcción.
