# C02: transporte M, corte funcional

Compara en los datos sintéticos de C01 original e integración de M en base y pin, por tubería, PTY crudo y FIFO de consultas. El conjunto completo contiene 48 casos con stdout y stderr por separado. `captures.tar.gz` incluye `manifest.json` y las 96 capturas completas; no incluye FIFO vacíos ni copia datasets. `manifest.json` también está fuera del tar para lectura rápida.

Los 48 casos acabaron con estado 0 y coincidieron byte a byte con M. Los 16 FIFO enviaron todas las consultas tras recibir y cotejar `ready`; `ready_before_fifo_write`, `writer_opened_after_ready` y `ready_line_bytes` conservan la evidencia de orden y contenido. El instrumento observó y comparó instantes monotónicos para establecer el orden, pero el manifiesto conserva el resultado booleano y el número de bytes, no tiempos absolutos de ready.

El intento C02 previo está etiquetado aparte en `failed-attempt-c02.json`: usó PIPE para stdout del FIFO, incumpliendo B-PASS. `verifier-negatives.json` registra rechazos del verificador ante manifiestos alterados. `wrapper-sanitized.json` conserva estado, inicio/fin e invocación con variables portables. Las huellas del paquete están en `integrity.json`.

## Extraer y verificar

Definir `DATA_INPUTS` al corpus sintético original y `EVIDENCE_TMP` a un directorio nuevo. Extraer las capturas del tar; no se necesitan los FIFOs:

    mkdir -p "$EVIDENCE_TMP/results"
    tar -xzf captures.tar.gz -C "$EVIDENCE_TMP/results"
    python3 -B verify_m_transport.py \
      --inputs "$DATA_INPUTS" --evidence "$EVIDENCE_TMP/results" \
      --base-original "$BASE_M_ORIGINAL" --base-integrated "$BASE_M_INTEGRATED" \
      --pin-original "$PIN_M_ORIGINAL" --pin-integrated "$PIN_M_INTEGRATED"

El verificador valida hashes de cada captura, las 48 identidades, bytes frente al oráculo y orden FIFO. Los binarios se obtienen por las rutas reproducibles C01 y sus SHA-256 deben ser los registrados en el manifiesto.
