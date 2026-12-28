# Proceso de trabajo de Nexo.UI

Aplicar este ciclo a cada etapa. Mantener separados los papeles de propuesta, revisión, implementación y validación. Usar español en la coordinación, los planes, los informes internos y los dictámenes.

1. **A propone con contexto limpio.** Iniciar un agente sin historial heredado. Entregarle el objetivo, las restricciones del usuario y las rutas de las fuentes. A revisa los originales y la guía de Nexo, redacta el plan con contratos, límites, pruebas y criterios de aceptación y lo entrega a B.
2. **B valida el plan.** Contrastar la propuesta con las fuentes y los requisitos. Si falta algo, B describe los hallazgos concretos, A corrige el plan y B vuelve a revisarlo. Repetir hasta que B emita `PASS` explícito sobre la versión vigente.
3. **C implementa con contexto limpio tras el PASS de B.** Iniciar otro agente sin historial heredado y entregarle el plan aprobado, los requisitos y las rutas necesarias. C implementa la etapa y sus pruebas. Si debe cambiar el alcance o el contrato, devolver el plan a A y B antes de continuar.
4. **D valida la implementación.** Revisar el código y ejecutar las comprobaciones del plan de forma independiente. D devuelve a C cada fallo con evidencia reproducible. C corrige y D repite la validación completa hasta emitir `PASS` explícito. Registrar la revisión probada y los resultados. Una comprobación bloqueada queda pendiente.

Mantener la biblioteca en Nexo puro. Consultar `compilador/GUIA.md` y seguir `origin/main` de Nexo en un clon independiente según [PLAN.md](PLAN.md). Conservar los originales de AetherUI y Nexo sin cambios. Reservar las herramientas externas para pruebas y mantenimiento.

