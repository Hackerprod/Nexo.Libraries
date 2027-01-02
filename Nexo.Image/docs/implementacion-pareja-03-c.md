# Implementación C de Image 0.3.0 con Compression 0.2.0

## Alcance y revisión

C implementa el cierre de pareja aprobado por B para BMP y QOI en Image 0.3.0 con Compression 0.2.0 y Nexo 0.9.0 `bc58b9b20bae1bdea09893579591d61b54f5f867`. Parte del corte publicado de paquete `79aad866539e801234dd5dc8ba07daafb8a5e28b`. La propuesta tiene el dictamen B · PASS `a81b3ab45a7d762def1717954c0434645bfd954e`. La validación final de C se debe asociar al SHA completo que publique el coordinador con estos instrumentos y resultados. La base de imagen es `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d`. La base de Compression 0.1.0 es `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`. El árbol integrado de Compression 0.2.0 es `abfc86cf20937765b556d5c750f87aaba596b0fd`, igual al árbol del D-PASS `21d076782fa7366942353c1609618c8b67202fbd` sobre `669502c5b74348bd3a6842eabe272697e986f168`.

No se alteraron los motores BMP/QOI ni el texto de A, de B o de los dictámenes históricos. No se repitieron campañas 0.1.0, pruebas p05 ni mediciones de tiempo. No se añadió PNG. Compression sigue opcional para consumidores que usan solo Image.

## Cambios

`Nexo.Image/codecs/nexo.toml` fija Compression en 0.2.0. Nexo regeneró los bloqueos de `codecs`, `codecs/tests`, `codecs/tests/external`, `codecs/tests/space`, `codecs/bench/nexo` y `examples/flow`. El paquete de Image permanece en 0.3.0 y las aristas restantes conservan sus rutas y huellas. Los seis `nexo lock --check` pasan.

El verificador acotado `Nexo.Image/codecs/pair_verify.py` comprueba, sin escribir, TOML, versiones, rutas, aristas transitivas y checksum en esas seis raíces. Su raíz predeterminada es `Nexo.Image`. La opción `--root` también recibe esa raíz, no la carpeta `codecs`. Desde `Nexo.Image/codecs` las órdenes son

```sh
python3 -B pair_verify.py --profile pair
python3 -B pair_verify.py --profile historical --root <exportación-4b106d5>/Nexo.Image
```

La segunda orden usa la exportación intacta de Image `4b106d5` y Compression `142e0be`. Se conservaron sin cambios los puntos de entrada históricos `gate.validate_packages('codecs')` y `build.dependencies()`. Sobre la exportación exacta pasan las órdenes `python3 -B -c "import gate; gate.validate_packages('codecs')"` desde `codecs/tests` y `python3 -B -c "import build; build.dependencies()"` desde `codecs/bench`. Sus huellas de archivo actuales y los resultados están en el índice de evidencia.

Las guías activas de Image, códecs, pruebas y banco explican la pareja candidata y la frontera histórica. La matriz nueva vive en `codecs/tests/external/pair.n`. Sus cinco pruebas `TestPairQ1`, `TestPairQ2` y `TestPairB1`–`TestPairB3` pasan con `nexo test --json pair.n --filter TestPair`. Q1 compara los 26 bytes QOI completos, sus guardas y el error con destino de 25 bytes. Q2 compara el píxel RGBA y todos los prefijos 0–26, incluidos campos y guardas. B1 compara el archivo BMP BGR24 de 58 bytes completo y su lectura. B2 compara los 70 bytes RGB565, el error con destino de 69 bytes, el respaldo y la lectura. B3 compara el píxel V5 enmascarado y los rechazos de longitudes 56 y 139–141. Las llamadas medidas usan `EncodeInto` y `DecodeInto` con destinos prestados.

