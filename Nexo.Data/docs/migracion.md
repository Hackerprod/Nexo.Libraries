# Usar Nexo.Data 0.1.0 en la revisión 07ac8865

**Candidato de migración en revisión.** La [comparación de implementación](comparacion-implementacion.md) descarta integrar `703e05f` por el aumento del tiempo de C1 con 6,4 millones de filas. La aplicación mixta también superó la meta de tiempo de consultas con un trabajador.

La versión del paquete sigue siendo 0.1.0. El compilador de destino es [07ac8865adada732f82f264d90a5fce9d33709a0](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0/compilador). El [contrato público](../data.n) conserva los nombres, tipos, variantes y préstamos. El CSV mantiene el mismo dialecto y los mismos límites. La [primera comparación](comparacion-compiladores.md) explica qué cambia al renovar únicamente el compilador. El [estudio por cambios separados](alternativas-migracion.md) describe los ensayos. Las [decisiones de implementación](decisiones-migracion.md) explican qué cambios se incluyen y cuáles se descartaron.

## Actualizar una aplicación

1. Comprueba `nexo version --json`. El campo de revisión debe identificar el destino y el árbol debe estar limpio. El número 0.9.0 coincide con el de revisiones anteriores.
2. Mantén la dependencia local en el manifiesto de tu aplicación. Si ya estaba fijada, comprueba el cambio con `nexo lock --check`. La huella debe cambiar al cambiar el contenido del paquete, aunque la versión no varíe. Revisa la procedencia y genera un bloqueo nuevo con `nexo lock`. Comprueba de nuevo el archivo con `nexo lock --check`.
3. Ejecuta `nexo check`, `nexo test` y una compilación limpia. Para proyectos que consumen vistas de texto, asegúrate de que su propietario sigue vivo durante el uso. Para proyectos con salida por tubería, comprueba además el caso de un consumidor que deja de leer.

## Alcance de la actualización

La combinación de cambios se fijó en `703e05f07d6b962d577e8cf5cb0ac57ea0eab628`. La [prueba de compatibilidad](../migration/evidence/compatibility.json) ejecutó `nexo check --json` sobre extracciones privadas de ese candidato.

| Directorio | Nexo 4badaa41 | Nexo 07ac8865 |
|---|---|---|
| Paquete | Sin errores en esta comprobación | Sin errores |
| `examples/consumer` | NX-E0101 en `console.WriteBytes` y `console.Flush` | Sin errores |
| `bench` | NX-E0101 al encontrar `fs.Writer` | Sin errores |

Actualiza también el compilador de tus consumidores. Para reproducir la versión anterior completa, empareja Data `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` con Nexo `4badaa41d921902731fe644de9a8f8d27aefe680`. El control sintáctico y de tipos del paquete nuevo con ese compilador antiguo no cubre su ejecución.

El cambio de fuentes afecta a la huella que aparece en `nexo.lock`. Las aplicaciones incluidas rechazaron sus dos bloqueos antiguos con el mensaje «su código ha cambiado». Tras regenerarlos en copias se reprodujeron byte a byte los archivos de [ejemplo](../examples/consumer/nexo.lock) y [banco](../bench/nexo.lock). En un consumidor local la ruta se calcula desde su propio manifiesto. Mantén tu ruta relativa.

`Batch.Select` compara el texto ya validado con el literal por bytes UTF-8. `EncodeCsv` lo emite desde la vista de la columna y comprueba la expansión de comillas antes de añadir el campo. Al buscar duplicados en el plan, se usa un mapa si una secuencia de nombres o índices supera 64 elementos. El comportamiento del filtro de lectura, el formato numérico, la precedencia de las cuotas y el orden global permanecen iguales.

El [cliente adicional](../migration/views.n.in) compara 140 salidas por modalidad y versión. Emplea cuatro separadores con tres tokens nulos, después aplica ocho predicados a 16 literales y proyecta las dos columnas en orden inverso. El [resultado](../migration/evidence/views.json) coincide con el [oráculo independiente](../migration/check_views.py) en 23 filas con el intérprete y 1.913 con el binario. Entre las filas hay textos de 22, 23 y 24 bytes, nulos, NUL, secuencias Unicode compuestas y descompuestas, el prefijo BOM, comillas consecutivas y saltos de línea. El cliente sobrescribe la entrada antes de finalizar la lectura.

Además prueba 64 combinaciones de límites de campo, registro y salida sobre un texto de cuatro comillas. Su representación ocupa diez bytes antes del LF y once con él. Si los tres límites son nueve se obtiene `FieldLimit`. Con los tres en diez se obtiene `OutputLimit` porque el LF entra en el límite de salida. Se comprueban también los planes de 64 y 65 campos, y en el binario los de 1.024.

## Lectura por fragmentos

`Feed` admite cualquier corte, incluso en medio de una secuencia UTF-8, una comilla doble o un CRLF. Usa el número de bytes consumidos para volver a entregar el sufijo antes de reutilizar el búfer. Una lectura corta requiere otra lectura. Solo el cero de la lectura exterior lleva a `Finish`. Un fragmento vacío es una entrada válida y no cierra el lector.

