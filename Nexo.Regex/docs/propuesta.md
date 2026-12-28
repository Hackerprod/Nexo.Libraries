# Nexo.Regex · propuesta de diseño y validación

**Decisión propuesta para 0.1.0.** Compilar expresiones a un autómata no determinista de Thompson con prioridad de caminos y capturas al estilo Pike. Escribir el motor íntegramente en Nexo 0.9.0. Una expresión compilada se puede reutilizar en muchas búsquedas. Un mismo recorrido alimenta recuentos, rangos, capturas y reemplazos. El llamante decide qué resultado necesita y cuánto trabajo permite.

Este documento fija el contrato para la implementación y la revisión. Los números de LangArena proceden del oráculo de referencia. Los objetivos de coste y las pruebas de aceptación todavía deben medirse en la biblioteca.

## 1. Casos reales que deciden el alcance

La referencia es [kostya/LangArena, revisión 644f217](https://github.com/kostya/LangArena/tree/644f21748789036a9b8fd11322396fffa8b86d93). Sus [datos cortos](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/test.js#L129-L140) y [datos de medida](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/run.js#L129-L140) identifican dos casos. `Template::Parse` es un tercer ejercicio de análisis manual y queda fuera de estas dos pruebas.

| Prueba | Entrada | Bytes de entrada | Calentamiento + vueltas medidas | Resultado por vuelta | Control final |
|---|---:|---:|---:|---:|---:|
| `Etc::LogParser` corta | 10 líneas | 1 344 | 1 + 2 | 39 coincidencias | 117 |
| `Etc::LogParser` grande | 52 000 líneas | 7 152 839 | 2 + 10 | 203 286 coincidencias | 2 439 432 |
| `Template::Regex` corta | 12 filas | 1 500 | 1 + 2 | 37 reemplazos, 1 198 bytes finales | 1 554 169 905 |
| `Template::Regex` grande | 50 000 filas | 6 011 872 | 10 + 50 | 150 001 reemplazos, 4 199 375 bytes finales | 3 554 506 535 |

**Registros.** Reproducir [el generador de Python](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/python/main.py#L4116-L4199) con LF final, índices desde cero, misma precedencia de divisibilidad por 3, 5 y 7, misma escritura decimal y hexadecimal. Ejecutar por separado las [trece expresiones de Go](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/golang/log_parser.go#L50-L68) sobre el texto completo. Las expresiones se muestran como texto recibido por el motor. En la primera importan los espacios de ambos extremos.

```text
errors          « [5][0-9]{2} | [4][0-9]{2} »
bots            (?i)bot|crawler|scanner|spider|indexing|crawl|robot|spider
suspicious      (?i)etc/passwd|wp-admin|\.\./
ips             \d+\.\d+\.\d+\.35
api_calls       /api/[^ " ]+
post_requests   POST [^ ]* HTTP
auth_attempts   (?i)/login|/signin
methods         (?i)get|post|put
emails          [a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}
passwords       password=[^&\s"]+
tokens          token=[^&\s"]+|api[_-]?key=[^&\s"]+
sessions        session[_-]?id=[^&\s"]+
peak_hours      \[\d+/\w+/\d+:1[3-7]:\d+:\d+ [+\-]\d+\]
```

Los signos `« »` delimitan la primera expresión y se quitan antes de compilar. Conservar la alternativa repetida de `bots`. En ese orden, exigir igualdad de cada componente del recuento por vuelta.

```text
corta   [6, 5, 1, 0, 2, 3, 4, 8, 4, 4, 1, 1, 0]
grande  [33089, 26000, 11885, 204, 12876, 13000, 17334, 39000, 17334, 17334, 6933, 3962, 4335]
```

**Plantilla.** Replicar [la generación, el mapa y la operación](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/python/main.py#L4201-L4297). Compilar `{{(.*?)}}` una vez. Para cada coincidencia tomar el grupo 1, aplicar `Trim()`, consultar `Map<String, String>.Get` y sustituir por el valor literal o `""` si falta. Conservar literalmente las llaves simples de comentarios, balances y texto. La suma de control es la suma de las longitudes renderizadas más [DJB2 del último resultado](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/golang/helper.go#L86-L92), todo módulo 2³². DJB2 empieza en 5381 y por cada byte hace `h = 33*h + byte`. El documento es ASCII. Los valores de DJB2 son 1 554 166 311 y 3 302 544 035 respectivamente.

**Reproducción.** He ejecutado en CPython 3.12.14 los extractos anteriores de `python/main.py` con las dos configuraciones, una vuelta por tamaño, y calculado el acumulado para vueltas idénticas. El ensayo de la entrega debe **ejecutar todas las vueltas**. El [controlador original](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/golang/benchmark.go#L161-L183) deja la preparación y el [calentamiento](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/golang/benchmark.go#L34-L49) fuera del cronómetro, pero conserva sus sumas. Verificar los bytes completos fuera de la medición. Estas huellas SHA-256 permiten localizar diferencias de generación antes de atribuirlas al motor.

| Flujo | Corta | Grande |
|---|---|---|
| Registro | `9131ae4bf74cf128ba2e1956ba1e425c6164c632f3078b006cef3113567d3a4e` | `138b682b88d3e6c68754da38dddbadfa2ec3817530fc13e1762dbc6e188b2e67` |
| Plantilla original | `2d931961483e99d1814040864d6d3bb4f09e30ed23a20843ead22288a417fcb0` | `b8c5d847fca3966e4489b949eebc53e5c72cf7ce349acd2c912d1b0aa6997d61` |
| Plantilla renderizada | `096baaec8c96c0902aab5eac0c1a83fcd7b233c633c30b90847cb267ece39e7e` | `c018229b55e96cb0923e17a502bf365c02d1e751dd4fc60f08466c000ffa0c89` |

Conservar la [licencia MIT de LangArena](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/LICENSE) junto con cualquier adaptación sustancial de su código y sus datos de prueba. Evitar publicar los corpus completos cuando puedan regenerarse localmente.

## 2. Decisiones respaldadas por otras implementaciones

| Fuente consultada | Qué conviene adoptar y por qué | Riesgo y comprobación en Nexo |
|---|---|---|
| [RE2, objetivos de diseño](https://github.com/google/re2/blob/main/README.md), [sintaxis](https://github.com/google/re2/wiki/Syntax) y [NFA](https://github.com/google/re2/blob/main/re2/nfa.cc) | Estados priorizados, presupuesto y exclusión de retroreferencias y aserciones de contexto arbitrario. Un patrón fijo permite una búsqueda individual lineal en el texto sin retroceso exponencial. | El tamaño del patrón compilado importa. Acotar expansión y probar `(a+)+b` en entradas sin `b`, además de repeticiones grandes anidadas. |
| [Rust regex](https://docs.rs/regex/latest/regex/) y [PikeVM de regex-automata](https://docs.rs/regex-automata/latest/regex_automata/nfa/thompson/pikevm/struct.PikeVM.html) | Separar detección, rango y capturas para omitir trabajo. Reutilizar memoria de ejecución dentro de una operación. Expresar índices en bytes UTF-8. | La iteración completa puede ser cuadrática. Medir `.*[^A-Z]\|[A-Z]` sobre `A` repetida y agotar un presupuesto común. Contrastar iteraciones vacías junto a emoji. |
| [Go regexp](https://pkg.go.dev/regexp), [regexp/syntax](https://pkg.go.dev/regexp/syntax), [compilador](https://github.com/golang/go/blob/master/src/regexp/syntax/compile.go#L252-L259) | Elegir primero la posición más temprana y después la primera alternativa viable. Suprimir el vacío adyacente y separar reemplazo literal. Preservar prioridad al repetir expresiones anulables. | Los empates afectan a las capturas. Comparar `(a?)*`, `(a?)*?`, `a\|aa` y `(a(b)?)+` contra RE2. El puerto Go de LangArena usa `coregex`, por lo que sus resultados de tiempo no representan a `regexp`. |
| [PCRE2, controles de compilación y búsqueda](https://pcre.org/current/doc/html/pcre2api.html) | Distinguir límites de fuente, programa, profundidad y trabajo. Informar dónde y por qué se interrumpió la operación. | Los límites de PCRE2 dependen del modo de ejecución. Probar cada límite propio justo debajo, en el valor y justo encima. Medir JIT aparte. |
| [Python re](https://docs.python.org/3/library/re.html) | Diferenciar `search` de `fullmatch`. Admitir grupos opcionales y una función de reemplazo para generar texto según la captura. | Sus reglas de vacíos, `$` y clases Unicode difieren. Restringir el oráculo a contratos idénticos o fijar manualmente esos casos. |
| [ECMAScript, avance](https://tc39.es/ecma262/multipage/text-processing.html#sec-advancestringindex) y [sustitución](https://tc39.es/ecma262/multipage/text-processing.html#sec-getsubstitution), [MDN](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String/replace) | Avanzar por escalar tras un vacío. Separar el texto de una función de las referencias de plantilla. | Los índices de JavaScript son unidades UTF-16. Comprobar rangos UTF-8 y que un resultado literal `$1` no se vuelva a interpretar. |
| [Russ Cox, máquina virtual](https://swtch.com/~rsc/regexp/regexp2.html) y [UTS #18 rev. 25](https://www.unicode.org/reports/tr18/tr18-25.html) | Deducir la prioridad de la cola y las condiciones de aceptación. Documentar por separado escalares, clases, grafemas y equivalencia canónica. | Una aceptación provisional puede perder frente a un hilo anterior. Probar `ab\|a` sobre `ab` y `ac`. No declarar conformidad Unicode completa. |
| [rebar, modelos de medida](https://github.com/BurntSushi/rebar/blob/master/MODELS.md) | Separar compilación, recuento, rangos y capturas. Cada operación responde a una pregunta de rendimiento distinta. | Verificar el mismo resultado observable en cada motor antes de comparar tiempos. |

## 3. Integración y API pública

Todo lo distribuido vive en `Nexo.Regex/`. El manifiesto `Nexo.Regex/nexo.toml` contiene `[package]`, `name = "regex"`, `version = "0.1.0"` y `root = "regex.n"`. Sin dependencias externas de ejecución, FFI, expresiones delegadas al sistema, generadores obligatorios ni cambios en otras bibliotecas. La raíz publica la API y declara `mod engine;` para cargar el módulo privado `engine.n` situado junto a `regex.n`. Los submódulos de `engine.n` se ubican en `engine/`, según la [guía de módulos](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/GUIA.md#L2373-L2377) y [`load_children`](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/src/check.rs#L812-L838).

| Archivo o directorio relativo a `Nexo.Regex/` | Responsabilidad |
|---|---|
| `regex.n` | Raíz del paquete. Declara `mod engine;` sin `pub` y ofrece los tipos y funciones del consumidor. |
| `engine.n` | Coordina el motor. Aquí `mod parser;` resuelve `engine/parser.n`. Aplicar la misma regla a los demás submódulos. |
| `engine/` | Submódulos del motor y pruebas `Test…` junto a las funciones que comprueban. |
| `examples/consumer/` | Paquete de ejemplo con `nexo.toml` y `main.n` propios. Declara `regex = { path = "../.." }` en `[dependencies]`. |
| `tests/`, `bench/` y `docs/` | Datos y contrastes externos, medidas y documentación respectivamente. `bench/main.n` importa el paquete mediante `use regex;`. |

Verifiqué esta estructura con un paquete mínimo temporal en 0.9.0. Pasaron `nexo check`, `nexo test` con una prueba en `engine/parser.n`, `nexo fmt . --check`, el consumidor local y el binario de `bench/main.n`. Un acceso externo a `regex.engine` dio `NX-E1308`, lo que confirma que el motor queda privado.

La [guía de Nexo fijada](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/GUIA.md) y [`std/prelude.n`](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/std/prelude.n#L217-L306) orientan las firmas. Usar nombres públicos ingleses en PascalCase, comentarios en español y parámetros `view` para patrón, texto y expresión. Mantener los campos del programa privados. Declarar `with no_io, no_block, no_suspend` donde lo confirme el compilador. Añadir `no_alloc` únicamente tras verificarlo con `nexo check --costs`.

**Superficie propuesta.** En la tabla, `R<T>` abrevia `Result<T, regex.Error>` solo para la lectura del diseño. `r` es un `regex.Regex` inmutable, `s` es `String`. Las posiciones, contadores y límites son `I64`.

| Operación | Devuelve | Contrato |
|---|---|---|
| `regex.Compile(pattern)`, `regex.CompileWith(pattern, options)`, `regex.DefaultOptions()` | `R<Regex>` para compilar, `Options` para los valores iniciales | Opciones de indicadores y límites verificadas al compilar. Los límites se aplican de nuevo en cada operación. |
| `regex.Escape(text)` | `R<String>` | Cita como literal de patrón, incluso llaves y barras. Respeta el límite de bytes de patrón predeterminado. |
| `r.IsMatch(s)`, `r.FullMatch(s)` | `R<Bool>` | Existe alguna coincidencia, o hay una que abarca todo el texto, respectivamente. Evitar registrar grupos. |
| `r.Find(s, from = 0)` | `R<Option<Span>>` | Primera coincidencia a partir de un byte válido. Conservar el contexto original para anclas y bordes. |
| `r.Count(s)`, `r.FindAll(s, limit = -1)` | `R<I64>`, `R<List<Span>>` | Contar sin materializar, o devolver como máximo `limit` rangos. |
| `r.Captures(s, from = 0)`, `r.CaptureCount()`, `r.GroupIndex(name)` | `R<Option<Captures>>`, `I64`, `Option<I64>` | `CaptureCount` excluye el grupo 0. Resolver nombres una sola vez cuando se reutilicen. |
| `c.Group(i)` | `Option<Span>` | Grupo 0 completo. Un índice desconocido o grupo ausente da `None`. Un grupo presente vacío da `Some([k,k))`. |
| `r.Replace(s, template, limit = -1)` | `R<String>` | Expandir una plantilla validada una vez por llamada. |
| `r.ReplaceLiteral(s, text, limit = -1)` | `R<String>` | Insertar exactamente los bytes de `text`, incluidos `$` y `\`. |
| `r.ReplaceWith(s, f, limit = -1)` | `R<String>` | Por coincidencia seleccionada invocar una vez `f(view String, view Captures) -> String`. Insertar su retorno literalmente. |

Un `Span` expone `Start` y `End` en bytes, intervalo semiabierto `[Start, End)` válido para `s.SliceBytes(Start, End)`. Las capturas contienen posiciones y pueden sobrevivir a la búsqueda sin retener el documento. Mantener `Captures` opaco con el método anterior para permitir reutilización interna. Un usuario que necesite transformar capturas puede cerrar sobre su mapa, sin incrustar en el motor un lenguaje de plantillas particular.

En Nexo, el literal `"{{{{(.*?)}}}}"` produce el patrón `{{(.*?)}}` y `"\\d{{2,}}"` produce `\d{2,}`. He verificado ambos con `nexo run` y `nexo build --no-hot` en 0.9.0. También he comprobado en un programa de prueba la recepción de una función por `view F` con una captura por lectura de `Map<String, String>` y `table.Get(key.Trim()).Or("")`. Para los dos argumentos de `ReplaceWith`, la cota pública que se debe comprobar desde el consumidor es la siguiente.

```text
F: Call(view String, view Captures) -> String with {
    create(unrestricted), copy(unrestricted),
    call(no_io, no_block, no_suspend), drop(unrestricted)
}
```

**Límites de la API.** `limit = -1` procesa todo, `0` devuelve una lista vacía o el original, `1` permite sustituir solo la primera y los valores positivos cuentan coincidencias seleccionadas. Rechazar valores menores que `-1`. Validar siempre plantilla, argumentos y límites, incluso sin coincidencias. Si se alcanza el límite voluntario, conservar el sufijo íntegro en el reemplazo. Alcanzar un límite de seguridad antes de terminar devuelve un error explícito, nunca un resultado truncado. Un resultado vacío, `Ok(None)`, `Ok(false)` y `Err(...)` tienen significados distintos.

**Reutilización de la biblioteca estándar.** Para operaciones puramente literales siguen disponibles `String.Contains`, `IndexOf`, `Replace`, `Split` y `Trim`. No añadir envoltorios de esas funciones ni conversiones de texto generales. Usar `String.ByteLen`, `ByteAt`, `SliceBytes` y `edit out.Append(...)`, `List.Reserve`, `std.map`, `std.text` y `std.time.Ticks` donde corresponda. En esta revisión [`String.ScalarAt`](https://github.com/Hackerprod/Nexo/issues/8), [`IsBoundary`](https://github.com/Hackerprod/Nexo/issues/55) y [`FindByte`](https://github.com/Hackerprod/Nexo/issues/16) son privados. Una consulta externa devuelve `NX-E1402`. Mantener un lector UTF-8 privado mínimo sobre `ByteAt`, comprobando siempre el fin antes de leer. Evitar `Scalars()`, `ToBytes()` o `Graphemes()` del documento entero, y evitar cortar cada sufijo para buscar desde otra posición.

## 4. Dialecto definido

Se recibe un patrón sin delimitadores externos. La precedencia de menor a mayor es alternancia, concatenación, cuantificador y átomo. Una expresión, rama o grupo vacío es válido. La concatenación vacía tiene anchura cero. Los espacios se toman literalmente.

| Construcción | Semántica |
|---|---|
| Literal, `.` | Un escalar Unicode exacto. El punto admite cualquiera salvo LF, y con `s` admite también LF. El NUL incrustado es un escalar normal. |
| `[abc]`, `[^abc]`, `[a-z]` | Unión de escalares, rangos inclusivos y clases escapadas. `^` niega solo al comienzo. `-` es literal en los extremos o escapado. Exigir `\]` para el cierre literal. Rechazar clases vacías, rangos invertidos, extremos que sean clases y sintaxis de conjuntos no soportada. |
| `\d \w \s` y `\D \W \S` | ASCII explícito. Dígitos `[0-9]`, palabra `[A-Za-z0-9_]` y espacio `[ \t\n\f\r]`, igual que Go. Sus complementos abarcan el resto de escalares. Dentro de una clase también se admiten estas categorías. |
| `\p{Alphabetic}` y `\P{Alphabetic}` | Consultar [`std.text.IsLetter`](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/std/text.n#L89-L99) sobre el escalar y su complemento. `Alphabetic` es distinta de la categoría general `L`. Rechazar propiedades desconocidas. |
| `\n \r \t \f \v \a`, `\xHH`, `\x{H…}`, puntuación escapada | Escalares de control, dos cifras hexadecimales o de una a seis entre llaves. Rechazar sustitutos UTF-16 y códigos mayores que U+10FFFF. `\xFF` corresponde a U+00FF. Se puede escapar la puntuación ASCII, incluida `\\`. Otros escapes son error. |
| `^ $ \A \z \b \B` | Inicio y fin absolutos por defecto, incluso si hay un LF final. Con `m`, `^` también después de LF y `$` justo antes de LF. `\A` y `\z` siempre absolutos. `\b` exige cambio de pertenencia a `\w` y `\B` su negación. Fuera del texto se considera que no hay palabra. Rechazar estos escapes de aserción dentro de clases. |
| `(e)`, `(?:e)`, `(?P<name>e)` | Grupo con captura, grupo sin captura y captura nombrada. Numeración por apertura desde 1. Nombre único de 1 a 64 bytes con sintaxis `[A-Za-z_][A-Za-z0-9_]*`. |
| `e\|f` | Preferir `e` si puede completar el resto del patrón desde la misma posición inicial. |
| `* + ? {n} {n,} {n,m}` | Repetición codiciosa. Con un `?` adicional, perezosa. Dígitos decimales sin signo, `0 ≤ n ≤ m ≤ 1000` en la forma acotada. `{0}` da vacío y mantiene la numeración de los grupos. Rechazar cuantificadores sin átomo, consecutivos salvo el sufijo perezoso, o aplicados directamente a aserciones. |
| `(?ims)`, `(?i:...)`, `(?im-s:...)` | `i` pliega solo las letras ASCII, `m` habilita anclas de línea, `s` habilita LF para el punto. Aceptar subconjuntos de `i m s`, sin duplicados ni contradicciones. La forma sin dos puntos altera el resto del grupo actual, incluidas ramas posteriores. La forma delimitada restaura el estado al cerrar. |

**Llaves.** Fuera de clases, `{` seguida de un dígito inicia una repetición obligatoriamente bien formada. Las demás llaves son literales, también `}` suelta. Así se acepta el patrón literal de LangArena. Para escribir texto con ambigüedad, usar `\{`, `\}` o `regex.Escape`. `{,m}` no significa repetición. Rechazar `(?=...)`, `(?!...)`, búsquedas hacia atrás, retroreferencias como `\1`, grupos atómicos, cuantificadores posesivos, recursión, modificadores desconocidos y escapes de bytes sin frontera de escalar. Distinguir sintaxis inválida de extensiones reconocidas pero no disponibles.

**Unicode y líneas.** `String` ya garantiza UTF-8. Buscar y avanzar por valores escalares incluso con `i` desactivado. Una clase negativa se complementa después de resolver el plegado de sus letras ASCII. `(?i)[^a]` excluye tanto `a` como `A`. `(?i)ñ` solo acepta `ñ`. Sin normalización implícita, segmentación por grafemas ni reglas regionales. `é` y `e` seguida de U+0301 son diferentes. `👍🏽` tiene dos escalares y ocho bytes. En CRLF, CR participa como carácter ordinario y LF fija el límite. El motor trabaja sobre cadenas ya válidas. La conversión de bytes inválidos corresponde a `Bytes.ToText()`.

### Prioridad y avance global

1. Seleccionar el menor inicio y, entre sus caminos, el primero viable según orden de alternativas y codicia. `a|aa` sobre `aa` encuentra `[0,1)`. `FullMatch` debe aceptar `aa` con ese mismo patrón porque obliga al final dentro de la ejecución. Comprobar solo el rango de `Find` daría la respuesta equivocada.
2. Una captura repetida conserva la última participación del camino ganador. En `(a(b)?)+` sobre `aba` el grupo 1 es `[2,3)` y el 2 es `[1,2)`. En `(a?)*` sobre vacío el grupo 1 es `[0,0)`. Con `(a?)*?` queda ausente. Para `(a?){1,}` y `(a?)+` sobre `a` he comprobado que RE2 de Debian 20240702 conserva el grupo 1 en `[0,1)` y PCRE2 10.46 devuelve `[1,1)`. El contrato adopta la prioridad de RE2.
3. Tras una coincidencia de anchura positiva, reanudar desde su final. Si aparece un vacío exactamente en el final de la anterior, suprimirlo. Tras cualquier vacío, emitido o suprimido, avanzar un escalar completo desde su posición o terminar si ya se llegó al final. No intentar una segunda alternativa en la misma posición. `a*` sobre `ab` produce `[0,1)` y `[2,2)`. El patrón vacío sobre `ñ🙂` produce `[0,0)`, `[2,2)` y `[6,6)`. Sobre texto vacío produce una sola coincidencia.
4. Mantener por separado el cursor de búsqueda y el primer byte pendiente de copiar en el reemplazo. El escalar saltado tras un vacío se conserva. Sustituir el patrón vacío por `-` en `ñ🙂` produce `-ñ-🙂-`. Un `from` en mitad de `ñ` es error. Buscar `\ba` desde el byte 1 de `ba` sigue sin encontrar un borde.

### Plantillas de sustitución

Interpretar `$$` como dólar literal, `$0` como coincidencia completa, `$1` hasta `$32` como grupos y `${1}` o `${name}` como referencias delimitadas, incluido `${0}`. Consumir toda la sucesión decimal tras `$`, sin ceros iniciales salvo `0`. `$12` solicita el grupo 12 y `${1}2` concatena el primero con `2`. Un grupo existente que no participó aporta vacío. Un grupo inexistente, un dólar aislado y una referencia incompleta generan error de plantilla incluso si no habrá coincidencias. Las barras inversas se preservan. `ReplaceLiteral` y `ReplaceWith` omiten esta interpretación. No volver a buscar en el texto insertado.

## 5. Arquitectura, costes y límites

### Compilación

1. Leer el patrón en orden de bytes con posiciones de diagnóstico. Usar pilas explícitas de operadores y grupos y una lista plana de nodos referenciados por índice. La profundidad de la pila nativa se mantiene constante incluso ante miles de alternativas, concatenaciones o delimitadores sin cerrar. Validar opciones, escapes, grupos y cuantificadores al leer. Comprobar el valor antes de multiplicar un acumulador decimal o hexadecimal.
2. Calcular por nodo si acepta vacío, su anchura mínima y el coste de expandirlo. Antes de duplicar por `{n,m}` comprobar el producto mediante división por el límite restante. Incluir instrucciones de salto, bifurcación, etiquetas y aceptación. Evitar construir por adelantado las copias de un subárbol descartado por `{0}`. Conservar los números de grupo de las repeticiones. Usar listas enlazadas por índices para unir salidas pendientes de cada fragmento en tiempo constante.
3. Emitir un programa plano con operaciones de escalar, clase, punto, aserción, salto, bifurcación ordenada, marca de captura y aceptación. Una bifurcación codiciosa intenta primero su cuerpo, una perezosa primero la salida. Para `x*` con `x` anulable, usar la estructura de `(?:x+)?`, manteniendo la misma preferencia en ambos niveles. Esto conserva la captura de `(a?)*` al eliminar duplicados. Para `x{0,}` usar `x*`. Para `x{n,}` con `n ≥ 1` emitir `n−1` copias de `x` seguidas de `x+`, manteniendo los mismos registros y la preferencia codiciosa o perezosa, según [la expansión de RE2](https://github.com/google/re2/blob/2024-07-02/re2/simplify.cc#L614-L631). Añadir `x*` tras `n` copias podría sobrescribir una captura con un vacío adicional.
4. Representar las clases con dos máscaras de 64 bits para ASCII, rangos no ASCII ordenados y fusionados y predicados de propiedades admitidas. Compartir la clase entre todas las copias de una repetición. Para el prefiltro deducir, solo cuando se demuestre, los posibles bytes iniciales o un prefijo literal obligatorio. Un punto de inicio admitido por el patrón jamás se debe saltar.

### Búsqueda

Mantener dos listas ordenadas de estados activos, una pila explícita para transiciones que no consumen texto y marcas de visita por generación. En cada frontera inyectar el comienzo de una nueva búsqueda detrás de las que ya están vivas. En una búsqueda completa inyectarlo solo en cero y permitir la aceptación solo al final. Recorrer las ramas sin consumo en profundidad, en orden de prioridad, antes de incorporar el siguiente candidato. Visitar también la frontera final del texto.

Dentro de una generación marcar cada instrucción al llegar por primera vez, antes de continuar las transiciones sin consumo. Así se cortan los ciclos anulables y se conserva el primer camino. Su futuro depende de la instrucción, el texto y la posición, y las capturas solo influyen en la salida. Esta propiedad deja de valer con retroreferencias. Al encontrar una aceptación, guardar su rango y sus grupos, descartar los caminos posteriores y continuar solo los anteriores. En cuanto no quede un camino mejor, devolver el candidato. Para `IsMatch` basta la primera aceptación válida.

Reservar una vez el espacio de trabajo por operación y reutilizarlo entre coincidencias. Las búsquedas sin grupos guardan a lo sumo el inicio por hilo. Con grupos, usar filas de enteros por estado o un banco equivalente con restauración al explorar ramas hermanas. Copiar los registros cuando un estado superviviente los necesite. Almacenar la captura ganadora por separado. Evitar `List<List<I64>>` copiadas en cada transición y una reserva por cada carácter. Conservar la capacidad de las colas y reiniciar sus índices lógicos. Evitar reinicializar un vector completo por cada byte del texto.

Añadir mejoras solo tras comparar con la ejecución general. Primero, omitir el cálculo de capturas cuando no se soliciten, luego filtrar inicios imposibles con una máscara ASCII cuando no haya hilos activos, y después evaluar un recorrido directo de literales o clases simples con retorno al autómata general en casos ambiguos. La vía rápida debe conservar el contexto de las anclas, los grupos, la prioridad y el avance global. Desactivarla en patrones anulables cuando omita inicios posibles. Prohibir especializaciones por nombre de prueba, por los 14 patrones concretos o por su contenido de entrada.

### Coste esperado y cómo demostrarlo

Sea `P` el tamaño del patrón en bytes, `M` el número de instrucciones tras expandir, `K` el máximo número de rangos de una clase, `G` el número de grupos solicitados, `N` los bytes de entrada y `B` los de salida. Sea `T` la suma de fronteras que realmente inspeccionan las búsquedas de una misma operación, incluidas las revisitadas. Los costes siguientes son objetivos verificables del diseño, no medidas.

| Operación | Tiempo objetivo | Memoria auxiliar, excluidas entrada y salida |
|---|---|---|
| Compilar | `O(P log(P+1) + M)` al ordenar rangos con un algoritmo acotado y emitir una vez | `O(P + M)` |
| Buscar una vez | `O((N+1) M (1+G+log(K+1)))`. Para ASCII sin capturas, `O((N+1) M)` | `O(M (1+G))` |
| Contar, enumerar o reemplazar | `O(T M (1+G+log(K+1)) + B + E)`, donde `E` incluye interpretar la plantilla y sus piezas emitidas o vacías | Igual que buscar, más el plan de plantilla y los resultados solicitados |

Aparte se contabiliza el coste que imponga la función del llamante. En una búsqueda, la marca por generación admite como máximo `M` instrucciones distintas por frontera. En una iteración global con el patrón `.*[^A-Z]|[A-Z]` sobre `A` repetida, cada primer intento puede llegar hasta el final antes de escoger la segunda rama. `T` puede alcanzar orden cuadrático. Mantener la semántica y cortar el trabajo acumulado con error. No prometer que toda operación global es lineal.

### Presupuestos propuestos

`Options` parte de `IgnoreCase = false`, `Multiline = false`, `DotAll = false`. Los indicadores internos del patrón modifican estos valores en su ámbito. Los valores iniciales siguientes permiten los cuatro ensayos y acotan la memoria propia. El llamante puede reducir los límites a enteros positivos en `CompileWith`. Validar antes de cualquier reserva que cada límite esté entre 1 y su máximo para esta versión.

| Recurso | Valor inicial y máximo propuesto | Comprobación |
|---|---:|---|
| Patrón y plantilla interpretada, cada uno | 65 536 bytes | Antes del análisis, también para el resultado de `Escape` |
| Grupos anidados, capturas y repetición explícita | 128, 32 y 1 000 respectivamente | En la apertura y al leer cada número |
| Rangos explícitos totales, instrucciones expandidas | 8 192 y 16 384 | Antes de insertar, expandir o duplicar |
| Texto de entrada, salida completa | 64 MiB y 64 MiB | Antes de leer y antes de añadir cada tramo, incluso el sufijo |
| Espacio de trabajo de búsqueda | 32 MiB de almacenamiento lógico | Sumar tamaños de tablas, colas, pila, registros y candidato antes de reservar |
| Rangos materializados por `FindAll` | 1 000 000 | Sin aplicar a `Count` ni a `ReplaceWith` |
| Trabajo de una llamada | 1 000 000 000 unidades | Compartido entre todas las búsquedas, expansiones y caminos rápidos de esa llamada |

Contar una unidad por frontera inspeccionada, por instrucción visitada, por comparación de rangos, por registro copiado y por pieza de plantilla procesada. En un salto optimizado cargar al menos el número de bytes inspeccionados. Descontar antes del trabajo y comprobar `coste > restante` para evitar desbordamientos. Limitar asimismo las pilas y los registros auxiliares por función de `M` previa a su creación. Como referencia, dos bancos de `16 384 × 66` enteros de ocho bytes ocupan 16,5 MiB. La suma de ambos y las demás estructuras debe respetar el tope de trabajo.

El presupuesto limita las operaciones del motor. No es un temporizador, no controla la memoria que reserve una función externa y no puede convertir en `Err` un fallo de asignación fatal del sistema. El tope de bytes lógicos tampoco predice el RSS. Las medidas de memoria del proceso se publican por separado. Si un presupuesto propuesto no permite el ensayo real, registrar la operación responsable antes de modificarlo y repetir todas las pruebas de umbral.

### Errores observables

`regex.Error` debería exponer un código estable, origen (`Pattern`, `Template`, `Text`, `Options` o `Execution`), posición opcional en bytes y detalle legible. Para un límite, identificar el recurso y el valor configurado. Evitar incluir el documento completo en el mensaje. Las posiciones señalan el primer byte ofensivo, la apertura si falta un cierre y el byte de inicio de una construcción no soportada. Admitir el final del texto como posición de diagnóstico.

- Distinguir `Syntax`, `BadEscape`, `BadRange`, `BadRepeat`, `BadGroup`, `DuplicateName` y `Unsupported` al compilar.
- Distinguir `BadOffset`, `BadLimit`, `BadOptions`, `BadTemplate` y `UnknownGroup` al validar la llamada.
- Distinguir `PatternLimit`, `NestingLimit`, `CaptureLimit`, `RepeatLimit`, `ClassLimit`, `ProgramLimit`, `InputLimit`, `TemplateLimit`, `WorkspaceLimit`, `WorkLimit`, `ResultLimit` y `OutputLimit`.
- En cualquier fallo controlado, descartar el resultado parcial y dejar el patrón reutilizable. Probar que una búsqueda pequeña posterior funciona. No invocar `Fail` para rechazar datos del usuario.

## 6. Plan de aceptación

### Corrección y casos límite

El objetivo son cero divergencias sin explicar y cero abortos en entradas inválidas. Cada fila debe tener al menos una prueba unitaria en Nexo. Las comprobaciones sobre un binario compilado complementan las del intérprete.

| Área | Casos mínimos y oráculo |
|---|---|
| Orden y codicia | `ab\|a` frente a `a\|ab` sobre `ab`, `a+?a` frente a `a+a` sobre `aaa`, `a{2,4}?`, `(a\|aa)b` y rama vacía. Verificar rangos, grupo 0 y grupos internos. |
| Anclas y bordes | `^$` en vacío, `a$` sobre `a\n` con y sin `m`, `\A` y `\z` con `from`, CRLF, `\b` entre `ñ` y `a`, `\B`, punto con y sin `s`. |
| Grupos y vacíos | `(a)?(b*)` sobre vacío, capturas repetidas y ausentes, `(?:)*`, `(?:a?)*`, `a*`, patrón vacío, texto vacío. Verificar avance en UTF-8, supresión de vacíos adyacentes y el grupo 1 de `(a?){1,}` y `(a?)+` sobre `a` en `[0,1)`. |
| Unicode | `ñ`, `漢`, `🙂`, U+0301, U+0000 y U+10FFFF, clases negativas y `\p{Alphabetic}` contrastada con `std.text.IsLetter`. Verificar todos los cortes con `SliceBytes`. |
| Reemplazo | `$$`, `$0`, `${1}2`, grupo nombrado, grupo ausente, valor de función que contiene `$1`, función que devuelve vacío, plantilla inválida sin coincidencias, `limit` de 0, 1 y -1, reemplazo más largo y más corto. |
| Errores | `[`, `[z-a]`, `a{3,2}`, `a{1001}`, `a**`, `(?=a)`, `\1`, `\x{D800}`, nombre duplicado, barra final y `ñ(`. Para el último exigir posición 2. Probar índices negativos, fuera de rango y de continuación UTF-8. |
| Límites | Para cada recurso provocar el umbral con presupuestos pequeños y valores justo inferiores, iguales y superiores al permitido. Incluir `(a{1000}){1000}`, miles de paréntesis, un número de miles de cifras, un millón de posibles vacíos y expansión repetida de una captura grande. |
| Reutilización | Repetir búsquedas con y sin resultado en el mismo patrón, alternar textos de distinto tamaño y repetir tras `WorkLimit`. Ejercitar desde un paquete consumidor el mapa capturado por la función y todos los métodos públicos. |

**Pruebas diferenciales.** Preparar un controlador de desarrollo que genere casos con semilla fija `20261228`, guarde entradas y respuestas en JSONL y ejecute el binario Nexo sobre lotes. Los oráculos son procesos independientes y solo se usan en validación. Incluir como mínimo 10 000 parejas de patrón y texto válidas, 2 000 mutaciones de sintaxis y 1 000 sustituciones. Generar árboles de profundidad máxima 4 con átomos literales, rangos, grupos, alternancias, formas codiciosas y perezosas, límites de 0 a 4, textos de 0 a 64 escalares y una fracción fija de entradas multibyte. Fijar la versión del generador y conservar, para cada divergencia, su semilla, patrón, texto, modo, expectativa, resultado y caso reducido.

- Usar RE2 como referencia de prioridad, capturas y coincidencias individuales, con `Match` sobre el documento original y alternativas de anclaje explícitas. Aplicar la regla global del apartado 4 a las respuestas individuales. Distinguir captura no participante de captura de longitud cero. En PCRE2 usar los pares de posiciones del motor de 8 bits. Registrar las diferencias previstas de capturas anulables del apartado 4 por separado y exigir en esos casos el resultado de RE2.
- Contrastar además con Python `re.ASCII` en el subconjunto equivalente. Convertir índices de escalares a bytes mediante una tabla de prefijos UTF-8. Separar los casos de `$` ante LF final, `\s` ante tabulación vertical, `\B` sobre vacío, avance tras vacíos y grupos repetidos anulables. Las discrepancias de dialecto previstas llevan una expectativa propia. No excluir fallos tras observar un tiempo o un resultado desfavorable.
- Si se incorpora Rust `regex` o Go `regexp`, fijar la versión y adaptar únicamente diferencias documentadas. Las referencias que interpreten `{{` como repetición pueden recibir `\{\{(.*?)\}\}`. Verificar que ambas expresiones den los mismos grupos sobre el corpus. Traducir referencias de plantilla a operaciones sobre grupos cuando la sintaxis externa sea distinta.
- Comparar existencia, primer rango, coincidencia total, todos los rangos, grupo 0, cada grupo opcional y la salida completa. Verificar `Count == FindAll.Len()` cuando quepa, `Find == Captures.Group(0)` cuando exista, orden sin solapes, frontera UTF-8 de cada rango y `Replace(s, "$0") == s`. Repetir con las optimizaciones desactivadas. Las mutaciones que sigan siendo válidas se contrastan como patrones válidos.
- Añadir al menos una ejecución del binario optimizado con 1 MiB de `a` seguido de `!` contra `^(a+)+$`, `^(a|aa)+$` y `^(a?)*b$`. Verificar ausencia de coincidencia sin desbordar la pila. Para las referencias con retroceso usar entradas pequeñas y un proceso con tiempo límite. El ensayo adverso grande se reserva al motor de coste acotado.

### Rendimiento reproducible

En `bench/` dejar un controlador, fuentes de los comparadores, datos regenerables, versiones, instrucciones y resultados brutos. Los siguientes comandos describen la interfaz de entrega propuesta, a ejecutar desde `Nexo.Regex/`. El consumidor de medición debe importar el paquete por su nombre. Todo archivo generado queda en una carpeta de trabajo ignorada dentro del paquete.

```sh
nexo --version
nexo check
nexo check --costs
nexo check --trust
nexo test
nexo test --doc
nexo fmt . --check
nexo check examples/consumer
nexo run examples/consumer
mkdir -p bench/.work
nexo build --no-hot bench/main.n -o bench/.work/nexo-regex
python3 tests/differential.py --seed 20261228
python3 bench/run.py --suite langarena --mode test
python3 bench/run.py --suite langarena --mode run
python3 bench/run.py --suite operations --samples 9
```

El ensayo completo de LangArena mide el programa idiomático correspondiente. El de operaciones aísla el coste del motor. Mantener ambas tablas separadas.

| Operación | Corpus reproducible | Resultado que se debe consumir en todas las implementaciones |
|---|---|---|
| Compilar | Las 14 expresiones, una clase de 256 escalares y alternativas de 8, 64 y 512 ramas | Programa construido desde datos en ejecución. Verificación con una búsqueda de control fuera del intervalo medido. Desactivar cachés implícitas o indicarlas aparte. |
| Existencia y primera posición | `abc[0-9]+` sobre `x` repetida, con `abc123` al principio, al final o ausente | Booleano o pareja de índices respectivamente, en filas distintas |
| Recuento y rangos | Cada patrón de registro por separado y `[A-Za-z]+` sobre `abc 123 ` repetido | Recuento para una fila, suma de inicios y finales para otra, lista materializada solo si todos la producen |
| Capturas | `([A-Za-z]+)=([0-9]+)` sobre `k=123 ` repetido y `{{(.*?)}}` sobre la plantilla | Número de grupos presentes y suma de sus rangos completos |
| Reemplazo | Valores literales, plantilla `$2:$1` y función de búsqueda en mapa sobre los corpus anteriores | Construir la cadena completa y comprobar bytes y longitud. Separar consulta de mapa y sustitución constante en filas independientes. |
| UTF-8 y escala | `.` y `[^ ]+` sobre `ñ 漢 🙂 ` repetido, y patrones adversos del apartado anterior | Rangos en bytes, estado de límite cuando corresponda y número de visitas instrumentadas |

Para los corpus repetidos usar tamaños objetivo de 4 KiB, 64 KiB, 1 MiB y 8 MiB. Conservar solo bloques completos y registrar los bytes reales. Para el ensayo de escalado usar potencias de dos desde 2¹⁰ hasta 2²⁰ bytes. Usar los perfiles de compilación optimizados convencionales, un proceso y un hilo por motor. Registrar CPU, sistema, compiladores, revisión, flags, afinidad si está disponible, memoria máxima y versión del comparador. En el entorno inspeccionado están disponibles Nexo 0.9.0, GCC 14.2.0, Python 3.12.14, RE2 de Debian 20240702 con `pkg-config re2` 11.0.0 y `libpcre2-8` 10.46. Las versiones de la documentación en línea pueden ser posteriores.

**Rangos que exceden el máximo de la lista.** A 8 MiB, `[A-Za-z]+` en el corpus ASCII da 1 048 576 coincidencias. Los 699 050 bloques completos de `ñ 漢 🙂 ` dan 4 194 300 coincidencias de `.` y 2 097 150 de `[^ ]+`. Para sumar posiciones en estos patrones de anchura positiva, repetir `Find` sobre el mismo documento con `from = End` del resultado anterior hasta `Ok(None)`. Ejecutar en los comparadores el mismo recorrido sin materializar listas y medir el coste completo de las llamadas. Para contar usar `Count`. Medir la materialización por separado en tamaños que quepan en el límite. En estos tres casos grandes comprobar fuera del cronómetro que `FindAll` sin límite voluntario devuelve `ResultLimit`, sin truncar ni elevar el máximo.

**Comparadores mínimos.** C++ con RE2 y C o C++ con PCRE2 de 8 bits en UTF-8, compilados en modo optimizado con `pkg-config --cflags --libs re2` o `pkg-config --cflags --libs libpcre2-8`. Python actúa como referencia adicional. Para PCRE2 separar compilación, ejecución normal y JIT, registrar disponibilidad, límites y coste de validación UTF-8. Verificar una vez el corpus si se usa el modo de entrada previamente validada, y etiquetarlo por separado. Las comparaciones de `(?i)` con plegado diferente se limitan a corpus ASCII. No llamar equivalente a una búsqueda que excluya capturas si la otra las materializa, ni comparar una operación que produce texto con otra que solo suma longitudes.

**Medición.** Excluir E/S, generación y compilación de patrones de la medición caliente y medir compilación aparte. Para operaciones, preestablecer lotes con duración de al menos 100 ms, calentar dos lotes y registrar nueve muestras válidas por motor y caso en orden alternado. Medir con `std.time.Ticks` o reloj monótono equivalente. Conservar la mediana, desviación absoluta mediana, ns por operación, MiB/s de entrada real y máximo RSS de proceso. Calcular las tasas de LangArena tanto por documento como por bytes examinables en 13 búsquedas independientes, indicando el denominador. Repetir el protocolo completo grande al menos tres veces con sus calentamientos exactos. Mantener fallos, tiempos agotados y diferencias en la tabla, fuera de cocientes de velocidad.

**Criterios cuantificables de aceptación.**

1. Las cuatro sumas de control, 26 componentes de recuento y seis huellas coinciden exactamente. Los tamaños grandes se ejecutan con opciones predeterminadas y con el binario compilado. Ninguna prueba sustituye la búsqueda por un analizador manual ni reutiliza resultados entre vueltas.
2. Cero divergencias sin justificar en los contrastes y cero abortos en el corpus inválido. Un segundo consumidor compila y usa la API, los ejemplos de documentación pasan y `--trust` no introduce dependencias de código inseguro del paquete.
3. Para una búsqueda individual, las visitas únicas de instrucciones no superan `M × (N+1)`. Para los patrones adversos lineales, duplicar la entrada desde 64 KiB no debe multiplicar por más de 2,1 las visitas, descontando preparación. Para el caso global cuadrático, un presupuesto reducido debe producir `WorkLimit` de forma reproducible y sin exceder sus unidades.
4. Tras preparar el espacio de trabajo, `IsMatch`, `Find` y `Count` deben evitar nuevas reservas dentro del bucle por escalar o coincidencia. Verificarlo con `--costs` y contadores de desarrollo o un perfilador. Para un patrón fijo el almacenamiento auxiliar calculado de `Count` debe ser el mismo a 64 KiB y a 8 MiB. El RSS puede variar con la entrada.
5. Publicar cocientes por operación contra ambos motores nativos con los correspondientes datos brutos. Investigar cualquier diferencia superior a 5× en la mediana de recuento o búsquedas calientes sobre al menos 1 MiB. Comparar las vías optimizada y general con la misma carga. Una diferencia por sí sola no identifica al compilador como causa. Para atribuirla a Nexo, aislar un ejemplo mínimo equivalente, medir por separado lectura de bytes, gestión de listas o llamadas, conservar versiones y resultados y comunicar la reproducción al coordinador.

## 7. Secuencia de entrega para la revisión

1. Fijar el contrato público y los datos de referencia. Verificar la carga de `engine.n` y sus submódulos, una prueba en `engine/`, la dependencia local y el contrato de la función de reemplazo antes de acoplar el motor.
2. Compilar y ejecutar el autómata general con límites y marcas de prioridad. Validar primero rangos y anclas, después capturas y vacíos, y finalmente las tres modalidades de sustitución.
3. Ejecutar la matriz de errores y el contraste diferencial. Incorporar casos reducidos al conjunto permanente. Validar ambos tamaños de LangArena antes de optimizar.
4. Medir los puntos de mayor coste, optimizar los caminos generales que lo justifiquen, volver a contrastar y guardar informes reproducibles. Mantener la ejecución normal sin herramientas externas.

La versión 0.1.0 deja para versiones posteriores el plegado Unicode completo, más propiedades UCD, grafemas, flujos de entrada fragmentados, conjuntos de múltiples patrones y un posible DFA con caché acotada. La prioridad de esta entrega es una biblioteca autocontenida y predecible para las búsquedas y sustituciones definidas aquí.
