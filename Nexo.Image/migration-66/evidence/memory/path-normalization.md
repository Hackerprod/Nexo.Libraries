# Normalización de rutas privadas en capturas

Se preservaron las capturas brutas byte por byte bajo `raw-memory-logs/` en el temporal del agente, añadiendo el sufijo `.raw`. En las copias de evidencia textual solo se sustituyeron estos prefijos: el worktree por `<WORKTREE>` y la raíz de temporales por `<TEMP>`. No se alteraron códigos de salida, stdout, stderr ni contenido de diagnósticos.

Para inspeccionar un original, use la copia `.raw` del mismo nombre en `raw-memory-logs/`.
