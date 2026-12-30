# Expectativas previas de los 33 controles

En cada variante se usa 07ac8865 y la matriz de `bench/migration/files.py` del corte 187edd2.
El primer cierre de O, K y V ocurre al crear el archivo. Si falla con EIO, el proceso devuelve 1 con −9299 y queda un temporal vacío. El segundo ocurre al añadir A. Si falla se exige el mismo error y limpieza. El tercero queda fuera de alcance y se exige éxito con A.
En W y G el escritor cierra solo al terminar. El primer EIO debe devolver 1 con −9299 y retirar el temporal. Segundo y tercer ordinal deben completar con A sin inyección. Se aplica al cierre real en ambos motores y a la omisión de la llamada nativa mediante strace. El resto de expectativas, inyecciones, centinelas, prefijo antes de Adler y sumas son idénticos.
