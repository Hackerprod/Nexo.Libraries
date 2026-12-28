# Nexo.Regex 0.1.0

Compila una expresión regular y reutilízala para buscar, contar, extraer grupos o sustituir texto UTF‑8. El motor de Thompson con prioridad de caminos está escrito en Nexo 0.9.0. Solo necesita la biblioteca estándar.

Desde un paquete como [el ejemplo](examples/consumer), declara la ruta relativa a `Nexo.Regex` en tu `nexo.toml`.

```toml
[dependencies]
regex = { path = "../.." }
```

## Buscar y extraer

Las posiciones son **bytes** y los extremos forman el intervalo semiabierto `[Start, End)`. Se pueden pasar directamente a `String.SliceBytes`. El grupo 0 abarca la coincidencia entera. El grupo 1 del ejemplo empieza en el byte 6, después de los dos bytes de `ñ` y de ` id=`.

```nexo
use regex;

fn Main() -> Result<(), regex.Error> {
    let re = regex.Compile("id=(?P<id>\\d+)")?;
    let s = "ñ id=42 id=7";
    Print(re.Count(s)?);
    let index = re.GroupIndex("id").Or(-1);
    match re.Captures(s)? {
        None => { Print("Sin coincidencias"); },
        Some(c) => {
            match c.Group(index) {
                Some(x) => { Print("{x.Start}..{x.End} {s.SliceBytes(x.Start, x.End).Or("")}"); },
                None => { Print("Sin grupo"); }
            }
        }
    }
    return Ok(());
}
```
```salida
2
6..8 42
```

`IsMatch` indica si hay algún camino válido. `FullMatch` exige que un camino cubra todo el texto y respeta esa restricción al decidir entre alternativas. Por ejemplo, con `a|aa` y el texto `aa`, `Find` devuelve `[0,1)` y `FullMatch` da `true`.

| Operación | Valor dentro de `Ok` |
|---|---|
| `Compile(pattern)`, `CompileWith(pattern, options)` | `Regex` inmutable |
| `Escape(text)` | `String` listo para usar como literal de patrón |
| `r.IsMatch(s)`, `r.FullMatch(s)` | `Bool` |
| `r.Find(s, from: 0)` | `Option<Span>` |
| `r.Captures(s, from: 0)` | `Option<Captures>` |
| `r.Count(s)` | `I64` sin guardar resultados |
| `r.FindAll(s, limit: -1)` | `List<Span>` en orden, sin solapes |
| `r.Replace(s, template)`, `r.ReplaceLiteral(s, text)`, `r.ReplaceWith(s, f)` | `String` con un parámetro opcional `limit` en las tres variantes |

`from` debe señalar una frontera de escalar entre cero y `s.ByteLen()`, inclusive. Las anclas y los bordes conservan el contexto del documento. `CaptureCount()` devuelve directamente un `I64` que excluye el grupo 0. `GroupIndex(name)` devuelve `Option<I64>`. `Captures.Group(i)` devuelve `None` si el grupo falta o no participó. Una participación vacía da `Some(Span(k, k))`. Las capturas solo guardan posiciones.

## Sustituir

`Replace` interpreta `$$` como dólar, `$0` como coincidencia completa y `$1` a `$32` como grupos. Se admiten referencias delimitadas como `${1}` y `${nombre}`. Una referencia a un grupo definido y ausente aporta vacío. Se consumen todos los dígitos de un índice, sin ceros iniciales salvo `0`. Un grupo inexistente y una plantilla incompleta se rechazan aunque el texto no tenga coincidencias.

`ReplaceLiteral` conserva todos los caracteres. `ReplaceWith` invoca una vez por coincidencia una función que recibe el documento y sus capturas por lectura. Su retorno se inserta literalmente. El cierre puede consultar un mapa, como en [el ejemplo completo](examples/consumer/main.n).

```nexo
use regex;

fn Main() -> Result<(), regex.Error> {
    let r = regex.Compile("(?P<key>[a-z]+)=(\\d+)")?;
    let s = "a=12 b=5";
    Print(r.Replace(s, "$2:${{key}}")?);
    Print(r.ReplaceLiteral(s, "$1", limit: 1)?);
    Print(r.ReplaceWith(s, fn(doc: view String, c: view regex.Captures) -> String {
        let x = c.Group(2).Or(regex.Span(0, 0));
        return doc.SliceBytes(x.Start, x.End).Or("");
    })?);
    return Ok(());
}
```
```salida
12:a 5:b
$1 b=5
12 5
```

En las operaciones globales `limit` vale `-1` para procesar todo, `0` para dejar el texto intacto o devolver una lista vacía y un entero positivo para seleccionar como máximo esa cantidad. Un valor menor que `-1` produce `BadLimit`. En las sustituciones se conserva el sufijo pendiente.

Después de un vacío se avanza un escalar entero. El vacío contiguo al final de la coincidencia anterior se suprime. Por eso `a*` sobre `ab` da `[0,1)` y `[2,2)`. Sustituir el patrón vacío por `-` en `ñ🙂` produce `-ñ-🙂-`.

## Dialecto

