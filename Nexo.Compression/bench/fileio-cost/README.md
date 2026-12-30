# Contadores de CPU en la lectura de P

Plan de C del 30 de diciembre de 2026, fijado después de la serie inicial y antes de cerrar la réplica. La lectura dinámica de P con zlib figura en las alertas iniciales del trabajador W respecto de V, K y O. Había sido el caso fijado en el [apéndice](../../docs/propuesta-correccion-constructores.md) para comprobar aperturas y prefijos. Las dos implementaciones ensayadas en 07ac8865 invocan el mismo [PutBytes](https://github.com/Hackerprod/Nexo/blob/07ac8865adada732f82f264d90a5fce9d33709a0/compilador/std/fs.n#L108-L121) con una vista. Sus secuencias de apertura y cierre son distintas.

## Diseño

Terminar las dos series y los perfiles antes de ejecutar esta sonda por separado. Mantener la CPU asignada en la misma ventana exclusiva por un máximo de cinco minutos adicionales. No se modifica ni sustituye ningún dato, control ni regla temporal. El diagnóstico solo ayuda a localizar un posible coste. No se calcula otra decisión de velocidad.

Comparar V y W en dos contextos. El primero utiliza los dos ejecutables intactos del trabajador sobre `archivos.d.zlib.P.dynamic.nexo.-` y conserva el objetivo habitual del lote de 250 ms. El segundo realiza 100 operaciones por hijo con un único ejecutable POSIX sin Nexo ni códec. En [replay.c](replay.c) se carga una vez el contenido descomprimido P y se reproduce la sucesión de operaciones de archivo. Cada vez se lee el archivo comprimido de 7039 bytes y se escribe el resultado real de 1.049.600 bytes en 17 entregas. En V se crea o trunca una vez y se vuelve a abrir en modo de adición en cada entrega. En W se mantiene un único descriptor de salida. En ambos contextos, cada hijo parte de una carpeta nueva sin salida y las llamadas posteriores dentro del mismo proceso reutilizan el nombre. No se vacía la caché del sistema.

Antes de las observaciones de CPU, contrastar en cuatro procesos separados la sucesión de llamadas con `strace`. Para una sola operación el trabajador usa un objetivo de 1 ns y el control recibe una repetición. Exigir la misma traza de `openat`, `read`, `write` y `close` para los archivos de datos que en las ramas originales de la preparación, normalizando el PID y el directorio. Exigir además las consultas de metadatos y comprobar el archivo real. No contabilizar esos cuatro procesos en la comparación de CPU.

Ejecutar ocho rondas de cuatro hijos sin instrumentar. En las rondas pares, primero los dos trabajadores y después los dos controles. En las impares, primero los controles. Dentro de cada pareja, alternar V y W por pares de rondas para observar cada orden dos veces en cada mitad. Conservar todos los resultados y terminar al primer error. Se comprueban las identidades de programas, fuentes, entrada y salida, número de entregas y códigos de terminación. En cada hijo se recoge directamente `wait4` con tiempos de usuario y sistema en microsegundos, cambios de contexto, faltas de página y operaciones de bloque. La contabilidad incluye arranque y carga inicial. Los tiempos de CPU se dividen por operaciones completas del propio proceso. No se restan controles ni se suman máximos. El intervalo interno del trabajador identifica su lote y se comprueba aparte. No se usa para añadir una serie a la decisión.

Si el patrón se reproduce sin ejecutar Nexo, considerar el efecto de las llamadas al sistema, los datos o el almacenamiento. La reproducción sin Nexo solo establece que no se necesita el códec para observar ese patrón. Si no se reproduce, comprobar por separado el perfil y las diferencias de trabajo de los binarios. Una simple diferencia entre V y W no identifica por sí sola una regresión del lenguaje.

## Reproducción

Para leer una entrega publicada desde la raíz del paquete, con Python 3.12 y sin `-O`, indicar las rutas de las entregas del mismo propietario.

```sh
d=bench/fileio-cost
python3 -B "$d/p_cost.py" bench/fileio/results-c "$d/results-c" --owner C
```

Para recoger un diagnóstico nuevo solo tras cerrar las series y los perfiles independientes de ese propietario, con CPU asignada, árbol de trabajo privado del banco y dos carpetas inexistentes.

```sh
taskset -c "$cpu" python3 -B "$d/p_cost.py" "$work/evidence" "$work/cost" --owner "$owner" --collect "$work" "$work/cost-raw"
```
