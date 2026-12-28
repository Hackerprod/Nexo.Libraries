# Nexo.Math 0.1.0 · validación independiente de la distribución

**Dictamen B · PASS de diseño, 28 de diciembre de 2026.** La [enmienda](distribucion.md) de la revisión `2c1294153e9c75e2f391dfe24226f8c78873ad26` permite distribuir todo el proyecto en `Nexo.Math/` y conservar la ruta pública `../Nexo.Math`. El traslado no requiere cambios en `Nexo.UI/`, en rutas compartidas ni en Nexo. Quedan pendientes la ejecución del traslado y la validación de la revisión definitiva.

Verifiqué la SHA-256 de la enmienda, `fd3e5840882a9605e26cf30384092634fab779de755237c2996709622dee1fa4`, y la de la [propuesta](propuesta.md), `6fdc1b86a508e8d83dbae3c7049e4b8c0b4ed2e59f302352aa61e30e5067b3aa`. La propuesta y su [validación](validacion-propuesta.md) permanecen idénticas a las de `e1a2b36`.

## Contraste en copias aisladas

Usé la guía local de Nexo, Linux x86-64, Nexo 0.9.0 de [b87b8031](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador) y GCC 14.2.0. Para repetir el ensayo, extraer el árbol de `2c12941` en un directorio temporal externo, aplicar la tabla de destinos y las cuatro rutas de manifiesto de la enmienda y regenerar los cuatro bloqueos. Ejecutar los controles de Nexo de sus pasos 3–5. Probar `nexo test --doc` antes y después del ajuste de importaciones previsto.

| Comprobación | Evidencia del ensayo |
|---|---|
| Cobertura | Los 111 archivos del árbol, incluida la enmienda, tienen destinos distintos dentro de `Nexo.Math/`. Son 13 de biblioteca, 5 de documentación, 7 de ejemplos, 33 de pruebas y 53 del banco. Ningún enlace simbólico. Tras preparar la copia solo diferían los cuatro manifiestos de consumo, sus cuatro bloqueos y el bloque documental de la primera revisión. Las huellas de los 111 archivos se mantuvieron durante los controles. |
| Paquetes | Pasaron los cuatro `nexo lock --check` con el nombre real `nexomath`, versión 0.1.0 y huella `b48dc1ad1d6b2043ef5dbe1c4257630928972d2009a896dbf3c17f1fea91666e` del candidato. En otra copia, añadir un comentario a `ejemplos/main.n` conservó el bloqueo. Añadirlo a `valores.n` hizo salir a `nexo lock ejemplos --check` con código 1 aunque pasaron `nexo lock --check` en la raíz y `nexo check ejemplos`. Esto justifica comprobar cada bloqueo al inicio. |
| Pruebas | Pasaron `check` y formato en los cinco proyectos, 28 fuentes en total. La suite recursiva dio 40 aciertos. Los recuentos independientes fueron 26 de biblioteca, 8 de ejemplos y 6 de contratos. Pasaron los cinco ejemplos del README. La documentación completa dio 9 de 10 por `NX-E0101` en el alias `nm` de la reproducción de D1–D3. Con las tres importaciones bajo `nexomath` pasaron los diez. |
| API y préstamos | Los dos JSON públicos coincidieron íntegramente al normalizar rutas y alias. De 87 funciones y métodos, 70 declaran `no_alloc`. El compilador confirmó los cuatro recorridos del consumidor sin reservas y atribuyó los seis servicios de confianza a `std`. Cada `check --json` dio un solo diagnóstico. En `privado`, `alias`, `escapa` y `reserva` fueron NX-E1308, NX-E1105, NX-E1318 y NX-E0412, respectivamente. Se ejecutaron los cuatro positivos. |
| Portabilidad | La copia mínima con ejemplos mantuvo su bloqueo y pasó 34 pruebas y cinco documentales. También comprobé una aplicación hermana a partir del consumidor con la ruta pública y un bloqueo propio. Ambos consumidores pasaron sus ocho pruebas e imprimieron `Nexo.Math 0.1.0` en intérprete y compilaciones normal y de depuración, con `--no-hot`. |
| Medición | Repetí ambas compilaciones del consumidor del banco de `ba102e2` y de la copia trasladada. En el C solo cambiaron rutas de `nx_files`. Los prefijos SHA-256 cambiaron de `2f5fd5ff` a `1062579b` en C y de `21444905` a `167a668d` en los binarios. Sigue funcionando el control `nexo test --filter RangoYPivotes`. |

## Requisitos que siguen vigentes

- Se conservan B1 y B2, con semisuma redondeada una vez, clasificación previa de extremos, bits, errores y tolerancias. También se conserva la norma con cero positivo. B3 mantiene el origen del préstamo y los controles negativos y positivos. B4 conserva las garantías y costes de las llamadas públicas, incluidas las 16 resoluciones independientes.
- Al aplicar la enmienda hay que actualizar los lanzadores y enlaces. De 63 enlaces Markdown locales del árbol ensayado, 21 cambian de destino si se deja el texto intacto. Hay 16 en `verificacion.md`, dos en `validacion-implementacion.md`, dos en el README de pruebas y uno en el del banco. Todos los destinos existen según el mapa propuesto. Conviene usar `../README.md` desde `docs/` para evitar salir de la carpeta al enlazar la guía de consumo.
- El [dictamen de implementación](validacion-implementacion.md) conserva D1–D3. Este ensayo no repitió el corpus ni cronometró los comparadores. El cierre M1–M6 exige resolver las discrepancias, repetir los oráculos y la campaña completa de 20 casos con sus controles y diagnósticos, conservar la evidencia histórica por separado y reproducir datos y veredictos en otra copia limpia. Siguen vigentes todos los criterios de las secciones 3–6 de la propuesta.

No detecté una carencia nueva de Nexo que afecte a esta distribución.
