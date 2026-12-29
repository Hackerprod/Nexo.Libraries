# Nexo.Compression 0.1.0 · verificación independiente D

## Dictamen final de la entrega

**D · PASS** en `ffa4e69fbfb864293b61e5661ef7a7071acbceda`, 29 de diciembre de 2026. Quedan verificadas C1, C2 y C3, incluidas las mediciones y su documentación. No encontré bloqueos para la versión 0.1.0 en la plataforma ensayada. El producto coincide con `328d3cf552a71eb3e721624ec01486d3494d26f9`. Desde esa revisión cambiaron el banco, sus resultados y la documentación. Se conservaron la biblioteca, el ejemplo y las pruebas funcionales.

La repetición confirmó los bytes de las 2.180 configuraciones y la estabilidad de las capacidades internas. El tamaño mínimo y todas las opciones que lo alcanzan coincidieron entre series. **La opción con menor mediana de tiempo cambió en 84 de los 354 grupos.** Las posiciones de velocidad describen una ejecución y pueden variar aun con las mismas fuentes, entradas y afinidad.

### Procedimiento y procedencia

Trabajé en un clon local limpio con historial, en Linux x86-64, Debian 13, núcleo 6.18.64 y AMD EPYC 9V74. Reservé la CPU lógica 2 para el banco, sin otras pruebas de la sesión durante las medidas. El contenedor tenía una cuota de 400.000 µs de CPU por periodo de 100.000 µs y 16 GiB de memoria. Usé Nexo 0.9.0 en `4badaa41`, GCC 14.2.0, Go 1.27.5, Rust y Cargo 1.99.1, Python 3.12.14 con zlib 1.3.2 y GNU gzip 1.13. Los [metadatos de la serie publicada](../bench/results/system.json) detallan instrucciones, opciones, versiones y huellas.

