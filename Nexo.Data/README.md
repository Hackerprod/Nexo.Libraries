# Nexo.Data 0.1.0

**Candidato de migración en revisión.** La [comparación de implementación](docs/comparacion-implementacion.md) descarta integrar `703e05f` por el aumento del tiempo de C1 con 6,4 millones de filas. La aplicación mixta también superó la meta de tiempo de consultas con un trabajador.

Lee CSV desde fragmentos binarios, convierte con un esquema explícito y entrega bloques de columnas propios. Puedes filtrar al leer, volver a consultar un bloque, agrupar ventas por producto y ordenar todos los resultados o solo los primeros `k`. El producto está escrito en Nexo puro y solo usa su biblioteca estándar.

Usa Nexo 0.9.0 en [07ac8865](https://github.com/Hackerprod/Nexo/tree/07ac8865adada732f82f264d90a5fce9d33709a0/compilador). Comprueba la revisión con `nexo version --json`. Si ya usabas el paquete, consulta la [guía de migración](docs/migracion.md) antes de renovar el bloqueo de dependencias. En el `nexo.toml` de un proyecto hermano agrega la dependencia local y fija la versión con `nexo lock`.

```toml
[dependencies]
data = { path = "../Nexo.Data", version = "0.1.0" }
```

## Leer una venta

Cada lector corresponde a un archivo. `Feed` recibe una vista y devuelve el número de bytes consumidos y, como máximo, un bloque. Si queda entrada, vuelve a enviar el sufijo. Un fragmento vacío es inocuo. Solo `Finish` indica el final y permite aceptar un registro sin salto de línea.

```nexo
use data;

fn Main() -> Result<(), data.Error> {
    let schema = [data.Field("producto", data.Kind.Text, false), data.Field("precio", data.Kind.Int, false)];
    var reader = data.NewCsv(schema, ["precio", "producto"], [], data.DefaultOptions(), data.DefaultLimits())?;
    for part in ["producto,precio\r", "\n\"Té, negro\",250"] {
        let bytes = part.ToBytes();
        var at = 0;
        while at < bytes.Len() {
            let step = edit reader.Feed(bytes[at..<bytes.Len()])?;
            at += step.Consumed;
            match step.Block {
                Some(block) => { Print(block.Len()); },
                None => {}
            }
        }
    }
    match edit reader.Finish()? {
        Some(block) => {
            let price = block.Int(0, 0)?;
            let name = block.Text(0, 1)?;
            Print("{name.Or("")} cuesta {price.Or(0)} céntimos");
        },
        None => {}
    }
    return Ok(());
}
```
```salida
Té, negro cuesta 250 céntimos
```

El [consumidor completo](examples/consumer/main.n) selecciona pagos, acumula céntimos, ordena por suma y emite CSV. Muestra cómo procesar tanto los bloques de `Feed` como el último de `Finish`. Ejecútalo desde esta carpeta.

```sh
nexo run examples/consumer
nexo run examples/consumer ventas.csv
printf 'product,amount,state,note\ncafé,250,paid,"dos\nlíneas"\n' | nexo run examples/consumer -
```

Para leer desde disco usa `fs.OpenRead(path)?` y un único `var part: Bytes = []`. Llama a `edit file.Read(edit part, most: 65536)?` hasta que devuelva cero. Con entrada estándar usa `console.ReadBytes(edit part, most: 65536)?`. Agota cada fragmento, aunque sea corto, antes de reutilizar el búfer. Un error de E/S se propaga enseguida. Al salir del ámbito el archivo se cierra, también si se detiene el procesamiento.

El [consumidor de ventas](examples/consumer/main.n) conserva el informe completo antes de escribirlo. `MaxOutputBytes` limita cada llamada a `EncodeCsv`. Si agregas resultados de varias llamadas, controla el total en la aplicación. La escritura en consola y el vaciado del búfer pueden fallar por separado. Comprueba los resultados de `console.WriteBytes` y `console.Flush`.

## Cómo elegir una operación

| Objetivo | Llamadas | Datos que conserva |
|---|---|---|
| Leer y filtrar | `NewCsv(fields, projection, predicates, options, limits)`, `Feed`, `Finish` | Plan, bloque en curso y residuo del registro partido. El bloque entregado pertenece al consumidor. |
| Consultar una columna | `Fields()`, `Len()`, `Index(name)`, `Int`, `Real`, `Flag`, `Text`, `TextBytes` | Los índices empiezan en cero. Guarda el índice de columna fuera del bucle. `TextBytes` presta la vista al bloque y `Text` entrega un texto propio. |
| Volver a consultar un bloque | `batch.Select(projection, predicates, limits)` | Un nuevo bloque con los campos y las filas seleccionados en orden. |
| Agrupar varios bloques | `NewGroups(fields, keys, measure, limits)`, `Add(batch)`, `Finish()` | Un estado por combinación de claves, en orden de primera aparición. La medida es I64. |
| Ordenar | `NewSort(fields, order, take, limits)`, `Add(move batch)`, `Seal()`, `Next()` | Con `None` conserva valores activos y una permutación. Con `Some(k)` conserva hasta `k` candidatos con texto propio. `Some(0)` valida los esquemas. |
| Serializar | `EncodeCsv(batch, options, includeHeader, limits)` | Los bytes de un bloque. Para varios bloques puedes conservar un escritor de `fs.OpenWrite`, llamar a `edit writer.Write` por bloque y comprobar `move writer.Finish()` al terminar. |

Las listas de proyección y filtros vacías seleccionan todas las columnas y filas. Una proyección conserva el orden solicitado. Los filtros se combinan con conjunción. `Predicate("state", Op.Eq, Value.Text("paid"))` exige texto. Para nulos usa `Op.IsNull` o `Op.IsNotNull` con `Value.Null`. Toda comparación ordinaria con nulo da falso, incluido `Ne`. Se validan todas las celdas, incluso las omitidas y las descartadas por el filtro.

`reader.Fields()` da el esquema proyectado antes de leer. Los operadores aceptan únicamente ese mismo esquema, incluidos orden y nulidad. Las claves de grupo pueden ser enteras, booleanas o texto. Las nulas también forman grupo. Las columnas añadidas son `count`, `valid_count`, `sum`, `min` y `max`. Si faltan todas las medidas, las tres últimas son nulas. Sin claves hay un grupo global incluso sin datos. La suma se comprueba paso a paso. Un desbordamiento detiene la operación.

Usa entre una y ocho claves `SortKey(Name, Descending, NullsFirst)`. El orden de los nulos es independiente de la dirección. Se compara el texto por bytes UTF-8, `false` precede a `true` y los dos ceros reales son iguales. Desempata la posición global de entrada. A partir de `Seal`, pide `Next` hasta `None`, repetible al agotarse.

## Dialecto, límites y errores

- El esquema es obligatorio. Nombres únicos, sensibles a mayúsculas y sin normalizar. Por defecto la cabecera es obligatoria y coincide en orden. Se permite una sola marca BOM inicial. `Options` permite cambiar `Header`, `AllowBom`, `NullToken` y el byte `Separator` entre coma, punto y coma, tabulador y barra vertical.
- UTF-8 estricto. Terminadores LF o CRLF. Se conservan los saltos dentro de comillas y una comilla se duplica para escaparla. El escritor usa LF y cita tras formatear cuando hay riesgo de confusión, incluido el token nulo o un BOM literal. Para reales usa 17 cifras significativas.
- El token nulo es opcional y solo se reconoce sin comillas. Con `Some("")`, un campo vacío sin citar es nulo y `""` representa texto vacío. Los nulos requieren `Nullable=true`. Los enteros se convierten a I64 sin pasar por F64. Los reales son finitos, con cifras obligatorias a ambos lados del punto. Los booleanos admiten `true` y `false`.
- `DefaultLimits()` fija los máximos. Se pueden reducir hasta uno. El lector cierra un bloque al completar 8.192 filas de entrada o 4 MiB de entrada, contando también las descartadas. La salida ordenada usa bytes lógicos. El [contrato de recursos](docs/propuesta.md#5-ejecución-errores-y-límites) detalla las cuotas de campo, registro, esquema, grupos y orden. Los límites lógicos y el RSS se miden por separado.
- Las funciones que pueden fallar devuelven `Result<…, data.Error>`. Cada error contiene `Code`, `Detail` y datos opcionales. `Offset` cuenta bytes desde cero. `Record`, `Line` y `Column` empiezan en uno. La cabecera cuenta como registro y cada LF avanza la línea. Un error mutante invalida el objeto. Las siguientes operaciones mutantes dan `InvalidState`. Los bloques ya entregados siguen siendo válidos.

## Verificación

```sh
nexo version --json
nexo check
nexo check --costs
nexo check --trust
nexo test
nexo test --doc
nexo fmt . --check
(cd examples/consumer && nexo lock --check)
(cd bench && nexo lock --check)
nexo check examples/consumer
nexo check bench
nexo run examples/consumer
python3 tests/sources.py
python3 tests/parallel_errors.py
python3 tests/differential.py --seed 6400000
python3 tests/resources.py
```

Python y los motores externos solo intervienen en las pruebas y el banco. Para inyectar errores de lectura, `tests/parallel_errors.py` requiere `strace` en Linux. Consulta el [banco de migración](docs/banco-migracion.md) antes de reproducir las medidas o validar las [muestras históricas](bench/results/). Las cargas, la metodología y los criterios de aceptación están en la [propuesta aprobada](docs/propuesta.md).

## Rendimiento y evidencia

La [comparación de compiladores](docs/comparacion-compiladores.md) mantiene las fuentes originales. El [estudio de alternativas](docs/alternativas-migracion.md) cambia una sola parte cada vez con el compilador nuevo. Las [decisiones de implementación](docs/decisiones-migracion.md) documentan las ganancias, pérdidas y límites observados.

### Referencia anterior

Con Data `142e0be` y Nexo `4badaa41`, en la [comparación sintética](docs/rendimiento.md) de 6.400.000 registros CSV, filtrar y agrupar por producto tardó 1,413 s de mediana con un trabajador y 0,785 s con cuatro. Ordenar los 6,4 millones de pares por importe e identificador y escribir la permutación completa tardó 5,002 s con un trabajador y alcanzó 344,71 MiB de RSS. Conservar solo los primeros 100 tardó 1,942 s. Los cinco motores produjeron los mismos resultados byte por byte.

El informe separa esos casos de la aplicación mixta de transacciones. Esta última mantiene sus índices y consultas y sustituye solo la carga CSV. Los [resultados completos](bench/results/summary.json) registran tiempo de operación, proceso, CPU, dispersión y memoria. Para verificar esas muestras con la revisión que las produjo, ejecuta `python3 -B migration/history.py` desde este directorio en el [entorno documentado](docs/banco-migracion.md#entorno-y-datos). Conserva las entradas originales en solo lectura.
