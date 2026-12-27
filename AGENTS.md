# Proceso de trabajo de Nexo.UI

Aplicar este ciclo a cada etapa. Mantener separados los papeles de propuesta, revisión, implementación y validación.

1. **A propone con contexto limpio.** Iniciar un agente sin historial heredado. Entregarle el objetivo, las restricciones del usuario y las rutas de las fuentes. A revisa los originales y la guía de Nexo, redacta el plan con contratos, límites, pruebas y criterios de aceptación y lo entrega a B.
2. **B valida el plan.** Contrastar la propuesta con las fuentes y los requisitos. Si falta algo, B describe los hallazgos concretos, A corrige el plan y B vuelve a revisarlo. Repetir hasta que B emita `PASS` explícito sobre la versión vigente.
3. **C implementa con contexto limpio tras el PASS de B.** Iniciar otro agente sin historial heredado y entregarle el plan aprobado, los requisitos y las rutas necesarias. C implementa la etapa y sus pruebas. Si debe cambiar el alcance o el contrato, devolver el plan a A y B antes de continuar.
4. **D valida la implementación.** Revisar el código y ejecutar las comprobaciones del plan de forma independiente. D devuelve a C cada fallo con evidencia reproducible. C corrige y D repite la validación completa hasta emitir `PASS` explícito. Registrar la revisión probada y los resultados. Una comprobación bloqueada queda pendiente.

Mantener la biblioteca en Nexo puro. Consultar `compilador/GUIA.md` y seguir `origin/main` de Nexo en un clon independiente según [PLAN.md](PLAN.md). Conservar los originales de AetherUI y Nexo sin cambios. Reservar las herramientas externas para pruebas y mantenimiento.
