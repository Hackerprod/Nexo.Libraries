# Cómo verificar la comparación de compiladores

El [verificador](../bench/verify_migration.py) y sus [controles negativos](../bench/test_verify_migration.py) auditan las dos extracciones de `21d076782fa7366942353c1609618c8b67202fbd` de acuerdo con la [propuesta](propuesta-migracion.md) y la [validación de B](validacion-propuesta-migracion.md). Para las campañas de 0.1.0 y de constructores siguen vigentes los [comandos históricos](propuesta-migracion.md#8-auditoría-histórica-y-entrega). No hace falta relanzarlas.

## Procedimiento

Trabajar desde la raíz del paquete con historial completo y Python 3.12 sin `-O`. Para generar una **serie nueva** seguir el [procedimiento del banco](../bench/migration/README.md) hasta completar la medición, las repeticiones y los perfiles, incluido el índice vacío si procede. Definir `work` como allí. Escribir en la carpeta de resultados aún sin publicar.

```sh
set -eu
report="$work/report"
python3 -B bench/verify_migration.py "$report" --owner C --write
```

Para **auditar** una serie ya cerrada, definir `report` con su carpeta y ejecutar directamente estas tres órdenes. En D, usar su carpeta independiente y pasar `--owner D` en todas las órdenes.

```sh
set -eu
python3 -B bench/verify_migration.py "$report" --owner C
python3 -B bench/test_verify_migration.py "$report" --owner C
(cd "$report" && sha256sum --check SHA256SUMS)
```

`--write` crea las tablas, el dictamen calculado y el manifiesto. En lectura se exige el mismo inventario recursivo y se vuelven a generar las tablas en memoria para cotejar hasta el último byte. Comparar también el SHA-256 del propio manifiesto con la huella publicada fuera de la carpeta. El verificador sale con error ante un exceso de tiempo repetido, incluso al escribir. La ausencia de ese bloqueo no basta para declarar PASS. Queda por interpretar la memoria, la dispersión y la réplica independiente.

## Identidad y orden

`system.json` fija la revisión de la rama desde la que se lanzó el banco. Se cotejan los 23 instrumentos con los objetos Git de esa revisión y con los de `7c71b8e28c911671fb9f053af4d4670085027334`. Para C se admite ese commit o su hijo inmediato con solo los dos verificadores y esta guía añadidos. D puede usar una revisión descendiente que conserve esos instrumentos. El identificador del producto permanece separado. Se comprueban las revisiones y huellas de los dos compiladores, los manifiestos de fuentes y binarios, las capturas, la configuración, los límites por modo y los registros de E/S.

El verificador reconstruye la selección y el orden sin importar el planificador. Consulta las tablas históricas, el origen de los límites en los clientes y los modelos de corpus y escritura. La [auditoría de observaciones](../bench/migration/observations.py) contrasta además los controles previos y las divergencias externas.

La serie principal contiene 106 grupos, con nueve grupos de dos familias. Son 115 claves por compilador y ronda. Las 18 rondas forman 4140 lotes, de los que se analizan 3680 tras dos rondas de calentamiento. El mínimo de 250 ms se aplica también a los calentamientos. Se comprueban la cadena de SHA-256 por grupo, la semilla, el índice estable, la alternancia, el orden interno de las familias, los registros de inicio y final y las reanudaciones. Cada par aporta ocho observaciones por orden. Una réplica tiene dos calentamientos y 16 rondas propias con orden inicial invertido y semilla desplazada en 1000.

## Lectura de las tablas

- `summary.tsv` separa serie, clave, familia y compilador. Registra llamadas y, cuando procede, bytes, tamaño comprimido y fracción. Calcula por lote la latencia en ns por operación y la tasa en MiB/s sobre bytes sin comprimir. En creación o vacío se interpreta la latencia. Las columnas de cada medida dan mediana, desviación absoluta mediana y extremos. El máximo residente del hijo, el del control sin códec y el del control vacío se presentan en KiB por separado. En el ejemplo se verifica cada tiempo y máximo de hijo, la suma de tiempos y que solo el último hijo alcance o rebase el objetivo acumulado.
- `ratios.tsv` conserva los 16 cocientes de latencias emparejadas. Compara B con A y, dentro de cada compilador, el constructor recuperable con el clásico. Incluye la mediana de cada orden, de cada mitad cronológica y el cociente entre la última y la primera mitad. La clasificación de velocidad excluye RAM. Los controles de sumidero tienen filas propias.
- `growth.tsv` muestra las medianas de RSS para 8 y 128 MiB de tráfico por compilador, la diferencia de medianas y la distribución de las diferencias por ronda. Los controles de procesos distintos se interpretan por separado.
- `decision.json` reconstruye las alertas y cruces persistentes a partir de `main.jsonl` y, cuando procede, `repeat.jsonl`. Se cotejan `alerts.json`, `again.json` y el alcance de los perfiles de `profiles/index.json`. Los perfiles instrumentados se conservan aparte del reloj ordinario.

Se usan fracciones exactas para las decisiones. El intervalo `q04` a `q13` toma los estadísticos de orden 4 y 13. Su cobertura puntual es del 97,873 % para pares independientes, continuos y con mediana común. Hacen falta 13 de 16 excesos para que el límite inferior supere un umbral. La potencia de ese contraste es 59,81 % con probabilidad individual 0,8 y 93,16 % con 0,9. Si el intervalo incluye 1, no se atribuye ventaja. Si alcanza 1,10, no se descarta una pérdida del 10 %. Revisar por separado la deriva, los empates, las discordancias por orden y las múltiples comparaciones.

Una mediana estrictamente superior a 1,10 obliga a repetir el grupo completo y perfilar. El exceso repetido para el mismo par y caso impide el PASS aunque el intervalo incluya 1. También se repite todo aumento de mediana de RSS y se incluyen juntas ambas escalas de RAM. Se debe explicar cualquier exceso persistente mediante capacidades, mapas, pila, código y controles.

## Controles negativos

El ensayo crea una copia temporal y la restaura entre 27 alteraciones. Recalcula el manifiesto tras cada cambio y vuelve a encadenar las muestras alteradas. Prueba identidad, datos, límites, semilla, resultados, número y orden de las observaciones, duración, llamadas, máximos, controles, aperturas, hijos del ejemplo, réplicas y tablas. Exige que cada alteración se rechace y que al final se acepte la copia restaurada.
