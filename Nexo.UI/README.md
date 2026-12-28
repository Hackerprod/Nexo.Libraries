# Nexo.UI

Biblioteca en Nexo puro para calcular [geometría y espacios de una caja](PLAN.md), resolver [Flexbox en el eje principal](docs/etapas/02-flex-plan.md), analizar [longitudes CSS y `calc()`](docs/etapas/03-longitudes-plan.md) y [colores CSS](docs/etapas/04-color-plan.md), editar el [DOM](docs/etapas/05-dom-plan.md), [analizar HTML](docs/etapas/06-html-plan.md), [compilar selectores CSS](docs/etapas/07-selectores-plan.md), [evaluarlos sobre el DOM](docs/etapas/08-coincidencias-plan.md), [leer declaraciones CSS y estilos en línea](docs/etapas/09-declaraciones-plan.md), [resolver propiedades personalizadas por ámbito](docs/etapas/10-variables-plan.md), [evaluar consultas de medios](docs/etapas/11-medios-plan.md) y [elegir declaraciones por elemento](docs/etapas/12-cascada-plan.md). La aplicación aporta las medidas intrínsecas, el orden de los hijos y el contexto de resolución. La colocación en pantalla y el dibujo quedan fuera de estas doce etapas.

## Uso local

El repositorio `Nexo.Libraries/` contiene el paquete autónomo `Nexo.UI/`. Su [manifiesto](nexo.toml) publica `ui` 0.1.0 con raíz [ui.n](ui.n) y sin dependencias de otras bibliotecas. Ejecuta las órdenes de tu aplicación en su propia carpeta. Las comprobaciones del paquete parten de `Nexo.Libraries/Nexo.UI/`, salvo cuando se indica la raíz Git `Nexo.Libraries/`.

Para una aplicación `demo/` al lado del clon `Nexo.Libraries/`, crea `demo/nexo.toml` con este contenido. Si la aplicación ya existe, conserva su configuración y añade solo la dependencia.

```toml
[package]
name = "demo"
version = "0.1.0"
root = "main.n"

[dependencies]
ui = { path = "../Nexo.Libraries/Nexo.UI" }
```

Si extraes el paquete autónomo `Nexo.UI/` junto a `demo/`, usa esta ruta en la aplicación.

```toml
[dependencies]
ui = { path = "../Nexo.UI" }
```

Guarda el primer ejemplo en `demo/main.n`. Antes de compilar o ejecutar la aplicación, revisa su `nexo.lock`.

