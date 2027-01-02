# Corte funcional C01

Estado del primer corte de comparación de Nexo.Data. La validación es funcional y no contiene mediciones formales de velocidad o memoria.

## Identidades y reproducibilidad

- Producto: Nexo.Data 0.1.0, revisión 302f8f0bb8cb272dc9fbc3e8fd34c082334cec05, árbol ae5171ba652fef00430cc573dc1e80b67b2384a1.
- Base: Nexo 0.9.0, revisión 4badaa41d921902731fe644de9a8f8d27aefe680, ejecutable SHA-256 42b99e4ad49159a7bf0f28cb6f775b11408a05d7eed3b063744931e225f43ea0.
- Pin: Nexo 0.10.0, revisión 66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024, ejecutable SHA-256 7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7.
- Huella del producto y los corpus: auditoría antes/después con 59 blobs del producto y 480 archivos de datos; compare informó identidad exacta de rutas, tamaños y SHA-256. Los dos registros completos están en evidence-inputs-c01. Los CSV/M compartidos se leyeron directamente, sin copiarlos.
- Los detalles crudos se conservan en el directorio temporal asignado como $AGENT_TMP. Incluye capturas de entradas antes/después, stdout, stderr, códigos, trazas de build y salidas funcionales. Cada salida de comparación C/M permanece completa. Para reconstruir rutas, definir DATA_WORKTREE, DATA_INPUTS y AGENT_TMP y seguir README.md.

## Builds y contratos

En ambos lados finalizaron con estado 0 check, test --json, test --doc --json, fmt . --check, lock --check de bench y lock --check del consumidor. Los dos binarios de bench y consumidor se compilaron con --no-hot y sin --cc ni --cpu.

La traza de execve de la base muestra /usr/bin/gcc y su cc1 durante el build de bench. La traza del pin para bench y consumidor solo muestra la invocación del ejecutable Nexo. Junto al default de producción Linux x86-64 fijado por el pin, esta es la evidencia del generador propio para esos dos builds. La traza y los binarios están separados por variante. Los hashes SHA-256 de data-bench base y consumidor base son 5930f15a712e4b10cd8152da906ed99fc6299e6cfdc50073cbe48d6602779b83 y 757d8e7e2cd638f0657a7b62730ffddd4f5ef4c97723831566aa0f278acf4ed2.

El build inicial del programa original M en base usó cwd en la raíz del paquete y argv con rutas absolutas de fuente y salida. Un primer intento de traza cambió a cwd mixed-build y argv relativa. Su hash resultó distinto, 3f828f224b602daf2499e8b74bc9b19f5a4f15497ddddb791974c6f4e39ac133, frente al binario funcional inicial 9def01952cabda6596ca65f816e31ef33131f3ded326bf26366d132505ba49f9; el ELF tenía Build ID y 18.448 bytes distintos. No se mezclan esos dos artefactos. El build repetido con el cwd y argv absolutos iniciales reprodujo exactamente 9def0195… y su traza queda en evidence-build-c01.

Para comprobar el mismo M original con la configuración simétrica, el pin se construyó desde la raíz de su copia del producto, con las mismas rutas absolutas de fuente, cwd, flags y NEXO_CACHE=no, primero con su generador propio y luego con `--cc gcc`. Las ocho salidas funcionales de ambos programas coinciden con M y tienen stderr vacío. Su stdout completo, estados, comandos y huellas están en evidence-pin-original-c01. El Build ID distinto del intento relativo fue una diferencia de invocación, no un fallo funcional confirmado.

En los comandos de build, LC_ALL y LANG fueron C.UTF-8 y NEXO_CACHE=no. Los builds principales usaron `nexo build --no-hot` sin `--cc`, `--cpu` ni `--map-path`; la única variante diagnóstica añade `--cc gcc`. Se conservaron cwd y argv exactos por cada intento en la traza, diferenciando el build relativo que produjo otro artefacto de los builds absolutos simétricos.

## Datos, precisión y M sintético

