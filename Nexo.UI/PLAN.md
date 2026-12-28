# Etapa 1 · Geometría, longitudes y cajas

El objetivo es que un programa Nexo pueda calcular rectángulos y espacios de una caja con los mismos resultados numéricos que AetherUI. El borrador es el punto de partida. La aceptación depende de las pruebas que siguen.

## Referencias y límites

- Usar AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`. Las rutas de la tabla parten de `native/src`.
- Seguir `compilador/GUIA.md` de la revisión de Nexo indicada en `nexo.rev`. Publicar el paquete local `ui` con raíz `ui.n`, módulos públicos `css` y `box`, argumentos de consulta `view` y operaciones `with no_io`. Solo Nexo y su biblioteca estándar en producción. C++, Python y Bash se limitan a la verificación.
- Partir de valores tipados. Quedan fuera el análisis de cadenas CSS y de `calc()`, la cascada, el árbol de elementos, los algoritmos de distribución, el dibujo y la compatibilidad binaria con la API C.

## Orden de trabajo y contratos

| Fuente | API Nexo | Comportamiento observable |
| --- | --- | --- |
| `primitives/geometry.cpp` | `Point`, `Rect`, `Insets` | Coordenadas y tamaños en `F32`. Los cuatro lados siguen el orden izquierda, arriba, derecha, abajo. |
| Mismo archivo | `Horizontal`, `Vertical`, `Contains` | Sumar lados opuestos. Incluir los cuatro límites del rectángulo, incluso si coinciden. |
| Mismo archivo | `FromEdges`, `Deflate`, `Inflate`, `Offset` | Las dos primeras limitan ancho y alto a cero por separado. Conservar el origen izquierdo y superior en la primera y desplazarlo por los espesores en la segunda. Inflar resta el valor al origen y suma el doble al tamaño, incluso si queda negativo. Trasladar solo cambia el origen. |
| `css/css_length.cpp` | `css.Length`, `css.Context`, `css.Resolve` | Representar cero con `Px(0)` y automático con `Auto`. Devolver `Some(F32)` para resultados finitos representables y `None` para automático, resultados no finitos o fuera de rango. |
| `layout/box_model.cpp` | `box.Edges`, `Resolve`, `Border` | Usar la misma referencia en los cuatro lados. Convertir ausencias en cero. Admitir negativos solo si se solicitan. Los bordes siempre son no negativos. Cada indicador de `BorderVisibility` expresa si el estilo ocupa espacio según `css/border_utils.h`. Tanto `none` como `hidden` lo anulan. |
| Mismo archivo | `HasBeforeDecoration`, `HasAfterDecoration` | Comprobar si el relleno o el borde del extremo correspondiente es positivo, arriba o abajo. |
| Mismo archivo | `Collapse`, `NextBlockY` | Sumar el máximo y el mínimo del conjunto formado por cero y los dos márgenes. Calcular la siguiente posición como `fin - inferior + colapso - superior`. |
| Mismo archivo | `AutoMargins`, `Margins` | Conservar cada margen explícito, incluso negativo. Contar cada `None` como cero al calcular el espacio libre. Repartir solo el sobrante positivo y finito entre los automáticos. En los demás casos estos valen cero. |

En `css.Resolve`, multiplicar los píxeles por `ScaleQuarters / 4.0`. La escala unitaria corresponde a 4. Resolver porcentajes sobre `Reference`, em y rem sobre `Font` y `RootFont`, y vw, vh, vmin y vmax como porcentajes del ancho, alto, mínimo y máximo de la ventana. Para `Linear` sumar en orden px, %, em, rem, vw y vh. Calcular en `F64` y comprobar el rango antes de convertir una sola vez a `F32`.

## Validación diferencial

1. Compilar `tests/reference.cpp` con los tres archivos originales, sin copiar sus fórmulas al comparador. Ejecutar las mismas entradas en `tests/main.n` como consumidor del paquete local, con `nexo run` y con el ejecutable de `nexo build`.
2. Para longitudes usar `aether_css_length_resolve_scaled`. Las cajas de C++ resuelven a escala unitaria. Para comparar cajas escaladas, preparar únicamente el término absoluto una vez en la entrada C++ y escoger productos representables sin redondeo intermedio. Probar las cancelaciones a través del resolutor escalado.
3. Conservar las 8 326 filas iniciales por modo, con valores de −12 a 32, pares con −8 a 16, cuatro combinaciones de márgenes automáticos, diez variantes de longitud y escalas 2, 4, 5 y 8. Ampliar ambos programas con los casos dirigidos de abajo.
4. Comparar cantidad y orden de filas, número de campos, indicadores exactos y patrones binarios de cada `F32`, incluido el signo de cero. Representar la ausencia con un indicador separado para distinguirla de cualquier valor válido, incluido −999. Normalizar el NaN de automático y los infinitos de desbordamiento de C++ a ausencia. Ante cualquier diferencia, informar modo, fila y ambos resultados y terminar con error.

### Casos dirigidos para cerrar la etapa

- Probar las cuatro esquinas y puntos exteriores, lados invertidos en cada eje, tamaño cero, espesores asimétricos, reducción excesiva, inflación negativa y traslaciones fraccionarias.
- Intercambiar ancho y alto, usar referencia cero y escalas 0 y 4, distinguir `Auto` de cero y −999 px. Incluir desbordamiento de ambos signos con entradas finitas, porcentaje con producto intermedio mayor que el máximo de `F32` y cancelación lineal con resultado finito.
- Probar bordes sólidos, ocultos y ausentes, decoración debida exclusivamente al borde o al relleno y lados no resolubles. Cubrir colapso positivo, negativo y mixto. Probar espacio sobrante, exacto, insuficiente y no finito por desbordamiento de operandos finitos.

## Criterio de cierre

Desde la raíz, verificar la revisión con `bash scripts/upstream.sh` sobre un clon de seguimiento independiente de Nexo. El script actualiza referencias remotas y compara `origin/main` con `nexo.rev`. Si difieren, revisar los cambios de la guía y del compilador, construir la nueva revisión en una copia aislada y repetir las pruebas con ese binario en `PATH`. Actualizar `nexo.rev` solo después de validarla. La coincidencia de referencias por sí sola no identifica el ejecutable instalado.

Exigir que `bash scripts/check.sh` pase con `nexo check`, `nexo lock --check` del consumidor y cero diferencias en ambos modos. Verificar en una copia temporal que una fila alterada provoca un fallo. Registrar los dos SHA, comandos y recuentos en la revisión. Comprobar que los árboles originales de Nexo y AetherUI permanecen intactos y que el paquete funciona sin cargar AetherUI.
