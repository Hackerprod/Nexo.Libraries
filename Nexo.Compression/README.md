# Nexo.Compression 0.2.0

Lectura y escritura de DEFLATE raw, zlib y gzip en Nexo puro. El paquete incluye acceso a enteros binarios, CRC-32 y Adler-32. Solo se necesitan Nexo y su biblioteca estándar. Usa [Nexo 0.9.0, revisión bc58b9b](https://github.com/Hackerprod/Nexo/tree/bc58b9b20bae1bdea09893579591d61b54f5f867/compilador). Comprueba con `nexo version --verbose` que la revisión sea `bc58b9b20bae1bdea09893579591d61b54f5f867`. Hay compiladores 0.9.0 anteriores que carecen de `List.TryReserve`.

## Primer flujo

Añade una dependencia local a `nexo.toml`, con la ruta desde tu proyecto.

```toml
[dependencies]
compression = { path = "../Nexo.Compression" }
```

```nexo
use compression;

fn Main() -> Result<(), compression.Error> {
    let data: Bytes = [0, 0, 255, 0, 128, 127];
    let format = compression.Format.Zlib;
    var limits = compression.DefaultLimits();
    let stream = compression.Encode(format, data, compression.Strategy.Fast, limits)?;
    limits.MaxOutput = 6;
    let rows = compression.Decode(format, stream, limits)?;
    AssertEq(rows, data);
    Print(rows);
    return Ok(());
}
```
```salida
[0, 0, 255, 0, 128, 127]
```

`Encode` genera siempre un final, incluso si la entrada está vacía. `Decode` exige el archivo completo y solo entrega los bytes después de validarlo. Ambas funciones devuelven `Result<Bytes, Error>`. Un `Bytes` propio contiene una lista de `U8`. Los tamaños y desplazamientos son `I64`.

| Formato | Qué acepta el lector | Qué escribe el codificador |
|---|---|---|
| `Format.Raw` | Bloques almacenados, fijos y dinámicos mezclados, incluso sin alineación entre bloques comprimidos | DEFLATE sin cabecera ni suma |
| `Format.Zlib` | CM=8, ventana de 256 a 32768 bytes, FCHECK y Adler-32 válidos | Cabecera `78 01`, ventana de 32 KiB y Adler-32 |
| `Format.Gzip` | Uno o varios miembros consecutivos. Comprueba FHCRC si existe, CRC-32 e ISIZE por miembro | Un miembro con cabecera `1f 8b 08 00 00 00 00 00 00 ff`, sin metadatos |

El formato se decide antes de llamar. Raw carece de integridad y una alteración de bits puede seguir siendo un flujo válido. Las sumas detectan corrupción accidental. Para comprobar autenticidad hace falta un mecanismo independiente. En zlib, FDICT da `DictionaryRequired` y el identificador de cuatro bytes. Se descartan los metadatos gzip. El lector admite declarar hasta 32 distancias, rechaza los símbolos reservados al aparecer y, por compatibilidad, acepta el código 284 con extras 31 como longitud 258. El escritor usa 285 para 258.

## Preparación con reserva recuperable

Elige `TryNewDecoder(format, mode, limits)` o `TryNewEncoder(format, strategy, limits)` si necesitas recuperar el control al preparar el estado. Devuelven `Result<Decoder, InitError>` y `Result<Encoder, InitError>` y cumplen `no_io, no_block, no_suspend`. La validación precede a cualquier reserva.

- `InitError.InvalidArgument` indica que al menos un límite es negativo. Cero es válido.
- `InitError.ReserveFailed` indica que el asignador rechazó una petición. El constructor libera las listas anteriores y devuelve el error de inmediato. Puedes liberar recursos del cliente y volver a intentarlo. La estrategia nunca se cambia automáticamente.

El estado devuelto en éxito es el mismo que en la API clásica. Este ejemplo distingue un fallo de preparación de un error de flujo y utiliza un arreglo de longitud fija para el destino.

```nexo
use compression;
use compression.{Format, Mode, InitError, Status};

@derive(Format)
enum Problem {
    Init(InitError),
    Stream(compression.Error)
}

fn Main() -> Result<(), Problem> {
    let src: Array<U8, length: 9> = [120, 1, 115, 4, 0, 0, 66, 0, 66];
    var dst: Array<U8, length: 2> = [0, 0];
    var reader = compression.TryNewDecoder(Format.Zlib, Mode.First, compression.DefaultLimits()).MapErr(fn(e: move InitError) -> Problem {
        return Problem.Init(e);
    })?;
    let step = (edit reader.Feed(src, edit dst)).MapErr(fn(e: move compression.Error) -> Problem {
        return Problem.Stream(move e);
    })?;
    AssertEq(step, compression.Step(9, 1, Status.End));
    Print(dst[0]);
    return Ok(());
}
```
```salida
65
```

La recuperación cubre el rechazo síncrono de las reservas internas del constructor. Quedan fuera el arranque, la pila, los búferes del cliente, las copias posteriores del estado y la memoria concedida que el sistema no pueda respaldar más tarde. Para transferir el estado usa `move`. Los errores de `Feed` y `Finish` conservan su tipo `Error`, las 24 variantes de `Kind` y los cursores de entrada.

**Migración desde 0.1.0.** Puedes seguir usando `NewDecoder`, `NewEncoder`, `Encode` y `Decode` sin cambiar las llamadas. Conservan la política clásica de reserva, que puede detener el proceso si falta memoria. Si tu dependencia fija una versión exacta, actualízala a `0.2.0`. En cada consumidor ejecuta `nexo lock`, `nexo lock --check` y `nexo build --no-hot`. Guarda el nuevo `nexo.lock`.

## Consumo incremental

`NewDecoder(format, mode, limits)` y `NewEncoder(format, strategy, limits)` devuelven un estado dentro de un `Result`. Ambos ofrecen `edit state.Feed(src, edit dst)` y `edit state.Finish(edit dst)`. Usan una vista de lectura y una de escritura, sin conservarlas después de la llamada. Pasa siempre un destino de longitud positiva.

1. Procesa `dst[0..<step.Written]` en cada éxito, incluido `End`. Avanza la entrada en `step.Consumed`. Los contadores son por llamada.
2. Con `Status.NeedInput` se ha consumido todo el fragmento. Un fragmento vacío es válido y deja abierta la entrada. Con `Status.NeedOutput` se ha llenado el destino. Vuelve a presentar el sufijo desde `Consumed`, incluso si está vacío.
3. Al agotar la fuente y sus sufijos llama a `Finish`. Si devuelve `NeedOutput`, procesa esos bytes y repite `Finish`. Durante este drenaje `Feed` da `InvalidState`. Un fin incompleto da `Truncated`.
4. Con `Status.End` se ha validado el resultado. En `Mode.First` termina exactamente al final de un flujo o del primer miembro. En `Mode.Whole` el final se confirma al declarar EOF. Raw y zlib rechazan el sobrante. Gzip verifica todos los miembros y rechaza incluso relleno cero tras el último.

Un error de flujo o `End` cierra el estado. Cualquier nueva llamada devuelve `InvalidState`. En un estado activo, un destino vacío devuelve `InvalidArgument` sin avanzar y admite reintento. Descarta el destino de una llamada fallida. Los bytes entregados antes de un error posterior siguen siendo provisionales. El [ejemplo de archivos](examples/consumer/README.md) conserva la salida en un temporal hasta verificar el último miembro.

```nexo
use compression;

fn Main() -> Result<(), compression.Error> {
    let src: Bytes = [120, 1, 115, 4, 0, 0, 66, 0, 66, 31, 139];
    var limits = compression.DefaultLimits();
    limits.MaxInput = 9;
    limits.MaxOutput = 1;
    var reader = compression.NewDecoder(compression.Format.Zlib, compression.Mode.First, limits)?;
    var dst: Bytes = [0];
    var at = 0;
    var done = false;
    while not done {
        let step = edit reader.Feed(src[at..<Len(src)], edit dst)?;
        at += step.Consumed;
        if step.Written == 1 { AssertEq(dst[0], U8(65)); }
        AssertEq(step.Status == compression.Status.NeedInput, false);
        done = step.Status == compression.Status.End;
    }
    Print(src[at..<Len(src)]);
    return Ok(());
}
```
```salida
[31, 139]
```

En PNG, un único lector zlib recibe los datos de todos los IDAT consecutivos, incluso vacíos. El consumidor valida el tipo, el tamaño y el CRC de cada fragmento completo y exige la cantidad exacta de filas filtradas. El [caso de dos filas](tests/idat.n) distingue un CRC de fragmento incorrecto de un Adler-32 zlib incorrecto. Usa `First` para contabilizar posibles bytes sobrantes en el último IDAT sin reiniciar el códec.

## Estrategias y presupuestos

`Strategy.Store` solo emite bloques almacenados. `Strategy.Fast` busca hasta 16 candidatos LZ77 por posición y compara como máximo 258 bytes de cada uno. Elige por coste en bits entre Huffman fijo y almacenamiento directo. En empate usa el bloque almacenado. Los cortes son cada 32768 bytes de entrada y se conserva el historial. Un bloque lleno espera el byte siguiente o el fin. La partición del llamante no determina la codificación. No se ofrece vaciado intermedio ni escritura dinámica. El análisis de un bloque completo se hace en una llamada, incluso si el fragmento que la provoca tiene un solo byte. Los límites de memoria no garantizan una latencia máxima por llamada.

`EncodedBound(format, n)` devuelve `Result<I64, Error>`. La cota es `n + 6 * max(1, ceil(n/32768))` más 0, 6 o 18 bytes según el formato. Se rechazan negativos y desbordamientos. Los límites se aplican al tamaño real y hace falta espacio también para la envoltura.

| Campo de `DefaultLimits()` | Valor inclusivo | Alcance |
|---|---:|---|
| `MaxInput` | 64 MiB | Entrada consumida. El sufijo en `First` queda fuera |
| `MaxOutput` | 256 MiB | Salida total. Al leer se valida una pareja completa antes de copiarla |
| `MaxBlocks` | 65536 | Todos los bloques, incluidos los vacíos |
| `MaxMembers` | 1024 | Total de miembros gzip |
| `MaxHeader` | 128 KiB | Por miembro gzip, con ID1, opciones, terminadores y FHCRC |

Los límites se copian al crear el estado. Ninguno puede ser negativo. Cero permite cero unidades del recurso. Al escribir, la salida se carga por cabecera, cola de bloque y tráiler al generarlos. Al leer, si no hay más bytes físicos, manda el final del flujo o `Truncated`. Ante un byte adicional de cabecera se verifica primero la entrada, después el miembro y luego el tamaño de cabecera.

`Error.Kind` es un `Kind` comparable. `Byte` y `Bit` indican el cursor de entrada desde cero tras el campo decisivo. `Truncated` señala el primer byte ausente y `TrailingData` el primer sobrante. Los límites señalan la posición de detección. `Member` vale cero en raw, zlib y errores de uso. Gzip numera los miembros desde uno. Tras un miembro correcto, `1f` aislado es `Truncated`, `1f 00` es sobrante del miembro terminado y `1f 8b 09` es `InvalidHeader` del nuevo. `DictionaryId` es `Some(id)` solo en `DictionaryRequired`.

### Memoria interna

| Estado | Capacidad lógica de listas en bytes | Desglose |
|---|---:|---|
| Lector | 44110 | Anillo de 32768, 318 longitudes y 1378 entradas de 8 bytes para tres tablas |
| Escritor Fast | 753670 | 65536 para historial y bloque, 32768 tokens de 4 bytes, dos tablas de 32768 índices de 8 bytes en una misma lista y cola de 32774 |
| Escritor Store | 65542 | Bloque de 32768 y cola de 32774 |

En los ejecutables comprobados, la capacidad de cada lista coincidió con su longitud y se mantuvo durante todo el flujo. Nexo permite reservar de más. Los estados en línea, incluidos los descriptores, ocuparon 504 bytes para el lector y 248 para ambos escritores. El [control por posición](tests/init/README.md) comprueba el rechazo y la liberación de cada lista. `Feed` y `Finish` cumplen `no_alloc, no_io, no_block, no_suspend`. La construcción de árboles usa además dos arreglos locales de 16 enteros de 8 bytes. Los valores escalares, constantes compartidas, pila del programa y búferes del llamante se contabilizan por separado. Las operaciones completas añaden un destino de 8192 bytes y la lista de resultado, cuya capacidad puede exceder la longitud. Un límite lógico no garantiza memoria física disponible.

## Binarios y sumas

El módulo `compression.binary` ofrece `ReadLittleU16`, `ReadBigU16`, `ReadLittleU32`, `ReadBigU32` y sus cuatro equivalentes `Write`. Se admiten desplazamientos desalineados. Las lecturas y escrituras fuera de rango dan `OutOfRange` en el desplazamiento solicitado y el destino queda intacto. `Crc32(input, previous)` y `Adler32(input, previous)` aceptan la suma del prefijo como semilla, con valores iniciales 0 y 1.

```nexo
use compression;
use compression.binary;

fn Main() -> Result<(), compression.Error> {
    var dest: Bytes = [0, 0, 0, 0, 0];
    let src = "123456789".ToBytes();
    let crc = compression.Crc32(src[4..<9], compression.Crc32(src[0..<4]));
    binary.WriteBigU32(edit dest, 1, crc)?;
    AssertEq(binary.ReadBigU32(dest, 1)?, U32(3421780262));
    Print(dest);
    return Ok(());
}
```
```salida
[0, 203, 244, 57, 38]
```

La [guía de pruebas](tests/README.md) reúne comandos, controles externos y diferencias conocidas. La [propuesta](docs/propuesta.md) detalla fuentes, criterios y alcance.

## Coste de los constructores en 0.2.0

El [banco zlib de 27 configuraciones](bench/init/README.md) compara la base, la API clásica de 0.2.0 y la recuperable. En creación y liberación del estado, las medianas de la ruta recuperable fueron 1,14 µs para el lector, 1,09 µs para Store y 11,08 µs para Fast. Cinco comparaciones de flujos superaron el umbral del 10 % en la primera serie. Ninguna lo superó en el mismo par y caso al repetir. La dispersión fue considerable. Consulta las [muestras](bench/init/results/samples.tsv) y los [cocientes por ronda](bench/init/results/ratios.tsv). Para auditarlos ejecuta `python3 -B bench/init/verify.py`.

## Banco histórico de 0.1.0

En el [banco reproducible](bench/README.md), Fast obtuvo estos resultados de escritura raw en memoria completa sobre una CPU lógica AMD EPYC 9V74. El rendimiento usa bytes de entrada. El RSS es el máximo del proceso, incluidos los datos residentes. La tabla muestra medianas de siete rondas tras dos calentamientos.

| Entrada | Bytes originales | Bytes Fast | MiB/s | RSS en KiB |
|---|---:|---:|---:|---:|
| Z, ceros | 1.048.576 | 6.708 | 213,5 | 2.600 |
| R, ruido reproducible | 1.048.576 | 1.048.736 | 27,2 | 3.608 |
| L, registros | 1.081.344 | 329.048 | 37,2 | 2.968 |
| P, filas de imagen | 1.049.600 | 11.897 | 192,0 | 2.604 |

En R, Fast buscó parejas y terminó almacenando los 32 bloques. Store entregó los mismos bytes en menos tiempo. En las cuatro entradas hubo opciones externas que mejoraron tanto el tiempo como el tamaño frente a Fast. Los [resultados completos](bench/results/README.md) incluyen las lecturas, los formatos con envoltura, el destino preasignado, los flujos, las medidas de memoria y los comparadores. Para comprobar esas cifras usa [la extracción por SHA](bench/README.md#auditar-sin-compilar) con el código y los bloqueos de 0.1.0.