H1 se conserva como fuente, plantilla `nexo.toml.in` y bloqueo esperado, no como manifiesto Nexo activo, en `docs/pareja-03-c/h1`. El fixture de ELF también guarda su manifiesto como `nexo.toml.in`. No hay manifiestos Nexo activos bajo `docs/pareja-03-c`, así que una extracción de Image no introduce proyectos temporales ni hace Compression directa para consumidores de solo Image. Para H1 se extrae Compression 0.2.0 al lado de un paquete temporal, se copia la plantilla como `nexo.toml`, se genera el lock y se compara con `nexo.lock.expected`. Su única prueba valida U16/U32 LE, U32 BE, serialización, rangos cortos y desplazados y respaldo intacto en escrituras fallidas. En esa extracción pasan `nexo lock --check`, `nexo fmt main.n --check` y `nexo test --json main.n --filter TestH1`.

## Resultado técnico

Se ejecutaron en `codecs` `nexo lock --check`, `nexo check --json`, `nexo check --costs --json`, `nexo check --trust --json`, `nexo doc --json` y `nexo doc compression.binary --json`. En ambos pins, `DecodeInto` y `EncodeInto`, junto con los seis auxiliares `compression.binary` usados por BMP/QOI, conservan `no_alloc` con análisis `never/verified`, máximo cero asignaciones y sin sitios de reserva. El informe completo del paquete Compression cuenta 102 funciones en 0.1.0 y 119 en 0.2.0. La comparación estructural de los clientes determina qué código alcanza BMP/QOI.

El cliente externo declara `codecs` sin declarar Compression directamente. Su comprobación y ejecución pasan. Los intentos de importar `compression.binary` y `codecs.internal` son rechazados con `NX-E1311` y `NX-E1308`. En un árbol sin Compression, el consumidor que declara solo `image` sigue pasando `lock`, `check` y ejecución. `codecs` produce `NX-E1321` por la carpeta ausente.

Los seis bloqueos históricos de 0.1.0 fallaron con `lock --check` al probarse contra Compression 0.2.0. Después de regenerarlos en la copia temporal, pasaron los seis. Con el pin 0.2.0 y el árbol Compression 0.1.0, `nexo check --json` rechazó el requisito en el manifiesto con `NX-E1311`.

Se construyó el mismo cliente externo, con `image` y `codecs` directos y Compression transitiva, en cada grafo y con Nexo fijado, con `--no-hot --stack 8 --map-path <raíz>=project`, sin `--cc`. Ambos ejecutables pasan las comprobaciones QOI RGB, BMP BGR24 superior primero, BMP RGB565 enmascarado y BMP V5 de 32 bits enmascarado. Los metadatos de los cuatro segmentos `PT_LOAD` y todos sus bytes coinciden. Los ejecutables completos difieren en 115 bytes, localizados en `.strtab`, que no es cargable. No se observó diferencia en instrucciones ni datos cargables del cliente y los casos dirigidos. Esto respalda una conclusión acotada a esta comparación estructural. No demuestra coste cero ni equivale a una comparación de CPU. Una lectura descriptiva de `ru_maxrss` por proceso con la misma afinidad y sin `RLIMIT` adicional registró 8.576 KiB para el cliente y su línea base en ambas configuraciones. Esa lectura no resuelve una diferencia de memoria ni es una serie.