Seguí los comandos de [repetición del banco](../bench/README.md#repetir-el-banco) desde `Nexo.Compression` con un directorio vacío externo, las dos distribuciones C verificadas y la caché de Cargo ya preparada. Para auditar la serie publicada y la repetición ejecuté, con `work` apuntando al directorio de esta última, lo siguiente.

```sh
python3 -B bench/verify.py
(cd bench/results && sha256sum --check SHA256SUMS)
python3 -B bench/verify.py --against "$work"
python3 -B bench/verify.py "$work/resultados"
(cd "$work/resultados" && sha256sum --check SHA256SUMS)
```

- Contrasté con Git los 43 archivos que intervienen en el banco, las ocho herramientas y plantillas auxiliares y los 13 archivos del producto en cada versión del piloto. Comprobé los dos archivos de distribución, las bibliotecas estáticas de zlib 1.4 y libdeflate 1.27 y los seis paquetes de los bloqueos Rust, incluidos flate2 1.2.0 y miniz_oxide 0.9.1.
- Coincidieron las huellas del lanzador, del trabajador Nexo, de los dos binarios del piloto, del perfil y de ambas bibliotecas estáticas. Los trabajadores C, Go y Rust incorporan rutas absolutas. Aislé esa diferencia fuera de la medición con `-ffile-prefix-map` en GCC, `go build` desde la ruta original tras cotejar `worker.go` y `--remap-path-prefix` en rustc para la caché de Cargo. Las tres recompilaciones coincidieron byte a byte con los respectivos ejecutables de la serie publicada. Para medir usé los binarios originales de D.
- Para contrastar también el punto de partida del piloto, usé otro clon temporal en `45c254a`, con `bench` y `tests` de `ffa4e69`. Regeneré `bench/nexo/nexo.lock` con `nexo lock` y repetí `bench/run.py` con `--build --prepare` en la CPU 0. Coincidieron byte a byte `cases.json`, `corpus.json`, los 92 archivos de entrada y los 134 del sumidero. La huella SHA-256 de [cases.json](../bench/results/cases.json) es `e5be2642b115c1b5df9731ee1d94be70f5ad0ca4eb7a43176b44bbebe39f6bf9`. Las muestras y los auxiliares de D quedaron fuera del repositorio. La huella de su `SHA256SUMS` es `19c2d6078fe8b48ebf0e589f636d2fa0a001e3eb5743ac5a606a0037e7e98b13`.

### Controles independientes del banco

Regeneré Z, R, L, P, los diez mensajes y las colisiones C. Comprobé los 16 tamaños raw de la propuesta. Recalculé las 46 variantes de escritura Nexo de estas entradas con un modelo ajeno al banco. Guardé las últimas 16 posiciones por índice en colas y formé los códigos canónicos y los bits extra por separado. Al elegir bloque incluí la alineación, el relleno final y la preferencia por almacenar en empate. Los bytes coincidieron en las 130 configuraciones de escritura correspondientes. También coincidió el coste fijo anterior a la decisión de almacenar, en bits, para los cinco perfiles de búsqueda.

Agrupé las 2.180 configuraciones por huella del comprimido y comprobé los [341 cruces](../bench/results/cross.tsv). Go y Rust releyeron 323 flujos y GNU gzip los 18 de escritura larga. En un control adicional obtuve de nuevo cada comprimido a partir de su fuente o de su trabajador. Leí con Python/zlib los datos completos y comprobé cada fin, incluidos los dos miembros de `multi`. Para los archivos largos usé trozos de hasta un MiB. Donde se publican bloques, otro lector local de RFC 1951 comprobó sus tipos, longitudes, parejas y distancias máximas. Recalculé FNV-1a y las sumas de los bytes sondeados por los trabajadores de memoria en las dos series.

La serie principal de D transcurrió de 07:24:02 a 08:10:03 UTC sin errores ni reinicios. Verifiqué las 19.620 muestras, 2.664 controles de sumidero, 198 muestras del piloto, 108 de los perfiles y 18 de la réplica en cada serie. Cada lote alcanzó los 100 ms. Reconstruí el plan y el orden desde la semilla `0x1951c3`, sin usar sus funciones de planificación. Para cada fila usé las rondas 2 a 8 tras los dos calentamientos. Calculé la mediana y la desviación absoluta mediana (MAD) del tiempo por llamada, de la tasa sobre bytes sin comprimir y del máximo residente. Comprobé además los controles de memoria, los 354 grupos comparables, las 130 opciones cercanas, las mejoras simultáneas de tiempo y tamaño y los 18 pares de memoria incremental. Los verificadores recalcularon los nueve informes y tablas. El [README](../README.md#rendimiento-observado) reproduce las cifras de la serie publicada.

**Controles negativos.** `bench/resume.py` recuperó una interrupción y una fila parcial y rechazó cambios de orden, fuentes y trabajador. En copias desechables introduje 22 alteraciones de metadatos, tamaños, controles, registros de ejecución, orden, integridad de filas, lecturas cruzadas, capacidades, piloto, perfiles y tablas. `bench/verify.py` rechazó las 22 y aceptó la copia restaurada. Con los trabajadores probé además 19 combinaciones de motor y modo sobre un gzip de dos miembros. Las 19 devolvieron los bytes completos y rechazaron el corte del último byte, el cambio de CRC del segundo miembro y el cambio de ISIZE. Las cinco combinaciones con destino preasignado rechazaron además un destino un byte más corto que la salida. Fueron 62 rechazos esperados.

### Resultados y diferencias

La tabla compara la escritura Fast raw en memoria completa. Cada tasa es la mediana ± MAD en MiB/s. El RSS es la mediana del máximo del proceso en KiB. C corresponde a las [muestras publicadas](../bench/results/samples) y D a mi repetición.

| Datos | Bytes Fast | MiB/s C | MiB/s D | RSS C | RSS D |
|---|---:|---:|---:|---:|---:|
| Z | 6.708 | 213,5 ± 9,4 | 220,9 ± 43,6 | 2.600 | 2.600 |
| R | 1.048.736 | 27,2 ± 2,3 | 24,6 ± 2,3 | 3.608 | 3.608 |
| L | 329.048 | 37,2 ± 3,1 | 29,1 ± 4,6 | 2.968 | 2.968 |
| P | 11.897 | 192,0 ± 5,2 | 166,2 ± 21,0 | 2.604 | 2.608 |

En ambas series hubo alternativas externas con menor tamaño y menor mediana de tiempo en los cuatro casos. Para L, zlib 1 con `Z_FIXED` produjo 351.452 bytes a 119,6 MiB/s en D. En R, Go en nivel 9 produjo dos bytes más que Fast a 79,7 MiB/s y alcanzó 11.912 KiB de RSS mediano. Store produjo exactamente los mismos bytes que Fast sobre R, en 174,1 µs frente a 40,67 ms en D.

- **Trabajo comparable.** Confirmé la entrada común por fila de lectura, la creación de estado por llamada, los destinos preasignados y los tramos de 64 y 4 KiB. libdeflate participa en memoria completa y destino conocido. En lectura con reserva propia usa un tope fijo de 2 MiB para este corpus. GNU gzip se presenta aparte con el coste de proceso. Los flujos incluyen el sumidero. En la lectura gzip dinámica de Z a 64 KiB medí 3,17 ms y el control de FNV sobre bytes residentes tomó 2,10 ms. Se conservan ambos tiempos sin restarlos.
- **Archivos.** Se repitieron los recuentos de operaciones del adaptador Nexo. Al escribir R en gzip, Fast hizo 34 aperturas y copió 65.714 bytes en 17 entregas parciales. Al leer R dinámico en gzip fueron 19 aperturas y 1.048.576 bytes copiados en 17 entregas. Las pruebas usan la caché del sistema y carecen de sincronización explícita de datos.
- **Piloto.** Sobre R con destino preasignado, Store pasó de 2.530,16 a 131,67 µs y la lectura almacenada de 1.129,31 a 76,60 µs en D. Con Fast, el mensaje de un byte pasó de 136,33 a 12,64 µs. En L, la mediana de Fast subió ligeramente en C y bajó en D de 27,63 a 24,59 ms. En la lectura dinámica raw de L bajó en C y subió de 4,90 ± 0,39 a 5,21 ± 0,51 ms en D. La variación entre series y la dispersión limitan la interpretación de pequeñas diferencias.
- **Perfil.** En D, inicializar y liberar lector, Store y Fast tomó 1,26, 1,32 y 13,91 µs. Sobre R, la copia tomó 40,55 µs, Adler-32 1,28 ms y CRC-32 1,37 ms. La búsqueda y los tokens tomaron 39,00 ms en R y 25,83 ms en L. La sonda instrumentada de códigos fijos duró 22,12 ms frente a 10,74 ms del lector raw completo de R fijo. Son cargas distintas y sus tiempos no se suman.

### Memoria y regresión funcional

El control vacío dio 384 KiB en nueve procesos antes y otros nueve después de mantener 128 MiB adicionales residentes en el organizador. El padre llegó a 146.816 KiB. En los cinco lectores, el destino preasignado para R raw almacenado aumentó la mediana del control en 1.024 KiB. El RSS incluye la entrada, los búferes, el código y el entorno de ejecución. Su diferencia con el control es orientativa.

En D, ninguno de los 18 pares de 8 y 128 MiB aumentó su RSS mediano. Sobre Z, el lector Nexo mantuvo 1.048 KiB y Store 1.944 KiB. Fast pasó de 2.648 a 2.584 KiB. Sobre R, lector y Store mantuvieron 1.944 KiB y Fast 2.584 KiB. La única subida en C, la lectura de Z con zlib, fue de 804 a 836 KiB con intervalos solapados. En D pasó de 836 a 804 KiB. Las réplicas dieron 804 en ambos tamaños en C y 836 en ambos en D.

Las 12 pruebas de capacidad abarcaron 19.862 llamadas. El lector conservó 44.110 bytes de listas en 4.628 llamadas, Store 65.542 en 8.704 y Fast 753.670 en 6.530. Se confirmaron los 504 y 248 bytes de los estados en línea y los tamaños de 1, 4 y 8 bytes de U8, U32 e I64.

Repetí los [comandos del informe inicial](#repetición-desde-la-raíz-del-repositorio) desde el clon final, incluyendo también `bench/nexo` en los controles de consumidor. La raíz pasó 17 pruebas y seis ejemplos. Pasaron `check --costs`, `check --trust`, `fmt . --check`, `lock --check` y `build --no-hot` donde corresponde. Los tres bloqueos apuntan a la misma huella `54c736cf21fbd4bf568565d8e184796f1d4e77a0884f30487e4d75ee76f3d4e9`. Los ejecutables y el C emitido de `examples/consumer` y `tests/stream` coinciden byte a byte con la revisión optimizada. `nexo doc` conserva la superficie pública. Los cuatro pasos `Feed` y `Finish` del lector y escritor conservan `no_alloc` verificado. El producto sigue sin módulos de confianza ni bibliotecas C.

Volvieron a pasar las 36.532 pruebas de lectura y límites y las 4.026 de escritura. Añadí `python3 -B tests/differential.py "$ARCHIVOS" --seed 0xd1950205` a las tres semillas anteriores. En total fueron 4.096 entradas generadas y 40.000 mutaciones. En la semilla nueva contrasté individualmente las 94 discrepancias con la lectura de bits de D. En 89, Rust aceptó distancias mayores que el historial disponible. En el caso 345, Go aceptó la bandera reservada `80` hexadecimal de gzip. libdeflate aceptó los símbolos reservados 287 y 286 en los casos 9 y 3.578, con la misma salida que el 285. También aceptó la rama ausente de alfabetos unitarios en 4.435 y 7.874. Los índices comienzan en cero. Cambiar solo el símbolo o bit implicado reprodujo la salida de libdeflate con zlib. Nexo y zlib coincidieron en todos los resultados de esa serie.

Repetí las sondas independientes de los informes siguientes, incluidos los dos barridos de 65.536 entradas, los 411 PNG, los 67 casos CLI y las 336 comprobaciones externas del corpus. Para el control estricto de ventana, compilar solo `inflate.c` con `-DINFLATE_STRICT` dejó pasar la distancia 257 bajo CINFO=0 por la ruta rápida. Al aplicarlo también a `inffast.c` reproduje el oráculo estricto anterior y las 15 comprobaciones correctas de ventana. Las medidas usan la compilación normal de zlib. Contrasté los cinco modos del trabajador Nexo entre `run --no-hot` y el ejecutable, con resultados y contadores equivalentes en nueve pares.

También se repitieron sin hallazgos de los sanitizadores los controles de CRC, símbolos, copias, enteros y reservas sobre el C emitido. Se confirmaron las 305.498 llamadas sin reservas posteriores a la inicialización y los topes inclusivos de 64 MiB de entrada y 256 MiB de salida del arnés. Persiste la limitación de la CLI de [Nexo#67](https://github.com/Hackerprod/Nexo/issues/67). Con `ulimit -v 1048576`, `nexo --version` terminó con 101 y el consumidor ya compilado funcionó. Con `ulimit -v 1572864` funcionaron la CLI y la sonda en el intérprete. Este límite afecta al espacio de direcciones y se evalúa aparte del RSS del banco.

Las dos revisiones siguientes conservan el histórico funcional. La verificación de las medidas que allí quedaba pendiente se cierra con este dictamen.

---

## Revisión funcional tras las optimizaciones

**D funcional · PASS** en `328d3cf552a71eb3e721624ec01486d3494d26f9`, 29 de diciembre de 2026. Las rutas nuevas conservan los bytes, el consumo, los errores y los límites en los casos ensayados. `Fast` necesita una reserva inicial menos. La revisión de tiempo y RAM, los datos del banco y la documentación final siguen pendientes.

Repetí desde otra extracción limpia los comandos del informe inicial, cambiando la revisión de `git archive` por `328d3cf552a71eb3e721624ec01486d3494d26f9`. Se mantienen las versiones y la afinidad de CPU. Los dos bloqueos del proyecto y el de la sonda externa coinciden en `54c736cf21fbd4bf568565d8e184796f1d4e77a0884f30487e4d75ee76f3d4e9`. Los nueve archivos modificados desde `91de19e` son seis fuentes Nexo, el README y ambos bloqueos.

Pasaron las 16 pruebas, los cinco ejemplos, el formato, los controles de costes y confianza y los consumidores. Se repitieron los 36.532 casos de lectura y límites, los 4.026 del escritor y las tres semillas de 10.000 mutaciones. Los recuentos por error y todas las diferencias de terceros coinciden con las tablas del informe inicial. Volví a probar los dos conjuntos exhaustivos de 65.536 entradas, los 160 flujos de árboles profundos, las 15 ventanas y distancias, las 256 banderas, los 411 PNG, los 67 casos CLI, la paridad intérprete/ejecutable y los 336 cruces del corpus. Las ocho huellas de las salidas raw de Nexo coinciden con las de `dd3c539`.

### Comprobaciones específicas de las rutas nuevas

Usé el consumidor de lotes de ambas revisiones y, para aislar las operaciones, arneses locales sobre el C emitido intacto por `nexo build --no-hot --emit-c`. Activé `NX_AUDIT`, AddressSanitizer y UndefinedBehaviorSanitizer. Ninguno señaló un fallo. Los parámetros siguientes permiten reconstruir las series adicionales.

| Ruta | Invariante y contraste |
|---|---|
| CRC-32 por grupos | Comprobé las cuatro contribuciones de la tabla y la cola de 0 a 3 bytes contra el polinomio reflejado, bit a bit, y zlib 1.4. Fueron 811.008 casos de una pieza y 13.787.136 biparticiones. |
| Literales fijos | Con siete bits basta consultar la tabla si el código mide siete. Solo se conserva una espera de ocho bits al faltar el noveno. Probé los 288 símbolos, incluidos fin y reservados, con todos los cortes próximos y con sufijos. |
| Distancias fijas | Contrasté los 32 códigos de cinco bits con su orden canónico e incluí las dos referencias prohibidas. El cursor no toma otro byte si el código cabe en los bits disponibles. |
| Repetición de distancia uno | En tramos de al menos ocho bytes el valor de origen se captura antes de tocar el anillo. Comprobé el punto de cambio y los cruces del extremo. |
| Copia de parejas por tramos | Para `n ≥ 16` y `distancia ≥ n` el tramo pasa por el destino antes de actualizar el historial. Esto conserva la fuente incluso cuando las dos zonas físicas del anillo coinciden o se superponen. Para las demás parejas se comprobó la copia progresiva. |
| Lectura de bloques almacenados | Las dos copias usan el mismo prefijo, acotado por el historial contiguo, los límites, el resto de LEN y las dos vistas. Volví a comprobar LEN de 65.535 y el máximo de entrada predeterminado. |
| Acumulación del escritor | Al copiar en el bloque se conserva la espera por el byte siguiente al corte de 32.768. Los ensayos incluyeron cortes duplicados y límites justo antes del corte. |
| Emisión y drenaje | La transferencia del bloque almacenado y la entrega de la cola usan longitudes idénticas a ambos lados. Comprobé vaciados parciales, drenaje sin entrada, centinelas y ausencia de modificación fuera del prefijo. |
| Índice unificado | Las cabezas ocupan 0–32.767 y los enlaces 32.768–65.535. Se consulta el candidato anterior antes de reemplazar su ranura. Verifiqué los extremos de ambas mitades y la distancia 32.768 con un modelo independiente de colas. |

**CRC y códigos.** Para CRC utilicé 48 bytes generados con el generador de R y semilla `0x328d3cf`. Varié el inicio de la vista de 0 a 7, uno de los cuatro primeros bytes de 0 a 255, la longitud de 0 a 32 y la semilla de suma entre 0, `ffffffff` y `a5020113` hexadecimales. Incluí todos los puntos de corte.

Para Huffman precargué entre cero y siete bits, también ocho al reanudar códigos de nueve. Añadí los 256 sufijos posibles de un byte y probé la entrada completa, el avance por bytes con llamadas vacías y el presupuesto exacto. Fueron 2.052.096 símbolos resueltos, incluidas 92.160 resoluciones sin tomar un byte. Se verificaron además 1.363.968 esperas y 653.312 detenciones con presupuesto insuficiente. Cada vez contrasté los bits residuales y el cursor con la codificación de RFC 1951 §3.2.6.

Por la API pública generé 2.560 flujos, uno por cada símbolo literal o de distancia en las ocho alineaciones. Para variar el inicio usé de cero a siete literales de nueve bits. Para las distancias antepuse un bloque almacenado con los 256 valores repetidos 128 veces. Los códigos permitidos usaron los extras máximos y se probaron con centinela y límite exacto, completos y truncados. Para los reservados fijé la ubicación tras el código. Las 7.648 ejecuciones por revisión dieron los mismos bytes, consumos y diagnósticos. zlib C y Python confirmaron la validez y el contenido.

**Copias e índice.** Para cada distancia de 1 a 32.768 comparé el anillo y la salida con una copia escalar hacia delante. Usé longitudes de 3, 7, 8, 9, 15, 16, 17, 257 y 258, diez posiciones incluidas las próximas a ambos extremos de origen y destino y primeros tramos de 1, 7, 8, 9, 15, 16, 17, 257 o 258. Se comprobaron 2.949.120 parejas en 4.296.252 pasos parciales o completos.

Para el escritor añadí 20 entradas con `random.Random(0x328d3cf)`, repeticiones de bloques o medios bloques, datos alternados, prefijos variables y cuatro casos de colisión. En cada uno de estos últimos tomé los primeros 20 tríos de bytes en orden entero menor primero con índice 0, 1, 32.766 o 32.767, respectivamente. Repetí 550 veces cada secuencia, añadiendo a cada trío su posición de un byte, `ABC` y el número de vuelta en dos bytes de menor a mayor. El modelo de colas alcanzó 16 visitas. Contrasté ambas estrategias en los tres formatos con el modelo, Go y Python/zlib. Probé destinos de 1, 15, 16, 17 y 32.768 bytes, memoria completa y presupuestos de entrada, salida y bloques una unidad por debajo del coste. Las 1.440 ejecuciones por revisión coincidieron.

### Reservas y límites

La tabla CRC compartida pasa de 256 a 1.024 entradas `U32`, 4.096 bytes de datos constantes. Las capacidades lógicas de las listas siguen en 44.110 bytes para el lector, 753.670 para `Fast` y 65.542 para `Store`. El contador del constructor de `Fast` pasa de cinco a **cuatro reservas**. El lector mantiene cinco y `Store` dos. En este entorno, `sizeof` del estado con los descriptores dio 504 bytes para el lector y 248 para el escritor, antes 272.

Se repitieron los 10.000 controles de enteros, sumas y cotas y las 132 operaciones de 4 MiB + 101 bytes. **Las 305.498 llamadas a Feed y Finish conservaron las capacidades y no hicieron reservas.** Se reprodujeron también los máximos inclusivos de 64 y 256 MiB, con los mismos errores y cursores al excederlos en un byte, bajo el tope de espacio virtual de 96 MiB del arnés. El caso de arranque de la CLI documentado en [Nexo#67](https://github.com/Hackerprod/Nexo/issues/67) sigue separado de las pruebas del ejecutable.

---

## Informe funcional inicial

**Dictamen funcional del 29 de diciembre de 2026 · PASS** en `dd3c539d7ddfcf7b6ee67b6c2723dc0fcffcd8ca`. Pasan C1, C2 y la parte funcional de C3. El lector preserva el consumo exacto, valida la integridad y respeta los límites en las pruebas descritas. Ambos escritores generan flujos interoperables y deterministas, dentro de la cota y con las relaciones de tamaño previstas. No encontré un bloqueo funcional de la biblioteca.

**Alcance pendiente.** Queda abierta la revisión final de C3 y D. Falta repetir las mediciones de tiempo y RAM, comprobar sus datos crudos, métodos, tablas y documentación, y revisar los cambios posteriores a esta revisión. Los controles de capacidad y los topes de proceso de este informe no miden el rendimiento ni el RSS.

## Versiones y trazabilidad

Partí de dos copias de `git archive`. En `45c254a0715b0a9f3a87c45f221b3a46a9d57957` pasaron las pruebas publicadas. Una semilla adicional mostró que el clasificador de desacuerdos solo reconocía los códigos reservados de libdeflate en raw. Separé los casos y comprobé sus bytes contra los demás motores. La corrección hasta `dd3c539` solo afecta a `tests/{README.md,differential.py,blockscan.py,streams.py}`. Repetí las pruebas desde la segunda copia. Los dos ejecutables y el C emitido por Nexo fueron idénticos byte a byte entre revisiones. Los resultados adicionales del mismo códec se aplican a ambas.

Usé la [propuesta](propuesta.md) aprobada en [B](validacion-propuesta.md), con SHA-256 de propuesta `5e6aeb7c9dc40f55b9af9cea6dd7bccb04b2c562c28fad58e4ee56d0bb5b87c6`. Contrasté las firmas y los contratos de coste con la [guía de Nexo 0.9.0](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md), revisión `4badaa41d921902731fe644de9a8f8d27aefe680`. Los dos `nexo.lock` y el de mi consumidor independiente resuelven `compression` 0.1.0 con la misma huella `aa4a4fa7be3261b3c7e95c526150d0631aa80069e3f00c3a4eaef5f59f15fd8c`.

Linux x86-64 6.18.64, AMD EPYC 9V74, afinidad de las pruebas 0 y 1. GCC 14.2.0, Go 1.27.5, Rust 1.99.1, Python 3.12.14 con zlib 1.3.2, Pillow 13.0.0 y GNU gzip 1.13. Construí los oráculos fuera del paquete. Verifiqué las distribuciones locales contra las huellas publicadas en el §7, las versiones de las cabeceras y la versión enlazada de zlib.

| Fuente | SHA-256 |
|---|---|
| [zlib 1.4](https://zlib.net/fossils/zlib-1.4.tar.gz) | `02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584` |
| [libdeflate 1.27](https://github.com/ebiggers/libdeflate/releases/download/v1.27/libdeflate-1.27.tar.gz) | `fd87458fadf2cbac51d66762c81f41ed7c7a2bb42047f3c4e6cb74675bae9c72` |
| [Cargo.lock](../tests/rust/Cargo.lock), flate2 1.2.0 sin características predeterminadas y miniz_oxide 0.9.1 | `3590d87d6bbee998c1f2ac939bc2803e8b5b456df073ad57895b8ddb94efe1c1` |

## Repetición desde la raíz del repositorio

Se necesita la caché Cargo del bloqueo y una ruta absoluta `ARCHIVOS` con `zlib.tar.gz` y `libdeflate.tar.gz` según la [guía de pruebas](../tests/README.md). Los programas Nexo y sus pruebas esenciales se pueden ejecutar sin estos oráculos. Usé `-O3 -DNDEBUG -std=gnu11` y enlace estático para las dos bibliotecas C, `go build` y `cargo build --release --locked --offline`.

```sh
set -eu
tmp=$(mktemp -d)
git archive dd3c539d7ddfcf7b6ee67b6c2723dc0fcffcd8ca Nexo.Compression | tar xf - -C "$tmp"
cd "$tmp/Nexo.Compression"
export CARGO_TARGET_DIR="$tmp/target"
for dir in . examples/consumer tests/stream
do
    (
        cd "$dir"
        nexo lock --check
        nexo check
        nexo check --costs
        nexo check --trust
        nexo test
        nexo test --doc
        nexo fmt . --check
    )
done
(cd examples/consumer && nexo build --no-hot -o "$tmp/consumer")
(cd tests/stream && nexo build --no-hot -o "$tmp/stream")
python3 -B tests/matrix.py --exe "$tmp/stream"
python3 -B tests/readers.py
python3 -B tests/writer.py
for seed in 0x19501952 0xd1950201 0xd1950202
do
    python3 -B tests/differential.py "$ARCHIVOS" --seed "$seed"
done
```

- La raíz pasó 16 pruebas Nexo, cinco ejemplos de documentación y el formato de 16 archivos. En cada consumidor se repitieron por separado una prueba y un ejemplo. Pasaron también los bloqueos y los controles de costes y confianza en los tres directorios.
- `nexo doc` publica la API solicitada y `compression.binary`. Los campos internos y `engine` quedan privados. `--trust` no registra módulos de confianza ni bibliotecas C en el producto. Identifica en la biblioteca estándar `list_append`, `list_room` y `mem_capacity`.
- `matrix.py` ejecutó 23.953 casos raw, 617 de límites raw, 2.240 zlib, 9.547 gzip y 175 de límites de envolturas, **36.532 en total**. `writer.py` ejecutó otros 4.026 casos. Se comprueban biparticiones, prefijos, destinos de 1, 2, 7, 257 y 258 bytes, cortes repetidos, reutilización de entrada, centinelas, progreso, drenaje y estados terminales. El consumidor exige el mismo diagnóstico completo en cortes distintos. Los lotes compilados tienen un tope de 40 s y 1 GiB de espacio de direcciones.
- Un tercer paquete con dependencia local comprobó, en `nexo test`, `nexo run --no-hot` y `nexo build --no-hot`, los cinco límites negativos en todos los formatos y estrategias, la copia de límites al construir, vistas de arreglos, rechazo de destinos vacíos con reintento, drenaje de `Finish`, `InvalidState`, rangos desde el mínimo de `I64` y rechazo de una pareja antes de copiarla.

## Lectura, consumo y errores

Contrasté [RFC 1951 §§3.1–3.3](https://www.rfc-editor.org/rfc/rfc1951.txt) con el orden de lectura de campos, la construcción canónica y el cruce del anillo. El acumulador solo toma el siguiente byte si los bits actuales no deciden el campo. La ruta de tabla exige que quepa la longitud de la hoja. Al alcanzar el fin, `First` deja el siguiente byte al consumidor. `Whole` exige el fin físico y comprueba todos los miembros gzip.

La matriz incluye LEN de 0 y 65.535, bloques comprimidos de más de 65.535 bytes de salida, los 29 códigos de longitud y 30 de distancia con sus extremos, 284 con extras 31, repeticiones 16–18 entre alfabetos, tablas degeneradas y ramas reservadas. Comprobé en particular los cursores de `07` y `03 02 00`, respectivamente `ReservedBlock` en (0, 3) e `InvalidDistance` en (1, 7). Con `00 01 00 fe ff 41 1b 05 00` y `MaxOutput=258`, el error es `OutputLimit` en (8, 0). La pareja completa de 258 no cabe después del primer byte.

### Series independientes

1. Enumeré las **65.536 cadenas raw de dos bytes**, como enteros de 16 bits en orden mayor primero. Solo las 64 que satisfacen `int.from_bytes(src, 'little') & 1023 == 3` forman un flujo completo. Todas dan vacío. También enumeré las **65.536 cabeceras zlib** seguidas de `03 00 00 00 00 01`. Obtuve 32 éxitos, 34 `DictionaryRequired` con identificador `03000000` hexadecimal y 65.470 `InvalidHeader`. Exigí el cursor en el primer byte si CM o CINFO eran inválidos, en el segundo si fallaba FCHECK y en el sexto para DICTID. Repetí cada entrada con `Job(op, src, 33)` y `Job(op, src, 1, (1, 1, len(src)))` de [matrix.py](../tests/matrix.py), operaciones 1 y 3. Ambos diagnósticos coincidieron. zlib C y Python confirmaron la aceptación, el consumo y los bytes.
2. Con `random.Random(0xd1950204)` construí 160 flujos raw, cada uno con un bloque almacenado de 32.760, 32.767, 32.768, 32.769 o 65.535 bytes y tres dinámicos consecutivos. Generé árboles completos dividiendo hojas hasta tener 286 longitudes literales, 30–32 distancias y 19 símbolos auxiliares. Alcancé profundidades 15, 15 y 7. Cada dinámico emitió 32 literales alternados con 32 parejas de longitud 258. Calculé los bytes esperados por repetición del sufijo, también con solapamiento. Añadí relleno a unos, 100 cortes por entrada y destinos de 5 y 191 bytes. Pasaron `Decode`, `Whole` y `First` con centinela y presupuestos exactos. Los cuatro motores aceptaron los 140 que declaran 30 distancias. En los otros 20 solo libdeflate y Nexo admitieron declarar 31 o 32 sin utilizar los símbolos reservados.
3. Para [RFC 1950 §2](https://www.rfc-editor.org/rfc/rfc1950.txt) probé las ocho ventanas, con historial de `n = 2^(8+CINFO)` bytes y distancia `n`, y también `n+1` cuando la distancia cabe en DEFLATE. Generé el historial con `(31*i+9) % 256`, lo almacené y emití un bloque fijo con 285 y la distancia ensayada. Construí FCHECK y Adler-32 correctos. En 15 archivos, con destino de 1 o 65.536 bytes y con `Decode`, Nexo coincidió con zlib 1.4 al recompilar `inflate.c` e `inffast.c` con `-DINFLATE_STRICT`. Las siete distancias excesivas dieron `InvalidDistance`. Python/zlib aceptó las 15 con destino amplio.
4. Para [RFC 1952 §2](https://www.rfc-editor.org/rfc/rfc1952.txt) enumeré los 256 valores de FLG en `First` y `Whole`. Incorporé los campos indicados por las banderas, bytes fuera de ASCII y FHCRC cuando correspondía. Las 32 combinaciones sin bits reservados entregaron una A. Las 224 restantes dieron `InvalidHeader` en (4, 0), miembro 1. Los cuatro motores leyeron también la concatenación de los 32 miembros distintos. El máximo de 31 miembros se detuvo al inicio del número 32. Tras un miembro válido comprobé `1f` truncado, `1f 00` y cero como sobrantes e `1f 8b 09` como cabecera inválida. CRC-32 incorrecto prevalece sobre ISIZE incorrecto.

## Oráculos y discrepancias

En cada serie se generan 1.024 entradas con los tres formatos y ambas estrategias. Las lecturas comprueban salida completa y consumo, también con centinela tras el primer flujo y al recorrer gzip concatenado. Por semilla se comparan 10.000 mutaciones distintas de hasta 64 KiB en Nexo, con y sin cortes. Los oráculos limitan cada entrada y salida descomprimida a 4 MiB. Python usa `eof`, `unused_data` y `unconsumed_tail` y pertenece a la familia zlib. Las dos zlib coincidieron con Nexo en las tres series de mutaciones.

| Semilla | Válidas | Rust acepta distancia inválida | Go acepta FLG reservado | libdeflate acepta 286 o 287 | libdeflate acepta rama ausente |
|---|---:|---:|---:|---:|---:|
| `0x19501952` | 1.821 | 62 | 1 | 1 | 0 |
| `0xd1950201` | 1.793 | 81 | 2 | 1 | 0 |
| `0xd1950202` | 1.715 | 75 | 1 | 4 | 1 |

- En la última semilla, el mutante gzip 218 contiene el símbolo 287 y Nexo lo rechaza en (26, 3), miembro 1. Verifiqué que cambiar solo ese código a 285 reproduce exactamente los 352 bytes de libdeflate y conserva las sumas válidas. Los casos raw reducidos `73 1c 03 00` y `73 1c 07 00` se conservan también con las envolturas.
- El mutante zlib 5103, `789cedc0b10000000080307f8e44c3e869b0aa181af1f5`, toma la rama 1 de una tabla de distancia con solo el código 0. Da `InvalidCode` en (18, 6). Cambiar `aa` por `8a` recupera 380 bytes `a3`. Lo reduje a `0dc081000000008020b6fca53e0f`, rechazado en (13, 3). Con último byte `0b`, todos devuelven `AAAA`. La [duplicación de ramas de libdeflate](https://github.com/ebiggers/libdeflate/blob/v1.27/lib/decompress_template.h#L378-L425) explica la aceptación adicional. La corrección del clasificador comprueba el bit o el símbolo exacto con el analizador de bloques y valida de nuevo consumo, bytes y sumas.
- `readers.py` dio 250 coincidencias con Go y Python/zlib y cuatro rechazos de nombres largos por Go. Se confirma el límite específico de Go de 511 bytes más terminador. Nexo recorre estos campos bajo `MaxHeader`. Rechaza FHCRC incorrecto y los ceros posteriores a gzip aunque otros motores los toleren.

## Integración y archivos

La prueba Nexo de [IDAT](../tests/idat.n) y Go verificaron los 15 cortes del zlib de dos filas. Añadí todos los pares `0 ≤ i ≤ j ≤ n` para tres IDAT, incluyendo fragmentos vacíos, con zlib de Python nivel 6 y las dos estrategias Nexo. Las longitudes 14, 14 y 17 dieron 411 archivos diferentes. Go y Pillow recuperaron siempre los píxeles `00 ff 80 7f`. Nexo entregó los seis bytes filtrados `00 00 ff 00 80 7f` con destino de un byte, límite exacto y dos bytes sobrantes en el último IDAT. El CRC del tipo y el zlib de ejemplo fue `d7db2d34`.

En cada fuente alteré por separado el CRC de IDAT y el último byte de Adler-32, regenerando el CRC en el segundo caso. Go rechazó los seis controles. En el par probado con Pillow, `verify()` detectó el CRC y `load()` entregó píxeles en ambos. La prueba Nexo distingue el error del fragmento del error de Adler. La validación de longitud exacta y CRC completo, incluso sobre el sobrante, pertenece al consumidor [PNG](https://www.w3.org/TR/png-3/#11IDAT).

El ejemplo compilado recuperó los cuatro archivos de `readers.py` y descartó los cuatro truncados. Añadí 67 ejecuciones de CLI con la semilla `0xd1950103`, archivos de 0, 1, 65.535, 65.536, 65.537, 131.072, 131.073 y 1.049.127 bytes, FIFO en tramos de 3.079, rutas UTF-8, errores de sistema, destino o temporal existentes y corrupción en un segundo miembro. Verifiqué todos los bytes y el CRC de los éxitos, y la ausencia de publicación o pérdida de archivos previos en los errores. El consumidor de lotes coincidió en texto y binario entre intérprete y ejecutable para 12 casos. La comprobación de nombres previa a la creación del temporal sigue requiriendo el directorio privado indicado por el ejemplo.

**Limitación del entorno.** El código de archivos conserva las reaperturas de [Nexo#60](https://github.com/Hackerprod/Nexo/issues/60) y materializa el prefijo parcial por [#65](https://github.com/Hackerprod/Nexo/issues/65). El intercambio binario usa archivos debido a [#66](https://github.com/Hackerprod/Nexo/issues/66). Reproduje [#67](https://github.com/Hackerprod/Nexo/issues/67) con `(ulimit -v 1048576; nexo --version)`. La CLI termina con 101 al intentar crear el hilo de pila virtual de 1 GiB antes de procesar los argumentos. Lo mismo ocurre con `check` y `run --no-hot` incluso en un programa que solo imprime texto. El ejecutable ya compilado funciona bajo ese tope y el intérprete de la sonda independiente funciona con `ulimit -v 1572864`. Es un límite de espacio de direcciones, distinto de la memoria residente.

## Escritura, tamaños y costes

Regeneré Z, R, L y P en Go siguiendo el §7 y las 16 salidas de referencia en C con zlib 1 fijo, zlib 6, libdeflate 1 y 6. Coincidieron los cuatro SHA-256 y los 16 tamaños de la propuesta. Leí esas 16 salidas en Nexo con ambos modos y en memoria. Para cada entrada comparé también las seis combinaciones de formato y estrategia entre `Encode` y dos particiones con `random.Random(0xd1950203)`, avances de 1 a 8.200 bytes, cortes duplicados y destinos de 193 y 8.191 bytes. El resultado fue idéntico byte a byte.

| Corpus | Original | Fast raw | Fast / original | Store raw | Parejas Fast | Bloques almacenados Fast |
|---|---:|---:|---:|---:|---:|---:|
| Z | 1.048.576 | 6.708 | 0,640 % | 1.048.736 | 4.064 | 0 |
| R | 1.048.576 | 1.048.736 | 100,015 % | 1.048.736 | 0 | 32 |
| L | 1.081.344 | 329.048 | 30,430 % | 1.081.509 | 122.349 | 0 |
| P | 1.049.600 | 11.897 | 1,133 % | 1.049.765 | 4.123 | 0 |

Los 40 archivos comprimidos de este cruce se comprobaron con cuatro motores en modo completo y con centinela, más `gzip -t` y `gzip -dc` en ocho gzip, **336 comprobaciones externas**. `Store` solo generó bloques almacenados. `Fast` cumple las tres metas de tamaño y almacena R. El modelo de colas de `writer.py` reproduce los bytes incluso bajo colisiones con 16 visitas, empates y referencias a 32.768 tras almacenamiento. El anillo de enlace se consulta antes de sobrescribir su ranura. El coste fijo elegido siempre es menor que la alternativa almacenada desde el mismo desplazamiento. Con hasta 42 bits de sobrecarga y siete pendientes caben los 32.774 bytes de la cola. La cota pública añade seis bytes por bloque y la envoltura.

### Comprobación de recursos

Los cuatro métodos de avance cumplen `no_alloc, no_io, no_block, no_suspend`. Comprobé las capacidades iniciales y tras los pasos, separando el estado escalar, la pila, las constantes, los búferes del llamante y la salida completa.

| Estado | Listas, en bytes | Capacidad lógica |
|---|---|---:|
| Lector | 32.768 + 318 + 8 × (1.084 + 128 + 166) | 44.110 |
| Fast | 65.536 + 4 × 32.768 + 2 × 8 × 32.768 + 32.774 | 753.670 |
| Store | 32.768 + 32.774 | 65.542 |

Como control adicional usé `nexo build --no-hot --emit-c` desde `tests/stream`. Incluí el C generado intacto en un arnés local con otro punto de entrada, GCC `-O1 -DNX_AUDIT -fsanitize=address,undefined -fno-sanitize-recover=all` y zlib 1.4. Comparé `nx_allocs` y las capacidades de `Raw.Payload` y `Writer.Payload` antes y después de cada paso. Los tamaños escalares de los estados, incluidos los descriptores de listas, fueron 504 y 272 bytes, respectivamente. El arnés es específico de esta revisión del generador.

- Con semilla `0xd00daa55` y el generador lineal de R contrasté 10.000 casos de endian, lecturas y escrituras inválidas sin mutación, ambas sumas con semilla y corte frente a zlib, ISIZE modular y `EncodedBound` frente a enteros de 128 bits. Los máximos de entrada para que la cota quepa en `I64` son 9221683496175544441, 9221683496175544435 y 9221683496175544423 en raw, zlib y gzip. El siguiente entero produce `SizeOverflow` en cada caso.
- Probé 4 MiB + 101 bytes de datos pseudoaleatorios, ceros, colisiones `ABC` seguidas del índice de 32 bits y bloques aleatorios alternados con su repetición. Recorrí los tres formatos, ambas estrategias, zlib externo almacenado, fijo o normal y salidas con un byte menos de presupuesto. Añadí ISIZE falso de `ffffffff` hexadecimal. Los destinos variaron entre 1 y 65.536 bytes. En 132 operaciones y **305.498 llamadas** no aumentó el contador de reservas ni cambió ninguna capacidad. Los sanitizadores no informaron de errores.
- Para los máximos predeterminados utilicé otro arnés con `-DNX_AUDIT -DNX_PLAIN`, `ulimit -v 98304`, 150 s de tope y destinos de 4.097 bytes. Una secuencia raw de 1.023 bloques almacenados de 65.535 ceros y uno final de 61.439 consumió exactamente 67.108.864 bytes y produjo 67.103.744. Un cero más en el último bloque dio `InputLimit` en (67108864, 0). Un gzip de 1.171.389 bytes generado por zlib 1.4 nivel 1 con 4.096 tramos de 65.536 ceros entregó 268.435.456 bytes y validó su tráiler. Añadir un cero antes del cierre dio `OutputLimit` en (1171380, 6). Los datos se comprobaron por partes, sin retener toda la salida.

Los controles adicionales usan programas temporales. Se indican los datos, transformaciones, versiones y parámetros para reconstruirlos. La matriz y los vectores reducidos de las discrepancias sí quedan incluidos en el repositorio. **D funcional · PASS. D final pendiente de las mediciones y su revisión.**