A, B, C, D y el orquestador usan la habilidad Nexo y su referencia `references/proyectos.md`, junto con [la guía](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/GUIA.md) de la revisión fijada en [nexo.rev](nexo.rev). Las rutas `scripts/...` de [PLAN.md](PLAN.md) y de los informes históricos parten de la carpeta del paquete `Nexo.UI/`. En particular, ejecutar allí `NEXO_REPO=/ruta/al/clon-de-seguimiento bash scripts/upstream.sh`. Ver [las dos formas de invocación](README.md#verificación) y [la procedencia del paquete](VALIDACION.md#traslado-a-nexolibraries). Conservar la habilidad compartida y los planes aprobados sin cambios.

## Trabajo concurrente en Nexo.Libraries

- El orquestador reserva `Nexo.UI/` y registra responsable, tarea, prefijo, rama, ruta, base y revisión. Un solo escritor por ruta. Limitar los cambios a este prefijo. Mantener intactos la raíz compartida, los otros paquetes, `docs/math/`, la documentación global, los archivos ocultos, los permisos, la configuración y la CI. No crear manifiestos, bloqueos ni automatizaciones comunes.
- Comprobar en cada base las instrucciones, los cambios ajenos y los controles vigentes. Partir de `origin/main` actualizado en un clon privado. Cada escritor dispone de una rama local corta y un worktree exclusivos. No intervenir en otras copias. Transferir revisiones por referencias locales explícitas y comprobar los padres antes de integrar por avance rápido. D valida en otra copia completa y limpia. Guardar informes, herramientas, temporales y cachés fuera de los árboles revisados. Evitar cargas pesadas durante las mediciones.
- Comprobar al inicio y al final las revisiones y la limpieza de las referencias y copias de validación, incluidos archivos sin seguimiento. Verificar el éxito de cada consulta de Git antes de interpretar su salida. Desactivar escrituras opcionales en los originales. El seguimiento de Nexo requiere su propio clon y directorio Git. Para leer el histórico usar las [protecciones locales](VALIDACION.md#traslado-a-nexolibraries). Si falla un control ajeno, documentar el fallo y coordinarlo sin alterar el control.

## Integración y recuperación

Solo el orquestador publica directamente en `refs/heads/main` por avance rápido normal, sin PR ni ramas remotas de trabajo. Exigir el `PASS` independiente de D para la punta exacta, su árbol y el plan vigentes. Cualquier cambio posterior, también documental, requiere un nuevo dictamen. Comprobar genealogía, diferencias, bloqueo, consumidor y limpieza. Verificar que `origin` lee y publica en Hackerprod/Nexo.Libraries con un único destino, sin espejo, etiquetas, otras referencias ni submódulos. Consultar por separado las puntas remotas y actualizar la base inmediatamente antes del envío. Durante el traslado, si cambia la punta acordada de UI, detenerse y ratificar el nuevo corte con A y B.

Si avanza `main`, comprobar si ya contiene la punta validada. En caso contrario, revisar el intervalo nuevo, las reglas y la CI. Si el cambio es compatible y disjunto, regenerar la integración en otra rama y worktree sobre la base nueva conservando el intento anterior. En el traslado, reconstruir la importación con la nueva base como primer padre y la punta acordada de UI como segundo, y aplicar solo las adaptaciones propias. Verificar que las demás entradas raíz son idénticas a la base nueva. Registrar las nuevas bases y **repetir toda la validación de D antes de publicar**. Ante colisiones, historias divergentes, importaciones parciales o cambios de contrato, coordinar con los autores y volver a A y B.

Si se interrumpe la conexión, consultar la punta remota antes de reintentar. Ante un rechazo concurrente, repetir el control de avance. Si una regla impide publicar, dejarlo pendiente. No forzar, reescribir ni cambiar protecciones. Tras el envío, confirmar en otro clon completo que la revisión está en la cadena de primeros padres de `main`, revisar cualquier avance posterior y repetir los controles de perímetro, historial, extracción, bloqueo y referencias originales. Comprobar la CI existente y registrar los enlaces permanentes al paquete, a la revisión y al dictamen. Conservar el repositorio de origen y sus referencias.

Antes del envío, guardar el intento local aislado. Para una reversión autorizada tras publicar, repetir el mismo ciclo desde la punta vigente. Si UI permanece intacta, revertir en orden inverso las adaptaciones sin confirmar, luego la importación con `git revert --no-commit -m 1 "$I"`, donde `I` identifica el commit de importación. Preparar un solo commit que retire únicamente el prefijo. Si hay aportaciones posteriores, acordar una recuperación selectiva con sus autores. Repetir D y los controles de concurrencia. Los objetos históricos siguen siendo alcanzables.

## Reporte obligatorio de carencias de Nexo

Esta norma rige desde ahora en todas las etapas, incluida la etapa 8. A, B, C y D avisan de inmediato al orquestador de cualquier carencia del lenguaje, el compilador, `std` o el runtime, aunque exista una solución provisional.

- **A** identifica carencias al contrastar las fuentes originales con `compilador/GUIA.md`.
- **B** verifica la evidencia y que el plan cubra cada hallazgo.
- **C** comunica también las soluciones provisionales que emplee y sus límites.
- **D** comprueba de forma independiente los hallazgos y los enlaces a las incidencias antes de emitir `PASS`.

En cuanto se confirme una carencia, el orquestador revisa las [incidencias de Nexo](https://github.com/Hackerprod/Nexo/issues) abiertas y cerradas. Si ya existe una, aporta allí solo la evidencia nueva. En otro caso, abre una por cada problema distinto. La corrección en Nexo corresponde a la sesión de Nexo.

Escribir **en inglés** todos los títulos, cuerpos, comentarios y actualizaciones dirigidos a Nexo. Mantener los antecedentes publicados. Incluir en el reporte el SHA de Nexo, el contexto y un enlace permanente al archivo probado de Nexo.UI, un ejemplo mínimo o pasos de reproducción, los resultados observado y esperado, el impacto, la alternativa si existe, sus límites y una prueba de aceptación. Registrar en la entrega la URL de cada incidencia y la revisión probada. Si falla la publicación, registrar el motivo y reintentar hasta publicar. El reporte queda pendiente mientras tanto.

Al seguir `origin/main` con `bash scripts/upstream.sh` en el clon independiente de Nexo según [PLAN.md](PLAN.md), revisar los cambios y la guía y reportar los nuevos hallazgos. Si la revisión difiere de `nexo.rev`, compilarla en una copia aislada y repetir con ese binario las reproducciones y las pruebas de la etapa antes de dar por resuelta una carencia o actualizar `nexo.rev`.

### Antecedentes

Las revisiones de referencia son Nexo `b87b8031c08f1e1afec119aa438cf64d5ae7d989` y Nexo.UI `3725740d`. El caso #5 surgió durante el trabajo en curso sobre coincidencia de selectores.

| Incidencia | Necesidad de Nexo.UI |
| --- | --- |
| [#3](https://github.com/Hackerprod/Nexo/issues/3) | Configurar la pila del hilo de entrada en `nexo build` para probar árboles profundos con memoria limitada. |
| [#4](https://github.com/Hackerprod/Nexo/issues/4) | Leer decimales directamente como `F32` para evitar el doble redondeo en colores CSS. |
| [#5](https://github.com/Hackerprod/Nexo/issues/5) | Editar a la vez dos posiciones distintas de una `List<T>` sin extraer los elementos. |
| [#6](https://github.com/Hackerprod/Nexo/issues/6) | Obtener los bits de un `F32` como `U32` y reconstruir el valor para pruebas diferenciales. |

Durante el traslado, con la misma revisión de Nexo, se registraron [#45](https://github.com/Hackerprod/Nexo/issues/45) y [#46](https://github.com/Hackerprod/Nexo/issues/46). Comprobar en el bloqueo escrito tanto la ruta como la huella y repetir `nexo lock --check` según el [procedimiento del consumidor](README.md#uso-local).
