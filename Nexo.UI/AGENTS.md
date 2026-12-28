# Proceso de trabajo de Nexo.UI

Aplicar este ciclo a cada etapa. Mantener separados los papeles de propuesta, revisión, implementación y validación.

1. **A propone con contexto limpio.** Iniciar un agente sin historial heredado. Entregarle el objetivo, las restricciones del usuario y las rutas de las fuentes. A revisa los originales y la guía de Nexo, redacta el plan con contratos, límites, pruebas y criterios de aceptación y lo entrega a B.
2. **B valida el plan.** Contrastar la propuesta con las fuentes y los requisitos. Si falta algo, B describe los hallazgos concretos, A corrige el plan y B vuelve a revisarlo. Repetir hasta que B emita `PASS` explícito sobre la versión vigente.
3. **C implementa con contexto limpio tras el PASS de B.** Iniciar otro agente sin historial heredado y entregarle el plan aprobado, los requisitos y las rutas necesarias. C implementa la etapa y sus pruebas. Si debe cambiar el alcance o el contrato, devolver el plan a A y B antes de continuar.
4. **D valida la implementación.** Revisar el código y ejecutar las comprobaciones del plan de forma independiente. D devuelve a C cada fallo con evidencia reproducible. C corrige y D repite la validación completa hasta emitir `PASS` explícito. Registrar la revisión probada y los resultados. Una comprobación bloqueada queda pendiente.

Mantener la biblioteca en Nexo puro. Consultar `compilador/GUIA.md` y seguir `origin/main` de Nexo en un clon independiente según [PLAN.md](PLAN.md). Conservar los originales de AetherUI y Nexo sin cambios. Reservar las herramientas externas para pruebas y mantenimiento.

## Reporte obligatorio de carencias de Nexo

Esta norma rige desde ahora en todas las etapas, incluida la etapa 8. A, B, C y D avisan de inmediato al orquestador de cualquier carencia del lenguaje, el compilador, `std` o el runtime, aunque exista una solución provisional.

- **A** identifica carencias al contrastar las fuentes originales con `compilador/GUIA.md`.
- **B** verifica la evidencia y que el plan cubra cada hallazgo.
- **C** comunica también las soluciones provisionales que emplee y sus límites.
- **D** comprueba de forma independiente los hallazgos y los enlaces a las incidencias antes de emitir `PASS`.

En cuanto se confirme una carencia, el orquestador revisa las [incidencias de Nexo](https://github.com/Hackerprod/Nexo/issues) abiertas y cerradas. Si ya existe una, aporta allí la evidencia nueva. En otro caso, abre una por cada problema distinto. La corrección en Nexo corresponde a la sesión de Nexo.

Incluir en el reporte el SHA de Nexo, el contexto y una referencia concreta de Nexo.UI, un ejemplo mínimo o pasos de reproducción, los resultados observado y esperado, el impacto, la alternativa si existe y una prueba de aceptación. Registrar en la entrega la URL de cada incidencia y la revisión probada. Si falla la publicación, registrar el motivo y reintentar hasta publicar. El reporte queda pendiente mientras tanto.

Al seguir `origin/main` con `bash scripts/upstream.sh` en el clon independiente de Nexo según [PLAN.md](PLAN.md), revisar los cambios y la guía y reportar los nuevos hallazgos. Si la revisión difiere de `nexo.rev`, compilarla en una copia aislada y repetir con ese binario las reproducciones y las pruebas de la etapa antes de dar por resuelta una carencia o actualizar `nexo.rev`.

### Antecedentes

Las revisiones de referencia son Nexo `b87b8031c08f1e1afec119aa438cf64d5ae7d989` y Nexo.UI `3725740d`. El caso #5 surgió durante el trabajo en curso sobre coincidencia de selectores.

| Incidencia | Necesidad de Nexo.UI |
| --- | --- |
| [#3](https://github.com/Hackerprod/Nexo/issues/3) | Configurar la pila del hilo de entrada en `nexo build` para probar árboles profundos con memoria limitada. |
| [#4](https://github.com/Hackerprod/Nexo/issues/4) | Leer decimales directamente como `F32` para evitar el doble redondeo en colores CSS. |
| [#5](https://github.com/Hackerprod/Nexo/issues/5) | Editar a la vez dos posiciones distintas de una `List<T>` sin extraer los elementos. |
| [#6](https://github.com/Hackerprod/Nexo/issues/6) | Obtener los bits de un `F32` como `U32` y reconstruir el valor para pruebas diferenciales. |
