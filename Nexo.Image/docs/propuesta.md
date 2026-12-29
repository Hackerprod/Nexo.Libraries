# Nexo.Image · hoja de ruta y propuesta de 0.1.0

En un atlas de 4.096 × 4.096 en RGBA8 hay 64 MiB de píxeles. Para leer una ficha de 32 × 32 basta calcular su origen y conservar el salto entre las filas del atlas. Para guardarla aparte hacen falta 4.096 bytes. Para cambiarla en el atlas basta prestar cada fila de 128 bytes durante la escritura. **La API debe distinguir esas tres operaciones y permitir medir su coste.**

Propongo un paquete `image` escrito íntegramente en Nexo, sin FFI, sin programas auxiliares en producción y sin dependencias nativas de imagen. **0.1.0 cubre el almacenamiento, las vistas y el intercambio de píxeles**. Esta propuesta identifica los compromisos de las cinco etapas. Cada etapa posterior tendrá su propio ciclo de propuesta, validación independiente, construcción y verificación antes de cerrar su API. Las mediciones de esta fase son sondas del lenguaje y de bibliotecas externas. Todavía no existe una implementación de Nexo.Image que se pueda cronometrar.

## 1. Decisiones a partir de las fuentes

Consultas en línea del 29 de diciembre de 2026. Los enlaces de API de Rust corresponden a la versión 0.25.10 usada en las pruebas. Las decisiones de diseño proceden de los contratos públicos y se implementarán en Nexo.

