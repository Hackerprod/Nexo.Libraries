# Nexo.UI

Biblioteca en Nexo puro para calcular geometría, longitudes CSS tipadas y espacios de una caja. Esta primera etapa de la reescritura de AetherUI trabaja con números y estructuras. El análisis de CSS textual, la distribución de elementos y el dibujo quedan fuera de su alcance.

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

## Verificación

Para usar la biblioteca basta con Nexo. Para contrastarla con AetherUI en Linux se necesitan también Git, Bash, Python 3, un compilador C++20 y un enlazador compatible con `--gc-sections`.

Desde la raíz de Nexo.UI, usa un clon independiente de seguimiento para Nexo y el árbol de referencia de AetherUI indicado en el [plan](PLAN.md).

```bash
NEXO_REPO=../Nexo-seguimiento bash scripts/upstream.sh
AETHER=../AetherUI CXX=g++ bash scripts/check.sh
```

El primer comando consulta `origin/main` y avisa con salida distinta de cero si difiere de `nexo.rev`. El segundo usa el `nexo` de `PATH` y compara la ejecución directa y la compilada con las fuentes C++ originales. Un ejemplo completo de consumidor está en [tests/main.n](tests/main.n).
