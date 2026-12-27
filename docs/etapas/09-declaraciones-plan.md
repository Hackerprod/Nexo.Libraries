# Etapa 9 · Lectura de declaraciones CSS y estilos en línea

Un programa Nexo debe poder leer el cuerpo de una regla o el atributo `style` de un elemento, recorrer las declaraciones en orden y consultar sus nombres, valores y prioridad `!important`. Debe conservar las propiedades personalizadas y distinguir la presencia de `var()` de la validez sintáctica de sus argumentos. Proporcionar también el lector de tokens, componentes y escapes que necesitarán las hojas de estilo, la cascada y la sustitución de variables.

Partir de Nexo.UI `557ba5244810e1afa57436ab02707f06a8b999de`, Nexo 0.9.0 en `b87b8031c08f1e1afec119aa438cf64d5ae7d989` según `nexo.rev` y AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Seguir [AGENTS.md](../../AGENTS.md), [PLAN.md](../../PLAN.md), la [etapa 8](08-coincidencias-plan.md), la guía de trabajo de Nexo y `compilador/GUIA.md` sobre texto, propiedad, módulos, errores, promesas y pruebas. Conservar las API y pruebas anteriores. Producción exclusivamente en Nexo seguro y su biblioteca estándar. Reservar C++, Python y Bash para verificación y mantenimiento.

## Fuentes y frontera

Las rutas de la tabla parten de `native/src/style_runtime` en AetherUI.

| Fuente | Contrato que se migra |
|---|---|
| `css_variable_tokens.h:16-75` y `css_variable_tokens.cpp:37-388` | Categorías, intervalos, escapes y decodificadores de identificadores, cadenas y URL. |
| `css_variable_tokens.cpp:389-459` | `variable_has_reference` y `validate_pending_declaration_value`. |
| `css_component_tokens.h:6-81` | Lectura de componentes en declaraciones y preámbulos, con tratamiento especial de cadenas. |
| `css_component_values.h:7-90` | Cursor estricto, división y búsqueda de delimitadores exteriores. |
| `css_important.h:7-66` y `css_single_identifier.h:4-18` | Prioridad terminal e identificador único plegado. |
| `style_source_compiler.cpp:18-64,157-216,726-821,1087-1104,1234-1274` | Límite de entrada, enmascarado, segmentos, nombres, selección de la vista del valor y entrada inline. |
| `style_string_utils_internal.h:6-26`, `style_property_registry_internal.h:304-313` y `style_source_compiler.cpp:225-289` | Diferencias entre extracción, normalización para el registro y tratamiento de propiedades individuales. |
| `style_source_accounting.h:22-29,90-108`, `style_runtime_types.h:315-339` y `style_runtime_core.cpp:705-757` | Límites, representación de propiedades personalizadas y uso real del atributo `style`. |

El resultado público corresponde a la lectura anterior al registro de propiedades. Puede mostrar declaraciones desconocidas, duplicadas y con valores que el analizador de una propiedad rechazará. La información de prioridad y sintaxis debe quedar disponible para esa decisión futura.

Quedan fuera el análisis de una hoja completa, los selectores y las condiciones de nuevas reglas, el registro de propiedades y sus gramáticas, la expansión de propiedades abreviadas, los valores calculados, la elección de ganadores, la herencia y sustitución de variables, la serialización de expansiones, los límites acumulados de un documento, las certificaciones B0, el dibujo y la ABI. Conservar los analizadores de longitud y color publicados sin aplicar automáticamente sus gramáticas a los valores leídos.

## API de `ui.declaration`

Añadir `pub mod declaration` en `ui.n`, con raíz `declaration.n` y auxiliares privados bajo `declaration/`. Todas las entradas son `view` y todas las funciones públicas garantizan `no_io`. Usar `String` para `source`, `I64` para `at`, `Delimiter` para `delimiter`, `dom.Document` para `d` y `dom.Node` para `n`.

| Función | Retorno | Semántica |
|---|---|---|
| `Parse(source)` | `Result<Block, Error>` | Leer un cuerpo de declaraciones, sin las llaves exteriores de una regla. Acepta también el texto de un atributo `style`. |
| `Inline(d, n)` | `Result<Option<Block>, Error>` | Leer `dom.Attribute(d, n, "style")`. Una referencia inválida, un nodo que no sea elemento o un atributo ausente dan `Ok(None)`. Un atributo presente vacío da `Ok(Some(...))` con cero elementos. |
| `StripImportant(source)` | `Priority` | Extraer la prioridad y el valor del intervalo completo según `css_strip_important`. |
| `HasVariable(source)` | `Bool` | Reconocer un token de función `var`, incluso si el resto de la llamada es inválido. |
| `ValidPending(source)` | `Bool` | Validar el valor completo después de quitar, cuando corresponda, la prioridad terminal. El predicado no quita esa anotación. |
| `DecodeIdentifier(source)` | `Option<String>` | Decodificar exactamente un identificador y conservar mayúsculas y minúsculas. |
| `SingleIdentifier(source)` | `Option<String>` | Admitir blancos y comentarios exteriores, exigir un identificador único y plegar A–Z tras decodificar. |
| `DecodeString(source)` | `Option<String>` | Decodificar una cadena entrecomillada cerrada que ocupe todo el intervalo. |
| `DecodeUrl(source)` | `Option<String>` | Decodificar una URL completa con contenido no vacío. No cargar el recurso. |
| `TokenAt(source, at)` | `Option<Token>` | Leer un token del lector de variables desde un índice de byte válido, incluido el fin. |
| `Components(source)` | `Option<List<Component>>` | Recorrer componentes exteriores estrictos. Devolver `None` ante error o desequilibrio y `Some([])` para vacío o solo blancos y comentarios. |
| `Split(source, delimiter)` | `Option<List<String>>` | Dividir por un delimitador exterior, conservando las porciones originales y las vacías. |
| `FirstDelimiter(source, delimiter)` | `Option<I64>` | Buscar el primer delimitador exterior alcanzado por un cursor válido. |

