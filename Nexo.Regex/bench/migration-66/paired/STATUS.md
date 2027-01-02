# Estado de preparación C

## Piloto cerrado

- El piloto de ocho series terminó con código 0. Duró 15:57.091 y dejó 113 filas selladas: 40 pares útiles de tiempo, 10 pares de tiempo descartados por ser cortos, 40 pares RSS y 7 calibraciones. No se registraron lados fallidos.
- La identidad CPU 2 conserva SHA-256 `c3fdb8bb38bd2d6aa9891ca8ac82971f1573a25b1fbe54aff2e3a5c317f271e6`. El SHA-256 del inventario sellado del piloto es `825012da63ead3a35d0b511f7a9bfb47500af61f42c053aae78a3f0e150af2df`.
- Herramientas del piloto: compilador base b87 con SHA `87f8b50026e370da41108a7a4265f82686685b05f261f0960e5e201db4515d68`, candidato 66 con SHA `7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7`, helper `measure` con SHA `9cb1c619970686daebfb46b813268b2f3a6726282a65354111886088d1a16fa4`.
- `pilot-portable-20270102-a` guarda 15 archivos de evidencia, tres anclas de salida de 17.364.086 bytes y un mapa para las 120 rutas originales (694.563.440 bytes lógicos). `portable_verify.py` comprobó bundle, mapa, anclas y huellas. La restauración copia las anclas al nuevo destino antes de crear hard links, así las salidas restauradas no pueden cambiar el bundle.
- Los directorios originales del piloto y de control permanecen preservados. Las herramientas nuevas de formal no alteran los hashes registrados por su identidad.

## Instrumentos formales preparados

- `formal_tranche.py` ejecuta la campaña completa desde un cursor sellado y detiene cada llamada al cerrar el número autorizado de series. Rechaza series parciales, bloquea `-O` y `-OO` antes de crear salida, verifica afinidad, ambiente, fuentes, manifests, datos, seis workers, compiladores, helper wait4 y controladores. Los recibos `tranches/<cursor>.json` son inmutables. En cursor 192 ejecuta `verify_records.py`.
- `formal_verify.py` fija los nombres, grupos, índices y orden exactos de las 96 series de tiempo y 96 RSS; valida parejas AB/BA, índices, lotes, calibración, dos calentamientos, epochs inválidos cortos y el único epoch válido, además del raw stdout/stderr. `raw-seal.json` conserva hashes independientes de cada stream capturado.
- `formal-preflight-report.json`, versión `regex-66-formal-tranche-preflight-2027-01-02.1`, registra el flujo sintético completo en CPUs 0–1. Rechazó calendario de 191 series y calendario reordenado, detectó un raw alterado tras reencadenar el journal y resellar el inventario exterior, rechazó `-O` y `-OO`, y bloqueó la recuperación dentro de una serie.
- El preflight cerró 192 series sintéticas como ocho tramos con cursores 24, 48, 72, 96, 120, 144, 168 y 192. Cerró en `COMPLETE` y verificó el sello. No ejecutó binarios de producto ni abrió relojes de medición.
- También se aceptó el patrón real del piloto `plain.bytes.1048576`: diez parejas cortas descartadas seguidas por diez parejas válidas. El control negativo rechazó el mismo epoch marcado inválido sin prueba de que sus duraciones fueran cortas.

## Apertura futura

- `formal-tranche-plan.json` propone ocho tramos de 24 series; el calendario fija sus cursores. El piloto tardó 15:57.091. La estimación provisional de campaña completa sigue en 2,5–4,5 horas y se usa solo para presupuestar ventanas.
- Antes de la campaña se debe generar una identidad formal nueva en CPU 2, con `NEXO_CACHE=no` y los overrides unset. La guía autocontenida está en `formal-README.md`; debe mantenerse intacta la identidad piloto.
- No hay autorización de medición formal. Requiere una autorización específica posterior por tramo o campaña.
