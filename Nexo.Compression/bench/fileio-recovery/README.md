# Observación suplementaria de memoria interrumpida

**C · 191 de 1604 observaciones completas · Recuperación detenida en el índice 191.** Esta evidencia parcial no cumple el control de integridad de la [sonda del banco](../fileio/resident_io.py). Se publica para revisar los incidentes. Sigue vigente el [rechazo de la comparación de producto](../../docs/bloqueos-archivos.md) de la campaña `224152b1da6dc2f79bd90c04b5f13ecb79a2052d`, archivada en `dc67178913aa3ad962fd4f3988de6bd37b0e4f96`. Ni los máximos ni los tiempos de esa campaña se recalcularon con estas observaciones.

La sonda usó la CPU lógica 4, fuera del reloj de decisión. Prevé 40 vacíos y dos vueltas de operación y preparación sobre 94 claves del trabajador con cuatro variantes y tres del ejemplo con cinco variantes. Son 40 + 2 × 2 × (94 × 4 + 3 × 5) = 1604 hijos válidos. Se numeran desde cero. Cada intento incompleto se guarda aparte y consume uno de los cuatro intentos máximos del índice. El [plan](io-resume-plan.md) y el [complemento](resume_fileio.py) se fijaron tras la primera interrupción y antes de reanudar. La [lista de sus huellas](io-resume-method.sha256) tiene SHA-256 `b48357ec04e6340379bf71bb6a7d702859abf1494b9835db98f0c79abfb84e2f`.

| Índice e intento | Clave, operación | Qué sucedió |
|---|---|---|
| [113, primero](partial-c/incidents/0113-1/observer.log) | W, `archivos.c.zlib.P.-.nexo.1` | Faltó la instantánea de devolución de pila, `release`. El recolector terminó con 1. Se conservaron 100 registros en cinco grupos, trece del grupo abierto, la traza y el error. Se completó este índice en el segundo intento. |
| [117, primero](partial-c/incidents/0117-1/details.json) | K, `archivos.c.zlib.P.-.nexo.1` | Faltó la instantánea de salida, `exit`. Se verificaron las otras fases y se completó el índice en el segundo intento. |
| [191, primero](partial-c/incidents/0191-1/details.json) | W, `archivos.d.gzip.Z.dynamic.nexo.-` | Solo se obtuvo `large`. Faltaron `release` y `exit`. El complemento exige una única ausencia. Se detuvo con 1 antes de un segundo intento. |

Se conserva el [registro del segundo cierre](partial-c/observer.txt). Las rutas locales de ambos registros se sustituyen por `$package` y `$private`. Los códigos de los observadores quedan en sus ficheros `observer.rc`. En 113 el observador original no guardaba canales individuales del hijo fallido. Se conserva lo que registró. En 117 y 191 las huellas SHA-256 de salida, error y traza originales se cotejaron con las copias privadas. Las entradas públicas recogen la respuesta funcional y la traza sin tiempos internos, como hace la sonda. No se reconstruyeron observaciones ausentes.

En 191 la observación de la llamada de devolución de pila y la de salida aparecieron una vez cada una. La traza recoge `madvise` del hilo 533511 con resultado 0 y la marca de retardo. El hijo 533510 terminó con `exit_group(0)`. Su padre 533509 obtuvo ese PID y el código de éxito en `wait4`. Quedaron identificados los ejecutables y se comprobó la ascendencia. La respuesta fue `1 1051 1048576 2166136261 2 0 0 0`, con el archivo esperado de SHA-256 `30e14955ebf1352266dc2ff8067e68104607e750abb9d3b36582b8af909fcb58`. Se verificó la instantánea disponible. La traza acredita la ejecución de las llamadas. No permite recuperar los mapas y contadores de las otras dos fases ni determinar la causa interna de la pérdida.

Los nueve grupos de 20 y las once observaciones anteriores al fallo en [el último grupo](partial-c/stopped.json) conservan las 191 entradas completas. Las 113 anteriores a la primera interrupción coinciden íntegramente con las iniciales. Quedan 1413 índices pendientes, del 191 al 1603. Falta una nueva decisión sobre la recuperación antes de continuar. No se ha elegido un intento por el valor de memoria que registra.

## Comprobación sin ejecutar la sonda

Desde el paquete, ejecutar las siguientes órdenes con Python sin optimización.

```sh
d=bench/fileio-recovery
(cd "$d" && sha256sum --check --quiet io-resume-method.sha256)
(cd "$d/partial-c" && sha256sum --check --quiet SHA256SUMS)
python3 -B "$d/check_partial.py"
```

El [lector](check_partial.py) verifica las huellas del método, el [inventario parcial](partial-c/SHA256SUMS), los sellos por incidente, los ejecutables registrados y las 191 entradas con el examinador original. Exige que el examinador rechace la captura del índice 191, que el complemento rechace su recuperación y que el verificador del banco rechace la matriz incompleta. La salida 0 del lector significa que se reprodujeron esos tres rechazos. No equivale a una aprobación de la matriz de memoria.
