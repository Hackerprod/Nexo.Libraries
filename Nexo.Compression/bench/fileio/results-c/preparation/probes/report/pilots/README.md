# Intentos de preparación de C

Los nombres de los diagnósticos de memoria expresan la hora UTC de lanzamiento del 30 de diciembre de 2026. Los directorios de los dos primeros controles del trabajador expresan la hora de archivo. Cada proceso usó una carpeta privada. Los registros sustituyen la raíz privada por `$work_root`. Ningún proceso de esta carpeta se incorpora a una serie ordinaria de tiempo o memoria.

| Registro | Observación |
|---|---|
| worker-100614 | El filtro absoluto de strace omitió la apertura relativa de output. Se conservó el fichero y se añadió el nombre relativo al filtro. |
| worker-100637 | Se obtuvo la llamada de apertura pero strace añadió su aviso de resolución de ruta al canal de errores. Se silenció solo el aviso del instrumento, manteniendo la validación del error del programa. Las 70 ejecuciones definitivas se conservan en el directorio superior. |
| 100810 | Faltó la captura de la liberación de pila de V sobre R en memoria completa. La llamada madvise sí figura en la traza. |
| 101006 | Faltó la captura previa a la liberación del índice de O sobre P en memoria completa. La llamada munmap sí figura en la traza. |
| 101037 | strace intercaló wait4 entre la entrada y la salida de exit_group del primer hijo vacío. El primer lector solo aceptaba una línea. La comprobación siguiente reúne ambas partes por PID y llamada y conserva los datos sin editar. |
| 101131 | De nuevo faltó la captura de liberación de pila de V, pese al aumento de las pausas. El control independiente de estados del hilo figura en stateprobe.log y stateprobe.py.gz. |
| 101231 | Piloto completo con el material del verificador preparado antes del primer proceso, recolección cíclica de Python aplazada durante la observación y pausas de 100, 110 y 120 ms. Se observaron las 16 salidas, 13 liberaciones de pila y tres índices previstos. La causa interna de las omisiones anteriores no quedó probada. |

Las carpetas incompletas contienen la copia del lector en uso, su configuración, la última traza y las entradas anteriores al incidente. El cruce de direcciones distingue el índice Fast de 528.384 bytes y una cadena de cuatro `mremap` en R. Las extensiones de 135.168 hasta 2.101.248 bytes, incluida otra de 528.384, son disjuntas del índice y compatibles con el crecimiento de la lista del resultado que construye `Encode`. Se mantiene la comprobación histórica sin `mremap` en los diez casos de Fast. Los datos no permiten extrapolar ese crecimiento a una reserva interna del códec.

Para auditar el piloto completo desde el paquete se puede usar el mismo lector del diagnóstico general.

```sh
p=bench/fileio/results-c/preparation
python3 -B bench/fileio/resident_io.py "$p" "$p/probes/report/pilots/101231" --owner C
```