- Se elige el inicio más temprano y la primera alternativa viable en ese inicio. Se admiten `|`, concatenación, grupos `(...)`, `(?:...)` y `(?P<nombre>...)`. Cada nombre es único y sigue `[A-Za-z_][A-Za-z0-9_]*`, hasta 64 bytes.
- `*`, `+`, `?`, `{n}`, `{n,}` y `{n,m}` son codiciosos. Un `?` adicional los vuelve perezosos. Una captura repetida conserva su última participación. Una llave de apertura seguida de un dígito inicia una repetición. Las demás llaves sueltas son literales.
- `.` consume un escalar salvo LF. `^` y `$` delimitan el texto. Con `m` reconocen también los límites alrededor de LF. `\A` y `\z` son absolutos. `\b` y `\B` prueban el borde de palabra y su negación.
- `[abc]`, `[^abc]`, `[a-z]` y clases escapadas expresan uniones de escalares. Usa `\]` para un cierre literal. `-` es literal en los extremos o escapado. Dentro de una clase, las parejas sin escapar `&&`, `--`, `||` y `~~` dan `Unsupported` en el primer byte del operador. Una barra vertical simple en `[a|b]` es literal. También puedes escribir `[a\|\|b]`. `\d`, `\w` y `\s` son ASCII. `\s` incluye espacio, tabulador, LF, FF y CR. Sus mayúsculas son complementos. `\p{Alphabetic}` utiliza `std.text.IsLetter` y `\P{Alphabetic}` lo complementa.
- `\n \r \t \f \v \a`, puntuación ASCII escapada, `\xHH` y `\x{H…}` representan escalares. La variante entre llaves admite de una a seis cifras hexadecimales. `\xFF` equivale a `ÿ`. Se rechazan sustitutos UTF‑16 y valores mayores que U+10FFFF.
- `(?ims)` modifica lo que queda del grupo actual. `(?im-s:...)` aplica indicadores locales. `i` pliega solo letras ASCII, `m` habilita líneas y `s` permite LF al punto. Las comparaciones conservan la composición Unicode original.
- Las retroreferencias, aserciones de contexto arbitrario, grupos atómicos, operaciones de conjuntos, recursión y cuantificadores posesivos quedan fuera del dialecto. En literales Nexo, duplica las llaves y las barras inversas. `"\\d{{2,}}"` produce `\d{2,}`.

## Límites y errores

`DefaultOptions()` crea un `Options` con `IgnoreCase`, `Multiline` y `DotAll` desactivados. Se pueden reducir sus límites a enteros positivos. Cada llamada recibe un presupuesto nuevo. Un límite de seguridad produce `Err(regex.Error)` y descarta cualquier resultado parcial.

```nexo
use regex;

fn Main() -> Result<(), regex.Error> {
    var o = regex.DefaultOptions();
    o.MaxResults = 2;
    let r = regex.CompileWith(".", o)?;
    match r.FindAll("abc") {
        Ok(xs) => { Print(xs.Len()); },
        Err(e) => { Print(e.Code == regex.Code.ResultLimit); }
    }
    Print(r.Count("abc")?);
    return Ok(());
}
```
```salida
true
3
```

| Campo | Inicial y máximo | Código si se supera |
|---|---:|---|
| `MaxPatternBytes` | 65 536 | `PatternLimit` |
| `MaxTemplateBytes` | 65 536 | `TemplateLimit` |
| `MaxNesting` | 128 | `NestingLimit` |
| `MaxCaptures` | 32 | `CaptureLimit` |
| `MaxRepeat` | 1 000 | `RepeatLimit` |
| `MaxRanges` | 8 192 | `ClassLimit` |
| `MaxProgram` | 16 384 | `ProgramLimit` |
| `MaxInputBytes` | 67 108 864 | `InputLimit` |
| `MaxOutputBytes` | 67 108 864 | `OutputLimit` |
| `MaxWorkspaceBytes` | 33 554 432 | `WorkspaceLimit` |
| `MaxResults` | 1 000 000 | `ResultLimit` |
| `MaxWork` | 1 000 000 000 | `WorkLimit` |

`Error.Code` es estable. `Source` identifica `Pattern`, `Template`, `Text`, `Options` o `Execution`. `Offset` y `Limit` son opcionales. `Detail` contiene una explicación. Al compilar se distinguen `Syntax`, `BadEscape`, `BadRange`, `BadRepeat`, `BadGroup`, `DuplicateName` y `Unsupported`. La validación de argumentos distingue `BadOffset`, `BadLimit`, `BadOptions`, `BadTemplate` y `UnknownGroup`.

Para un programa fijo una búsqueda individual es lineal en los bytes del texto. Una operación global puede volver a examinar sufijos y llegar a coste cuadrático. `MaxWork` se comparte entre todas las búsquedas de una misma llamada. La memoria que reserve la función de reemplazo y el tiempo que esta consuma quedan bajo control del llamante.

## Reproducir las pruebas

Desde `Nexo.Regex/` con Nexo 0.9.0, revisión [b87b803](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador).

```sh
nexo check
nexo check --costs
nexo check --trust
nexo test
nexo test --doc
nexo fmt . --check
nexo check examples/consumer
nexo run examples/consumer
```

El [informe funcional](docs/validacion-funcional.md) describe la máquina, la [validación externa](tests/README.md), los [casos de LangArena](bench/README.md) y la evidencia regenerable. El [informe de rendimiento](docs/rendimiento.md) recoge tiempos, memoria, diferencias por operación y [datos brutos](bench/results/). Los comparadores solo se usan en desarrollo.
