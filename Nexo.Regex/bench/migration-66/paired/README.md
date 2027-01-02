# Instrumentos del contraste pareado

Este subdirectorio fija el plan de tiempos y RSS para el árbol de Regex `062e144…`, la base b87 y 66b077bf. La matriz completa queda codificada en `plan.json`. La fuente de cada fila se conserva intacta. Las únicas variantes de compilador son el predeterminado de base y el predeterminado propio de 66. El diagnóstico C del pin usa `--cc gcc` solo cuando una divergencia lo exige y siempre queda fuera de las cifras principales.

## Unidades y controles

- Operaciones y primitivas usan una pareja por unidad inferencial, con proceso nuevo por lado. El orden AB/BA queda equilibrado y se determina con semilla registrada. Se calibran lotes para 140 ms, se hacen dos calentamientos y diez parejas útiles. Si un lote útil queda bajo 100 ms se invalida la serie completa, se ajusta el lote y se registra el intento íntegro.
- LangArena conserva sus calentamientos, vueltas, documentos, mapa y controles. Las dos cargas grandes llevan diez parejas completas en procesos nuevos. Se comprueban los trece recuentos por vuelta y, para plantilla, sustituciones, longitudes, bytes finales y DJB2.
- RSS se recoge con wait4 para cada proceso y se informa aparte del tiempo. Las reservas lógicas y la auditoría C de `--emit-c` se guardan en grupos independientes del RSS ordinario.
- Cada respuesta tiene 90 s y cada ejecución LangArena 300 s. Se conservan stdout, stderr, códigos, señales, fragmentos, fallos y descartes. No se reanuda un intento parcial ni se repite una serie válida. `stats.py` conserva cocientes y medianas/MAD como fracciones exactas y aplica intervalos por posiciones 2/9 de 10 parejas o 6/15 de 20; contacto con 0,95 o 1,05 queda inconcluso. Si hay ambigüedad en C/D, se reserva confirmación independiente de al menos veinte pares; no se reutilizan pares anteriores como nuevas unidades.
- Los intervalos pareados usan cocientes 66/b87 y reglas de B-PASS: equivalencia solo dentro de `(0,95, 1,05)`, tocando frontera queda inconclusa; tiempo y RSS se dictaminan por separado.

## Recuperación desde 274c887

La recuperación toma solo mecanismos del controlador histórico: lectura monotónica de líneas con plazo, wait4, captura de cierre, orden append-only con cadena SHA, prefijos sellados, cursor de series completas y rechazo de prefijo corrupto. No arrastra matrices, fuentes, corpus, binarios, rutas ni cifras del objetivo histórico. El caso READY sintético de 90 s y la recuperación tras EOF parcial ya pasaron en el preflight publicado del corte funcional.

El verificador exige esquema, identidades de producto y compiladores, SHA del manifest de datos, cobertura de parejas y alternancia; la matriz de casos debe coincidir con los recuentos capturados por el calendario. El calendario fija para `count.log.*` las 13 etiquetas sobre `original.log` de 7.152.839 bytes y SHA `138b682b88d3e6c68754da38dddbadfa2ec3817530fc13e1762dbc6e188b2e67`; además coteja los seis hashes históricos test/run de LangArena. La implementación nueva debe guardar bajo un directorio por SHA de configuración: `identity.json`, `schedule.json`, `attempts.jsonl`, `head.json`, `prefixes/`, `records/`, `failures.jsonl`, `raw-seal.json` y `sha256.json`. La identidad enumera todos los scripts del controlador, fuentes del paquete, compiladores, binarios, datos regenerados, herramientas, opciones, afinidad y ambiente. Antes de abrir un tramo se valida el cursor, la cadena y cada prefijo. Al cierre se vuelven a sellar y verificar los registros.

## Estado

El calendario completo queda fijado con 96 series de tiempo y 96 RSS en orden exacto. `verify_records.py` rechaza calendarios truncados incluso si también se rehacen el SHA del calendario y los recuentos de identity. `campaign.py` valida el pin, manifiestos, fuentes, datos, binarios, helper wait4, controladores y afinidad antes y después; recupera solo entre series cerradas, verifica las capturas y sella al finalizar. Rechaza Python `-O` y `-OO` antes de crear la carpeta de salida.

El preflight sintético completo pasó en modo normal y optimizado. `flow_preflight.py` recorrió el calendario 192 series / 2304 eventos, verificó la cobertura, selló y devolvió `COMPLETE` sin ejecutar los binarios de producto. También rechazó una respuesta raw alterada aunque el journal se reencadenó.

La extracción de campaña usa exclusivamente el árbol de producto `062e14463a1a2f614f000d8031d3a6fb7f1a790c`; el manifest contiene 81 fuentes. Se confirmaron los SHA de ambos compiladores y se construyeron en temporal aislado los workers de operaciones, primitivas y LangArena para ambas versiones, más el helper wait4. Esos workers aún no se han lanzado. El identity guardado corresponde al preflight con afinidad CPUs 0–1; el piloto necesita regenerar identity en CPU 2 tras publicarse esta configuración y aislarse la máquina.

`pilot-plan.json` fija un primer piloto separado: `count.log.errors`, `plain.bytes.1048576`, `run.log` y `run.template`, diez parejas tiempo y diez RSS por caso, plazos originales y salida en un directorio nuevo. Estimación provisional: 20–40 minutos, por medir; el piloto no emitirá conclusiones de rendimiento. Solo se abre tras autorización específica. El presupuesto de la campaña completa sigue en 2,5–4,5 horas, excluyendo confirmaciones de veinte o más parejas.
