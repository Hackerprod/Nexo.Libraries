Bundle portátil de evidencia del piloto

La ejecución original se cerró correctamente y permanece en su directorio original. `sha256.json` es el inventario sellado original. `outputs-map.json` relaciona cada ruta de salida original con un ancla verificada por bytes y SHA-256 dentro de `anchors/`. Para reconstruir cada ruta, copia el ancla que señala el mapa y comprueba su tamaño y huella. El bundle guarda una sola copia de cada contenido distinto. Por ello, el `sha256.json` original no se puede validar directamente contra las rutas de este bundle deduplicado.