### Datos publicados

- `Error` tiene variantes `SourceTooLong` y `TooManyDeclarations`. Los errores de sintaxis se recuperan por segmento cuando el original lo permite.
- `Priority` contiene `Value: String` e `Important: Bool`.
- `Block` contiene `ByteCount`, `SegmentCount`, `MalformedCount`, `EmptyCount`, `LexicalError: Bool` e `Items: List<Declaration>`. Los cuatro primeros campos son `I64`. `LexicalError` indica que el barrido original de enmascarado encontró al menos un token de error. Los errores estructurales posteriores se reflejan por separado en los recuentos.
- `Declaration` contiene `Name: String`, `Value: String`, `OriginalValue: Option<String>`, `Important: Bool`, `Custom: Bool`, `HasVariable: Bool`, `ValidPending: Bool` y los `I64` `Segment`, `Begin`, `Colon` y `End`. `Segment` es el ordinal desde cero entre los segmentos no vacíos de entrada. Puede haber huecos. El orden de la lista sigue la fuente. El `declaration_order` del compilador depende del registro y se tratará en esa etapa.
- `Begin` y `End` delimitan el segmento completo `[Begin, End)`, con sus blancos y comentarios originales y sin el `;` exterior. `Colon` señala el primer `:` exterior. Los desplazamientos son de bytes UTF-8 en la entrada efectiva. `OriginalValue` solo se publica para una propiedad personalizada cuya vista original, procesada independientemente por `StripImportant`, difiera de la limpia.
- `Token` publica `Kind: Kind`, `Serialization: Serialization`, `Begin: I64`, `End: I64`, `NumericEnd: I64`, `Delimiter: U8`, `IsVar: Bool`, `Dashed: Bool`, `EofRecoverable: Bool`, `EscapeTail: EscapeTail`, `StartsDoubleHyphen: Bool` y `ExactDoubleHyphen: Bool`. `NumericEnd` es el final absoluto del prefijo numérico o cero. Conservar el valor cero del delimitador cuando el original lo deja inactivo.
- `Kind` incluye `Other`, `Whitespace`, `Comment`, `Ident`, `Function`, `Open`, `Close`, `Comma`, `End` y `Error`. `Serialization` incluye `Other`, `Ident`, `Function`, `AtKeyword`, `Hash`, `Number`, `Percentage`, `Dimension`, `Url`, `BadUrl`, `String`, `BadString`, `Delimiter`, `OpenParenthesis`, `Cdo`, `Cdc`, `Whitespace`, `Comment`, `End` y `Error`. `EscapeTail` distingue `None`, `Backslash`, `Hex` y `HexCr`. Seguir `css_variable_tokens.h:16-37`, incluso para categorías que el lector actual no emita.
- `Component` contiene `Token: Token`, `End: I64` y `WhitespaceBefore: Bool`. El token inicial conserva sus límites propios. El componente completo va desde `Token.Begin` hasta `End`, incluido el cierre correspondiente cuando haya bloque.
- Los dos delimitadores públicos de `Split` y `FirstDelimiter` son `Delimiter.Comma` y `Delimiter.Slash`. Los auxiliares privados pueden comparar otros delimitadores de fuente para las declaraciones.
- `TokenAt` devuelve `None` para posiciones negativas, posteriores al fin o en bytes de continuación UTF-8. En el fin devuelve el token `End` con intervalo vacío. Todo token anterior al fin avanza. El inicio puede ser cualquier frontera de escalar, incluso si un recorrido desde cero la saltaría. En `xvar(--x)`, el byte 1 da `Function` con `IsVar` verdadero y límites `[1, 5)`, mientras `HasVariable` sobre la entrada completa da falso. Los auxiliares de tokens, componentes, prioridad y decodificación conservan los NUL internos.

Una lista o declaración guardada debe seguir siendo legible tras destruir o modificar la fuente y tras modificar, mover, reemplazar o destruir el documento. Las consultas no cambian el DOM. Evitar copias profundas de la lista al consultarla. Una porción de `String` puede mantener vivo el almacenamiento del texto de origen.

## Algoritmo y comportamiento observable

### Tokens y decodificación

Implementar un cursor acotado por bytes, sin materializar una lista de caracteres. Separar el reconocimiento de tokens de la emisión de texto decodificado. Un mismo recorrido de nombres puede reconocer `var`, `url` y el prefijo `--` sin construir una cadena por token. Conservar privados los modos de lectura de los distintos consumidores.