Para reconstruir esa comparación, exporta `Nexo.Image` de `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d` y `Nexo.Compression` de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b` a una raíz temporal `base`. Exporta `Nexo.Image` del corte publicado `79aad866539e801234dd5dc8ba07daafb8a5e28b` y `Nexo.Compression` de `abfc86cf20937765b556d5c750f87aaba596b0fd` a una raíz `pair`. Copia `elf-client/main.n` y `elf-client/baseline.n` a cada raíz, y copia `elf-client/nexo.toml.in` como `nexo.toml`. La plantilla de manifiesto solo es activa después de copiarse al temporal. Los directorios de evidencia no contienen manifiestos Nexo activos. Fija y compila el cliente en ambas, y ejecútalo así

```sh
nexo lock
nexo check --costs --json
(taskset -c 0,1 nexo build main.n -o client.bin --no-hot --stack 8 --map-path <raíz-temporal>=project)
taskset -c 0,1 ./client.bin
```

No pases `--cc`. `cost-comparison-raw.json` conserva las salidas completas de `nexo check --costs --json` para Image/codecs y Compression en ambos pins. `cost-comparison.json` extrae las ocho funciones implicadas. `elf-builds.json` guarda las órdenes efectivas, respuestas y SHA-256 de ambos ejecutables. `elf-loads.json` incluye offsets, tamaños, permisos y SHA-256 de cada `PT_LOAD`, además del conteo y sección de las diferencias no cargables. `elf-client/main.n` es idéntico para las dos configuraciones y su huella se registra en `identities.json`. `elf-client/baseline.n` es la línea base sin operación. `rss-observation.json` conserva los cuatro resultados y `rss_probe.py` permite repetir una lectura individual.

## Comprobación y evidencia

Las pruebas funcionales y las compilaciones nativas se fijaron a `taskset -c 0,1`. Se usó Nexo `bc58b9b20bae1bdea09893579591d61b54f5f867`, ejecutable SHA-256 `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910`, Linux x86_64 y GCC 14.2.0. No se forzó otro generador. La política fue `NEXO_CACHE=no`.

Desde `Nexo.Image`, reproducir la matriz principal con

```sh
(taskset -c 0,1 nexo test --json pair.n --filter TestPair)
```

desde `codecs/tests/external`. Desde `codecs`, usar las dos órdenes `pair_verify.py` indicadas arriba. Para los controles públicos explícitos desde `codecs/tests/external`, ejecutar `taskset -c 0,1 nexo test --json main.n --filter TestBlue`, `taskset -c 0,1 nexo test --doc --json README.md` y `taskset -c 0,1 nexo fmt main.n --check`. Para H1, seguir la receta de extracción de la guía activa de pruebas. La carpeta de evidencia solo contiene `main.n`, `nexo.toml.in` y `nexo.lock.expected`. Los negativos de locks y dependencias requieren las copias temporales registradas en `lock-negatives.json`, `manifest-negative.json`, `external-access-negatives.json` y `missing-dependency.json`. `h1-extraction.json` registra la validación del fixture temporal y la igualdad del lock generado. `verifier-runs.json` registra los perfiles correctos y ambos cruces rechazados bajo `python3 -O`. En sus argumentos solo se normalizó el prefijo absoluto de `--root`: `<base>/Nexo.Image` representa la exportación histórica y `<pareja>/Nexo.Image` la candidata. Salidas y códigos son los capturados.

El expediente original `docs/pareja-03-c` conserva sus registros para C `7c7c908e1205d160f69fa81c9592359880dc6f7e`. Para verificar esas sumas sin cambiarlas, extrae ese SHA con `git archive` a una carpeta temporal y ejecuta allí `sha256sum -c Nexo.Image/docs/pareja-03-c/SHA256SUMS`. El suplemento `docs/pareja-03-c-reparacion` corresponde al corte correctivo `1961817daebfd4502bbe628ae51549f2cbb4783e`; sustituye solo las conclusiones de verificación física, guardas y matriz nativa que D marcó. Sus órdenes, argumentos normalizados, locks antes/después y resultados nuevos están en su propio expediente y SHA256SUMS. El directorio `docs/pareja-03-c` conserva los registros originales de salida y código de retorno, identidades, cliente ELF, efectos y resultados de `PT_LOAD`. Para verificar integridad en el árbol original, desde ese directorio ejecutar

```sh
sha256sum -c SHA256SUMS
```

El manifiesto excluye al propio `SHA256SUMS` y cubre el informe narrativo. No se hizo una serie de CPU. `rss_probe.py` lee solo `ru_maxrss` de cada hijo y no consulta relojes. Los `ms` que Nexo incluye en las salidas de pruebas son diagnósticos de una ejecución funcional, no una campaña de rendimiento. La revisión independiente D debe repetir la validación desde una extracción limpia del SHA final de C.
