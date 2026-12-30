# Nexo.Math 0.1.0 · verificación D6 tras el primer control

**30 de diciembre de 2026 · verificación superada.** Se completó la comprobación que quedó pendiente en el [primer control de disponibilidad](disponibilidad-0001-migracion.md) de `fb385728a10a40a44aca22cd1d15cab1b5ac51e3`. Las pruebas se ejecutaron en CPU 2 sobre copias externas. No se inició la segunda oportunidad ni se ejecutaron mediciones de Math.

## Protección de los destinos y comparación por bytes

[El control D6](../pruebas/destinos.py) rechazó destinos internos en los 18 lanzadores. El generador de informes rechazó también los ocho destinos indebidos, reprodujo fuera del proyecto los 18 archivos históricos y conservó el inventario de la copia. Un bloqueo obsoleto provocó el rechazo antes de escribir.

El lanzador de disponibilidad rechazó por su causa prevista las siete rutas de prueba. Se incluyeron rutas relativas, internas, ascendentes y con enlaces, también entre los argumentos del banco y de los originales. Las siete pruebas conservaron el contenido de los archivos y las fechas de modificación de archivos y directorios.

Los cuatro informes regenerados coincidieron byte por byte con los publicados. Las [pruebas sintéticas](instrumental-disponibilidad-migracion.md#controles-previos-sin-sonda-real) emplearon relojes, consumos, intervalos y decisiones simulados.

| Informe cotejado | SHA-256 |
|---|---|
| [D6](../pruebas/resultados/disponibilidad/destinos.json) | `d83c610e6b6a1860296c3ef68a3825b033929593df96b82de234ca6cf43ca7a8` |
| [Siete guardas](../pruebas/resultados/disponibilidad/guardas.json) | `037dbb9df81047c72940ba87541ac939ac3e1f20b37b35254f83620ec90178f9` |
| [Controles sintéticos](../pruebas/resultados/disponibilidad/controles.json) | `5eebe57878d40a316f9d532a95a0d6d87327fb3fa946ed031c4b300e55c9e7b7` |
| [Instrumental](../pruebas/resultados/disponibilidad/instrumental.json) | `f24ae9af1095736fa7b011999e69655cb61e944fb2b5b8269ac21626db8f20ee` |

## Continuidad del registro

Al preparar la [relectura](disponibilidad-0001-migracion.md#relectura-sin-carga-y-estado-pendiente) se ubicó inicialmente el registro dentro del directorio padre de la copia de `Nexo.Math`. D6 rechazó ese destino por estar dentro del área protegida. Se usó otra copia del mismo registro y del banco fuera de ese directorio. El lector reprodujo exactamente la salida anterior, con SHA-256 `77ea8231f6eb80b161436daffab9bfc4d54d5275cb4ff9b4a8c40b946e5e2e02`.

La [reserva](../pruebas/resultados/disponibilidad/reserva.json) y los seis archivos del control coincidieron con los originales. Se verificaron las huellas del banco, la interrupción, el acta con su enmienda, el tramo 0001 y el instrumental. El [cierre de disponibilidad](../pruebas/resultados/disponibilidad/controles/0001/cierre.json) conserva el código 2, sin entrega a Math y con la segunda oportunidad pendiente de autorización exclusiva en su franja. Siguen vigentes los descartes y el cierre por presión de la [primera ventana](ventana-0001-migracion.md). La comparación sigue sin selección en los 36 casos.