1. Los blancos CSS son SP, TAB, LF, CR y FF. Los saltos de línea son LF, CR y FF. Una pareja CRLF cuenta como una unidad al consumir el terminador opcional de un escape hexadecimal o una continuación de línea. Un segundo blanco queda fuera del escape.
2. Admitir de uno a seis dígitos hexadecimales. Convertir cero hexadecimal, sustitutos UTF-16 y escalares mayores que U+10FFFF a U+FFFD. Una barra inversa final en un identificador produce U+FFFD. Una barra inversa seguida de salto de línea no inicia un escape de nombre. Preservar sin normalización Unicode los demás escalares.
3. Seguir `ident_at`, `number_at` y `name` del original. Distinguir `<!--` y `-->` antes de la lectura normal. Reconocer signo, fracción y exponente solo cuando cumplan las condiciones léxicas. Conservar `Number`, `Percentage` y `Dimension` y el final del número sin convertirlo a punto flotante. Reconocer también hash, palabra de arroba, identificador, función, aperturas, cierres, coma, delimitador, blancos y comentarios.
4. `Dashed` se calcula sobre los escalares decodificados y requiere dos guiones y al menos un escalar adicional. `StartsDoubleHyphen` y `ExactDoubleHyphen` dependen de los bytes literales. `IsVar` exige una función cuyo nombre decodificado sea exactamente `var` sin distinguir caja ASCII.
5. Consumir las URL sin comillas como un solo token, incluidos sus restos inválidos. Las URL con comillas se representan como función, cadena y cierre. `BadUrl` cerrado sigue siendo `Other` para lectores antiguos, pero invalida la sintaxis pendiente. Aplicar las reglas de `finish` para errores irrecuperables, categorías conservadas al fin y colas de escape `Backslash`, `Hex` y `HexCr`.
6. Conservar los dos contratos de lectura de cadenas. El lector de variables mantiene categoría, recuperación al fin y reglas de escape de `css_variable_tokens.cpp:277-301`. El lector de componentes de `css_component_tokens.h:40-81` devuelve error al encontrar un salto inválido o el fin sin cierre. Este último no añade los metadatos de recuperación del otro lector.
7. `DecodeIdentifier` rechaza blancos y comentarios ajenos al identificador y cualquier otro resto. `SingleIdentifier` omite comentarios y blancos exteriores y pliega exclusivamente A–Z. Ninguno vuelve a interpretar la puntuación decodificada. En entradas de longitud explícita, el NUL literal escapado en un nombre sigue el comportamiento de `escape()` y `emit_scalar`, que emiten el byte cero.
8. `DecodeString` admite cadena vacía, ambas comillas, escapes simples, terminadores hexadecimales y continuaciones de línea. Rechaza una barra inversa final, un salto literal o bytes posteriores al cierre. Sustituye NUL literal o escapado por U+FFFD. `DecodeUrl` exige prefijo literal ASCII `url(` sin distinguir caja, admite blancos CSS periféricos y contenido citado o sin citar, rechaza contenido vacío, NUL, basura posterior y los casos prohibidos de controles, comillas, paréntesis y blancos interiores de `css_variable_tokens.cpp:170-235`. Una continuación de línea solo se admite en la variante citada. No decodificar porcentajes, rutas ni el resultado una segunda vez.
9. Publicar los decodificadores de forma atómica. Un error da `None`, incluso tras un prefijo válido. `Some("")` es un resultado distinto. Nexo recibe `String` UTF-8 válido. Los casos de UTF-8 mal formado permanecen en las pruebas originales y en las de rechazo del transporte.

### Componentes y prioridad

El cursor estricto de `css_component_values.h` usa el lector de variables. Saltar blancos y comentarios exteriores. Solo los tokens de blanco activan `WhitespaceBefore`. Agrupar funciones y bloques con una pila explícita de cierres. Si aparece un cierre suelto o incompatible, un token de error o un bloque abierto al fin, invalidar toda la lista de componentes y toda división.

Para `Split`, cortar en las posiciones del delimitador exterior y conservar los bytes entre cortes, incluidos espacios y comentarios. Una fuente vacía da una parte vacía. Para `FirstDelimiter`, devolver el primer acierto inmediatamente, incluso si un componente posterior invalidaría la división completa. En `a,f(` se encuentra la coma en el byte 1 y la división falla.

Para `StripImportant`, usar el lector de `css_component_tokens.h` y una pila de cierres. Mantener la posición del primer componente exterior y los dos últimos componentes con el final de sus prefijos. Un bloque equilibrado cuenta como un único componente. Si hay error, cierre incompatible o aperturas pendientes, devolver el texto de entrada intacto con prioridad falsa.

La prioridad exige que los últimos dos componentes exteriores sean un delimitador literal `!` y un identificador que decodifique exactamente a `important` sin distinguir caja ASCII. Quitar una sola anotación y los blancos y comentarios exteriores por tokens completos. Los espacios escapados y terminadores hexadecimales forman parte del identificador. `37px !!important` produce `37px !` con prioridad verdadera. `37px !important !important` conserva la primera anotación en el valor.

### Lectura de declaraciones

