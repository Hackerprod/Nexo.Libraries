# Nexo.UI

Biblioteca en Nexo puro para calcular [geometría y espacios de una caja](PLAN.md), resolver [Flexbox en el eje principal](docs/etapas/02-flex-plan.md) y analizar [longitudes CSS y `calc()`](docs/etapas/03-longitudes-plan.md). La aplicación aporta las medidas intrínsecas, el orden de los hijos y el contexto de resolución. La cascada, el árbol, la colocación en pantalla y el dibujo quedan fuera de estas tres etapas.

## Uso local

Con el proyecto consumidor y `Nexo.UI` en carpetas hermanas, añade esta dependencia al `nexo.toml` del consumidor.

```toml
[dependencies]
ui = { path = "../Nexo.UI" }
```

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

## Verificación

Para usar la biblioteca basta con Nexo. Para contrastarla con AetherUI en Linux se necesitan también Git, Bash, awk, Python 3, compiladores C y C++20 y un enlazador compatible con `--gc-sections`.

Desde la raíz de Nexo.UI, usa un clon independiente de seguimiento para Nexo y el árbol de referencia de AetherUI indicado en el [plan](PLAN.md).

```bash
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
```

El primer comando consulta `origin/main` y avisa con salida distinta de cero si difiere de `nexo.rev`. El segundo usa el `nexo` de `PATH` y compara el [consumidor de pruebas](tests/main.n) en ejecución directa y compilada con las fuentes C++ originales. También ejecuta los tres ejemplos de este archivo desde un consumidor aislado. Para añadir 10 500 consultas Flex y 18 000 consultas de longitudes con semillas fijas, ejecuta el segundo comando con `--stress`. Los comandos y recuentos están en [VALIDACION.md](VALIDACION.md).