1. Ejecuta `nexo lock --check` desde `demo/`. La orden deja el archivo intacto. En una aplicación nueva devuelve 1 por falta de bloqueo. Si trasladas la dependencia, conserva una copia del bloqueo anterior, cambia solo `path` en el manifiesto y comprueba que el código 1 corresponde al cambio de ruta.
2. Tras revisar el cambio, ejecuta `nexo lock` y comprueba que terminó sin avisos. Vuelve a abrir `demo/nexo.lock` y verifica el formato 1, el paquete `ui` 0.1.0, la ruta elegida y el campo `checksum`. En esta revisión su valor es `sha256:f833ddea603cbdfe8ac63cde1823895320c454f9e609eda65fe20e6a2745dfc7`. Si solo trasladas la dependencia, la única línea distinta debe ser `path`.
3. Exige que `nexo lock --check` termine con 0 y guarda el bloqueo con tu aplicación. Revisa por separado cualquier cambio en las fuentes. Nexo 0.9.0 puede [anunciar solo la ruta cuando también cambia la huella](https://github.com/Hackerprod/Nexo/issues/45) o [devolver 0 con un aviso si no logró escribir el archivo](https://github.com/Hackerprod/Nexo/issues/46).

Este programa calcula el rectángulo interior de una caja con un relleno horizontal del 10 % por lado y 8 px arriba y abajo.

```nexo
use ui.box;
use ui.css;
use ui.css.Length;

fn Main() {
    let r = ui.Rect(F32(0), F32(0), F32(200), F32(80));
    let c = css.Context(r.Width, F32(16), F32(16), F32(800), F32(600), U32(4));
    let x = Length.Percent(F32(10));
    let y = Length.Px(F32(8));
    let padding = box.Resolve(box.Edges(x, y, x, y), c, false);
    let inner = ui.Deflate(r, padding);
    Print("{inner.X} {inner.Y} {inner.Width} {inner.Height}");
}
```

Ejecuta `nexo run` desde el consumidor. El origen esperado es (20, 8) y el tamaño es 160 × 64. El último argumento de `Context` expresa la escala en cuartos. Con 4, cada píxel conserva su valor. Solo se escala la parte absoluta de una longitud.

## Flexbox en el eje principal

Este programa reparte 200 px entre dos hijos y una separación de 10 px. Las bases suman 140 px. El primer hijo recibe los 50 px libres porque es el único con crecimiento positivo.

```nexo
use ui.flex;
use ui.flex.Basis;
use ui.flex.Error;

fn Main() {
    var first = flex.NewItem(Basis.Content(F32(60)));
    first.Grow = F32(1);
    let second = flex.NewItem(Basis.Length(Some(F32(80)), F32(50)));
    match flex.Resolve([first, second], Some(F32(200)), F32(10), false) {
        Ok(result) => {
            let line = result.Lines[0];
            Print("{line.Start}..<{line.End} {result.Items[0].Target} {result.Items[1].Target}");
        },
        Err(Error.NonFiniteHypothetical) => {
            Print("Hay una medida no finita");
        }
    }
}
```

La salida es `0..<2 110.0 80.0`. Cada línea delimita un intervalo de índices en el orden de entrada, con el extremo final excluido. `HypotheticalOuter` suma los tamaños hipotéticos, los márgenes y las separaciones de esa línea antes del reparto.

- Usa píxeles ya resueltos en `F32` para las medidas de caja de borde. `Decoration` suma relleno y borde. `Margins` suma los márgenes explícitos con su signo. Los factores `Grow` y `Shrink` carecen de unidad y empiezan en 0 y 1.
- `BaseSize` usa el tamaño especificado en `Basis.Auto` o la medida resuelta en `Basis.Length`. Si faltan o no son finitos, usa el contenido. Entrega `None` para una longitud indefinida, incluso si existe un valor provisional.
- Con `Min = None` se usa `AutomaticMinimum(item.AutoMin)`. Un contenedor desplazable tiene mínimo automático cero. `Max = None` deja libre el límite superior. El tamaño hipotético y el objetivo se ajustan a los límites y a la decoración. `InnerBase` conserva la base menos la decoración y puede ser negativa.
- `Resolve` admite una lista vacía. Con espacio disponible `None` o no finito, todos los hijos presentes quedan en una línea con objetivos iguales a sus bases y `Frozen = false`. Los márgenes no finitos cuentan como cero. El reparto de márgenes automáticos y el eje transversal quedan a cargo del consumidor.
- `HypotheticalSize` devuelve `Err(Error.NonFiniteHypothetical)` si la base recibida, la decoración o el contenido del mínimo automático no son finitos, o si un límite o sugerencia opcional es infinito. En esos opcionales `Some(NaN)` equivale a `None`. `Resolve` valida las bases después de resolverlas y propaga cualquier error sin devolver resultados parciales.

## Longitudes CSS y `calc()`

El análisis conserva las unidades hasta que se conoce el contexto. En este ejemplo el 50 % de 400 px menos 8 px da `192.0`.

```nexo
use ui.css;

fn Main() {
    let c = css.Context(F32(400), F32(16), F32(16), F32(1280), F32(720), U32(4));
    match css.ParseLength("calc(50% - 8px)") {
        Some(length) => {
            match css.Resolve(length, c) {
                Some(px) => {
                    Print(px);
                },
                None => {
                    Print("Longitud automática o fuera de rango");
                }
            }
        },
        None => {
            Print("Longitud inválida");
        }
    }
}
```

- `ParseLength(text)` acepta `auto` en minúsculas, un literal o un `calc()` dimensional. Un literal sin unidad se interpreta como píxeles. Un resultado numérico como `calc(0)` se rechaza. `None` indica fallo y `Some(Length.Auto)` es un análisis válido. Tanto esta función como `ParseLengthWith(text, allowNestedCalc)` leen hasta el primer byte NUL.
- `ParseNumericLiteral(text)` conserva el tipo en `Value`, como `Numeric.Number(F64)` o `Numeric.Dimension(Length)`. `Original` guarda el valor en `F64` previo a la conversión a `F32`. Por ejemplo, `-1e-46px` conserva un original negativo aunque se guarde como −0 px. Cada propiedad puede aplicar sus propios límites después del análisis.
- `LengthFromUnit(ident, value)` exige un identificador completo sin recortar y un `F32` finito. Reconoce `px`, `em`, `rem`, `vw`, `vh`, `vmin` y `vmax` sin distinguir mayúsculas ASCII. Las cuatro unidades de ventana admiten los prefijos `d`, `s` y `l`. Los analizadores admiten también `%` pegado al número.
- `ParseCalc(text, allowNestedCalc)` requiere la llamada completa y conserva números en `F64` o dimensiones en `Length.Linear`. Las operaciones redondean cada coeficiente a `F32` en cada paso. `vmin` y `vmax` y sus alias quedan fuera de `calc()`. Esta función, `ParseNumericLiteral` y `LengthFromUnit` usan el texto completo, incluido cualquier NUL.

Se admiten paréntesis de agrupación. Para aceptar llamadas anidadas a `calc()`, usa `true` en `ParseCalc` o `ParseLengthWith`. `ParseLength` deja desactivado ese anidamiento. Los operadores binarios `+` y `-` necesitan blancos CSS a ambos lados. Los comentarios pueden separar tokens de la expresión, pero sus blancos internos no cuentan. Solo se suman o restan valores de la misma clase. Para multiplicar hace falta al menos un número y para dividir se exige un divisor numérico distinto de cero. Los literales admiten punto decimal, signo y exponente. Se rechazan los valores no finitos y se sigue el comportamiento de glibc en el límite inferior de `F64`, detallado en el [plan de análisis](docs/etapas/03-longitudes-plan.md).

## Colores CSS y `currentColor`

Usa `ui.RgbaFromBytes(r, g, b, a)` para convertir cuatro bytes a canales `R`, `G`, `B` y `A` en `F32` entre 0 y 1. El alfa se conserva por separado. Por ejemplo, `#f000` tiene rojo 1 y alfa 0. Los tres analizadores devuelven `None` ante una entrada inválida. `transparent` es un color concreto válido.

| Entrada | Cuándo usarla | Límites del texto |
| --- | --- | --- |
| `css.ParseRgba(text)` | Para obtener un `ui.Rgba` concreto. | Lee hasta el primer NUL. Omite solo espacios y tabuladores iniciales. Deben quedar de 1 a 127 bytes UTF-8, sin recorte final. |
| `css.ParseLegacyRgbaStrict(text)` | Para exigir `rgba(r,g,b,a)` con cuatro valores y comas. | Rechaza NUL. Admite blancos CSS y comentarios cerrados alrededor de la función. Solo la función cuenta para el máximo de 127 bytes. |
| `css.ParseColor(text)` | Para conservar `css.Color.CurrentColor` o un `css.Color.Concrete` hasta la resolución. | Lee hasta el primer NUL, recorta espacio, tabulador, CR y LF en ambos extremos y admite el símbolo o un color concreto de hasta 127 bytes. |

El ejemplo resuelve un fondo primero para un elemento con texto rojo al 25 % de alfa y después para un descendiente con texto azul de alfa cero. Imprime `1.0 0.25 1.0 0.0`.

```nexo
use ui.css;

fn Main() {
    let blue = ui.RgbaFromBytes(0, 0, 255, 0);
    let red = css.ParseRgba("rgb(255 0 0 / 25%)").Or(blue);
    match css.ParseColor("currentColor") {
        Some(background) => {
            let parent = css.ResolveColor(background, red);
            let child = css.ResolveColor(background, blue);
            Print("{parent.R} {parent.A} {child.B} {child.A}");
        },
        None => {
            Print("Color inválido");
        }
    }
}
```

Para fondos, bordes y sombras, aporta el color de texto final del elemento, incluidos los cambios de `text-fill-color` y su alias. Para `color: currentColor`, aporta el color de partida, normalmente heredado. La resolución copia los cuatro canales del valor concreto o del contexto, sin aplicar opacidad. Un concreto igual al color del padre conserva su valor aunque cambie el contexto.

Se admiten los 148 nombres CSS, `transparent`, las cuatro formas hexadecimales y `rgb`, `rgba`, `hsl` y `hsla`. Se ignoran mayúsculas ASCII. Con comas, los tres componentes RGB deben usar todos números o todos porcentajes. Sin comas se admiten mezclas, `none` como cero y alfa opcional tras `/`. En HSL el tono admite grados sin unidad o `deg`, `grad`, `rad` y `turn`. La saturación y luminosidad se miden sobre 100 y, con comas, requieren `%`. La parte numérica de un porcentaje ocupa como máximo 31 bytes.

Los canales de las funciones se redondean directamente a `F32` antes de escalar y recortar. Se conservan los subnormales finitos y se rechazan los desbordamientos. El tono se convierte a grados en `F64` y se reduce a un giro antes de pasar a `F32`. Las reglas completas y los límites de la etapa están en el [plan de color](docs/etapas/04-color-plan.md).

## Documento y árbol DOM

El [módulo `ui.dom`](docs/etapas/05-dom-plan.md) permite construir y editar documentos a mano. El ejemplo busca un botón por ID, cambia su clase y lo separa del documento. Imprime `Guardar true false`. El nodo y su texto siguen disponibles tras la separación.

```nexo
use ui.dom;

fn Main() -> Result<(), I64> {
    var d = dom.NewDocument();
    let root = dom.Root(d);
    let button = dom.CreateElement(edit d, "BUTTON");
    let text = dom.CreateText(edit d, "Guardar");
    dom.SetAttribute(edit d, button, "ID", "save").OrErr(1)?;
    dom.AppendChild(edit d, button, text).OrErr(1)?;
    dom.AppendChild(edit d, root, button).OrErr(1)?;
    let found = dom.ElementById(d, "save").OrErr(1)?;
    dom.SetAttribute(edit d, found, "class", "primary").OrErr(1)?;
    dom.RemoveChild(edit d, root, found).OrErr(1)?;
    let label = dom.TextContent(d, text).OrErr(1)?;
    Print("{label.Value} {dom.HasClass(d, found, "primary")} {dom.IsConnected(d, found)}");
    return Ok(());
}
```

Cada `Document` es dueño de todos sus nodos, incluidas las ramas separadas. Préstalo con `view` para leer o `edit` para cambiarlo y usa `move` para transferir la propiedad. Al terminar su vida se libera el bosque completo. Los identificadores `Node` se pueden copiar, comparar y usar como claves de mapa. Siguen siendo válidos al mover el documento o reordenar el árbol. `IsValid` comprueba la pertenencia al documento y `IsConnected` exige además un camino hasta su raíz.

| Operación | Resultado |
| --- | --- |
| `NewDocument`, `Root`, `Version` | Documento vacío, raíz de tipo `Kind.Document` y versión 0. La edición manual mantiene esa versión. |
| `CreateElement`, `CreateText`, `CreateComment` | Nuevo nodo sin padre. `NodeKind` distingue `Element`, `Text` y `Comment`. `StyleNodeId` da 0 para la raíz y números consecutivos desde 1 por orden de creación, independientes del atributo `id`. |
| `Parent`, `ChildCount`, `Child`, `IndexInParent` | Navegación en tiempo constante. Las posiciones empiezan en 0 e incluyen textos y comentarios. Un índice fuera de rango devuelve `None`. |
| `AppendChild`, `RemoveChild` | Mover al final, incluso dentro del mismo padre, o separar un hijo directo conservando su rama. Se admite cualquier tipo de padre. |
| `DocumentElement`, `Body`, `ElementById` | El primer `html` directo o, en su defecto, el primer hijo de la raíz. Para `body` o un ID exacto y no vacío, el primer elemento conectado en preorden actual. |
| `TextContent`, `TagName` | Texto propio, vacío en documento y elemento, y etiqueta solo para elementos. |
| `SetAttribute`, `Attribute`, `HasAttribute` | Asignar o sustituir por nombre, leer y comprobar presencia. Se admiten nombres y valores vacíos. `AttributeCount`, `AttributeName` y `AttributeValue` enumeran por nombre canónico en orden de bytes UTF-8. |
| `HasClass` | Token completo no vacío y sensible a mayúsculas. Solo separan espacio, tabulador, LF, FF y CR. |
| `IsRequired`, `IsDisabled`, `IsFocusable`, `CheckableKind` | Los dos primeros comprueban presencia. Son enfocables `input`, `button`, `textarea`, `select` y los elementos con `tabindex`, aun deshabilitados. Para `input` se reconoce el tipo `Checkbox` o `Radio` sin recortar blancos e ignorando mayúsculas ASCII. |
| `State`, `SetState` | Leer o reemplazar los 32 bits de cualquier nodo. `SetState` indica si cambiaron. Combina `StateNone`, `StateHover`, `StateActive`, `StateFocus` y `StateInvalid` con `BitOr`. |

Todas las entradas de texto terminan en el primer NUL. Solo se convierten A–Z a minúsculas en nombres de etiqueta y atributo. Las operaciones de edición manual conservan literalmente los valores, incluidos blancos, saltos de línea y entidades. Las consultas de cadenas dan `Option<Shared<String>>`. El valor en `.Value` sigue disponible al sustituir el atributo o liberar el documento. `None` indica ausencia, incluso cuando una cadena vacía sería válida.

**Memoria de los valores manuales.** `CreateText`, `CreateComment` y el valor de `SetAttribute` pueden compartir el almacenamiento del argumento íntegro. Esto permite asignar el mismo texto a muchos nodos sin duplicar sus bytes. Cada alta o sustitución crea su propio `Shared<String>`. Las lecturas de la misma celda comparten ese envoltorio. Con NUL se guarda una copia independiente del prefijo.

Un valor íntegro de `SliceBytes` o `Replace` puede conservar una reserva del llamador mucho mayor que los bytes visibles. Para reutilizarlo en varias altas, prepara una vez `let propio = "".Concat(valor);` y pasa `propio` a cada una. Si quieres reutilizar solo el prefijo anterior al NUL, recórtalo antes de esa copia. Las etiquetas y los nombres de atributo ya tienen almacenamiento propio.

Un identificador ajeno da `None`, cero en las cuentas y `false` en los predicados. Lo mismo ocurre al consultar propiedades exclusivas de elemento en los demás tipos. Los errores de edición son `Error.InvalidNode`, `NotElement`, `RootAsChild`, `Cycle` y `NotChild`. Los rechazos dejan el bosque intacto. Todas las operaciones garantizan `no_io`. Las consultas, `SetState` y `RemoveChild` garantizan además `no_alloc`.

Este árbol solo contiene nodos del autor. Los pseudo-elementos generados y los envoltorios de distribución quedan para etapas posteriores.

## Analizar y reemplazar HTML

El [analizador de HTML](docs/etapas/06-html-plan.md) construye el mismo tipo de documento que se puede editar a mano. El ejemplo guarda el texto del primer hijo antes de reemplazar el árbol. Imprime `Café & té 2 false`.

```nexo
use ui.dom;

fn Main() -> Result<(), I64> {
    var d = dom.ParseHtml("<p ID='pedido'>Caf&eacute; &amp; té</p>");
    let item = dom.ElementById(d, "pedido").OrErr(1)?;
    let child = dom.Child(d, item, 0).OrErr(1)?;
    let label = dom.TextContent(d, child).OrErr(1)?;
    dom.ReplaceHtml(edit d, "<p id='pedido'>Agua</p>");
    Print("{label.Value} {dom.Version(d)} {dom.IsValid(d, item)}");
    return Ok(());
}
```

- `ParseHtml(source)` devuelve por transferencia un documento en versión 1. `ReplaceHtml(edit d, source)` sustituye todo su contenido y suma una versión, incluso con la misma fuente, una cadena vacía o una etiqueta incompleta. La edición ordinaria conserva esa versión. Ambas funciones garantizan `no_io`.
- Al reemplazar, vuelve a obtener `Root(d)`. Se conservan sus 32 bits de estado. Los demás nodos nuevos empiezan sin bits activos y los números de estilo vuelven a empezar en 1. Los identificadores anteriores, incluida la raíz y las ramas separadas, pasan a ser inválidos. Editar con ellos da `Error.InvalidNode`. Las cadenas `Shared<String>` obtenidas antes siguen disponibles aunque cambie la fuente o se libere el documento.
- Se lee UTF-8 hasta el primer NUL. CRLF y CR se convierten en LF antes de reconocer las marcas. Se decodifican una vez las referencias numéricas y los 251 nombres admitidos por AetherUI con punto y coma en texto, atributos, `title` y `textarea`. Los comentarios, `style` y `script` conservan las referencias literales. En `pre`, `listing` y `textarea` se omite como máximo un LF inicial elegible.
- Un texto, comentario, nombre o valor de atributo que conserves al soltar el documento ocupa espacio proporcional a sus propios bytes. Esto incluye el texto sin marcas que abarca toda la entrada. Guardar los resultados de varias lecturas independientes del mismo HTML puede requerir una copia por lectura.
- En una apertura gana el primer atributo de cada nombre canónico. `SetAttribute` permite sustituirlo después. La barra de `<x a=b/>` pertenece al valor. En `<x a=b />` cierra el elemento. Una apertura truncada se descarta completa. El analizador conserva los nodos ya confirmados y admite varios hijos directos de la raíz.
- Se reproduce el subconjunto de AetherUI, con clasificación ASCII explícita. No se añaden envoltorios implícitos, no se ejecutan scripts y no se sanea el contenido. No ofrece conformidad HTML5 completa ni recuperación ante el agotamiento de memoria.

## Compilar selectores CSS

El [módulo `ui.selector`](docs/etapas/07-selectores-plan.md) prepara los selectores para su lectura de derecha a izquierda. El ejemplo entrega el texto previo a la llave de una regla. AetherUI admite `::placeholder` en el preámbulo y omite esa rama. La primera rama conserva el ID del botón, su especificidad y el enlace al formulario. El programa imprime `true 1 save 1 1 2`.

```nexo
use ui.selector;

fn Main() -> Result<(), I64> {
    let report = selector.CompilePrelude("form > button#save.primary, input::placeholder ");
    let list = report.Selectors.OrErr(1)?;
    let button = selector.At(list, 0).OrErr(1)?;
    let info = selector.Info(button);
    let id = info.Anchor.Id.OrErr(1)?;
    let spec = info.Specificity;
    Print("{report.Discarded} {selector.Count(list)} {id.Value} {spec.Ids} {spec.Classes} {spec.Types}");
    return Ok(());
}
```

| Entrada | Resultado y tratamiento de errores |
| --- | --- |
| `Compile(source)` | `Option<Selector>` para una sola rama completa. Solo esta entrada guarda en `Info(s).Source` el texto efectivo, incluidos comentarios y blancos. |
| `CompileList(source)` | `Report` con las ramas válidas en orden, incluidas las repetidas. Exige al menos una. |
| `CompilePrelude(source)` | `Report` para una regla completa. Un error invalida la lista entera. Se omiten las ramas admitidas sin soporte de evaluación. Si todas son omitibles, hay una lista válida vacía. |
| `CompileStrictProfile(source)` | `Option<SelectorList>` del perfil H5. Exige listas válidas y no vacías en todos los niveles. Rechaza NUL, más de 65 536 bytes UTF-8 o más de 32 funciones lógicas anidadas por ruta. |
| `ProfileSupported(source)` | `Bool` que indica si la compilación estricta tiene éxito. |

Las tres primeras entradas leen hasta el primer NUL y carecen de los límites de bytes y profundidad del perfil. Una fuente efectiva de longitud cero falla sin descartar ramas. `Report.Selectors = None` indica fallo sin resultado parcial. `Discarded` señala cualquier rama omitida o inválida visitada, incluso dentro de otra rama o si se rechaza la lista. Salvo en el perfil estricto, `:is` y `:where` se recuperan localmente y conservan el argumento aunque esté vacío. `:not` y `:has` exigen una lista íntegra y prohíben pseudo-elementos en sus argumentos. En un preámbulo, un `:has` relativo como `:has(> img)` puede volver omitible la rama tras validarla.

- `Count` y `At` recorren las ramas. `StepCount` y `StepAt` recorren cada selector desde el sujeto en la posición 0. `Relation` indica el combinador hacia el paso siguiente y acaba en `Combinator.End`. `TypeName` da `None` tanto para el universal como para un tipo ausente.
- Cada paso conserva las categorías en su orden original. Usa `IdCount` y `IdAt`, `ClassCount` y `ClassAt`, `AttributeCount` y `AttributeAt`, `PseudoCount` y `PseudoAt`. Los índices son `I64` desde cero y los accesos fuera de rango devuelven `None`. `Attribute` distingue valor ausente, valor vacío, operador, modo de comparación de mayúsculas y política HTML predeterminada. `Pseudo` conserva el bit de estado, el par An+B o la lista anidada cuando corresponde.
- `Info` devuelve el pseudo-elemento terminal, el calificador de barra, las dependencias `Dep…`, la especificidad y el anclaje. `Compare` ordena primero por IDs, luego por clases y después por tipos. `:where` suma cero y las demás funciones lógicas suman la mayor terna conservada. Las dependencias combinan todas las ramas conservadas, incluidas las de `:where`. El anclaje reúne el primer ID directo, la primera clase directa y el tipo del sujeto. `IsUniversal` exige que falten las tres claves.
- La compilación garantiza `no_io`. Las consultas de metadatos y pasos garantizan además `no_alloc` y tienen coste constante. `SelectorList`, `Selector` y `Step` son referencias opacas copiables. Una sola referencia retiene toda la compilación, incluidas las ramas hermanas. Solo el selector exterior de `Compile` guarda en `Info(s).Source` una copia de toda la fuente efectiva, incluidos blancos y comentarios. Las ramas lógicas, listas, preámbulos y el perfil estricto carecen de esta fuente. Los textos `Shared<String>` se leen con `.Value`. Un texto aislado de un paso o del anclaje sobrevive por sí solo al soltar la última referencia a la compilación. Modificar una copia con `PrepareUnique` conserva los datos originales.

La lectura sigue el subconjunto de AetherUI. Solo se convierten A–Z a minúsculas en tipos, nombres de atributo y pseudos. Se conservan las mayúsculas en IDs, clases y valores. Los caracteres Unicode se guardan sin normalización. La compilación es iterativa, sin recursión por nivel lógico. La creación de contenido generado, las hojas completas y la cascada quedan fuera de esta API.

## Evaluar selectores sobre el DOM

Con [estas consultas](docs/etapas/08-coincidencias-plan.md) puedes comprobar un elemento concreto o buscar los anfitriones de una o varias ramas. Este menú contiene un comentario entre los dos elementos de la lista. `save` sigue siendo el segundo elemento y su hermano anterior cumple `.item`. La unión devuelve `menu` y `save`, en ese orden, aunque `#save` aparezca dos veces. El programa imprime `true 2 true`.

```nexo
use ui.dom;
use ui.selector;

fn Main() -> Result<(), I64> {
    let d = dom.ParseHtml("<ul id='menu'><li class='item'></li><!--x--><li id='save' class='item'></li></ul>");
    let menu = dom.ElementById(d, "menu").OrErr(1)?;
    let save = dom.ElementById(d, "save").OrErr(1)?;
    let item = selector.Compile("ul > li.item:nth-child(2)").OrErr(1)?;
    let rules = selector.CompileList("#menu:has(.item + #save),#save,#save").Selectors.OrErr(1)?;
    let hit = selector.Matches(d, save, item);
    let nodes = selector.FindAllAny(d, dom.Root(d), rules);
    Print("{hit} {nodes.Len()} {nodes == [menu, save]}");
    return Ok(());
}
```

| Consulta en `ui.selector` | Resultado |
| --- | --- |
| `Matches(d, n, s)` | `Bool` para un `Selector`. |
| `MatchesAny(d, n, list)` | `Bool` para la disyunción de una `SelectorList`. |
| `FindAll(d, root, s)` | `List<dom.Node>` con los anfitriones de una rama. |
| `FindAllAny(d, root, list)` | `List<dom.Node>` con la unión de todas las ramas. |

Las cuatro funciones reciben sus argumentos por `view` y garantizan `no_io`. Solo pueden coincidir elementos. Una lista vacía o una referencia de nodo inválida dan falso o una lista vacía. Una compilación fallida se distingue antes de consultar por su `None`. Para tratar cada acierto por separado recorre `Count` y `At` y usa `Info` sobre la rama. Por ejemplo, `div::before` comprueba el `div`. El pseudo-elemento y el calificador se leen en `Info`. No se crea contenido ni se elige una declaración ganadora.

La búsqueda incluye `root` y visita su subárbol en preorden, una vez por identidad. El contexto de cada candidato abarca toda la componente, incluidos los antepasados y hermanos que quedan fuera del intervalo. También se puede partir de una rama separada. `dom.Root(d)` solo alcanza la parte conectada. Los identificadores devueltos conservan el orden del momento de la búsqueda. Tras una edición, vuelve a consultar para ver los cambios. `ReplaceHtml` invalida incluso la raíz anterior.

- Los IDs y las clases se comparan exactamente. Para valores de atributo rigen `CaseMode` y la clasificación HTML compilada. El plegado afecta solo a A–Z. Los estados proceden de los bits de `dom.State`. La presencia de un atributo o el foco de un hijo no derivan bits adicionales.
- Los ordinales cuentan hermanos elementos desde uno. Un elemento sin padre es raíz, primero y último, pero falla `:only-child`. `:empty` ignora comentarios y texto vacío. Un blanco basta para que falle.
- En `:has`, tanto el inicio como el final de la rama deben quedar estrictamente bajo el sujeto. En `body > section > i`, el `section` cumple `:has(i)` y `:has(:is(body i))` pero falla `:has(body i)`. `:is`, `:where` y `:not` evalúan sus argumentos por separado en el nodo actual. Una lista extraída de un argumento se puede consultar independientemente.

Un cotejo puntual de un solo compuesto con tipo, IDs, clases, atributos o estados trabaja directamente sobre el nodo. Las búsquedas y los cotejos estructurales preparan la componente una vez por llamada. Para `N` nodos, `S` pasos, términos y ramas alcanzables, `L` bytes de patrones largos con tabla de prefijos y `R` resultados, el trabajo estructural amortizado es `O(N × (S + 1) + L + R)`. Se añade el coste de consultar atributos, comparar y recorrer bytes y calcular hashes. Se supone coste esperado constante por operación del mapa de primeros tipos, aparte del coste de las claves.

El evaluador conserva la mayor profundidad de inicio de cada camino. Cada relación propaga esas marcas en una o dos pasadas y `:has` las acumula en preorden inverso. El plan es plano. Al resolver primero el subárbol que necesita más columnas, solo un empate requiere una adicional. Cada aumento duplica como mínimo el número de hojas. El espacio temporal y la salida ocupan `O(S + L + N × (1 + log(S + 1)) + R)`. No hay garantía de recuperación ante agotamiento de memoria.

## Etapa 9 · Declaraciones CSS y estilos en línea

Usa `declaration.Parse(source)` para leer el cuerpo de una regla sin las llaves exteriores. Con `declaration.Inline(d, n)` puedes leer el atributo `style` de un elemento. El DOM ya ha resuelto las entidades HTML. Este ejemplo imprime `2 color var(--Ink) true true true`.

```nexo
use ui.dom;
use ui.declaration;

fn Main() -> Result<(), I64> {
    let d = dom.ParseHtml("<p id='m' style='--Ink:#123; COLOR:var(--Ink) !important'></p>");
    let n = dom.ElementById(d, "m").OrErr(1)?;
    match declaration.Inline(d, n) {
        Ok(Some(block)) => {
            let item = block.Items.Get(1).OrErr(1)?;
            Print("{block.Items.Len()} {item.Name} {item.Value} {item.Important} {item.HasVariable} {item.ValidPending}");
        },
        _ => {
            return Err(1);
        }
    }
    return Ok(());
}
```

`Parse` devuelve `Result<Block, Error>`. `Inline` devuelve `Result<Option<Block>, Error>`. El atributo ausente, un nodo inválido o un nodo que no sea elemento dan `Ok(None)`. Un atributo vacío produce un bloque presente sin declaraciones. Las consultas de [`ui.declaration`](declaration.n) toman sus entradas por `view` y garantizan `no_io`. Los resultados sobreviven a la fuente y al documento. Pasa el bloque por `view` al consultarlo para evitar copiar toda la lista.

Los elementos de `Block.Items` mantienen el orden, los nombres desconocidos y los duplicados. Cada `Declaration` incluye el nombre decodificado, el valor, `Important`, `Custom`, `HasVariable` y `ValidPending`. Los nombres ordinarios se pliegan solo en ASCII. `--Ink` y `--ink` son distintos. Los comentarios se sustituyen por blancos, salvo LF. Una propiedad personalizada conserva en `OriginalValue` su valor anterior a ese cambio si difiere. Las dos formas de `backdrop-filter` usan el valor original. El registro de propiedades y sus gramáticas quedan para etapas posteriores. Para la cascada de personalizadas y contenido usa la etapa 12. La etapa 10 permite sustituir variables tras seleccionar los ganadores. Aquí se conserva también `content` y se omite el recorte de SP, TAB, CR y LF que el compilador realiza al procesar propiedades individuales.

En `bad;x:;--v:;color:var()` hay cuatro segmentos, un nombre sin dos puntos y un valor ordinario vacío. Se publican los segmentos 2 y 3. El último tiene `HasVariable` verdadero y `ValidPending` falso. `SegmentCount` es la suma de `MalformedCount`, `EmptyCount` y `Items.Len()`. `ByteCount` mide la entrada efectiva. `LexicalError` indica si el barrido de comentarios encontró algún token de error. `Begin`, `Colon` y `End` son posiciones de byte UTF-8 desde cero en esa entrada. El intervalo `[Begin, End)` incluye los blancos y excluye el punto y coma exterior.

| Consulta | Resultado |
| --- | --- |
| `StripImportant(source)` | Devuelve `Priority` con el valor y la prioridad de la última anotación exterior. Si hay desequilibrio conserva la entrada intacta. |
| `HasVariable(source)` y `ValidPending(source)` | Detectan una función `var` y comprueban la sintaxis pendiente por separado. El segundo recibe el valor sin anotación. Admite el cierre implícito de `var(--x` al fin. |
| `DecodeIdentifier`, `SingleIdentifier`, `DecodeString` y `DecodeUrl` | Devuelven `Option<String>` y decodifican una vez. `SingleIdentifier` admite blancos y comentarios exteriores y pliega A–Z. Una cadena puede estar vacía. Una URL debe tener contenido. |
| `TokenAt(source, at)` | Lee desde una frontera de escalar. En el fin devuelve el token `End`. Un índice inválido da `None`. Cada token expone categoría, intervalo, prefijo numérico, delimitador, indicadores de nombre y recuperación al fin. |
| `Components(source)` | Agrupa bloques equilibrados y devuelve su token inicial, su fin y si había blanco previo. Un comentario por sí solo no cuenta como blanco. |
| `Split(source, delimiter)` y `FirstDelimiter(source, delimiter)` | Usan `Delimiter.Comma` o `Delimiter.Slash`. La división conserva las partes vacías y exige equilibrio. En `a,f(` la primera coma está en 1 y la división falla. |

Solo la lectura de bloques e inline se detiene en el primer NUL. Se admiten hasta 16 777 216 bytes y 65 536 segmentos no vacíos. Superar esos límites da `SourceTooLong` o `TooManyDeclarations` sin publicar un prefijo. Se comprueba primero el tamaño en bytes. La búsqueda del NUL en entradas largas usa tramos de hasta 64 KiB.

Cada `Name`, `Value` y `OriginalValue` presente en el bloque devuelto por `Parse` o `Inline` puede sobrevivir al bloque sin conservar el resto de la entrada ni la máscara de comentarios. Lo mismo se cumple para cada parte de `Split` y los textos de `StripImportant` y de los decodificadores. Si el atributo manual `style` sigue en el documento, puede conservar su propio respaldo hasta que se sustituya o se libere el documento y se suelten las demás referencias.

Para N bytes efectivos, D niveles de anidación, K elementos y Z bytes publicados, el trabajo amortizado es `O(N + K + Z)` y la memoria con resultados es `O(N + D + K + Z)`. La búsqueda de `style` añade `O(log(A + 1))` para A atributos. Los lectores usan pilas planas de profundidad D. `TokenAt` y `HasVariable` no reservan memoria. El bloque terminado retiene `O(K + Z)`. Un campo aislado retiene espacio proporcional a sus bytes más una constante. La cota excluye las entradas que el llamador siga conservando.

## Etapa 10 · Propiedades personalizadas y sustitución de `var()`

[El módulo `ui.variable`](docs/etapas/10-variables-plan.md) recibe un ganador por nombre personalizado y elemento. El padre calcula `--alias` con su propio `--base`. El hijo cambia la base y hereda el alias ya calculado. El ejemplo imprime `20px 90px 7px`.

```nexo
use ui.declaration;
use ui.variable;
use ui.variable.{Channel, Status};

fn Main() -> Result<(), I64> {
    let limits = variable.Defaults();
    let channel = Channel.Normal;
    let a = declaration.Parse("--base:20px;--alias:var(--base)").OrErr(1)?;
    let b = declaration.Parse("--base:90px;width:var(--alias)").OrErr(1)?;
    let first = variable.Collect(a.Items).OrErr(1)?;
    let second = variable.Collect(b.Items).OrErr(1)?;
    let parent = variable.Compute(variable.Empty(), first, limits);
    let child = variable.Compute(parent, second, limits);
    let width = variable.Resolve(child, b.Items[1].Value, channel, limits);
    let base = variable.Lookup(child, "--base", channel).OrErr(1)?;
    let fallback = variable.Resolve(child, "var(--missing,7px)", channel, limits);
    if width.Status != Status.Valid or base.Status != Status.Valid or fallback.Status != Status.Valid {
        return Err(1);
    }
    Print("{width.Value} {base.Value} {fallback.Value}");
    return Ok(());
}
```

| Operación | Contrato |
|---|---|
| `Collect(items)` | Toma los `Custom` de un bloque de `Parse` o `Inline`. Pide nombres decodificados con `--` y al menos un byte más. Devuelve `Error.InvalidName` si falta ese prefijo o sufijo y `Error.DuplicateName` ante la primera repetición, incluso si cambia la prioridad. Selecciona los ganadores antes de llamar. |
| `Prepare(inputs)` | Recibe una lista de `Source(Name, Value, Initial, OriginalValue)` con claves y valores ya clasificados. Conserva los NUL internos. Solo rechaza duplicados. Con `Initial = false`, `"initial"` sigue siendo texto literal. |
| `Empty()` y `Compute(parent, sources, limits)` | Parten de un padre ausente y crean un nivel inmutable por elemento, incluso sin entradas locales. El nivel del padre debe ser menor que `9223372036854775807` también en uso aislado. Una infracción de esta precondición detiene el programa. |
| `Root(parent, sources, name, channel, limits)` | Calcula una sola raíz local. Devuelve `None` si falta en las fuentes. Para sus dependencias busca primero entre todas las fuentes locales y luego en el padre. |
| `LocalCount(scope)`, `Local(scope, name, channel)` y `Lookup(scope, name, channel)` | Cuentan las entradas locales una vez por nombre, consultan solo ese nivel o leen la definición visible más cercana. Una consulta ausente da `None`. Las claves distinguen caja y composición Unicode. |
| `Resolve(scope, source, channel, limits)` | Sustituye sobre los valores calculados. El primer NUL termina el texto del consumidor. Conserva los bytes de la alternativa desde la primera coma exterior. Puede insertar `/**/` para impedir que se fusionen tokens. Un resultado válido como `10/**/px` todavía debe pasar la gramática de destino. |

`Collect` y `Prepare` devuelven `Result<Sources, Error>`. Tanto las fuentes como los ámbitos `Scope` pueden sobrevivir a los argumentos que los crearon. Pasar una lista vacía a `Prepare` y crear el nivel correspondiente con `Compute` permite contar un elemento sin propiedades locales.

En `Collect`, la clasificación usa `Value` sin SP, TAB, CR ni LF en los extremos e ignora la caja ASCII. `inherit` y `unset` dejan visible al antecesor. `initial` y `revert` publican un valor inválido que lo oculta. Los demás valores, incluido `revert-layer`, conservan su texto. `Channel.Normal` usa la fuente con comentarios enmascarados. Para `backdrop-filter` y `-webkit-backdrop-filter` elige `Channel.Backdrop`, que prefiere `OriginalValue` y usa esa misma vista en todas las dependencias. Los canales se comparten si el padre ya los comparte y ninguna fuente local no inicial tiene un original presente.

Cada `Resolution` trae `Status`, `Value` y `Remaining`. `Valid` admite texto vacío. `Invalid` permite una alternativa exterior, por ejemplo al referirse a un ciclo. `WorkExhausted` se propaga incluso si hay alternativa. Los dos fallos devuelven texto vacío. `Defaults()` entrega `Limits(32, 65536, 1048576)` para `MaxDepth: I32`, `MaxExpansionBytes: I32` y `Work: U64`. El consumidor empieza a profundidad cero y una raíz nombrada a uno. Un límite de expansión cero admite un resultado vacío. Cada raíz y cada consumidor estrenan un presupuesto con todo el intervalo de `U64`. Un cargo que no cabe puede dejar saldo positivo. Gastar el saldo exacto permite terminar con éxito. Las lecturas devuelven el saldo guardado de la raíz. La profundidad de sustitución es independiente del número de ámbitos.

Preparar fuentes cuesta en promedio tiempo proporcional a las entradas y bytes inspeccionados. `Compute` recorre una vez las fuentes por vista efectiva y paga la resolución de cada raíz y la inserción de cada terminal. `Root` evita calcular las demás raíces. Las expansiones repetidas vuelven a consumir trabajo. Los índices comparten versiones y guardan el hash de cada nombre. Durante la preparación se copian una vez los bytes útiles de cada nombre, incluso si ya era compacto. Las dos vistas reutilizan esa clave. Las colisiones pueden exigir comparar claves completas. Las pilas y los bloques crecen con lo procesado. El índice de activos retiene todos los nombres distintos de la operación hasta su fin. Los ámbitos conservan claves y valores compactos. Los bloques que devuelven `Parse` e `Inline` también separan sus campos de la entrada. Una `Declaration` o una `variable.Source` construida a mano puede incluir cadenas con capacidad sobrante. `Sources` puede seguir compartiendo el almacenamiento de esos valores hasta que se descarte. Véanse [mediciones y límites](VALIDACION.md).

## Etapa 11 · Consultas de medios

[`ui.media`](media.n) compila el preámbulo de una regla `@media` sin la palabra clave ni el bloque. Puedes guardar la condición y volver a evaluarla al cambiar la ventana, la escala, el tema, el puntero o la preferencia de movimiento. La aplicación decide qué reglas combinar y cuándo volver a aplicar sus declaraciones.

```nexo
use ui.media;

fn Main() {
    let report = media.Compile("(min-width:700px), (width:50%)");
    var env = media.Environment(F32(939), F32(900), F32(1.5), F32(24), 0, 0, 0);
    let unknown = media.Evaluate(report.Condition, env) == media.Truth.Unknown;
    let before = media.Matches(report.Condition, env);
    env.ViewportWidth = F32(1200);
    let after = media.Matches(report.Condition, env);
    Print("{unknown} {before} {after} {report.Diagnostics.Len()} {report.Evidence.ProfileSupported}");
}
```

El programa imprime `true false true 1 false`. Con 939 píxeles físicos y escala 1,5 hay 626 píxeles CSS. La primera alternativa falla y la segunda tiene un porcentaje inadmisible. El resultado es `Truth.Unknown`. Al ampliar a 1200 píxeles físicos la primera alternativa se cumple. El diagnóstico de la segunda sigue en el informe.

`Environment` recibe `ViewportWidth`, `ViewportHeight` y `RootFontSize` en píxeles físicos. `DpiScale` expresa píxeles de dispositivo por píxel CSS. Si la escala no es positiva y finita se aplica 1. `ColorScheme` admite `Light` o `Dark`, `PointerAccuracy` admite `NoPointer`, `Coarse` o `Fine` y `MotionPreference` admite `NoPreference` o `Reduce`. Otros códigos se comparan literalmente. `DefaultEnvironment()` usa 1280 × 720, escala 1, fuente de 16 px, tema claro, ningún puntero y ninguna preferencia de movimiento.

`Compile` reconoce tipos, `only`, `not`, conjunciones con `and` y alternativas separadas por comas. Se admiten ancho, alto, resolución y las tres preferencias del [plan](docs/etapas/11-medios-plan.md). Las dimensiones aceptan longitudes CSS y `calc()` sin porcentajes ni sustitución de variables. Para resolución se admiten `dpi`, `dpcm`, `dppx` y `x`. Una alternativa con sintaxis inválida aporta `Truth.False`. Un rasgo desconocido o inválido aporta `Truth.Unknown`. `Report.Diagnostics` conserva en orden el código, la propiedad, el valor y el mensaje, incluso de alternativas descartadas. `Evaluate` devuelve una de las tres verdades. Usa `And`, `Or` y `Not` antes de decidir la activación de reglas anidadas. `Matches` solo acepta `Truth.True`.

`ByteCount` cuenta los bytes UTF-8 anteriores al primer NUL. En cambio, `Profile` y `Report.Evidence` describen la entrada íntegra según el perfil H5. Cuando está vacía, supera 65 536 bytes o contiene NUL, los tres indicadores valen falso y `ConsumedBytes` vale cero. En otro caso, `FullConsumption` indica que no hubo recuperación al final y `SawUnknownOrDiscarded` es el inverso de `ProfileSupported`. H5 exige consumo pleno y una sola alternativa sin restrictores. Admite `all`, `screen` o `print`, una dimensión literal en píxeles no negativos o ese tipo unido a una dimensión de esa clase por `and`.

Compilar cuesta tiempo amortizado y espacio lineales en los bytes efectivos, los componentes y los diagnósticos con sus textos. La condición opaca se copia en tiempo constante y conserva solo las alternativas y características necesarias. Se puede soltar el informe junto con la fuente. `Evaluate` y `Matches` recorren a lo sumo esos datos, con espacio auxiliar constante y sin reservas. `Profile` descarta por tamaño en tiempo constante y en el resto cuesta a lo sumo tiempo y espacio lineales. Las pilas de análisis son explícitas.

## Etapa 12 · Cascada por elemento

[`ui.cascade`](cascade.n) recibe grupos preparados. Una regla reúne **toda la lista** de selectores, el bloque de declaraciones, las condiciones de medios del exterior al interior, la capa y una posición única entre 0 y 2 147 483 646. En este ejemplo, al ensanchar la ventana, la declaración importante de la regla desplaza tanto al atributo como a la última declaración del bloque. El alias ve el resultado aunque se haya escrito antes.

```nexo
use ui.cascade;
use ui.declaration;
use ui.dom;
use ui.media;
use ui.selector;
use ui.variable;

fn Main() -> Result<(), I64> {
    let d = dom.ParseHtml("<p id='sale' style='--price:12px'></p>");
    let sale = dom.ElementById(d, "sale").OrErr(1)?;
    let selectors = selector.CompilePrelude("p, #sale").Selectors.OrErr(2)?;
    let block = declaration.Parse("--alias:var(--price);--price:20px!important;--price:99px").OrErr(3)?;
    let condition = media.Compile("(min-width:700px)").Condition;
    let rule = cascade.Rule(selectors, move block, [condition], cascade.Layer.Author, 1);
    let rules = cascade.Prepare([move rule]).OrErr(4)?;
    var env = media.DefaultEnvironment();
    let limits = variable.Defaults();
    env.ViewportWidth = F32(600);
    let first = cascade.Select(d, sale, cascade.Target.Host, rules, env).OrErr(5)?.OrErr(6)?;
    let small = cascade.Compute(variable.Empty(), first, limits).OrErr(7)?;
    let price = variable.Resolve(small, "var(--price)", variable.Channel.Normal, limits);
    env.ViewportWidth = F32(800);
    let second = cascade.Select(d, sale, cascade.Target.Host, rules, env).OrErr(8)?.OrErr(9)?;
    let large = cascade.Compute(variable.Empty(), second, limits).OrErr(10)?;
    let alias = variable.Resolve(large, "var(--alias)", variable.Channel.Normal, limits);
    let winner = cascade.Custom(second, "--price").OrErr(11)?;
    if price.Status != variable.Status.Valid or alias.Status != variable.Status.Valid {
        return Err(12);
    }
    Print("{price.Value} {alias.Value} {winner.Item.Important} {winner.Specificity.Ids}");
    return Ok(());
}
```

Imprime `12px 20px true 1`. A 800 píxeles se cumplen las dos ramas de la lista. La especificidad ganadora procede de `#sale`. Guarda las `Rules` para repetir la selección tras cambiar el entorno, el árbol o el estado del elemento. Para añadir o eliminar grupos prepara otra versión conservando las posiciones de los demás.

| Consulta | Resultado |
|---|---|
| `Compare(a, b)` y `WinnerIndex(priorities)` | Para un destino que ya ha identificado la aplicación, compara dos `Priority` (−1, 0 o 1) o elige el último máximo de una secuencia (`None` si está vacía). Por orden deciden importancia, origen en atributo, capa (`EngineDefaults`, `Theme`, `Author`), especificidad, posición de fuente y ordinal de declaración. |
| `Prepare(groups)` | Valida las posiciones y la coherencia de `Custom` con cada nombre decodificado. `InvalidOrder` y `RepeatedOrder` indican el índice del grupo. `InvalidCustom` añade el del elemento en el bloque. Los índices empiezan en cero. Una lista de selectores admitida sin ramas no acierta nunca. |
| `Select(d, n, target, rules, env)` | `Ok(None)` para identificadores ajenos, caducados o que no son elementos. `Ok(Some(winners))` incluye los elementos separados y destinos sin ganadores. Solo activa grupos si se cumplen todas sus condiciones. Toma la máxima especificidad entre las ramas coincidentes de ese destino. |
| `CustomCount(w)`, `CustomAt(w, i)` y `Custom(w, name)` | Personalizadas ganadoras locales en orden de primera aparición elegible, por grupo, bloque y después atributo. Un reemplazo conserva la plaza. Índices fuera del intervalo y nombres exactos ausentes dan `None`. Cada `Winner` conserva la declaración íntegra, índice en `Block.Items`, origen y prioridad de grupo. Dicho índice puede diferir del ordinal nativo tras el registro de propiedades. |
| `Content(w)` | Texto ganador de `content` dentro de su declaración para `Target.Before` o `Target.After`. Ausencia y `Target.Host` dan `None`. Si contiene variables, sustituye en el ámbito del pseudo-elemento por el canal normal. Conserva los literales tal cual, incluidas las comillas. |
| `Compute(parent, w, limits)` | Entrega las ganadoras personalizadas a `variable.Collect` y crea un nivel con `variable.Compute`, aunque esté vacío. Pasa el ámbito del anfitrión a ambos pseudo-elementos y a los hijos reales. Para una raíz usa `variable.Empty()`. Se conserva la precondición de nivel del padre inferior al máximo de `I64`. |

Solo `Host` lee el atributo mediante `declaration.Inline`. Sus límites inclusivos por lectura son 16 777 216 bytes efectivos y 65 536 segmentos no vacíos. `SourceTooLong` tiene precedencia sobre `TooManyDeclarations`. Ambos errores descartan la consulta entera. Incluso tras una lectura válida, al registrar o expandir las propiedades el compilador nativo de hojas o de atributos puede rechazar el bloque por cuotas adicionales. Esta etapa termina antes de ese registro.

Un valor vacío puede ganar. Las palabras de herencia son observables antes de calcular el ámbito. Un ciclo o una sustitución fallida mantiene descartados a los perdedores. El [plan de cascada](docs/etapas/12-cascada-plan.md) delimita las dos consultas. Para propiedades ordinarias, la aplicación que usa `WinnerIndex` debe determinar primero los destinos, alias y abreviadas. La selección sobre el DOM solo proyecta personalizadas y contenido. Quedan pendientes la lectura de hojas completas, el registro, la generación de nodos y la aplicación al estilo.

Preparar cuesta en promedio tiempo lineal en grupos, condiciones, declaraciones, bytes de nombres examinados y textos conservados. Se compacta una vez cada campo de texto superviviente por grupo. `Rules` comparte las compilaciones de los selectores y condiciones. `Select` suma el recorrido de grupos y ramas, las evaluaciones de medios, los cotejos de selectores, las ofertas reducidas con sus claves y la lectura del atributo. Un cotejo estructural puede examinar la componente DOM completa. `Winners` guarda las plazas locales y textos ganadores independientemente del documento y las reglas. Ambas referencias opacas se copian en tiempo constante.

`Compare`, `CustomCount`, `CustomAt` y `Content` cuestan tiempo constante. `WinnerIndex` recorre la secuencia una vez. `Custom` recorre el nombre y busca en una tabla de dispersión. Las colisiones pueden exigir comparar claves completas. Estas seis consultas no reservan memoria. `Compute` reúne las declaraciones locales y suma los costes por canal y raíz de la etapa 10.

## Verificación

Para usar la biblioteca basta con Nexo. Para contrastarla con AetherUI en Linux se necesitan también Git, Bash, awk, Python 3.11 o posterior, compiladores C y C++20 y un enlazador compatible con `--gc-sections`. La comprobación del motor completo requiere además CMake y Make.

Utiliza un clon independiente de seguimiento de [Nexo](https://github.com/Hackerprod/Nexo) y un checkout limpio de AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`, según el [plan](PLAN.md). Elige uno de estos dos puntos de entrada si `AetherUI/` y `Nexo-seguimiento/` son hermanos de `Nexo.Libraries/`. Reserva un directorio temporal absoluto fuera del repositorio en cada ejecución.

```bash
# Desde Nexo.Libraries
TMPDIR=$(mktemp -d) || exit "$?"
export TMPDIR PYTHONDONTWRITEBYTECODE=1
NEXO_REPO=../Nexo-seguimiento bash Nexo.UI/scripts/upstream.sh
AETHER=../AetherUI CXX=g++ bash Nexo.UI/scripts/check.sh
AETHER=../AetherUI CXX=g++ bash Nexo.UI/scripts/check-variable-runtime.sh
AETHER=../AetherUI CXX=g++ bash Nexo.UI/scripts/check-media-runtime.sh
AETHER=../AetherUI CXX=g++ bash Nexo.UI/scripts/check-cascade-runtime.sh
```

```bash
# Desde Nexo.Libraries/Nexo.UI
TMPDIR=$(mktemp -d) || exit "$?"
export TMPDIR PYTHONDONTWRITEBYTECODE=1
NEXO_REPO=../../Nexo-seguimiento bash scripts/upstream.sh
AETHER=../../AetherUI CXX=g++ bash scripts/check.sh
AETHER=../../AetherUI CXX=g++ bash scripts/check-variable-runtime.sh
AETHER=../../AetherUI CXX=g++ bash scripts/check-media-runtime.sh
AETHER=../../AetherUI CXX=g++ bash scripts/check-cascade-runtime.sh
```

Las rutas explícitas se resuelven desde la carpeta donde lanzas cada orden. `--aether` tiene prioridad sobre `AETHER` en los generadores que admiten la opción. Los valores predeterminados buscan `AetherUI/` y `Nexo-seguimiento/` junto a la raíz Git o, en una copia autónoma sin Git, junto al paquete. Una ruta incorrecta detiene la prueba. Para un worktree externo o una exportación sin metadatos Git puedes indicar rutas absolutas como `AETHER="/datos/referencias/AetherUI"` y `NEXO_REPO="/datos/seguimiento/Nexo-seguimiento"`. Usa siempre un clon dedicado para `NEXO_REPO`, con `origin` en Hackerprod/Nexo. El script actualiza sus referencias y rechaza los worktrees ligados al original.

El primer comando de Bash ejecuta `git fetch origin` en ese clon. Tras una consulta correcta, muestra la revisión validada y `origin/main`. Devuelve 0 si coinciden y 1 si difieren. Un fallo de acceso deja la consulta pendiente. Para identificar el compilador, contrasta `command -v nexo`, `nexo version` y `sha256sum "$(command -v nexo)"` con la compilación de [nexo.rev](nexo.rev). La versión por sí sola no acredita su procedencia.

El segundo comando usa el `nexo` de `PATH` y compara el [consumidor de pruebas](tests/main.n) en ejecución directa y compilada con las fuentes C++ originales. También ejecuta los doce ejemplos de este archivo desde un consumidor aislado. Para comprobar qué memoria conservan [los ámbitos](tests/variablememory.n), [los lectores de texto](tests/textmemory.n), [los informes de medios](tests/mediamemory.n) y [los ganadores de cascada](tests/cascadememory.n) usa copias temporales del C emitido por Nexo, compiladas con `CC` (por defecto `gcc`). Para añadir 10 500 consultas Flex, 18 000 de longitudes, 26 991 de colores, 5 200 pasos aleatorios sobre cuatro bosques DOM, 3 000 fuentes HTML, 3 200 fuentes de selectores, 3 200 consultas de coincidencia, 5 000 fuentes de declaraciones, 4 000 escenarios de variables, 6 000 mezclas de consultas de medios, 4 000 secuencias de tokens, 1 024 pruebas de umbrales, 4 000 escenarios de cascada y 10 000 secuencias de ofertas con semillas fijas, ejecuta el segundo comando con `--stress`. La serie ampliada incluye además la página de validación de Flexbox completa y pruebas de profundidad, anchura, nombres largos y texto de más de 1 MiB. Con `bash scripts/check.sh --both` se ejecutan la serie habitual y la ampliada en orden, reutilizando la compilación y las comprobaciones comunes. Cada serie conserva sus propias entradas, referencias, ejecuciones, controles negativos y huellas SHA-256. El tercer comando construye el núcleo original en un directorio temporal, ejecuta ocho pruebas nativas y contrasta los eventos de ámbitos y sustituciones del motor. El cuarto ejecuta las tres pruebas de porcentajes, valores tipados y DPI con el núcleo nativo completo. El quinto comprueba la cascada en el motor completo. El original privado de orden de fuentes tiene un fallo conocido en la simulación de un límite de 128 bytes. Se exige ese diagnóstico exacto y se prueban aparte el subconjunto independiente y los presupuestos explícitos. Los comandos y recuentos están en [VALIDACION.md](VALIDACION.md).

Los nombres `scripts/...` de los informes anteriores parten de la carpeta de UI. Sus rutas a carpetas hermanas corresponden al antiguo checkout autónomo. La [guía del traslado](VALIDACION.md#traslado-a-nexolibraries) explica cómo extraer la base original desde la raíz Git. Para verificar esa extracción ejecuta `python3 -B scripts/test_ui_paths.py` desde el paquete. La comparación histórica requiere un clon completo con la etapa 10, Git con `--no-lazy-fetch` y, para reconstruir las variantes anteriores, `patch`. El consumo habitual de `ui` funciona sin Git ni AetherUI.

El [plan de retención de texto](docs/etapas/10-retencion-texto-plan.md) explica cuándo se comparte o se copia cada cadena. Puedes ejecutar la comprobación de capacidad por separado. El primer comando de abajo crea un directorio de trabajo, el segundo ejecuta las tres variantes del consumidor y el tercero verifica que se rechacen los fallos introducidos en copias temporales. Para la comparación de costes con la etapa 10 consulta [las órdenes y mediciones](VALIDACION.md#ajuste-de-la-memoria-retenida-por-los-lectores-de-texto).

```bash
work=$(mktemp -d)
python3 -B scripts/text_memory.py "$work/lector"
python3 -B scripts/text_negative.py "$work/lector" "$work/negativos"
```

En Linux puedes repetir por separado las pruebas de memoria de medios y la comparación por tamaños con la CPU elegida para el ensayo. El primer programa ya se ejecuta en `check.sh`. El segundo mide por separado compilación, evaluación, perfil y prefijos terminados en NUL. Usa un directorio nuevo y sustituye `2` por una CPU disponible.

```bash
work=$(mktemp -d)
python3 -B scripts/media_memory.py "$work/medios"
taskset -c 2 python3 -B scripts/media_measure.py "$work/costes"
```

La prueba de capacidad de cascada también está incluida en el arnés común. Para verificar las tres modalidades aisladas del consumidor sobre las mismas entradas y salidas, conserva el directorio temporal que imprime la orden con `NEXO_UI_KEEP_TESTS=1`. Las mediciones de preparación, selección y cálculo se hacen por separado, con las entradas ya creadas.

```bash
work=$(mktemp -d)
python3 -B scripts/cascade_memory.py "$work/ganadores"
taskset -c 2 python3 -B scripts/cascade_measure.py "$work/medidas"
NEXO_UI_KEEP_TESTS=1 bash scripts/check.sh --both
python3 -B scripts/cascade_isolated.py /ruta/al/directorio/conservado
```