1. Para `Parse`, seguir la entrada `const char*` del compilador. Detenerse en el primer NUL. Aceptar hasta **16 777 216 bytes** efectivos y **65 536 segmentos no vacíos**, ambos inclusive. Son los límites predeterminados de una llamada con presupuesto nuevo. El límite de bytes precede al de segmentos. Si se supera alguno, devolver el error correspondiente sin publicar un prefijo. No introducir el límite de 65 536 bytes del perfil estricto de selectores ni el presupuesto de lectura de 1 048 576 del resolutor de variables.
2. Conservar la fuente efectiva y una vista limpia de idéntica longitud. Recorrer la original con `css_component_lexer`. Reemplazar cada byte de comentario por SP excepto LF, incluidos los comentarios abiertos hasta el fin. Respetar los bytes semejantes a comentarios dentro de cadenas y URL atómicas. Registrar errores léxicos sin abandonar este barrido. Comprobar los desplazamientos y la longitud en bytes, especialmente para comentarios multibyte.
3. Recorrer la vista limpia como `declaration_spans`. El primer `:` exterior separa el nombre. Un `;` exterior o el fin termina el segmento. Una función o apertura apila su cierre. Un cierre incompatible marca el segmento inválido y conserva la pila previa. Un token de error también lo invalida. Una apertura pendiente al fin, por sí sola, no modifica `valid`. Un punto y coma dentro de un bloque pendiente sigue siendo contenido.
4. Omitir siempre los segmentos compuestos únicamente de blancos de `std::isspace` en localidad C, incluidos VT y FF. Contar los demás antes de descartarlos. Fijar `LC_ALL=C` en la referencia diferencial. En Nexo reproducir esa clasificación ASCII sin depender de la configuración regional del sistema.
5. Contabilizar como mal formados los segmentos inválidos, sin dos puntos o cuyo nombre no sea exactamente un token identificador, salvo blancos y comentarios exteriores, como en `declaration_name`. Decodificar una sola vez. Un `:` o `;` obtenido de un escape sigue siendo parte del nombre.
6. Extraer `Value` desde `Colon + 1` hasta `End` en la vista limpia y llamar a `StripImportant`. La prioridad publicada proviene de esa llamada. Si el nombre decodificado comienza por `--` y tiene al menos otro carácter, conservar exactamente su identidad, incluidas caja y composición Unicode. Admitir valor vacío. Procesar también el intervalo original con `StripImportant` y guardar la vista alternativa solo cuando difiera.
7. Para los demás nombres, contar y omitir el valor limpio vacío. Plegar A–Z como `str_to_lower` en localidad C. El nombre `--` es ordinario en esta frontera. Su ausencia del registro se tratará posteriormente. Conservar `content` entre las declaraciones leídas, aunque el compilador inline no exporta el vector de contenido. Para `backdrop-filter` y `-webkit-backdrop-filter`, sustituir el valor por el del intervalo original procesado independientemente por `StripImportant`. Conservar la prioridad de la vista limpia.
8. Evitar `String.Trim()` en el texto CSS. `str_trim` del registro y de `try_compile_longhand` solo elimina SP, TAB, CR y LF en su propia fase. Documentar esa diferencia y comprobarla mediante el compilador original. La API de esta etapa conserva el valor anterior al tratamiento específico de la propiedad.
9. Calcular `HasVariable` y `ValidPending` independientemente sobre el `Value` publicado. Ninguno decide por sí solo si se añade el elemento a la lista. Exigir siempre `SegmentCount = MalformedCount + EmptyCount + Items.Len()`.
10. `Inline` toma el valor ya publicado por el DOM, con sus entidades HTML resueltas cuando corresponda. Aplica exactamente el lector común. No vuelve a interpretar HTML ni agrega información de especificidad, ganador o herencia.

### Detección y sintaxis pendiente

`HasVariable` devuelve verdadero al primer token de función marcado `IsVar`. Si alcanza el fin o un error antes, devuelve falso. `var()`, `VAR(--x)` y `v\61r(--x)` contienen una referencia. `'var(--x)'`, `#var(--x)`, `@var(--x)`, `1var(--x)`, `xvar(--x)`, `var (--x)`, `var/**/(--x)` y `url(var(--x))` no la contienen.

`ValidPending` usa una pila de bloques con cierre esperado y fase `Ordinary`, `Name`, `Separator` o `Fallback`, más un marco raíz.

- Omitir blancos, comentarios y comentarios recuperables al fin. Rechazar errores irrecuperables, `BadUrl`, `BadString`, cierres sueltos o incompatibles y cierres de `var()` mientras se espera el nombre.
- En `Name`, exigir exactamente un identificador `Dashed`. En `Separator`, solo permitir el cierre correspondiente o una coma que inicia `Fallback`. En esta última fase admitir valor vacío, comas adicionales y otras llamadas anidadas.
- Rechazar delimitadores literales `!` y `;` en la raíz y en la frontera inmediata de un fallback. Permitirlos dentro de un bloque ordinario anidado. En la raíz, una apertura `{` exige que su bloque sea el único componente exterior. El fallback no tiene esa restricción.
- Al fin admitir cierres implícitos siempre que ningún marco siga esperando un nombre. Conservar las diferencias entre los lectores. `var(--x` pasa esta validación, `var(` falla y un componente estricto sin cierre falla. `var(--x, var())` detecta referencia y falla la validación.

El compilador original admite una propiedad individual con referencia como diferida antes de aplicar su gramática, mientras una propiedad abreviada con referencia debe pasar esta validación para participar. Las propiedades personalizadas conservan su fuente incluso cuando la sintaxis pendiente sería inválida para una propiedad abreviada.

## Complejidad y carencias de Nexo

Usar índices de byte comprobados, recorridos iterativos y pilas planas. Evitar expresiones regulares en producción, concatenaciones crecientes, una copia del resto de la entrada por token y recorridos completos del sufijo por cada nivel de anidación. El recorrido y la liberación de componentes deben poder ejecutarse con pila de llamadas acotada.