Las filas rechazadas por un predicado y las columnas omitidas se siguen validando. Si el campo citado empieza en el byte 2 y contiene un escalar inválido en el 4, el diagnóstico informa del 2, incluso si el campo no se proyecta. Una cabecera cuenta como registro y cada LF dentro de comillas avanza la línea. Al fallar una operación mutante el lector queda cerrado para nuevas operaciones mutantes. Los bloques entregados conservan sus datos.

`TextBytes` presta una vista del bloque. Si hay que conservar el valor sin retener ese bloque, obtén `Text`. El esquema, los literales y el token nulo se compactan al construir el plan. El almacenamiento de una clave de grupo o un candidato de ordenación debe sobrevivir a la liberación de los bloques de entrada.

## Salida, errores y capacidad

El [ejemplo de ventas](../examples/consumer/main.n) acumula el informe en memoria y solo comienza a enviarlo después de validar toda la entrada. La cuota de salida se aplica **por llamada** a `EncodeCsv`. Si acumulas varios resultados, limita el total en tu aplicación. Cada llamada añade LF al final de cada registro.

### Consola

`console.Print` y `console.WriteBytes` devuelven `Result`. Si el búfer admite el mensaje, el error de una tubería cerrada puede manifestarse al vaciarlo. Si el mensaje lo llena, la propia escritura puede fallar. Comprueba ambas operaciones. El ejemplo propaga el fallo de la escritura y, si esta tuvo éxito, devuelve el resultado de `console.Flush()`. El diagnóstico de consola conserva el código −9002 y el estado 1. La función libre `Print` carece de resultado y una tubería cerrada puede terminar el proceso por SIGPIPE. Las pruebas con salidas próximas a 65.536 bytes están en la [comparación inicial](comparacion-compiladores.md). El umbral observado depende del modo de ejecución. Evita hacer depender la corrección de ese tamaño.

### Archivos

Cuando vayas a escribir varios fragmentos, abre el destino una sola vez con `fs.OpenWrite`, entrega los bytes mediante `edit writer.Write` y comprueba el cierre con `move writer.Finish()`. Una apertura de escritura puede truncar un destino existente. Si la lectura debe completarse antes de publicar, retrasa la apertura hasta confirmar la primera entrega o una salida vacía intencionada. Para una única entrega también se puede usar `fs.WriteBytes`. Conserva la primera causa si falla una operación. Un error tardío puede dejar un prefijo en disco. El cierre comprobado carece de garantías de publicación atómica y de persistencia tras una pérdida de alimentación.

### Cuotas

Los límites de grupos y de ordenación controlan el tamaño lógico. Aparte de esos datos hay capacidad reservada, índices y almacenamiento temporal de ordenación. La memoria física disponible depende del proceso y del sistema. `TryReserve` solicita elementos adicionales y puede devolver −9901. Si ya tienes tres bytes y pides otros 65.536, el objetivo es al menos 65.539. Esa comprobación solo cubre la petición concreta. Inserciones, copias y mapas pueden requerir memoria adicional.

## Verificar sin alterar los resultados históricos

Desde `Nexo.Data/` utiliza los comandos de la [guía principal](../README.md#verificación). Los controles de E/S con fallos inyectados requieren Linux y `strace`. Para las pruebas de recursos, reserva un entorno aislado con las condiciones del [banco de migración](banco-migracion.md#entorno-y-datos).

Las [muestras originales](../bench/results/) incluyen las huellas de las fuentes que las generaron. Para verificarlas con sus propias fuentes utiliza `python3 -B migration/history.py` en el entorno indicado por el banco. El programa extrae `142e0be` en un directorio privado, contrasta cada archivo y vuelve a calcular el resumen sin repetir las mediciones. Los comandos de [la guía histórica](pruebas.md) corresponden a aquella revisión y su compilador.

Los datos sintéticos del banco se conservan en solo lectura, separados de las nuevas salidas. Las conclusiones de rendimiento se limitan a esos datos, al entorno documentado y a los programas ensayados. Los resultados no se pueden extrapolar al archivo privado ausente.

### Controles del candidato

Para comprobar las dos evidencias adicionales, sitúate en `Nexo.Data/` dentro de un repositorio que conserve la historia citada. Activa el [entorno del banco](banco-migracion.md#entorno-y-datos) y ejecuta lo siguiente.

```sh
CANDIDATE=703e05f07d6b962d577e8cf5cb0ac57ea0eab628
python3 -B migration/check_compatibility.py --product "$CANDIDATE" --check migration/evidence
python3 -B migration/check_views.py --product "$CANDIDATE" --check migration/evidence
```

La primera orden revisa los diagnósticos y las huellas de los bloqueos. La segunda recalcula entradas, salidas de referencia y huellas de los programas fuente. Para compilar y repetir los casos desde cero, usa directorios privados vacíos de trabajo y resultados y quita `--check migration/evidence` de cada orden. Los [controles de compatibilidad](../migration/check_compatibility.py) requieren los dos compiladores. Las pruebas de vistas usan el de destino en ambos lados.
