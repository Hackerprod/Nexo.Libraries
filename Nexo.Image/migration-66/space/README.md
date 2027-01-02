# Auditoría de memoria Image para 0.10

`audit_66.py` instrumenta el C emitido por el pin 66. La batería completa terminó en las fuentes de la pareja exacta: 46 ejecuciones para el backend propio. `space-66-own.json` conserva resultados íntegros y huellas; el corte anterior de bc58 está en `space-bc58.json`. El contraste diagnóstico del mismo C con `--cc gcc` está en `space-66-gcc.json`.

El contador compara la salida del binario principal y del auxiliar, y registra solicitudes de reserva, capacidad y trazas en separado. `run_66.py` protege contra `python -O/-OO` antes de construir o iniciar la batería. Las salidas completas, fallos previos y verificaciones están en `../evidence/memory/`; las copias BMP grandes, una vez cotejadas, se preservaron en el archivo privado comprimido descrito allí.

Las capturas de `pair bmp 4097x8192` dieron anon P/M/F de 444–448 KiB con el generador propio, 344–348 KiB con `--cc gcc` y 344–348 KiB con bc58. El control `small` sin códec también mostró un pico mayor solo en el generador propio. El programa mínimo de reposo de [idle-libm-diagnostic.md](../idle-libm-diagnostic.md) identifica una dependencia `libm.so.6` heredada por ese ELF; no se atribuye el conjunto de diferencias de Image a una fuga ni a una sola causa.

No hay series de tiempos formales ni pilotos abiertos en este corte.