Para `N` bytes efectivos, `D` de profundidad máxima, `K` elementos y `Z` bytes publicados, exigir trabajo amortizado `O(N + K + Z)` en cada lectura completa. `Inline` añade `O(log(A + 1))` por la búsqueda binaria de `dom.Attribute` entre `A` atributos del elemento, con el nombre fijo `style` según `dom.n:301-317,337-343`. La extracción puede emplear `O(N + D + K + Z)` de memoria, incluidos el enmascarado y el resultado. `HasVariable` y `TokenAt` deben poder operar sin reservas. Cada `TokenAt` empieza directamente en `at` y examina solo el token y su anticipación léxica. Los recorridos de prioridad y validación solo necesitan una pila `O(D)` además de los textos resultantes. Justificar los límites mediante pasadas y tamaños de estructuras. No prometer recuperación ante agotamiento de memoria.

Aplicar `view`, `edit`, `move`, `Reserve`, `Push`, `Pop` y `SliceBytes` según la guía. Comprobar los límites antes de cada `ByteAt`. Evitar dos préstamos mutables simultáneos de una lista. Consultar `compilador/std/{prelude,text}.n`, `compilador/ejemplos/hoja.n` y `compilador/tests/biblioteca/textos.n` para las operaciones de texto disponibles.

Se comunicaron al orquestador dos carencias adicionales, ya publicadas en Nexo.