| Fuente primaria | Qué incorporar y qué evitar |
|---|---|
| C# · ImageSharp, [procesamiento](https://docs.sixlabors.com/articles/imagesharp/processing.html), [formatos](https://docs.sixlabors.com/articles/imagesharp/pixelformats.html) | Conservar la lectura de izquierda a derecha de las cadenas, el tipo del píxel en la firma y la elección expresa entre modificar y producir otra imagen. Separar el almacenamiento, el perfil de color y el códec. En Nexo la mutación lleva `edit`. Evitar una copia profunda implícita por eslabón y el paso universal por cuatro flotantes. |
| ImageSharp, [acceso por filas](https://docs.sixlabors.com/articles/imagesharp/pixelbuffers.html) y [gestión de memoria](https://docs.sixlabors.com/articles/imagesharp/memorymanagement.html) | Adoptar acceso puntual, recorridos con préstamo acotado, intercambio de datos propios o prestados y estimación antes de reservar. Al igual que `ProcessPixelRows`, la vía de filas funciona aun si el rectángulo carece de un tramo contiguo. Evitar depender de un asignador global, un puntero o una única reserva para toda imagen futura. |
| Rust · [image-rs/image](https://github.com/image-rs/image), [ImageBuffer](https://docs.rs/image/0.25.10/image/struct.ImageBuffer.html), [DynamicImage](https://docs.rs/image/0.25.10/image/enum.DynamicImage.html) | Adoptar `Buffer<P>`, entrega y recuperación del almacenamiento, y códecs independientes con inspección previa. Resolver el formato dinámico una vez en el borde del decodificador. Evitar un objeto dinámico por píxel y una dependencia obligatoria de todos los códecs. La adopción compacta exige longitud exacta aunque `from_raw` pueda aceptar sobrante. |
| Rust · [FlatSamples](https://docs.rs/image/0.25.10/image/flat/struct.FlatSamples.html), [SubImage](https://docs.rs/image/0.25.10/image/struct.SubImage.html) y [Limits](https://docs.rs/image/0.25.10/image/struct.Limits.html) | Construir una vista después de validar paso, canales y extensión. Permitir subregiones anidadas. Excluir planos, pasos nulos y muestras con alias en la primera entrega. Diferenciar los límites lógicos estrictos de la RAM física, que el asignador y el entorno también consumen. |
| C · [libvips](https://www.libvips.org/), [evaluación](https://www.libvips.org/API/current/how-it-works.html), [regiones](https://www.libvips.org/API/current/class.Region.html) e [hilos](https://www.libvips.org/API/current/using-threads.html) | El destino pide regiones y cada operación calcula qué necesita de su fuente. Separar preparación, cálculo y cierre, con estado reutilizable por trabajador. Distinguir fuentes secuenciales de las de acceso aleatorio. Evitar cachés sin presupuesto, ficheros temporales silenciosos, errores globales compartidos y medir solo la construcción del grafo. |
| Go · [image](https://pkg.go.dev/image), [NRGBA.SubImage](https://go.dev/src/image/image.go) y [color](https://pkg.go.dev/image/color) | Mantener el salto de la imagen padre y los rectángulos semiabiertos. El equivalente de RGBA8 recto es `NRGBA`. `Color.RGBA()` devuelve canales premultiplicados de 16 bits y perdería el color oculto. Dar al recorte coordenadas locales desde cero y rechazar las salidas de rango en lugar de hacer una intersección implícita. |
| C++ · [OpenCV Mat](https://docs.opencv.org/4.13.0/d3/d63/classcv_1_1Mat.html) y [Skia SkPixmap](https://api.skia.org/classSkPixmap.html) | Adoptar el paso en bytes, la prueba de continuidad de una fila y la extensión mínima que excluye el último relleno. Comprobar siempre el respaldo. Evitar asignación superficial mutable y la ambigüedad del solapamiento parcial de `Mat.copyTo` mediante una operación específica. |
| Python · [Pillow Image](https://pillow.readthedocs.io/en/stable/reference/Image.html) y [modos](https://pillow.readthedocs.io/en/stable/handbook/concepts.html) | Usar L, LA, RGB y RGBA como referencias. Separar explícitamente préstamo y copia. `frombuffer` solo comparte ciertos modos. Los presupuestos de una llamada deben poder rechazar una expansión antes de reservar, sin depender de una advertencia configurable globalmente. |
| Python · [Torchvision ToTensor](https://docs.pytorch.org/vision/stable/generated/torchvision.transforms.ToTensor.html) | Preparar recorridos que permitan escribir CHW o HWC directamente en el destino. El escalado de U8 a [0, 1] es útil para algunas redes, pero alteraría las clases de una máscara. El llamante escogerá el orden, el tipo y la normalización. |

## 2. Arquitectura y entregas

`Nexo.Image/nexo.toml` tendrá este contenido inicial.

```toml
[package]
name = "image"
version = "0.1.0"
root = "image.n"
```

`image.n` define los tipos públicos y los métodos que protegen sus campos privados. Los módulos internos separan comprobación geométrica y bucles de filas. Un rectángulo y una fila son el contrato común entre las capas. Las funciones de cálculo reciben las ventanas ya validadas y escriben únicamente el destino solicitado. No conocen rutas de archivo, GPU, sockets, perfiles ni componentes de interfaz. Los estados de flujo conservan contadores y memoria propia entre llamadas, sin retener el préstamo del fragmento del usuario. Los paquetes de ejemplo, oráculos y bancos se prueban por separado.

| Hito previsto | Cobertura y condición para avanzar |
|---|---|
| 1 · `0.1.0` | Los cuatro formatos de ocho bits, almacenamiento compacto propio, vistas con paso, edición, copias y expansión sin pérdida de los apartados 3 a 7. Cero fallos de datos, contratos y casos adversos. Banco reproducible de CPU y RAM. |
| 2 · `0.2.x` | Recortar, redimensionar, girar, componer y filtrar sobre cualquier vista válida. Verificar la equivalencia entre llamada directa y cadena, el orden y el tratamiento de bordes y alfa. Separar la vía que escribe un destino, la que crea una salida y la que puede reutilizar el dueño. |
| 3 · `0.3.x` | Leer y escribir BMP, QOI, PNG y JPEG por hitos, en ese orden. Después, WebP y formatos adicionales con matriz propia. Cada perfil declara por separado inspección, lectura, escritura, precisión, flujo y casos rechazados. Los códecs tienen límites y pruebas negativas desde su primera versión. |
| 4 · `0.4.x` | Planificar por regiones bajo demanda, repartir trabajo y estudiar SIMD. Comparar salidas de la misma operación completa, por bloques y en paralelo. Demostrar la cota de memoria, el trabajo realmente omitido y el beneficio medido antes de activar optimizaciones. |
| 5 · `0.5.x` | EXIF, ICC, animaciones y campaña transversal de archivos malformados bajo límites acumulados. Verificar tiempos, orientación, composición entre cuadros, privacidad y consumo con archivos hostiles. |
| `1.0.0` | Estabilizar tras repetir el banco, la matriz de formatos y los ejemplos de los cinco consumidores. Publicar compatibilidad, límites, costes y migraciones. La numeración previa expresa objetivos y puede subdividirse según cada revisión. |

### Etapa 2 · transformar sin confundir lectura y escritura

Una cadena como `orientar → recortar → redimensionar → componer → filtrar` conserva el orden escrito. La orientación manual estará disponible antes de leer EXIF. Una representación de operaciones con parámetros propios permitirá validar tamaños intermedios y evaluar la misma cadena contra una vista o una fuente por regiones. En 0.2 se puede ejecutar de inmediato y alternar destinos acotados. Una cadena que devuelve otra imagen conserva la original. Para mutar, validar primero y publicar en qué operaciones hace falta otro búfer. No reordenar filtros ni redondeos para acelerar.

- Recorte materializado equivalente a `Sub` seguido de `ToBuffer`, giros exactos de 90°, 180° y 270°, inversión de ejes y rotación arbitraria con centro, lienzo e interpolación definidos. Probar cuatro giros, doble inversión, dimensiones impares y píxeles de las esquinas.
- Vecino más cercano para máscaras, bilineal y un filtro antialias de reducción. Estudiar bicúbico y Lanczos con soporte y coeficientes explícitos. Fijar centros de píxel, empates, extensión de bordes y redondeo. Comparar constantes, impulsos, dameros y gradientes con un cálculo independiente de doble precisión. Exigir identidad exacta para permutaciones y vecino con la misma convención. Objetivo inicial de un nivel de ocho bits por canal para interpolación con la misma aritmética definida.
- [Composición W3C, source-over](https://www.w3.org/TR/compositing-1/#porterduffcompositingoperators_srcover). En la representación de trabajo premultiplicada, `ao = as + ad·(1−as)` y `co = cs + cd·(1−as)`. Declarar cómo se vuelve a alfa recto cuando `ao = 0`. Separar cálculo en canales codificados de cálculo en [luz lineal](https://www.w3.org/TR/css-color-4/#color-conversion-code). Interpolar y desenfocar con alfa asociado para evitar halos. Validar transparencia, opacidad y bordes con RGB oculto.
- Filtros puntuales, conversión a grises con coeficientes publicados, convolución 3 × 3, desenfoque separable y enfoque. Distinguir canal de máscara de luminancia. Prever extracción a `edit Slice<F32>` por canales, con medias, escalas y longitud comprobadas, y probarla contra una referencia NumPy. Los modelos y sus tensores pertenecen al consumidor.

### Etapa 3 · formatos de archivo

Un módulo por códec, un frente de inspección que reconoce firmas y comprueba cabeceras antes de reservar y una API completa encima de lectores y escritores reanudables. El frente informa del formato de salida, profundidades, dimensiones, características no admitidas y coste mínimo. Obtener bytes parciales durante la decodificación no certifica el archivo. Definir consumo, producción, necesidad de entrada o espacio, fin, error con posición y estado después del error. No confiar en la extensión ni reinterpretar un formato corrupto como otro. Mantener el núcleo de píxeles independiente. En la etapa 3 se podrá separar el paquete de códecs con dependencias locales hacia `image` y `compression`, sin ciclos.

| Perfil que debe especificarse | Criterios y referencias |
|---|---|
| [BMP · Microsoft](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapinfoheader) | Empezar por BI_RGB de 24 bits BGR, paso redondeado a cuatro bytes, alturas positivas y negativas. Verificar desplazamiento, cabecera DIB y longitud. Añadir paletas y máscaras de bits en perfiles explícitos. En 32 bits distinguir un byte reservado de un alfa declarado. Comparar lectura y escritura con Pillow y Rust. |
| [QOI 1.0](https://qoiformat.org/qoi-specification.pdf) | RGB/RGBA, los seis tipos de operación, caché de 64 entradas, valores modulares, repeticiones que cruzan filas, píxel inicial, marcador final y conteo exacto. Los campos de canales y espacio son informativos. Contrastar con la [implementación del autor](https://github.com/phoboslab/qoi) e image-rs con casos de colisión, transparencia y truncamiento. |
| [PNG, tercera edición](https://www.w3.org/TR/png-3/) | Empezar por las combinaciones legales de ocho bits, incluidas paleta y transparencia, filtros 0–4 y lectura y escritura sin entrelazado. Ampliar a subbytes, 16 bits y Adam7 con política explícita de conservación de precisión. Reservar una representación de mayor profundidad antes de ofrecer conservación exacta de 16 bits. Validar orden, longitudes, CRC por fragmento y fin. Comparar con libpng y Go `image/png`. |
| [JPEG · ITU-T T.81, anexos B, C, F y G](https://www.w3.org/Graphics/JPEG/itu-t81.pdf) | Primer perfil secuencial base de ocho bits, Huffman, gris y YCbCr, 4:4:4, 4:2:2 y 4:2:0. Ensayar relleno de bytes, reinicios, MCU parciales y tablas. Separar progresivo y flujos con otros modelos. Contrastar con libjpeg-turbo y un segundo motor independiente, por ejemplo Go. Fijar tablas, submuestreo, interpolación y DCT antes de medir error máximo, PSNR, tamaño y velocidad. Un mismo número de calidad no garantiza equivalencia. |
| [WebP · RFC 9649](https://www.rfc-editor.org/rfc/rfc9649) y [contenedor RIFF](https://developers.google.com/speed/webp/docs/riff_container) | Tras los cuatro anteriores, distinguir VP8L, VP8 y las extensiones de VP8X, alfa y animación. Verificar tamaños, alineación y fragmentos con libwebp y otro lector. Evaluar por separado GIF y TIFF según consumidores, perfiles de lectura y coste de escritura. Un lector parcial o el análisis de RIFF por sí solo no acreditan soporte completo. |

**PNG y Nexo.Compression.** Reutilizar [`binary`](../../Nexo.Compression/binary.n) para enteros de 16 y 32 bits y [`Crc32`, `NewDecoder` y `NewEncoder`](../../Nexo.Compression/compression.n) para CRC y zlib. Un estado `Format.Zlib` para los IDAT consecutivos. El lector usa `Mode.First` y cuenta los bytes sobrantes conforme al [apartado 11.2.3 de PNG](https://www.w3.org/TR/png-3/#11IDAT). Verificar incluso el CRC del último fragmento y jamás enlazar un segundo zlib. Presupuestar por pasada no vacía `alto × (1 + ceil(ancho × bitsPorPíxel / 8))`, comprobar cada operación y exigir la longitud exacta, también al finalizar. El escritor alimenta un único zlib y reparte su salida entre IDAT. Repetir el [vector de 2 × 2 y sus 15 cortes](../../Nexo.Compression/docs/propuesta.md), con fallos independientes de CRC y Adler. Cada texto o perfil comprimido tiene su propio estado y comparte los topes acumulados.

### Etapa 4 · regiones, varios hilos y SIMD

Una vista mantiene vivo su respaldo completo. Para procesar imágenes mayores que la RAM hace falta además una **fuente que produzca solo lo solicitado**. El destino pide una región de salida con coordenadas globales. Cada paso calcula hacia atrás la región de entrada, incluidos los márgenes del filtro y la fase del muestreo. El plan indica si necesita acceso secuencial, aleatorio o una pasada adicional. Un PNG secuencial puede requerir decodificar filas anteriores y un giro de 90° puede requerir releer, guardar o rechazar el plan si el presupuesto lo impide. No prometer acceso aleatorio gratuito.

- Contar las entradas vivas, el destino, las filas del códec, los márgenes, la caché acotada y los bloques en vuelo, también los que esperan su turno de escritura. Ningún almacenamiento temporal en disco sin política explícita. Identificar las operaciones de imagen completa. Ensayar teselas de 64, 128 y 256 píxeles y franjas, incluidos bordes incompletos.
- [Nexo y varios hilos](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md#L2159-L2208) ofrece `executor: migrable`. Probar lectura compartida y salidas propias por tarea, enviadas por movimiento a un ensamblador con cola limitada. Cerrar préstamos editables antes de esperar. Verificar cancelación, orden, progreso y propagación del error sin interbloqueo.
- Mantener el bucle escalar de referencia. Medir autovectorización del ejecutable e inspeccionar las instrucciones del bucle concreto. La guía y `std` de esta revisión no ofrecen una API SIMD portátil explícita. Una vía especializada necesita soporte comprobable en Nexo, detección fiable, cola escalar y paridad. No introducir FFI para cumplir el hito.
- Control de memoria propuesto para una cadena local de radio fijo y salida consumida por filas. Con ancho, número de trabajadores y bloque fijos, multiplicar la altura por 16 y comprobar que no crece la cota de memoria auxiliar. Registrar el pico real y las solicitudes atendidas. Comparar con libvips forzando el mismo destino. Exigir resultados idénticos entre divisiones e hilos en rutas enteras y tolerancias previamente fijadas en las demás.

### Etapa 5 · datos asociados, secuencias y resistencia

Envolver uno o varios búferes en un documento con metadatos separados. El píxel sigue siendo utilizable por sí solo. Seguir [CIPA DC-008, Exif 3.1](https://www.cipa.jp/e/std/std-sec.html) para endianidad, directorios, miniaturas y las ocho orientaciones. Comprobar referencias cíclicas, profundidad y multiplicaciones antes de leer. Distinguir conservar, eliminar y normalizar, quitar localización a petición y actualizar orientación y dimensiones al transformar para evitar dobles giros.

Distinguir conservar un perfil de convertir color de acuerdo con [ICC.1:2022](https://www.color.org/icc_specs2/). Verificar tamaños y tablas antes de interpretar. Especificar qué perfiles, espacios e intenciones se admiten y comparar parches con Little CMS. Rechazar explícitamente una conversión no admitida. Para APNG, GIF y WebP animado definir rectángulos, reloj racional, repeticiones, mezcla y restauración del lienzo. Probar los cuadros ya compuestos y los tiempos con dos lectores. Admitir recorrido incremental y presupuestar lienzo, copia de restauración y cuadros retenidos.

Ampliar las pruebas negativas presentes desde cada entrega. Cubrir archivos truncados en cada frontera, tamaños extremos, combinaciones contradictorias, datos repetitivos, perfiles comprimidos y secuencias con miles de cuadros diminutos. Cobrar entrada total, salida, trabajo, metadatos expandidos, memoria simultánea, transiciones y número de cuadros. Exigir error reproducible, ningún bloqueo ni acceso fuera de rango y diagnóstico si un límite impide terminar. Mantener cada caso reducido como regresión.

## 3. Especificación de 0.1.0

### Píxeles, geometría y almacenamiento

Los canales son `U8`, de 0 a 255, intercalados en el orden de la tabla y sin relleno entre píxeles. El alfa es recto. Las lecturas, copias y expansiones preservan los canales incluso con alfa cero. Los números no implican un perfil ICC ni una transformación de gamma.

| Tipo y campos públicos | `Format` | Bytes por píxel | Expansión a `Rgba8` |
|---|---|---:|---|
| `Gray8(Y)` | `Gray8` | 1 | `Y,Y,Y,255` |
| `GrayAlpha8(Y,A)` | `GrayAlpha8` | 2 | `Y,Y,Y,A` |
| `Rgb8(R,G,B)` | `Rgb8` | 3 | `R,G,B,255` |
| `Rgba8(R,G,B,A)` | `Rgba8` | 4 | `R,G,B,A` |

La representación del búfer se define byte a byte, independientemente de la disposición física del `struct`. Las tres firmas públicas de `Pixel8` llevan los mismos cuatro efectos que deberán respetar sus implementaciones.

```text
pub trait Pixel8 {
    fn Kind() -> Format with no_alloc, no_io, no_block, no_suspend;
    fn Pack(self: view) -> Array<U8, length: 4> with no_alloc, no_io, no_block, no_suspend;
    fn Unpack(raw: view Array<U8, length: 4>) -> Self with no_alloc, no_io, no_block, no_suspend;
}
```

Para cada `P: Pixel8 and Copy and SuspendSafe`, `Kind()` identifica un formato constante de `b` canales. Los tres métodos deben ser totales y deterministas en su dominio. `Pack` coloca en orden los `b` canales, seguidos por ceros. `Unpack` ignora las posiciones sobrantes. `GrayAlpha8(9,33)` se empaqueta como `[9,33,0,0]` y se expande a `[9,9,9,33]`. Hay dos leyes independientes.

1. Para todo valor `p` de `P`, `P.Unpack(p.Pack())` conserva exactamente el valor de `p`.
2. Para todo arreglo `raw` de cuatro bytes, `P.Unpack(raw).Pack()` conserva exactamente los primeros `b` bytes de `raw` y completa los restantes con ceros. Esto incluye todas las combinaciones de canales con alfa cero, incluso RGB oculto. Dos entradas con el mismo prefijo de `b` bytes dan el mismo píxel.

La igualdad de valores expresa una ley semántica, sin añadir una cota de comparación a la API. Derivar `Format` y `PartialEq` en los píxeles incorporados, enumeraciones, errores, límites y rectángulos. El compilador comprueba los efectos. Probar las dos leyes corresponde a la biblioteca para los cuatro tipos incorporados y al autor de cada implementación externa para su tipo. La geometría guarda un valor de `Format` del conjunto cerrado y calcula por sí misma el tamaño y los índices. Los métodos de `Pixel8` reciben como máximo el píxel o cuatro canales locales. El respaldo queda bajo control de la biblioteca. Leer únicamente los bytes presentes y completar con ceros antes de desempaquetar. Separar los futuros canales de 16 bits o flotantes de este contrato de ocho bits.

- `Rect(X, Y, Width, Height)` usa cuatro `I64` públicos. Coordenadas enteras desde arriba a la izquierda, x hacia la derecha e y hacia abajo. Rectángulos semiabiertos, de tamaño estrictamente positivo. Una subvista empieza en (0, 0) y conserva el paso del padre. La edición de una subregión solo cambia sus bytes activos.
- `Layout<P>` es una descripción validada de tamaño constante y sin préstamos. No contiene datos y se puede volver a aplicar a distintos respaldos. Sus campos son privados.
- `View<P>` contiene una descripción y un `Slice<U8>` de lectura, ambos privados. Copiarla o subdividirla no copia píxeles. Solo expone los bytes activos de la vista. Una subvista pequeña aún mantiene prestado el origen. Para independizarla se usa `ToBuffer`.
- `Buffer<P>` contiene una descripción compacta y `Bytes` propios, privados. Ancho exacto de fila, origen cero y longitud exacta. Pasarlo mediante `view`, `edit` o `move`. Una asignación ordinaria de un dueño puede copiar todos sus datos. No usarla para prestar ni para encadenar operaciones.

### Superficie pública

En las tablas, `R<T>` abrevia `Result<T, Error>`. Los números de geometría son `I64`. Todo argumento se recibe con `view` salvo `edit` y `move` indicados. `limits` es el último argumento opcional, `limits: view Limits = DefaultLimits()`. `data` prestado es `Slice<U8>`, `pixel` es `P`, `rect` es `Rect` y `src` es `View<P>`. Se conserva el orden indicado. El prefijo `edit` o `move` en una llamada también especifica el receptor.

| Función del paquete | Resultado y efecto |
|---|---|
| `DefaultLimits()` | `Limits` con los topes del apartado 4. |
| `Tight<P>(width, height, limits)` | `R<Layout<P>>` compacto. Permite validar y dimensionar con antelación. |
| `Strided<P>(width, height, stride, offset, limits)` | `R<Layout<P>>` con paso y desplazamiento explícitos en bytes, incluso si un paso no es múltiplo del tamaño de píxel. |
| `New<P>(width, height, limits)` | `R<Buffer<P>>` compacto con todos sus bytes a cero, incluido alfa. |
| `Adopt<P>(width, height, move data, limits)` | `R<Buffer<P>>`. Recibe `Bytes` compactos sin copiar. Se consume la lista incluso si hay error. Para conservarla ante una longitud incorrecta, validar primero con `Tight` y comparar `Len`. |
| `ExpandInto(src, target, edit data)` | `R<()>`. `target` es `Layout<Rgba8>` del mismo tamaño lógico. Expande según la tabla, sin reserva intermedia. Para RGBA equivale a copiar. |

`Layout<P>`, `View<P>` y `Buffer<P>` tienen `Width()` y `Height()`. Los dos últimos añaden `Info() -> Layout<P>`. Los accesores carecen de efecto y devuelven números o una descripción por valor.

| Método de `layout` | Resultado y efecto |
|---|---|
| `Kind()`, `Offset()`, `Stride()`, `RowBytes()`, `Span()`, `End()`, `ByteLen()`, `IsContiguous()` | `Format`, seis `I64` y un `Bool`. Fórmulas en el apartado 4. |
| `Sub(rect)` | `R<Layout<P>>` relativo al mismo respaldo, con desplazamiento actualizado y paso heredado. |
| `Bind(data)` | `R<View<P>> from(data)`. Basta alcanzar `End()`. No se vincula a la vida de la variable `layout`. |
| `Set(edit data, x, y, pixel)`, `Fill(edit data, pixel)` | `R<()>`. Escritura de un píxel o de toda la región. |
| `CopyFrom(edit data, src)` | `R<()>`. Mismo `P` y dimensiones, pasos independientes. Se puede preparar el destino mediante `Sub`. |
| `CopyWithin(edit data, rect, x, y)` | `R<()>`. Copia dentro de un solo respaldo, incluido el solapamiento. El origen es `rect` y la esquina de destino es `(x,y)`. |
| `EditRows(edit data, move action)` | `R<()>`. Una llamada por fila, con y local y un préstamo editable de longitud `RowBytes()`. |

| Método de `v` de tipo `View<P>` | Resultado y efecto |
|---|---|
| `Sub(rect)` | `R<View<P>> from(self)` en tiempo constante y sin recorrer el respaldo. |
| `Get(x, y)` | `R<P>`. Píxel por valor. |
| `Row(y)` | `R<Slice<U8>> from(self)`. Solo la parte activa de la fila. |
| `Contiguous()` | `Option<Slice<U8>> from(self)`. Tramo exacto si es contigua. `None` si hay huecos entre filas. |
| `ToBuffer(limits)`, `ToRgba8(limits)` | `R<Buffer<P>>` y `R<Buffer<Rgba8>>`. Copias independientes y compactas, incluso cuando el tipo y la disposición ya coinciden. |

| Método de `b` de tipo `Buffer<P>` | Resultado y efecto |
|---|---|
| `b.AsView()` | `View<P> from(self)`, infalible. La lectura puntual se expresa como `b.AsView().Get(x,y)`. |
| `move b.IntoBytes()` | `Bytes`. Recupera la lista compacta por transferencia, sin clonar. |
| `edit b.Set(x, y, pixel)`, `edit b.FillRect(rect, pixel)` | `R<()>`. Validar antes de cambiar nada. |
| `edit b.Fill(pixel)` | `()`. Cubre todo el dueño y no necesita validar un rectángulo externo. |
| `edit b.CopyFrom(src, x, y)`, `edit b.CopyWithin(rect, x, y)` | `R<()>`. El destino debe contener el rectángulo completo. `CopyWithin` permite el mismo origen y destino. |
| `edit b.EditRows(rect, move action)` | `R<()>`. Los mismos préstamos de fila de `layout.Sub(rect)` aplicados al almacenamiento privado. |

**Edición real de una vista.** [Nexo 0.9.0, vistas](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md#L882-L974) permite un préstamo local editable mediante un rango. Guardarlo dentro de un objeto o devolverlo elimina la capacidad de edición. Para editar una región reutilizable se conserva el `Layout` y se entrega `edit data` en cada llamada. Para un dueño se presta el rectángulo mientras dura `EditRows`. El cierre genérico lleva la siguiente cota, verificada en una sonda.

```text
F: CallMut(view I64, edit Slice<U8>) -> () with {
    create(unrestricted), copy(unrestricted),
    call(no_alloc, no_io, no_block, no_suspend),
    drop(no_alloc, no_io, no_block, no_suspend)
}
```

Recibir `action: move F` y llamarlo con `edit action(y, edit data[inicio..<fin])`. Puede capturar un contador o un destino distinto. Queda prohibido retener la fila, esperar o tocar el mismo dueño mientras está prestado. Primero se valida toda la operación. Si se rechaza, el cierre no llega a ejecutarse. Un fallo deliberado del código del usuario no admite reversión automática. Los consumidores que necesiten E/S o errores propios pueden leer con `Row` y reutilizar un almacenamiento externo validado.

**Solapamiento.** `CopyFrom` y `ExpandInto` leen un respaldo distinto del editable. Para un único respaldo usar `CopyWithin`. Su resultado equivale a guardar una instantánea de la región original y luego escribirla, con espacio auxiliar constante. Recorrer las filas desde abajo si el destino queda más abajo, y hacia atrás en la misma fila si se desplaza a la derecha. Manejar identidad antes de copiar. Nunca solicitar dos préstamos editables del mismo origen ni copiar los huecos.

### Ejemplo de uso propuesto

Este bloque documenta llamadas que ya pasaron la comprobación de firmas desde otro paquete. En C se convertirá en una prueba documental ejecutable, con `use image;` cuando figure en la documentación del propio proyecto.

```text
use image.Gray8;
use image.Rgba8;

fn Main() -> Result<(), image.Error> {
    var bytes: Bytes = [81, 1, 2, 83, 3, 4, 85];
    let layout = image.Strided<Gray8>(2, 2, stride: 3, offset: 1)?;
    let full = layout.Bind(bytes)?;
    let col = full.Sub(image.Rect(1, 0, 1, 2))?;
    let row = col.Row(1)?;
    AssertEq(row[0], U8(4));
    let rgba = col.ToRgba8()?;
    Drop(row);
    Drop(col);
    Drop(full);
    layout.EditRows(edit bytes, fn(y: view I64, line: edit Slice<U8>) {
        line[0] = U8(9 + y);
    })?;
    AssertEq(rgba.AsView().Get(0, 1)?, Rgba8(4, 4, 4, 255));
    Print(bytes);
    return Ok(());
}
```

La salida debe ser `[81, 9, 2, 83, 10, 4, 85]`. Los extremos y el byte 83 comprueban el respeto de los límites. La columna seleccionada contiene 2 y 4, en filas distintas.

## 4. Límites, errores y coste

`Limits(MaxWidth, MaxHeight, MaxPixels, MaxBytes)` contiene cuatro campos públicos `I64`. Topes inclusivos por descripción o salida. Valores de `DefaultLimits()` de 32.768 por eje, 67.108.864 píxeles y 268.435.456 bytes (256 MiB). Admiten una imagen de 8.192 × 8.192 RGBA8 compacta exactamente. Un cero impide usar ese recurso. Un valor negativo invalida la configuración. Los topes son explícitos y se pueden elevar en procesos que dispongan de más memoria.

`MaxBytes` cubre el intervalo mínimo ocupado por la imagen, con los huecos internos. Un prefijo exterior no se carga a esa cuenta y sí debe caber en el respaldo real. Para una nueva salida se aplica su propio límite. La suma simultánea de originales, copias y temporales se planifica aparte por el consumidor y, a partir de las cadenas, por el ejecutor. Ningún tope convierte la memoria del proceso en un recurso garantizado. `Bytes` puede tener sobrecapacidad y el sistema puede fallar al reservar. No prometer recuperación de falta de memoria física mediante `Result` si el asignador de `List` no la ofrece.

**Orden de validación.** El error público `Error` es un enum comparable e imprimible sin textos dinámicos en el camino de cálculo. Estas variantes sin carga son suficientes para el núcleo. El llamante ya conoce los datos de la solicitud. Los futuros errores de formato añadirán por separado posición, etapa y causa del códec.

1. Examinar todos los límites. Cualquier negativo da `InvalidLimits`. Ancho o alto menores que uno dan `InvalidDimensions`. Un desplazamiento negativo da `InvalidOffset`. En `Strided` un paso menor que uno da `InvalidStride`.
2. Con `b` bytes por píxel y `M = 9223372036854775807`, calcular `row = width × b`. En `Tight` fijar `offset = 0` y `stride = row`. Exigir `stride >= row` incluso para una sola fila. Si no, `InvalidStride`. Calcular después `pixels = width × height`, `active = row × height`, `span = (height − 1) × stride + row` y `end = offset + span` en ese orden. Si una operación no cabe en `I64` devolver `SizeOverflow` en ese punto. Usar `TryMul` y `TryAdd` y traducir el fallo, o comprobar los operandos no negativos contra `M / factor` para factor positivo y `M − sumando` antes de operar. Nunca calcular `height × stride` para probar la extensión mínima.
3. Contrastar por orden ancho, alto, píxeles y `span` con sus topes. Devolver `WidthLimit`, `HeightLimit`, `PixelLimit` o `ByteLimit` al primero excedido. `RowBytes()`, `ByteLen()`, `Span()` y `End()` dan respectivamente `row`, `active`, `span` y `end`. `IsContiguous()` equivale a `height == 1 or stride == row`.
4. En `Adopt` exigir `Len(data) == active` y devolver `LengthMismatch` tanto por defecto como por exceso. En `Bind` y las escrituras sobre un respaldo externo exigir `Len(data) >= end`, o `BufferTooShort`. Volver a comprobar en cada préstamo, pues la descripción puede reutilizarse con una lista más corta. Los topes para una materialización se comprueban antes de reservar el primer byte.
5. Validar los argumentos de la operación tras comprobar el respaldo. Dos vistas de tamaño desigual en una operación que exige igualdad de ancho y alto dan `DimensionMismatch`. Un tamaño de rectángulo no positivo da `InvalidDimensions`. Coordenadas y filas inválidas dan `OutOfBounds`. Comprobar `0 ≤ x < width` y `0 ≤ y < height` antes de `w ≤ width − x` y `h ≤ height − y`. En `CopyWithin` validar origen y después destino. Nunca usar `x + w` ni `y + h` antes de validar. La incompatibilidad entre tipos de píxel en la copia se rechaza al compilar.
6. Solo entonces formar `offset + y × stride + x × b`. Una subregión repite estas comprobaciones relativas a su padre. El nuevo `offset` es absoluto respecto al mismo respaldo. `Sub` hereda la admisión del padre, incluso con topes personalizados mayores que los predeterminados. No aplica de nuevo los límites de fábrica. La fila empieza en `offset + y × stride` y termina en ese valor más `row`. Las cotas anteriores demuestran que todos esos valores caben y que `end` de la hija no supera el del padre. Evitar sumar el paso al terminar la última fila, en particular con una sola fila y paso `M`.

Un error comprobable deja el destino y su relleno intactos. Las funciones que reciben `move` consumen el argumento según las reglas del lenguaje. Separar estas garantías de los fallos provocados por implementaciones externas de `Pixel8` o por una función del llamante. Evitar `Fail`, conversiones que paren el proceso y resultados parciales para argumentos fuera del dominio.

### Contratos y herramientas disponibles

Revisión contrastada de [Nexo 0.9.0, 4badaa41](https://github.com/Hackerprod/Nexo/tree/4badaa41d921902731fe644de9a8f8d27aefe680/compilador). La [guía de préstamos](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md#L344-L431) y los [contratos de coste](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md#L976-L1136) son parte de la interfaz. Un rango usado sin contexto de `Slice` puede materializar una lista. Anotar el tipo de cada corte guardado y comprobar tanto el paquete como quien lo llama.

| Operaciones | Tiempo | Memoria y promesas públicas |
|---|---|---|
| Describir, prestar, acceder a una fila o píxel, `Sub`, `Contiguous`, adoptar y extraer | Constante para píxeles incorporados | `with no_alloc, no_io, no_block, no_suspend`. Sin copias de píxeles al mover o prestar. |
| Rellenar, copiar, expandir sobre destino, editar filas | Lineal en bytes activos afectados. Para `EditRows`, una llamada por fila más el coste del cierre | Las mismas cuatro promesas. Auxiliares de tamaño constante. Ninguna fila temporal proporcional al ancho. |
| `New`, `ToBuffer` y `ToRgba8` | Lineal en bytes de salida | `with no_io, no_block, no_suspend`. Una sola lista de salida y auxiliares constantes. No duplicar la imagen fuente ni generar una lista por fila. |

Reutilizar [`core.FillList`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/core.n#L32-L39) al inicializar, y [`Reserve`, `Append`, `Capacity` y `ToList`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/prelude.n#L703-L770) si procede. `Reserve` cambia capacidad y deja la longitud igual. La copia a un destino ya existente sí necesita recorrer sus posiciones. No reimplementar listas, asignadores, cálculo de tiempo, ficheros ni parseo de enteros. [`std.mem`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/mem.n#L14-L39) tiene reservas brutas falibles que requieren módulos de confianza. El núcleo propuesto prescinde de ellas.

En los programas de prueba usar [`std.fs`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/fs.n#L189-L211). `OpenRead` permite lectura incremental, aunque una lectura corta no asegura fin. Para escribir, `WriteBytes` y `AppendBytes` reciben `Bytes` y reabren por llamada. Contabilizar esas copias y aperturas solo en los ensayos de archivos. Las mediciones de memoria a memoria no deben incluirlas.

## 5. Qué se pudo comprobar en A

### Lenguaje y consumo

Cada sonda usó dos paquetes temporales unidos por una dependencia local. Se probaron tres niveles sin cambiar el compilador.

1. **Préstamos ejecutados.** En una geometría fija de dos filas y dos grises, un consumidor externo obtuvo una vista de una lista, una subvista y un `Result<Slice<U8>, Error> from(self)`. Tras cerrar los préstamos, una función `CallMut` con captura editable sumó 6 y modificó solo dos posiciones. `nexo run --no-hot` y el ejecutable de `nexo build --no-hot` dieron `[81, 9, 2, 83, 10, 4, 85]`.
2. **Genéricos ejecutados.** Otra sonda combinó `Layout<P>`, `View<P>`, `Buffer<P>` sin campo ficticio de tipo `P`, `Pixel8` con canales en `Array<U8, length: 4>`, `Bind … from(data)`, cierre directo con `move` y `IntoBytes` mediante `return move self.data`. Con una escritura tipada adicional del valor 33, ambas vías dieron `[81, 33, 2, 83, 10, 4, 85]`. Pasaron `check --costs`, `check --trust`, `fmt . --check`, la prueba del consumidor y `lock --check`. El comprobador confirmó que las 14 funciones y métodos de la sonda no reservan memoria. Las dos listas del consumidor corresponden a la entrada y al resultado esperado.
3. **Superficie comprobada por tipos.** Una tercera sonda con cuerpos simulados declaró la superficie del apartado 3, incluidos los tipos de píxel, genéricos, valores por defecto, destinos, copias, expansión y callbacks. El consumidor con las llamadas y el ejemplo pasó comprobación, formato y construcción. Este ensayo comprueba sintaxis y resolución de tipos. La lógica variable de geometría, los errores reales, las transformaciones y los costes de esas funciones quedan para C y D.

**Leyes de un tipo externo.** En la revisión de la propuesta añadí una sonda con `Sample(value: U8)` y `Mark(on: Bool)`, ambos de formato `Gray8`. `Sample` conserva el byte. `Mark` decodifica mediante `raw[0] > 0` y codifica con 0 o 255. Ambos superan la vuelta desde todos sus valores. Para `raw = [v,71,2,63]`, variando `v` de 0 a 255, `Sample` respeta las 256 vueltas desde bytes y `Mark` altera 254. En particular 9 vuelve como 255. El test detectó las 254 infracciones tanto en intérprete como en binario. El contrato de efectos del genérico que llama a los tres métodos pasó `check --costs`. Quitar los cuatro efectos del trait produjo `NX-E0412`, `NX-E0413`, `NX-E0414` y `NX-E0415`. La prueba separa la verificación del compilador de las propiedades de los datos.

Los ensayos negativos separados dieron `NX-E1318` al devolver una vista prestada de un dueño local o de una lista local, `NX-E1105` al modificar un dueño prestado, `NX-E0102` al escribir un `Rgba8` en `Buffer<Gray8>`, `NX-E1308` al construir desde fuera el dueño con un campo privado y `NX-E0202` al usar una lista entregada. Repetirlos como casos `compile_fail` en la implementación.

### Oráculo de regiones independiente

Regenerar las siguientes combinaciones en el orden indicado, con el último índice variando más rápido.

- Modo en `L, LA, RGB, RGBA`, ancho en `1, 2, 5, 17, 31`, alto en `1, 2, 4, 9` y relleno en `0, 1, 3, 17`. Para `b` canales, prefijo de 3 bytes, `stride = b × ancho + relleno`. Prefijo y huecos valen 165.
- La esquina del recorte usa `x = 1` si ancho > 2 o cero en otro caso, e igual para y con el alto. Tamaño `max(1, ancho − 2) × max(1, alto − 2)`. En cada posición absoluta `(i,j)` y canal `k` desde cero escribir `(11 + 17i + 37j + 61k) mod 256`. Si existe alfa, forzar a cero únicamente el alfa del píxel de la esquina del recorte.
- El oráculo escalar genera directamente el área solicitada con la fórmula, sin reutilizar lógica de pasos. Concatenar los bytes activos recortados, fila a fila y sin cabeceras. En 320 casos resultaron **21.560 bytes** con SHA-256 `43e78a11d9c727e5d7caba0250deb032441dcc4aad22afb548bc8b7c95486a42`. Comparar siempre los bytes, además de comprobar la huella del corpus.

| Referencia ejecutada | Cómo se obtuvo el resultado |
|---|---|
| NumPy 2.3.5 | `ndarray((h,w,b), uint8, buffer, offset=3, strides=(stride,b,1))` con el último relleno ausente. Las 320 ventanas compartieron memoria y `tobytes()` coincidió. |
| Pillow 13.0.0 | `Image.frombytes` con modo explícito, raw, paso y orientación 1, sin prefijo y con el último relleno completo, seguido de `crop` y `tobytes`. Coincidieron las 320. |
| pyvips 3.2.0 / libvips 8.18.8 | `new_from_memory` sobre una entrada compacta sin relleno, `crop` y `write_to_memory`, caché de operaciones desactivada. Coincidieron las 320. Esta vía confirma la geometría y los canales. |
| Rust 1.99.1 / image 0.25.10 | `FlatSamples` con `SampleLayout::row_major_packed` ajustando `height_stride`, respaldo mínimo después del prefijo, `as_view`, `view` y `get_pixel`. Coincidieron las 320. |
| Go 1.27.5 | `image.Gray` e `image.NRGBA` con paso y respaldo mínimo, `SubImage` y coordenadas del padre, acceso mediante `GrayAt` y `NRGBAAt`. Coincidieron los 160 casos aplicables, 10.780 bytes. |

Para RGBA de 5 × 4 con tres bytes de relleno, la imagen empieza en el byte 3, `stride = 23` y `End = 92`. La subvista de 3 × 2 empieza en el 30, `Span = 35` y `End = 65`. El resultado compacto esperado en hexadecimal ocupa 24 bytes.

```text
41 7e bb 00  52 8f cc 09  63 a0 dd 1a
66 a3 e0 1d  77 b4 f1 2e  88 c5 02 3f
```

Las coincidencias corresponden a los oráculos. C deberá incluir el generador y las entradas verificables, y D comparará los resultados del paquete real.

## 6. Banco de CPU y RAM

### Línea de base ejecutada antes de implementar

La pregunta de esta sonda es cuánto cuesta copiar píxeles entre dos respaldos ya existentes. El programa Nexo contiene un bucle de bytes entre dos `Slice<U8>` de igual longitud. Se comprueba la longitud antes del bucle y se asigna `dst[i] = src[i]` para `i` de cero a `Len(src)` exclusivo. Se mide tanto una llamada por fila como una sola para toda la superficie compacta. No se incluyen búsquedas de píxeles, geometría ni la API futura. Los controles externos distinguen la operación de biblioteca de su acceso directo a bytes.

Entorno compartido Linux 6.18.64 x86-64, AMD EPYC 9V74, GCC 14.2.0, CPU lógica 3, `GOMAXPROCS=1`. `nexo build --no-hot` sin ajuste de CPU, `go build` 1.27.5, `cargo build --release --locked` con Rust 1.99.1 e `image = { version = "=0.25.10", default-features = false }`. Cada proceso inicializa dos superficies de 1.920 × 1.080 × 4 bytes, con `src[i] = i mod 256` y `dst[i] = 57`. Se recorren todos los bytes antes de medir.

1. Ejecutar cuatro copias de calentamiento y a continuación 64 copias cronometradas con `time.Ticks`, `time.Now`/`Since` o `Instant`. En cada serie reiniciar `k` en cero. Antes de cada copia cambiar `src[(k × 123457) mod 8294400]` a `k + 42` y después sumar el byte correspondiente de destino. Usar `black_box` sobre las dos referencias de Rust. La suma cronometrada debe ser 4.704. Tras parar el reloj, `Σ (i+1) × dst[i]` debe ser 4.385.845.053.633.856.
2. Para Go usar dos `image.NRGBA`, `draw.Draw` con límites del destino, origen cero y `draw.Src`, o `copy(dst.Pix,src.Pix)`. Para Rust usar dos `RgbaImage`, `GenericImage::copy_from` en (0,0), o `dst.as_mut().copy_from_slice(src.as_raw())`. La variante Nexo por filas hace 1.080 llamadas con cortes de 7.680 bytes. Los tres controles compactos copian 8.294.400 bytes por llamada.
3. Ejecutar once rondas, un proceso nuevo por combinación y ronda, sin procesos del banco simultáneos. Barajar en cada ronda la lista resultante de la anterior con `random.Random(73)` de Python 3.12.14, orden inicial Nexo filas, Nexo compacto, Go compacto, Rust compacto, Go draw y Rust copy_from. Usar un lanzador pequeño que haga `fork`, `exec` y `wait4` del proceso individual. Informar CPU de usuario más sistema y RSS máximo del hijo en KiB. Incluyen arranque, preparación, calentamiento y comprobaciones. El reloj interno solo cubre las 64 iteraciones. El caudal cuenta una vez los bytes útiles de destino.

| Vía | Mediana interna ms | Q1–Q3 ms | GiB/s | CPU total ms | Pico RSS KiB |
|---|---:|---:|---:|---:|---:|
| Nexo · bucle por fila | 47,16 | 36,98–57,42 | 10,48 | 77,44 | 16.768 |
| Go · `draw.Src` | 50,94 | 45,90–72,96 | 9,70 | 85,03 | 18.496 |
| Rust · `copy_from` | 146,74 | 125,48–161,98 | 3,37 | 167,78 | 17.216 |
| Nexo · bucle compacto | 46,86 | 42,29–60,13 | 10,55 | 83,37 | 16.768 |
| Go · `copy` compacto | 32,51 | 27,52–39,74 | 15,21 | 64,66 | 18.380 |
| Rust · `copy_from_slice` compacto | 49,98 | 40,04–62,06 | 9,89 | 70,23 | 17.204 |

Todas las columnas de coste son medianas, salvo el intervalo intercuartílico inclusivo. El caudal se deriva de la mediana de tiempo. Los dos respaldos suman 16.200 KiB lógicos. El pico del proceso incluye las bibliotecas, el ejecutable y el asignador.

La desviación absoluta mediana relativa de los tiempos internos estuvo entre el 14,4 % y el 25,2 %. Repetí la serie completa. En el mismo orden de la tabla las medianas internas fueron 72,78, 90,31, 175,67, 70,25, 54,05 y 97,43 ms. Las medianas de CPU total fueron 114,07, 157,71, 215,95, 116,18, 104,75 y 123,94 ms. Se conservaron las sumas y todos los picos medianos de la tabla salvo la última vía, con 17.184 KiB. La dispersión y la diferencia entre rutas de un mismo motor aconsejan publicar ambas y repetir en un equipo estable. Estos números no predicen el rendimiento de una biblioteca completa.

### Dos límites del entorno verificados por separado

**Expansión de canales.** [`--cpu x86-64-v3`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md#L38-L39) ya selecciona AVX2. La selección de arquitectura no asegura que un bucle concreto aproveche esos registros. En una sonda con `nexo build --no-hot --cc gcc --cpu x86-64-v3`, inicializar 32.768 grises a 23 y 131.072 bytes de salida a cero. Para `k` de 0 a 9.999 escribir `src[k] = k.WrappingU8()` y expandir toda la fila a RGBA8, alfa 255. Verificar después la suma 13.746.072. Tras dos rondas de calentamiento, se mezclaron las variantes con semilla 19 y se midieron once procesos por variante sobre la CPU 3. La tabla recoge solo los programas Nexo.

| Operación de la sonda | Tiempo interno ms | MAD relativa |
|---|---:|---:|
| Escribir `v,v,v,255` en cuatro posiciones de `edit Slice<U8>` | 291,48 | 6,47 % |
| Formar `U32(v).WrappingMul(65793).BitOr(4278190080)`, desplazar 0, 8, 16 y 24 bits y extraer cada byte con `WrappingU8` | 600,78 | 2,05 % |
| Misma palabra, una escritura en `edit Slice<U32>` por píxel | 52,24 | 6,33 % |

El informe de GCC sobre el C emitido con `--emit-c`, recompilado con las opciones del [compilador](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/src/toolchain.rs#L139-L155) y `-fopt-info-vec-all`, desestimó por coste la vectorización del primer bucle y señaló vectores de 32 bytes en los otros dos. La tercera vía cambia el tipo y depende del orden de bytes para su interpretación. Pasar un `List<U32>` a un parámetro `view Slice<U8>` da `NX-E0102`. Seguir [Nexo#69](https://github.com/Hackerprod/Nexo/issues/69) y medir futuras mejoras de escritura agrupada sobre bytes sin sustituir el contrato público ni añadir código nativo al producto.

**Falta de memoria.** En Linux, compilar un `Main` con `var data: Bytes = [1, 2, 3]` y `edit data.Reserve(67108864)` usando `nexo build --no-hot --stack 8`. El proceso normal conservó longitud 3 y declaró capacidad 67.108.867. Bajo `ulimit -v 49152` aplicado solo al hijo, terminó con código 101 y «no queda memoria». `edit data.TryReserve(67108864)` produjo `NX-E1402`. La propuesta de reserva falible se sigue en [Nexo#70](https://github.com/Hackerprod/Nexo/issues/70). La biblioteca puede prevenir excesos del presupuesto declarado y ofrecer operaciones sobre destino preasignado. No debe prometer que toda reserva fallida será un error recuperable.

### Banco de 0.1.0 · qué se ejecuta

C incluirá en `bench/` los programas, el generador, versiones, bloqueos y las órdenes para generar el manifiesto y ejecutar los perfiles `completo` y `breve`. D regenerará todo desde una copia limpia. Los motores externos son ejecutables aparte. El banco de costes usa una muestra de las pruebas de corrección. El perfil breve sirve para iterar y el completo es obligatorio para publicar la entrega.

**Datos comunes.** Cada trabajo se identifica por cinco enteros `j,f,t,d,a`. `j` identifica la operación de la tabla siguiente. Los demás índices se numeran desde cero.

- `f` recorre `Gray8, GrayAlpha8, Rgb8, Rgba8`. Hay `b = f+1` bytes por píxel. `t` recorre en orden 32 × 32, 257 × 129, 1.920 × 1.080, 3.840 × 2.160, 1 × 4.096 y 4.096 × 1. Las dimensiones activas son `w,h`.
- `d=0` usa el dueño compacto y `d=1` una región prestada de igual tamaño con prefijo de 5 bytes, paso `r + pad(r)` y sufijo de 11, donde `r=w×b` y `pad(r)` vale 3 si `r` es par o 2 si es impar. Un destino independiente preasignado es compacto para `d=0`. Para `d=1` tiene prefijo 7, paso `r' + pad(r') + 4` y sufijo 13, donde `r'` es su ancho activo en bytes. En ambos casos desplazados el sufijo empieza en `End()`. Rellenar todos los huecos y extremos con 165 y los píxeles del destino previo con 57. Los destinos de expansión tienen cuatro canales. Toda operación que entrega un dueño nuevo produce salida compacta.
- `a=0` repite en cada píxel el prefijo de longitud `b` de `[17,54,91,128]`. `a=1` usa `(11 + 17x + 37y + 61c) mod 256` para el canal `c` desde cero y fuerza solo el alfa de (0,0) a cero si existe. En las pruebas de creación el fondo de entrada es inaplicable y se comprueba la inicialización obligatoria. Los controles de transferencia reciben la lista compacta original sin perder su capacidad.
- Definir `u=max(1,floor(w/2))`, `v=max(1,floor(h/2))` y `R` de tamaño `u,v` con esquina `floor((w−u)/2),floor((h−v)/2)`. Para la operación `k` de un ciclo, el punto `p(k)` tiene coordenadas `(37k+7) mod w` y `(53k+11) mod h`. La subvista móvil tiene tamaño `u,v` y usa los mismos numeradores módulo `w−u+1` y `h−v+1`. El color `q(k)` contiene en el canal `c` el byte `(7+47k+29c) mod 256`.

**Un ciclo** comprende 1.024 operaciones para `j = 0,1,2,3,14` y dos operaciones para los demás. Reiniciar `k` en cero con cada ciclo. No reconstruir los respaldos entre ciclos de una muestra. Para cada escritura observar el píxel indicado al acabar esa operación. En lecturas observar todos los canales rectos del píxel elegido. Sumar en `I64` los canales observados y comprobar el acumulado esperado para el lote. El generador independiente proporciona tanto la suma por ciclo como el estado final. Para evitar que el compilador reduzca una secuencia de lecturas idénticas, en `0,1,2` recorrer las 1.024 posiciones en orden circular empezando en `númeroDeCiclo mod 1024`, sin alterar el conjunto ni la suma.

| `j` | Trabajo por operación, dentro del reloj |
|---:|---|
| 0 | `Sub` móvil y lectura de su (0,0). |
| 1 | `Row` de la y de `p(k)` y lectura de los `b` bytes del píxel x. |
| 2 | `Get` en `p(k)`. |
| 3 | `Set` de `q(k)` en `p(k)` y lectura de vuelta. |
| 4 | `Fill` completo con `q(k)` y lectura en `p(k)`. |
| 5 | `FillRect` en `R`, o `Sub(R)` y `Fill` del descriptor prestado, con `q(k)`. Leer la esquina de `R`. |
| 6 | `CopyWithin`. Definir `dx=1` si `w>1` y 0 si no, igual `dy` para h. Mover `(w−dx) × (h−dy)` de (0,0) a `(dx,dy)` en `k=0` y en sentido inverso en `k=1`. Antes de cada traslado poner `q(k)` en la esquina de origen y después leer la de destino. |
| 7 | `EditRows` en toda la región. Aplicar XOR con 1 a cada byte activo. Leer `p(k)`. Al terminar cada ciclo vuelve el fondo original. |
| 8 | `ToBuffer` y lectura del primer píxel del dueño nuevo. |
| 9 | `ExpandInto` en destino preasignado y lectura del primer píxel de salida. |
| 10 | `ToRgba8` y lectura del primer píxel del dueño nuevo. |
| 11 | `CopyFrom` de la región completa sobre otro respaldo y lectura del primer píxel de destino. |
| 12 | `New` con ceros y lectura del primer y último píxel. Medir aquí la creación lógica. |
| 13 | `New` y primer uso completo. Sumar cada byte inicial, que debe ser cero, y sustituirlo por `1+k`. Leer el último píxel escrito. Así se tocan todas las páginas. |
| 14 | Una vuelta `Adopt → IntoBytes`. Antes de entregar la lista cambiar el píxel `p(k)` a `q(k)`. Tras extraerla leer ese píxel, verificar longitud y capacidad. |

En `8–11` cambiar el primer píxel de la fuente a `q(k)` antes de cada operación y rehacer el préstamo. Contar ambos pasos. En `8,10,12,13` soltar la salida anterior antes de obtener otra y conservar la última para verificarla. Para `d=0` con un destino externo en `9` usar su lista compacta y `Tight<Rgba8>`. Las escrituras de marcadores, el consumo observable y los cierres de los resultados intermedios forman parte de cada intervalo en las tres rutas. Excluir preparación, generación del oráculo y cotejo final del intervalo. Conservar las sumas incluso cuando no se imprime el resultado detallado. Usar `black_box` en Rust y comprobar mediante el código emitido o duplicación del lote que las operaciones se ejecutan. Si el optimizador las elimina, el ensayo es inválido.

**Manifiesto determinista.** Generar y verificar antes de medir los identificadores en orden lexicográfico, las rutas, los controles, las exclusiones y el número de procesos. Las huellas siguientes son SHA-256 de las filas ASCII `j,f,t,d,a` sin cabecera, sin espacios y con LF final en cada fila.

| Conjunto | Selección | Filas | Huella |
|---|---|---:|---|
| Corrección | Todos los `f,t,d,a` para `j=0…11` y solo `d=0` para `j=12…14` | 1.296 | `ea9c741f58c81e054c16fc097285c4e488e6c206d3698fde3d51289f3355a867` |
| Completo | Para `j=0…10` usar cada `f` con `t=(j+2f) mod 6`. Para `j=11` los 24 pares `f,t`. Para `j=12…14` cada `f` con `t=f`. En todos usar `d=(f+t) mod 2` y `a=(floor(f/2)+floor(t/2)) mod 2` | 80 | `1a019637f2c18d9371bddaad3ec7a9a022aa1079d081bfe7732af5c7c74e05c7` |
| Breve | Del completo tomar para `j=0…14`, en orden, `f=[0,3,2,1,3,1,3,0,1,2,1,3,0,1,2]`. Para `j=11` tomar solo `t=2` | 15 | `4bd91ebc39060caa55bce0f601f2402ef48ef351929ad88fe0c4049af2667270` |

En corrección ejecutar al menos un ciclo por fila y comparar todos los bytes finales y los centinelas con una implementación independiente. Son 96 combinaciones de datos, de las cuales 48 son compactas y aplicables a la creación y la transferencia. Se suman a los 320 recortes, las 42.000 copias, las secuencias y los casos negativos del apartado 7. En rendimiento evitar atribuir un coste aislado a un factor que cambia junto a otro.

### Rutas y equivalencia

Cada trabajo tiene una vía del paquete Nexo, una de Rust y una de Go. Son tres ejecutables compilados con las versiones y opciones portátiles de la línea de base. Identificar por separado las rutas de biblioteca **L** y los controles **C**. Los controles conservan el trabajo lógico y se publican, pero no deciden los umbrales entre bibliotecas. Un acceso implementado manualmente en Go no cuenta como otra biblioteca de imagen. Clasificar la vía de la API pública de Nexo como L y registrar las tres rutas incluso cuando una externa solo proporcione un control.

| Trabajo | Rust 1.99.1, image 0.25.10 | Go 1.27.5 |
|---|---|---|
| Subvista, fila, lectura y escritura puntual | `ImageBuffer` compacto o `FlatSamples` y `as_view` / `as_view_mut`. `view`, `get_pixel` y `put_pixel` son L. Para `Row` delimitar el intervalo en las muestras prestadas comprobando su longitud, C. | `image.Gray` y `image.NRGBA` con `SubImage` y coordenadas del padre, `GrayAt` / `NRGBAAt` y `SetGray` / `SetNRGBA` son L. Fila mediante `PixOffset` y un corte, C. Para LA y RGB, descriptor de bytes con origen, dimensiones y paso y vistas reales en Go, C. |
| Rellenos y edición de filas | Recorrer las filas activas de muestras y llenar por canales o aplicar XOR. El bucle explícito es C. | Mismo recorrido sobre `Pix` o el descriptor de bytes, C. |
| Copia y traslado dentro del respaldo | `GenericImage::copy_from` y `copy_within` sobre el dueño o la vista mutable, L. | `draw.Draw` con `draw.Src` en Gray y NRGBA, con el mismo objeto como fuente y destino para el traslado, L. En LA y RGB copiar filas con `copy` en orden de solapamiento seguro, C. |
| Materializar y expandir | `ImageBuffer::new` y `copy_from` para materializar. En expansión, `Pixel::to_rgba` por píxel y `put_pixel` sobre el destino preasignado o `ImageBuffer::from_fn` para el nuevo. Son L con el bucle de adaptación incluido. | Materializar en `NewGray` o `NewNRGBA` más `draw.Src`, L. Materialización LA y RGB y expansión de cualquier formato por filas en Go, C. Para `ToRgba8` reservar destino nuevo aun si ya es RGBA. |
| Creación y transferencia | `ImageBuffer::new` y `from_raw` con longitud exacta seguido de `into_raw`, L. Igual primer uso en `j=13`. | `NewGray` y `NewNRGBA`, L. `make` para LA/RGB y envoltura por referencia para la transferencia de cualquier formato, C. La envoltura de Go no verifica exclusividad. |

En `j=11,f=3` añadir tres controles de bytes de categoría C, uno por ejecutable. En compacto usar una sola copia y en desplazado una por fila, con el bucle de `Slice` de la línea de base, `copy_from_slice` y `copy` respectivamente. Contar los mismos cambios de origen y lecturas de destino. Así se obtienen 258 rutas en el perfil completo y 48 en el breve. En `j=1,4,5,7` solo hay controles externos. Dar las cifras de cada vía sin atribuir una diferencia de interfaz a la biblioteca.

Ninguna ruta puede premultiplicar, perder color oculto, sustituir un préstamo por una copia ni entregar salida pendiente de evaluación. Si falla la equivalencia, informar del fallo y corregir el adaptador antes de comparar. Mantener NumPy, Pillow y libvips como oráculos en 0.1.0. Las llamadas de Python por píxel y las copias de enlace quedan fuera de las razones de CPU del núcleo. Los futuros ensayos de extremo a extremo identificarán la llamada vacía del adaptador, las materializaciones (`tobytes` o `write_to_memory`) y el motor efectivo.

### Medición, controles y presupuesto

Ejecutar en Linux con afinidad a una CPU lógica disponible, preferiblemente la 3, un hilo por motor y `GOMAXPROCS=1`. Registrar versiones, opciones, modelo de CPU, afinidad y carga. Usar un lanzador mínimo que cree y espere a cada hijo mediante `fork`, `exec` y `wait4`. No heredar del generador los mapas grandes de datos al medir el pico. Solo un hijo de medición a la vez, salvo el ensayo de servidores. [`time.Ticks`](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/time.n#L3-L6) mide tiempo transcurrido. La CPU del proceso se recoge externamente mientras siga pendiente [Nexo#71](https://github.com/Hackerprod/Nexo/issues/71).

1. **Calibrar cada ruta en un hijo propio.** Probar lotes de 1, 4, 16, 64, 256, 1.024, 4.096 y 16.384 ciclos completos, reponiendo el estado inicial antes de cada lote. Parar en el primero que dure al menos 3 ms, al llegar a la última opción o tras acumular 100 ms de intervalos piloto. Tomar el último intervalo positivo dividido por sus ciclos como `τ` en ns/ciclo. Si no existe ninguno, invalidar la medición. Aplicar `acotar(x) = max(1,min(16384,x))`. Congelar los recuentos hasta terminar ambas series.
2. **Tiempo por operación.** Para cada ruta usar `acotar(ceil(20000000/τ))` ciclos en un proceso nuevo por ronda. Medir únicamente el bucle y normalizar por su número real de operaciones. El objetivo es 20 ms y una sola vuelta puede superarlo. Señalar muestras demasiado cortas por el tope de ciclos. Publicar ns/operación y, en operaciones masivas, megapíxeles/s y GiB/s. Contar una vez los bytes activos de destino, solo el área escrita en `5` y `6`, excluyendo huecos, lecturas auxiliares y marcadores. En `12` informar creaciones/s y reservar el caudal de primer uso físico para `13`.
3. **CPU y RAM con trabajo idéntico.** En otros hijos ejecutar en todas las rutas de cada trabajo exactamente `acotar(floor(10000000/max(τ)))` ciclos, donde el máximo incluye los controles de bytes de ese trabajo. Se apunta a 10 ms en el motor más lento. Preparar los mismos datos, tocar los respaldos preasignados completos, ejecutar un ciclo de calentamiento fuera del intervalo y restablecer el estado inicial. Hacer lo mismo en la pasada de tiempo. En ambas pasadas validar al final la suma observada y todos los bytes de los respaldos vivos, incluidos los huecos. Comparar mediante el mismo recorrido lineal contra el modelo fuera del reloj interno. Evitar una copia adicional del tamaño de la imagen para el verificador. El proceso sí incluye preparación, calentamiento, validación y cierre. Publicar por separado CPU de usuario, de sistema, su suma y RSS máximo absoluto del hijo en KiB. Informar también longitud, capacidad y espacio auxiliar. Usar para las comparaciones de CPU y RSS solo esta pasada de recuento común.
4. **Controles de proceso.** Por ronda, un hijo vacío por ejecutable que inicializa argumentos y reloj y emite la respuesta mínima, y un hijo de páginas por ruta. Este último prepara los mismos datos y número de respaldos con las mismas capacidades previstas, incluidas las salidas lógicas cuando se crean. Escribir y leer todas las páginas y recorrer el mismo número de bytes de comprobación, sin invocar la operación de imagen. Documentar cualquier diferencia de capacidad observada. No compartir el control de páginas entre rutas ni restar máximos. Señalar dominio del coste base si el control vacío o de páginas llega al 50 % de la mediana de CPU o del pico mediano que se examina. Publicar esos valores sin inferir un coste neto.
5. **Series e incertidumbre.** Dos rondas descartadas y once medidas, siempre con procesos nuevos. Cada ronda parte del orden lexicográfico de los identificadores, seguido del orden Nexo, Rust, Go y después sus controles de bytes, con las pasadas de tiempo, trabajo común y páginas en ese orden por ruta. Añadir los tres vacíos al final y barajar la lista con `random.Random(7300 + 100×serie + ronda)` en Python 3.12.14, numerando desde cero. Informar mediana, cuartiles inclusivos y `MAD relativa = mediana(|x−mediana(x)|)/mediana(x)` para tiempo normalizado, CPU total y RSS. Si cualquier ruta o control supera 5 % en su métrica, o su mediana es cero, repetir una vez el perfil completo seleccionado, incluidas sus rondas descartadas y controles, con los lotes ya fijados. Publicar ambas series. Si persiste la dispersión o el cero, marcar la métrica inconcluyente para clasificaciones. No escoger la serie favorable.
6. **Presupuesto.** Por serie hay `13 × (3×rutas + 3)` procesos. Resultan 10.101 en completo y 1.911 en breve. Incluyendo pilotos y hasta dos series, los máximos son 20.460 y 3.870 respectivamente. A los objetivos de 20 y 10 ms, las dos pasadas temporizadas de dos series sumarían unos 201 s o 37 s. El resto del coste depende de arranques, controles, operaciones grandes y validación. Presupuesto operativo de 45 minutos para el perfil completo y tres minutos para el breve, sin compilación ni pruebas de corrección. Tope de 10 s por hijo. Ante plazo agotado o salida anómala guardar identificadores, errores y todas las muestras parciales, declarar la serie incompleta y reanudar por los identificadores que faltan tras diagnosticar la causa. No rebajar el recuento ni la cobertura para cumplir el plazo. Si cambian el equipo, las opciones o los ejecutables, reiniciar la serie y su calibración.
7. **Registro.** Por proceso conservar en CSV o JSON perfil, identificador, ruta, categoría L o C, fase, serie, ronda, semilla, ciclos, operaciones, bytes, tiempos brutos, capacidades, límites, sumas esperadas y reales, estado y motivo de exclusión. Registrar también descartes y pilotos. El manifiesto fija qué resultados se esperan. Exigir correspondencia exacta entre el manifiesto y las mediciones.

**Comprobación del plan en A.** Un generador temporal enumeró los tres conjuntos y comprobó las huellas, los límites de las subregiones móviles, los máximos de procesos sin identificadores duplicados y la igualdad del número de ciclos de CPU dentro de cada trabajo. Para tres tiempos de ciclo simulados de 4, 40 y 640 µs, la regla fijó respectivamente 5.000, 500 y 32 ciclos en la pasada de tiempo y 15 ciclos para cada ruta en la de CPU. Los presupuestos de duración son objetivos para C y D. Todavía no se ha medido el paquete.

### Latencia de aplicaciones y evolución

Para 0.1.0 ejecutar además tres cargas Nexo, una vez cada una tras el perfil completo y separadas del banco anterior. Son seis hijos adicionales en total, con plazo de 60 s por carga y sin repetirlas por el ruido del banco. Registrar las latencias individuales, la mediana y el p95 como el elemento `ceil(0,95×n)` en orden ascendente desde 1. La CPU y el RSS se informan por proceso, sin sumar picos.

- **Juegos.** Un proceso para una ficha y otro para un cuadro. En cada uno hacer ocho llamadas de calentamiento y 128 medidas. Para la ficha usar un atlas RGBA8 compacto de 4.096 × 4.096 con fondo no uniforme. Tomar una subvista 32 × 32 desde `(32×(k mod 128),32×(floor(k/128) mod 128))` y copiarla a un dueño reutilizado. Para el cuadro copiar una superficie RGBA8 compacta de 1.920 × 1.080 no uniforme a otra ya creada. Medir desde antes de pedir la ficha o iniciar la copia hasta observar el primer píxel de salida.
- **Servidores.** Cuatro procesos simultáneos con un hilo cada uno y datos privados. Tras ocho calentamientos sincronizar la salida con una barrera del lanzador. Cada hijo procesa en serie 64 solicitudes en memoria, cada una con `ExpandInto` de RGB8 no uniforme de 257 × 129 a RGBA8 preasignado. Medir desde antes de validar y vincular la entrada de la solicitud hasta leer el último píxel de salida. Calcular el p95 conjunto de 256 solicitudes y publicar afinidades. No se mide red ni espera en cola.

En etapa 2 comparar transformaciones con ImageSharp, Pillow, OpenCV o libvips bajo la misma política de muestreo y color. En 3 añadir archivos, calidad, tamaño, primer bloque útil y trabajo completo por códec. En 4 exigir la misma fuente y destino con libvips, cachés fría y caliente separadas, uno y varios trabajadores y salida forzada. En 5 medir picos y trabajo por secuencia y por rechazo temprano. Especificar en cada revisión sus nuevas celdas y el coste de los adaptadores.

## 7. Aceptación de 0.1.0

### Consumidores de referencia

| Consumidor | Demostración exigida en esta entrega | Continuación |
|---|---|---|
| Nexo.UI | Del píxel `Rgba8` a [`ui.RgbaFromBytes`](../../Nexo.UI/ui.n) en un ejemplo con las dos dependencias locales. Verificar canales divididos por 255 en `F32`, incluido alfa cero. La biblioteca `image` no depende de `ui`. | Componer y escalar recursos cuando corresponda al renderizador. |
| Juegos | Seleccionar fichas de un atlas con `Sub`, cambiar una sin tocar vecinas y desplazar un rectángulo solapado sin imagen temporal. | Reescalar pixel art y preparar subidas de textura declarando orden y alfa. |
| Servidores | Consultar `Tight` antes de reservar y reutilizar un destino externo. Mostrar rechazo sin cambios con límite un byte inferior. | Miniaturas por filas con límites por solicitud, cancelación y máxima concurrencia. |
| Editores | Duplicar solo la selección con `ToBuffer`, modificarla y restaurarla con `CopyFrom`. Verificar independencia de ambas copias. | Cadenas, deshacer por regiones y metadatos. |
| Preprocesamiento de IA | Recorrer `Rgb8` por filas hacia un destino del consumidor con orden CHW y escala elegida. Preservar índices de una máscara `Gray8` por separado. | Redimensionado e interpolación apropiados para imagen y máscara. |

### Pruebas de contrato y propiedades

- **Píxeles y copias.** Probar todos los grises, las 65.536 parejas gris/alfa y combinaciones de RGB y RGBA de canales en `0, 1, 127, 128, 254, 255`. Exigir ambas leyes del apartado 3 para cada valor y para cada prefijo de bytes de esos conjuntos, con los canales sobrantes a cero, a 255 y con el sufijo correspondiente de `[9,71,2,63]`. Verificar también lectura y reescritura sobre la misma posición con RGB oculto, inicialización a cero y expansión por los cuatro caminos. Desde un paquete externo comprobar las dos leyes de `Sample` y exigir que el comprobador de propiedades detecte exactamente los 254 fallos de `Mark` del apartado 5. Este último compila y sirve de control negativo. `Adopt` seguido de `IntoBytes` conserva orden, longitud y capacidad, incluso con capacidad adicional. Comparar vistas, copias y expansión sobre destino con el oráculo independiente.
- **Vistas.** Para cada caso del corpus, comprobar `Row` y `Get` en todas las coordenadas, `Contiguous`, copia compacta y recorte de recorte frente al rectángulo compuesto. Repetir sin último relleno, con un byte menos y con sufijo. Probar datos procedentes de `Array`, `Bytes` y cortes. Reutilizar el descriptor con listas de distintas longitudes. Con un límite de ancho elevado a 32.769, construir una fila gris de ese ancho, extraerla completa mediante `Sub` y verificar que conserva su admisión. Comprobar el número, orden, índices y tamaño de préstamos de `EditRows` y que en cada fallo se invocó cero veces.
- **Escrituras.** Comparar cada respaldo entero con la actualización de un modelo independiente, incluidos prefijo, sufijo, márgenes y relleno. Para anchos de 1 a 5 y altos de 1 a 4, enumerar por formato todos los rectángulos no vacíos y destinos válidos de `CopyWithin` con prefijo de tres bytes, sufijo de cinco y dos pasos, compacto y con tres bytes extra. Las 42.000 combinaciones incluyen 12.768 intersecciones, de ellas 5.600 identidades. El modelo copia antes todo el origen. Cubrir identidad, bordes y los ocho sentidos de desplazamiento. Para `CopyFrom` y `ExpandInto` cruzar pasos y desplazamientos distintos.
- **Aritmética adversa.** Usar enteros de precisión arbitraria en el oráculo de geometría. Para cada campo probar negativos, cero, uno, el tope y sus vecinos, mínimos y máximos `I64`. Sin reservar datos gigantes, probar `Tight<Rgba8>(2305843009213693952,1)` por desbordamiento de fila, `Tight<Gray8>(M,2)` por píxeles, `Tight<Rgba8>(2,1152921504606846976)` por bytes activos y `Strided<Gray8>(1,2,M,0)` por extensión. `Strided<Gray8>(1,1,M,M)` desborda el final. Con offset cero esa última geometría es válida para un solo byte. Probar valores enormes de esquina y rectángulos que salen por uno y verificar precedencia cuando hay varios fallos.
- **Presupuestos y fallos.** Verificar cada variante del apartado 4, incluidos topes iguales y uno inferiores. Comprobar que un RGB que cabe puede exceder el presupuesto al expandirse a RGBA. En cada rechazo comprobar el contenido completo y el estado del consumidor. Ejecutar los casos extremos con límite de tiempo y de memoria en proceso separado. Una terminación anómala, un acceso inválido, una espera sin avance o una reserva proporcional a una dimensión rechazada bloquean la entrega.
- **Secuencias reproducibles.** Generar al menos 10.000 operaciones con semilla pública 731 y registrar el primer contraejemplo reducido. Alternar escrituras puntuales, rellenos, recortes, copias y lecturas con argumentos válidos e inválidos. Mantener un modelo de filas independiente y compararlo después de cada operación. Repetir los casos reducidos en intérprete y ejecutable. Fijar además como pruebas de compilación las prohibiciones de préstamo y propiedad del apartado 5.

### Puertas de revisión

| Fase | Evidencia necesaria |
|---|---|
| B · validar la propuesta | Desde cero, comprobar las firmas y los costes críticos en otro paquete. Reproducir los casos de préstamos, las cinco familias de rechazo del compilador, los 320 recortes y su huella, y los casos aritméticos con un oráculo independiente. Reproducir las dos leyes de `Pixel8` con el tipo externo y el contraejemplo, y comprobar los efectos en las tres firmas. Regenerar identificadores, huellas, recuentos y exclusiones de los perfiles. Verificar que la matriz empareja trabajos equivalentes, que el planificador conserva el trabajo común y repetir la línea de base de copias con sus sumas y CPU/RSS. Registrar revisión, versiones, resultados y bloqueos concretos antes de pasar a C. |
| C · construir | Implementar solo 0.1.0 en Nexo. Entregar documentación de uso y costes, `examples/consumer/` con dependencia local `image = { path = "../.." }` y bloqueo actualizado, pruebas, vectores externos y banco. Cubrir todas las firmas, los cinco ejemplos, las 1.296 filas de corrección, las variantes de error y las propiedades anteriores. Publicar los resultados reales de la biblioteca, incluso si son desfavorables. |
| D · verificar | Repetir en limpio sin reutilizar salidas calculadas por C. Auditar los accesos a memoria, las dependencias y los contratos. Ejecutar oráculos y banco con versiones identificadas y revisar las discrepancias byte a byte. Exigir cero divergencias no explicadas, cero escrituras fuera de región, cero reservas en las vías prometidas y crecimiento constante de auxiliares al aumentar el área con los mismos destinos prestados. Entregar informe con revisión exacta y decisión de paso o bloqueo. |

En C y D ejecutar `nexo check`, `nexo check --costs`, `nexo check --trust`, `nexo test`, `nexo test --doc`, `nexo fmt . --check` y `nexo doc --json`. Verificar `nexo lock --check` desde cada consumidor, contrastar `nexo run --no-hot` con el ejecutable optimizado de `nexo build --no-hot` y distinguir las dependencias de prueba de las del producto. Si un generador externo interviene en la verificación, fijar su versión, sus parámetros y la huella de sus resultados.

En el perfil completo, por identificador y serie, investigar si la mediana de CPU total de Nexo supera 2 veces la menor mediana de las rutas L equiparables o si su mediana de picos RSS supera en más del 25 % la menor de esas rutas. Usar únicamente la pasada de recuento común. Publicar reproducción y causa o hipótesis pendiente ante cada exceso. Si una métrica está dominada por el control de proceso, presenta ruido persistente o carece de ruta L equivalente, documentarlo sin dictaminar sobre el núcleo ni calcular un cociente atribuido a él. No convertir el ruido de la máquina ni la elección de un adaptador lento en una afirmación de superioridad. Una medición ausente, una copia oculta proporcional al área en una vista o una reserva que contradiga `no_alloc` sí bloquean la entrega. Cualquier cambio posterior de contrato debe pasar de nuevo por la revisión de su etapa.