En C1, C2, C2top, C3, C4, C2one y C2 con cuatro trabajadores, las salidas de ambos compiladores coincidieron byte por byte con sus oráculos para 6.400, 640.000 y 6.400.000 filas. Los 42 casos del índice evidence-csv-c01/manifest.json terminaron con estado 0. El índice registra comando portable, tamaño y SHA-256 de la salida, SHA del oráculo, resultado individual, huellas del ejecutable antes/después, stdout, stderr y su archivo gzip completo. C2one leyó el archivo único conservado, sin copiarlo.

Los C3 comprimidos de 640.000 y 6.400.000 filas están en $AGENT_TMP y enlazados por nombre desde el índice CSV. Base y pin generaron los mismos bytes:

| C3 | Salida original | SHA-256 original | Gzip en $AGENT_TMP | SHA-256 gzip | Comparación |
|---|---:|---|---:|---|---|
| 640.000 filas | 5.120.000 B | b096d5dd191073d54f0ae81ce7a2d02c5818e77b71bc50e11918051cddcb3a50 | 2.104.033 B | f312f1e2fc7e70d21bc7565b01bb953df8e2fa2f27c44ed0ec37c792163fbf1b | cmp igual para base y pin |
| 6.400.000 filas | 51.200.000 B | 0e14b442e88c937bdce46dc068f316d481505958c68bdfedec89f146ebb59422 | 24.310.404 B | a4b939ec3aadddcdcc386de91c0c36199dc756aa7c0255a833ffddf04317e930 | cmp igual para base y pin |

Ambos gzip por escala se verificaron después de moverlos al temporal con verify_gzip_oracle.py. El verificador cotejó por bloques cada flujo descomprimido con el oráculo y volvió a comprobar tamaño y SHA originales. Los C3 de 6.400 filas y todas las salidas pequeñas siguen completos junto al índice en el worktree.

El control M estático confirmó el producto de integración, el original de otra.n, el medidor, la plantilla, el parche y la licencia. El adaptador se generó una vez desde la fuente fijada de la base. Su SHA-256 es 24966aa2a07a6d80005a281262cfda452282123cf2046a05833ec50fe3ef90d6 y el parche es 7d8a745f98eec4e1ace8da999b46a5412732927bdda85c76a2864f9965a17887. Los mismos bytes de adaptador, control, lock, parche y manifiesto se copiaron para el build del pin.

Original e integración produjeron bytes exactos del oráculo M para 6.400 y 6.400.000 filas, uno y cuatro trabajadores, en ambos compiladores. Son 16 controles funcionales de tubería, todos con estado 0 y stderr vacío. evidence-m-c01/manifest.json conserva las salidas completas, tamaños, hashes, oráculos, comandos parametrizados y huellas de los cuatro ejecutables M. El alcance sigue siendo sintético porque no está disponible el ZIP privado.

## Intentos de instrumentación conservados

El primer lanzador C2one hizo una llamada extra con el directorio shards en vez de one.csv y después sobrescribió su captura con la llamada correcta. Se repitió la misma orden incorrecta en ambos binarios y las tres escalas; las seis capturas por lado tienen estado 1 y el mensaje de directorio como entrada. Es un error del lanzador, no una diferencia de Nexo. La llamada correcta posterior con one.csv pasó en todos los casos.

Un build inicial del control original de M usó un cwd incorrecto y devolvió estado 2 con «no puedo leer control/otra.n». Se conserva stdout, stderr y estado. El build repetido con cwd en mixed-build terminó con 0. El build integrado y el test del adaptador también terminaron con 0.

## Pendiente

Este corte no aprueba todavía la migración completa. Quedan la comparación JSON de API y consumidor positivo/negativo, ejecución de los vectores dirigidos de precisión, errores de lectura/escritura/cierre y transporte por tubería, PTY y FIFO. El código estático queda preparado en run_precision_vectors.py, run_io_faults.py y run_m_transports.py; todavía no se ha ejecutado. Falta completar el inventario de SHA-256 con los ejecutables bench y consumidor de ambos lados. También quedan las mediciones de memoria y las series de rendimiento, sujetas a autorización exclusiva de reloj. Los cambios documentados de fs.WriteBytes y AppendBytes se reportarán separados como diferencia intencional de contrato si aparece el fallo de cierre previsto.