| Incidencia | Evidencia y alternativa en `b87b8031` |
|---|---|
| [#7 · Añadir un escalar Unicode a un `Bytes`](https://github.com/Hackerprod/Nexo/issues/7) | `compilador/std/prelude.n:160-175` ofrece un auxiliar privado. `std.text.FromScalars` requiere una lista y materializa un búfer y texto propios. Centralizar en un auxiliar privado seguro la emisión UTF-8 de 1–4 bytes, como en `selector/tokens.n:106-132`, sin crear listas o cadenas por escape. |
| [#8 · Leer un escalar por índice de byte](https://github.com/Hackerprod/Nexo/issues/8) | `String.ScalarAt` y `WidthOf` son privados en `prelude.n:156-159,373-382`. Usar `ByteAt` con fronteras comprobadas, avanzar el escalar válido y conservar su ancho. Evitar `Scalars()` por entrada o token. |

Mantener también los antecedentes [#3](https://github.com/Hackerprod/Nexo/issues/3), [#4](https://github.com/Hackerprod/Nexo/issues/4), [#5](https://github.com/Hackerprod/Nexo/issues/5) y [#6](https://github.com/Hackerprod/Nexo/issues/6). C y D deben verificar las alternativas y comunicar inmediatamente cualquier nueva carencia según `AGENTS.md`, aun cuando puedan continuar trabajando.

## Verificación diferencial y originales

### Adaptador C++ y pruebas oficiales

Usar los objetos de `scripts/check.sh` y las opciones C++20, `-pthread`, `-ffunction-sections`, `-fdata-sections` y `-Wl,--gc-sections`. Mantener las aserciones activas. Verificar el enlace de cada ejecutable y registrar los objetos usados.

1. Crear una unidad de pruebas, por ejemplo `tests/declaration_bridge.cpp`, que incluya directamente el `style_source_compiler.cpp` original y llame dentro de esa misma unidad a `source_charge_bytes`, `remove_comments_accounted`, `declaration_spans`, `declaration_name` y `compile_declarations`. Estas cinco funciones tienen enlace interno por ser `static`. Exponer al adaptador solo funciones de prueba que proyecten los resultados necesarios. Compilar la unidad una vez en lugar del objeto independiente del compilador de fuente y compartirla con los originales que lo requieran. Evitar definiciones duplicadas. El registro de pruebas y `main` pertenecen a cada ejecutable. Mantener AetherUI intacto.
2. `tests/declaration_reference.cpp` debe invocar las funciones reales de tokens, prioridad, validación, decodificación y componentes. Para las declaraciones, proyectar los intervalos y llamadas originales en los campos públicos. Evitar implementar un segundo analizador en C++ o Python.
3. Contrastar la salida de `compile_declarations` obtenida mediante ese puente con las de `style_source_compile_inline` y `style_source_compile` originales mediante un registro privado sellado siguiendo `test_shorthand_compiler.cpp`. Registrar propiedades individuales que conserven el texto recibido, ambos nombres de backdrop y una propiedad abreviada con destinos válidos. Comprobar sobre cuerpos dirigidos el orden real, el descarte de nombres desconocidos, la prioridad, el contenido de hoja frente a inline, la vista alternativa de propiedades personalizadas, el tratamiento de `str_trim`, los valores diferidos y el rechazo de abreviadas pendientes inválidas. Usar cuerpos equilibrados para las comparaciones entre hoja e inline. Verificar aparte los fallos de límite sobre salidas con centinelas. No atribuir a `Parse` la semántica posterior del registro.
4. Compilar y ejecutar los originales completos siguientes. Comprobar código de salida y resumen cuando exista. Verificar los recuentos al ejecutar.

| Original de `native/tests` | Cobertura y objetos de referencia |
|---|---|
| `test_important_tokens.cpp` | 456 comprobaciones. Reutilizar `css_variable_tokens.o`. |
| `test_pending_declaration_syntax.cpp` | 50 válidos y 41 inválidos, profundidad 20 000, contrato de fin y presupuesto agotado. Reutilizar `css_variable_tokens.o`. |
| `test_shorthand_compiler.cpp` | Registro privado, publicación atómica, orden y valores pendientes. Reutilizar los objetos del compilador de fuente y sus dependencias de la etapa 7. |
| `test_background_layers.cpp` | URL reales, escapes y componentes. Añadir `background_layers.o` y reutilizar `linear_gradient`, `color_rgba`, `css_variable_tokens`, `css_length` y `aether_abi`. El original termina sin resumen numérico. |
| `test_css_variable_boundaries.cpp` | Clasificación, intervalos y límites de serialización del motor original. Añadir `variable_resolver.o` y `frozen_runtime_metadata.o` y comprobar los símbolos restantes del enlace. El resolutor se ejecuta únicamente como prueba del original. |

5. Ejecutar también las funciones originales `string_decoder`, `identifier_decoder`, `lexical` y `string_hex_spans` de `test_css_variable_strings.cpp` en una unidad de pruebas aislada. Una opción es incluir el archivo en esa unidad con su `main` renombrado y llamar explícitamente a esas cuatro funciones. `string_hex_spans` llama a `variable_resolve` en las líneas 286–305, por lo que debe enlazarse con los objetos de resolución del original anterior. Identificar con precisión la cobertura parcial. Incorporar sus entradas representables al catálogo diferencial aunque se ejecute el original.
6. Usar las matrices de `test_css_component_consumers.cpp:54-96`, `test_custom_property_case.cpp:110-184`, `test_important.cpp` y `test_stylesheet_eof_compiler.cpp` para los casos dirigidos. Dejar fuera de los resultados de la etapa sus rutas completas de cálculo, sustitución, herencia y renderizado.

### Catálogo y protocolos

Crear `scripts/declaration_cases.py`, `tests/declarationcases.n`, `tests/declarationchecks.n` y `scripts/declaration_negative.py` o equivalentes. Añadir `@declarations` después de `@matches`. El lector anterior debe exigir esta frontera y el nuevo debe exigir datos y fin.

- Usar IDs únicos, operaciones identificadas y textos en hexadecimal UTF-8 canónico. `_` representa la cadena vacía y `-` representa ausencia. Incorporar un campo específico para intervalos que admitan NUL, conservando el rechazo de NUL en los campos anteriores que lo prohíben.
- Distinguir al menos las operaciones de bloque, atributo inline, prioridad, detección y validación, decodificación, secuencia de tokens, token en una posición indicada, componentes, división, primer delimitador y límites. Poder agrupar varias proyecciones de una misma fuente.
- Para bloques emitir una cabecera con estado, presencia, cantidades y error léxico, seguida de una fila por elemento con índice, segmento, intervalos, nombre, valor, original y cuatro indicadores. En los errores de límite no publicar elementos.
- Para tokens recorrer desde cero por el `End` de cada resultado, incluido un token final. Comparar todos los campos, progreso y reconstrucción exacta del texto por intervalos. Para una consulta aislada en otra frontera válida, iniciar `css_variable_lexer(source.data(), source.size(), at)` allí mismo y comparar los índices absolutos. En los componentes comparar token inicial, final completo y blanco previo. Contrastar las porciones resultantes también con `css_split_components`, `css_split_component_delimited` y `css_find_component_delimiter`.
- Para inline, obtener el texto tanto mediante DOM construido con operaciones como mediante HTML original con entidades, comillas, saltos y atributos vacíos. Comparar el valor publicado por el DOM antes de leerlo y las declaraciones resultantes. En C++ usar el DOM de autor existente y respetar la vida de las referencias.
- En `scripts/compare.py` comprobar esquema y orden, cantidades acotadas por la fuente, intervalos UTF-8, primer y último byte, relaciones entre recuentos y presencia frente a vacío. Validar indicadores y categorías cerradas, prefijos numéricos, intervalos crecientes y precedencia del límite de bytes. Acotar por separado el tamaño de las salidas decodificadas, que pueden crecer. Por ejemplo, `DecodeIdentifier` de una sola barra inversa produce tres bytes U+FFFD. Una cota de `3 × N` bytes decodificados por intervalo de `N` bytes es suficiente en estos decodificadores. Contemplar el factor dos del hexadecimal, los campos fijos y la suma de todos los textos de cada fila.
- Rechazar un intervalo publicado con índices negativos, fuera de rango o en medio de un escalar, incluso si los tres canales coinciden. Distinguirlo de una consulta inválida a `TokenAt`, que en las pruebas propias de Nexo debe devolver `None` sin pasar un índice inválido al lector C++.
- Leer catálogo, referencia, `run` y `build` por flujo y comparar los dos modos por separado. Exigir igualdad exacta de filas, separadores y salto final. Mostrar etapa, modo, caso, operación, fila y ambos resultados. No calcular en Python los resultados semánticos del lexer.
- Mantener por serie los 45 controles negativos de `scripts/compare.py` y las 40 copias inválidas de `scripts/match_negative.py` de la etapa 8. Añadir al menos 16 alteraciones independientes de nombre, valor, original, prioridad, identidad de propiedad personalizada, presencia de referencia, validez pendiente, extremo de intervalo, orden de segmento, recuento mal formado, recuento vacío, categoría de token, recuperación al fin, prefijo numérico, blanco previo y ausencia frente a vacío. Exigir que todas se ejecuten y detecten la diferencia esperada. Fijar en el script el total de controles de filas, como mínimo 61 por serie, y verificar aparte los controles de copias inválidas.
- En copias pequeñas del catálogo y salidas probar además ID repetido, operación desconocida, hexadecimal inválido, UTF-8 inválido, índice publicado fuera de rango o dentro de un escalar, cantidades excesivas, filas extra, desorden, sección ausente o vacía, truncamiento y falta del salto final. Incluir corrupción individual de `run` y `build` y corrupción simultánea de los tres canales para comprobar el esquema.

### Serie habitual

1. Incorporar los 91 casos de `test_pending_declaration_syntax.cpp` y los casos representables de `test_important_tokens.cpp`. De sus 456 comprobaciones, 455 se pueden representar en `String`. El caso con el byte inválido `FF` se mantiene en el original. Verificar en las fuentes fijadas los tamaños de las tablas de prioridad, con 27 marcadores válidos, 11 cargas, 38 inválidos, 13 valores atómicos y 22 mal formados antes de proyectarlos.
2. Cruzar los 41 fragmentos de `test_css_variable_boundaries.cpp:94-99` por parejas, incluyendo la concatenación literal como entrada léxica y cada fragmento separado. Cubrir CDO, CDC, `--`, funciones, dimensiones, porcentajes, barras inversas finales, escapes hexadecimales con CR y CRLF, URL y cadenas opacas. La comparación de esta etapa es de tokens y componentes.
3. Barrer los 128 bytes ASCII en posiciones iniciales y de continuación de nombres, valores, cadenas y URL mediante texto UTF-8 válido. Añadir Unicode compuesto y descompuesto, É/é, I turca, emoji, guiones escapados, U+0000, límites de escalares, sustitutos, séptimo dígito literal, espacios escapados, NUL interno y saltos LF, CR, FF y CRLF.
4. Probar nombres `--Brand`, `--brand`, `--\6A`, `--j`, `\2d\2d Brand`, `--`, `\57 IDTH`, nombres desconocidos y nombres con `:`, `;`, `,`, paréntesis o llaves escapadas. Conservar valores de caja mixta y declaraciones duplicadas. Cubrir prioridades con comentarios, escapes, caja mixta, texto residual, marcadores anidados y marcadores repetidos.
5. Incluir propiedades ordinarias vacías, personalizadas vacías y personalizadas solo con anotación. Comparar enmascarado de comentarios multibyte con LF y CR, comentarios en URL y cadenas, `--x:1/*abierto`, `--x:1 !important/*abierto`, `content`, las dos formas de backdrop y valores con `/**/` entre tokens. Probar nombre inválido seguido de una declaración recuperable, cierre desparejado, función abierta al fin y `;` contenido dentro de ella.
6. Cruzar presencia y validez de `var()`, incluida referencia válida, referencia inválida, fuente sin referencia válida y fuente sin referencia inválida. Incluir fallbacks vacíos, anidados y con comas, llaves exteriores, comentarios incompletos, URL malas, llamadas con nombre escapado, `var(--x, !important)` y `var(--x, f(!;))`.
7. Contrastar las entradas de los decodificadores de `test_css_variable_strings.cpp:153-198,386-436` y `test_background_layers.cpp:23-75`. Incluir cadenas vacías, URL vacías, comillas alternas, barras, escapes que generan otra barra y puntuación literal, errores tras un prefijo válido y entradas que no deben decodificarse dos veces.
8. Extraer los 11 cuerpos originales de `examples/dotnet/RegistrationApp/Views/RegistrationView.view.css`, conservando los blancos. La fuente fijada contiene 45 declaraciones. Comprobar los 11 cuerpos por separado y también la integración con los 11 preámbulos de la etapa 8 y su HTML, obteniendo anfitriones mediante `ui.selector`. Los selectores `.submit-button` y `.submit-button.highlighted` pueden dar cero anfitriones en el HTML sin interpolar, donde la clase contiene `{{ ClaseBoton }}`. Comprobar sus declaraciones de todos modos.
9. Probar en ambos modos documentos diferentes, elemento separado, atributo cambiado, identidad antigua tras `ReplaceHtml`, ausencia, vacío, referencia retenida tras destruir el documento y lectura repetida sin mutaciones. Comparar `TokenAt("xvar(--x)", 1)` con el lector C++ iniciado en 1 y verificar que `HasVariable("xvar(--x)")` sea falso. Probar otras posiciones válidas dentro de tokens con Unicode. En Nexo probar índices negativos, de continuación, posteriores al fin y el máximo de `I64`.
10. Añadir pruebas internas `Test…` sobre UTF-8 y escapes, límites y colas de token, pilas de componentes, fases pendientes, enmascarado y publicación atómica. Exigir en `nexo test` los nombres de las 12 pruebas anteriores y de las nuevas. Conservar en particular `selector.conditions.TestMatchOrdinals`, `selector.evaluation.TestMatchColumns` y `selector.evaluation.TestMatchHasBoundary`.

### Serie ampliada

Conservar la serie habitual y sumar al menos **5 000 fuentes distintas** de tamaño acotado con semilla documentada, por ejemplo `927031`. Combinar nombres normales y escapados, funciones, bloques, declaraciones, comentarios, cadenas y URL con mutaciones, truncamientos en fronteras UTF-8 y cambios de delimitadores. Comprobar que haya éxitos, errores y recuperación efectiva. Evitar que el generador dependa del comportamiento del programa Nexo.

Añadir las siguientes cargas, construidas con `Repeat` o búferes. Comparar con el original cuando se trate de lectores iterativos. Para los límites grandes se admiten recetas de entrada compartidas y resultados resumidos, comprobando internamente todos los elementos sin volcar el texto entero.

| Carga | Comprobaciones mínimas |
|---|---|
| 16 777 215, 16 777 216 y 16 777 217 bytes | Éxito, éxito y rechazo. Incluir un NUL temprano seguido de más de 16 MiB y un NUL exactamente en el límite. |
| 65 535, 65 536 y 65 537 segmentos | Aceptación exacta y rechazo atómico al exceder. Probar segmentos mal formados y valores ordinarios vacíos que consumen presupuesto, junto con segmentos de blancos o comentarios que no lo consumen. |
| 20 000 niveles de bloques equilibrados | Validación, componentes y prioridad sin recursión de entrada ni de liberación. Repetir con cierre incorrecto y aperturas pendientes al fin. |
| 10 000 invocaciones de `var()` anidadas | Fallback válido, nombre interior ausente, error interior y recuperación permitida al fin. Verificar detección y validación por separado. |
| 10 000 componentes y delimitadores exteriores | Porciones, índices finales, blancos previos y orden completos. Incluir delimitador temprano seguido de componente inválido. |
| 200 000 bytes de nombre, comentario o URL y 45 000 escapes consecutivos | Progreso, decodificación exacta, ausencia de truncamiento artificial y comportamiento lineal sin crear una lista o cadena por escalar. |

Medir el tiempo de pared y el pico residente del consumidor ampliado y al menos una carga aislada de lectura. Registrar tamaño, modo, unidad, entorno y alcance de la medición. Examinar reservas y copias mediante `nexo check --costs` y confianza mediante `nexo check --trust`. Confirmar que `TokenAt` y `HasVariable` no reservan. Identificar las reservas del enmascarado, las pilas, los decodificadores y los resultados. No imponer umbrales de segundos dependientes del equipo.

## Integración, ejemplo y cierre

Preservar `bash scripts/check.sh`, `--stress` y `--both`. Compilar una vez el consumidor optimizado y compartir los objetos originales y las comprobaciones independientes de las entradas. En cada serie generar una vez el catálogo, la referencia y la entrada agregada. Ejecutar una vez `nexo run --no-hot` y una vez el binario compilado. Mantener las huellas SHA-256 por canal y serie, los controles negativos y las validaciones anteriores. Fijar en el script los recuentos nuevos verificados de casos y filas.

Conservar los recuentos por etapa y modo de `scripts/check.sh`, confirmados en la [validación de la etapa 8](../../VALIDACION.md). Excluir las cabeceras de sección. Mantener las 3 200 consultas aleatorias de coincidencia de la serie ampliada con semilla `827031`.

| Serie | Filas de etapas 1–7 | Consultas de etapa 8 | Filas de etapa 8 | Total de etapas 1–8 |
|---|---:|---:|---:|---:|
| Habitual | 129 995 | 2 248 | 10 368 | 140 363 |
| Ampliada | 474 523 | 5 448 | 30 068 | 504 591 |

Actualizar `README.md` con el enlace al plan, la API, el ámbito, los ejemplos de recuperación y los costes. Añadir a ese archivo y a `scripts/examples.py` un noveno ejemplo de consumidor aislado. En `<p id='m' style='--Ink:#123; COLOR:var(--Ink) !important'></p>` obtener `m` mediante el DOM, llamar a `declaration.Inline` e imprimir la cantidad y los campos de la segunda declaración. Exigir la salida `2 color var(--Ink) true true true` para cantidad, nombre, valor, prioridad, presencia de variable y validez pendiente. Comprobar individualmente los nueve ejemplos publicados y ejecutarlos juntos en ambos modos sin AetherUI. Mantener los cuatro rechazos de propiedad y privacidad existentes, uno `NX-E0201` y tres `NX-E1308`.

B debe revisar el plan y emitir `PASS` explícito sobre la huella de la versión vigente antes de que C implemente en contexto limpio. D repetirá de manera independiente la revisión y la validación completa de la implementación vigente. Para C y D, `--both` cubre las dos series. Si cambia el contrato o el alcance, devolver el plan a A y B.

Desde la raíz, efectuar las comprobaciones siguientes.

```bash
export PATH=/workspace/scratch/target/release:$PATH TMPDIR=/workspace/scratch
command -v nexo
nexo version
cat nexo.rev
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
sha256sum docs/etapas/09-declaraciones-plan.md
(cd tests && nexo lock)
git diff -- tests/nexo.lock
nexo fmt . --check
nexo check --costs
nexo check --trust
AETHER=../AetherUI CXX=g++ bash scripts/check.sh --both
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

El bloqueo solo se actualiza durante la implementación de C o en una copia de comprobación. D debe verificar el bloqueo publicado mediante `nexo lock --check` desde `tests`. Si `origin/main` de Nexo diverge de `nexo.rev`, revisar la guía y los cambios, construir en una copia aislada y repetir las reproducciones y series con el binario correspondiente según `AGENTS.md`.

Exigir cero diferencias por modo, éxito efectivo de las pruebas internas y originales, rechazo de todos los controles negativos y conservación de las comprobaciones de las ocho etapas anteriores. Registrar en `VALIDACION.md` revisiones, huellas del plan aprobado y del paquete probado, entorno, comandos, registros de enlace, cobertura parcial identificada, recuentos, semillas, mediciones, costes, confianza, alternativas y enlaces a las incidencias. Verificar que los originales permanecen intactos. Cualquier comprobación bloqueada sigue pendiente.
