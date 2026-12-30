# Ejecución de C y comprobaciones independientes

Cada par de ficheros conserva la salida combinada del programa en `.txt` y el estado directo devuelto a Bash en `.rc`. El [inventario del plan](plan.sha256) se tomó antes de lanzar el diagnóstico de E/S. Sus tres rutas son relativas a `bench/fileio-cost`. Su huella SHA-256 es `dfdaf13e80345e5cd30c1bfe7b58ca779ad949d234f2fbd2a6b3b3e34c172cde`.

| Registro | Estado directo | Lectura |
|---|---:|---|
| [series](series.txt) | 1 | Serie principal y réplica completas. El criterio devolvió FAIL para 50 pares. |
| [profile](profile.txt) | 0 | 169 perfiles para 42 claves. |
| [cost](cost.txt) | 0 | Cuatro trazas de E/S y 32 ejecuciones de control con contadores de CPU. |
| [verify-main](verify-main.txt) | 1 | El lector reprodujo el FAIL del banco. |
| [negatives](negatives.txt) | 0 | Se rechazaron las seis alteraciones reencadenadas de memoria y las otras 70 alteraciones intencionadas. |

El gestor de comandos registró 1 al terminar las sesiones de perfil y de contadores pese a que los dos procesos principales habían devuelto 0. Los códigos directos se guardaron antes de salir de Bash. En esta máquina se pudo reproducir la discrepancia sin volver a ejecutar ninguno de los programas. En una sesión Bash de inicio sin terminal con `SHLVL=1`, `set -e`, `/usr/bin/true` y `exit 0`, el programa devuelve 0 y la sesión 1. Al ejecutar la misma prueba con `set +e` o sin sesión de inicio, la sesión devuelve 0. El cierre de la sesión de inicio invoca `clear_console -q` en esas condiciones. No se cambiaron parámetros globales ni se seleccionó otra ejecución por ese resultado. Los chequeos del banco y del diagnóstico volvieron a leer los ficheros originales. Los controles posteriores de esta incidencia se ejecutaron sin sesión de inicio.

El [informe de bloqueos](../../../docs/bloqueos-archivos.md) vincula la comparación y sus condiciones. Los contadores suplementarios no intervienen en la decisión.
