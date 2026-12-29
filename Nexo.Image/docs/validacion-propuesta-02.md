# Nexo.Image 0.2.0 · validación independiente de la propuesta

**FAIL de B sobre `35f1ac8382575047b35672b81d609b29ac639ed0`, 29 de diciembre de 2026.** La [propuesta](propuesta-02.md) cubre las operaciones de la [segunda etapa](propuesta.md#etapa-2--transformar-sin-confundir-lectura-y-escritura). Hay dos bloqueos antes de C. El cálculo literal del bilineal incumple la igualdad que exige el banco y el control de páginas no alcanza a Rust. Ambos tienen soluciones comprobadas sin cambiar las operaciones ni el calendario.

La propuesta leída tiene SHA-256 `c91dbb88a678315cdeb885c52d8471421b5a697c8425fa9e14763ba75d88f4b4`. Partí de una exportación propia de `05bb3698cb5275b26b578b223573c4d8287f38d5`. Escribí en un directorio temporal un consumidor Nexo, modelos numéricos y adaptadores nuevos para Rust y OpenCV. Las mediciones siguientes corresponden al piloto externo y a controles de viabilidad. El producto 0.2.0 queda pendiente de implementación.

## B1 · redondeo observable en bilineal y alfa

En el trabajo `b` del §7 el canal rojo del destino en (1,1) toma muestras de las dos primeras filas de la esquina superior izquierda. Los pesos por eje son 3/4 y 1/4. Al aplicar el orden horizontal y luego vertical del §3 con los canales normalizados del §4 obtuve esta reproducción tanto en `nexo run --no-hot` como en `nexo build --no-hot --stack 8`.

```text
use std.math;

fn Main() {
    let a = 0.75 * (11.0 / 255.0) + 0.25 * (28.0 / 255.0);
    let b = 0.75 * (48.0 / 255.0) + 0.25 * (65.0 / 255.0);
    let v = 255.0 * (0.75 * a + 0.25 * b);
    Print("{v} {math.Floor(v + 0.5)} {(9*11 + 3*28 + 3*48 + 65 + 8)/16}");
}
```

La salida es `24.499999999999996 24.0 25`. El oráculo entero y los dos motores dan 25. En NumPy F64 sobre toda la entrada de `b`, al normalizar antes de ponderar, **300.444 de 2.359.296 canales** quedaron un nivel por debajo del oráculo. La tolerancia general del §6 cubre un nivel, pero el §7 exige coincidencia exacta para esta ruta. Ocurre también fuera de Nexo.

**Cierre propuesto.** Especificar para bilineal codificado sin alfa la acumulación F64 de las muestras en unidades de byte, con la división por 255 después de ambas pasadas y antes de aplicar `q`. Con los mismos datos y sólo ese cambio obtuve cero diferencias. Es una regla por tipo de cálculo que también puede usar cualquier tamaño. Mantener las mismas operaciones al procesar un paso aislado, una cadena, una ventana o un destino prestado. Añadir (1,1) como regresión.

Hay otra frontera que puede cambiar un canal entero. En YA de 2 × 1 a 5 × 1 bilineal, usar `[(255,5),(0,0)]`. En x=3 el centro cae en `u=9/10`. La elección del peso cambió el resultado en ambos ejecutores de Nexo.

| Primer peso | Alfa antes de cuantizar, en unidades de byte | Resultado YA |
|---|---:|---|
| `1.0 - (9.0/10.0)` | 0,4999999999999999 | (0,0) |
| `1.0/10.0` o fracción exacta | 0,5 | (255,1) |

Para reproducir, evaluar `255.0 * ((5.0/255.0) * peso)` y luego `math.Floor(valor + 0.5)`. En el primer caso la cobertura cuantizada obliga a poner a cero el color. El §6 pide comprobar la decisión F64 y además respetar un nivel por canal. Precisar qué salida es vinculante cuando la referencia de mayor precisión cambia de rama. Con la regla escrita `1−f` conviene fijar (0,0), formar `f` a partir del resto y usar en el oráculo la misma secuencia F64 para decidir la rama. Registrar la discrepancia con la razón exacta. Una tolerancia aditiva en alfa no resuelve la divergencia de 255 en el gris.

## B2 · control de RAM por motor

Según [el criterio anterior](propuesta-medicion.md#comparación-y-revisión) se usa la mediana de P−B anónima por motor y escala. En el calendario nuevo el único control indicado es `c`. Sus motores son N y O. El conjunto `id=c, motor=R` está vacío en ambas escalas. Una consulta como la de [analysis.py](../bench/fases/analysis.py) no tiene mediana para R y faltaría una condición para declarar reproducibles los contrastes de RAM con ese motor.

**Cierre propuesto.** Para N y O mantener `c`, con 4.159.079 bytes de origen y 1.852.559 de destino contando huecos, prefijos y sufijos. Para R usar `i`, con un único dueño RGBA de 1.920 × 1.080, 8.294.400 bytes tocados en P. Se puede regenerar el original al restaurar la entrada. Por motor y escala usar los seis P−B medidos, comparar la mediana en KiB multiplicada por 1.024 con la longitud en bytes, admitir hasta el 10 % y propagar el fallo a sus comparaciones de RAM.

Lo probé en hijos de control independientes, con un descarte y seis lecturas por programa. Adapté una copia del [lanzador](../bench/launch.c) para que tras `fork` enviase el PID del hijo por otra tubería. Comprobé el ejecutable en `/proc/PID/exe`, la afinidad, `clock_getcpuclockid`, las siete señales A B P W E S F, los acuses y `smaps_rollup`. En P toqué cada byte de las listas indicadas y comprobé las sumas al volver a recorrerlas. La mediana de P−B fue **5.876 KiB** en Nexo y C++ con las dos listas, **8.104 KiB** en Rust con la lista única. En las 21 observaciones no hubo intercambio y S−E anónimo fue cero. Con la espera de 20 ms en E, la mayor fracción de CPU respecto al intervalo exterior fue inferior al 0,52 %. Este ensayo prueba el mecanismo de lectura. En la campaña habrá que validarlo para cada escala sobre los adaptadores finales.

## Lenguaje, contratos y costes

Usé la [guía](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/GUIA.md) y [std.math](https://github.com/Hackerprod/Nexo/blob/4badaa41d921902731fe644de9a8f8d27aefe680/compilador/std/math.n). Probé el mismo paquete consumidor en Nexo 0.9.0 `4badaa41d921902731fe644de9a8f8d27aefe680` y `fc1d71fd9028b034fa278e92670b1e399c59214f`. Pasaron `lock --check`, `check`, `fmt . --check`, `test`, `run --no-hot` y `build --no-hot --stack 8`. Las cuatro salidas coincidieron.

- Construí un enum de recorte, capa, dimensiones y matriz de nueve F64 en un arreglo fijo. Dos capas con un corte de la primera fila de vistas RGBA y Gray, prestadas con `from`, coexistieron en el mismo arreglo. El auxiliar genérico recibió una vista, pasos, destino del mismo tipo, `edit Slice<U8>`, espacio de trabajo y `Slice` opcional de capas. Sin capas admitió tres listas vacías. Al alternar las listas de bytes y editar la F64 reproduje `[7] [16] [3] [15.966610165238235] true`, incluida la sustitución de otro dueño por movimiento.
- `check --costs --json` y el C emitido corroboran las dos direcciones de préstamo sin clonar listas, la lectura de tabla constante y el reemplazo del dueño. Las sondas críticas aceptaron `no_alloc, no_io, no_block, no_suspend`. El informe de confianza no incluye módulos propios de confianza ni librerías C. Aparecieron `list_append`, `list_room`, `mem_capacity`, `f64_bits`, `f64_of_bits`, `u64_high` y `u64_leading` de la estándar. La creación de la tabla con `Push` ocurre en `comptime`.
- Editar el respaldo todavía prestado y soltar una vista retenida por las capas dieron `NX-E1105`. Combinar vista Gray con destino RGBA dio `NX-E0102`. Reproduje [#75](https://github.com/Hackerprod/Nexo/issues/75) con `Result<T,I64>.MapErr`, `NX-E0412` y especialización U8 sin reserva. `match move` pasó el mismo contrato. La revisión de las instancias concretas de [#73](https://github.com/Hackerprod/Nexo/issues/73) sigue siendo pertinente. No encontré otro fallo atribuible al compilador.
- Los 256 valores de una tabla sRGB generada en compilación volvieron al byte original. El rojo puro dio 127,10218 y la media lineal de negro y blanco 187,51603 antes de redondear. El par Q30 a 45° fue (759250125,759250125), a −30° (929887697,−536870912) y a 17° (1026824413,313931728). A 89,999999° y 90,000001° el coseno cuantizado pasó de 19 a −19, con seno 1073741824. El subnormal mínimo positivo dio (1073741824,0) y el F64 finito máximo (−661061475,846120104). También comprobé los cuadrantes, −0 y 450°.

### Geometría, límites y errores

Rehice las ocho orientaciones en las ocho formas pequeñas mediante permutaciones de matrices. Para todos los ejes de longitud 1…16 reconstruí el centro como media de los extremos de la huella, el vecino por piso y los pesos de área mediante intersecciones racionales. Suman uno y el número de celdas nunca supera `ceil(n/m)+1`. Verifiqué para las 160 fracciones de fase distintas la suma unitaria de Catmull–Rom y una suma mínima de Lanczos3 de 0,9942985488 con mpmath 1.3.0 a 80 decimales. Este barrido verifica las fórmulas, no sustituye los 10.240 casos de producto. A 45° en 3 × 2 recuperé `0100 / 4420 / 0563 / 0060` y en 1 × 1 los cuatro ceros con vecino y borde cero.

Contrasté `Mirror` con extensión reflejada de NumPy para longitudes 1…65 y 64 posiciones a cada lado. Para `2⁶²`, `2⁶²+1` y `2⁶³−1` contrasté con enteros ilimitados la reflexión de la distancia al borde. En las ventanas de una rotación la envolvente ha de incluir los índices que se reflejan dentro de la vista. En un filtro tras recorte se extiende el recorte. La fase y las coordenadas globales pertenecen al paso actual. Este contrato admite la futura división por bloques y distingue el acceso secuencial de los códecs.

Los ejes hasta `2³⁰` mantienen `(2j+1)n` por debajo de `2⁶¹`. Las sumas de giro y sus desplazamientos de medio píxel caben en I64. Los cruces de capas con posiciones extremas deben salir antes de negar el mínimo. Los acumulados de trabajo, las tres listas, el anillo y el total vivo siguen necesitando comprobación previa de suma y producto. Para ancho 512, cuatro canales y radio 3 obtuve 14.343 valores F64 para las tres alturas. El radio, sigma e intensidad admitidos dan pesos gaussianos normalizables incluso si las colas se redondean a cero. La prueba de ambos extremos en la exportación F32 es suficiente por monotonía, también con escala negativa o cero.

| Previsión del editor | Resultado de B |
|---|---:|
| Primer y segundo máximo en bytes | 1.360.000 y 1.228.800 |
| Valores F64 | 6.405 |
| Auxiliar en bytes | 2.640.040 |
| Simultáneos, compacto y paso 1.283 | 4.311.336 y 4.312.053 |
| Trabajo por paso | 340.000 + 307.200 + 691.200 + 153.600 + 851.200 |
| Trabajo total | 2.343.200 |

La estimación cobra los resultados intermedios por paridad, cada referencia de capa y el intervalo de salida. El respaldo retenido por una subvista y la capacidad libre requieren contabilidad aparte. La vía de edición local valida todos los pasos antes del primer cambio. Para una cadena mixta el dueño original vive hasta cerrar el préstamo y mover el nuevo resultado. Mantener el error previo sin variantes nuevas conserva los `match` exhaustivos. Para fijar los errores dobles en C conviene registrar el primer índice que excede trabajo o auxiliar, reservar −1 para los fallos globales e incluir un destino corto y un último paso inválido en la misma petición. Los fallos de reserva de [#70](https://github.com/Hackerprod/Nexo/issues/70) permanecen fuera de la garantía.

También ensayé con la API 0.1.0 el control nuevo de memoria. Bajo `MALLOC_ARENA_MAX=1`, `--stack 8`, tres segundos y `RLIMIT_AS` de 160 MiB, tocar dos listas de 64 MiB y copiar entre ambas con `Layout.CopyFrom` terminó con estado cero y 131.712 KiB de RSS máximo. La suma de cada lista tras copiar fue 4.294.967.296 y sus capacidades siguieron en 67.108.864. Mantener además una tercera copia deliberada falló con 101. Esta prueba separa espacio de direcciones y pico residente.

## Fuentes y equivalencias comprobadas

El 29 de diciembre de 2026 consulté las 26 páginas distintas del §1. Todas respondieron HTTP 200. Contrasté las decisiones que pueden cambiar el resultado o el trabajo medido.

- En [ImageSharp](https://docs.sixlabors.com/articles/imagesharp/processing.html) cada procesador consume la salida del anterior. [ResizeOptions](https://docs.sixlabors.com/api/ImageSharp/SixLabors.ImageSharp.Processing.ResizeOptions.html) separa luz, alfa, ajuste y muestreador. Las opciones de giro, opacidad y extensión en los filtros justifican pedirlas explícitamente.
- [Rust image 0.25.10](https://docs.rs/image/0.25.10/image/imageops/fn.resize.html) presupone alfa premultiplicado si varía. Su [código](https://docs.rs/image/0.25.10/src/image/imageops/sample.rs.html#259-299) ensancha el soporte al reducir. En el trabajo `b` se amplía RGB al doble, sin alfa. En [libvips 8.19](https://www.libvips.org/API/current/method.Image.resize.html) la reducción puede comenzar por cajas y el redimensionado no premultiplica. [Pillow 13](https://pillow.readthedocs.io/en/stable/_modules/PIL/Image.html#Image.resize) pasa por La o RGBa y su gaussiano usa [cajas extendidas](https://pillow.readthedocs.io/en/stable/reference/ImageFilter.html).
- Las referencias de OpenCV 4.13 describen el [mapa inverso](https://docs.opencv.org/4.x/da/d54/group__imgproc__transform.html), [bordes aislados](https://docs.opencv.org/4.x/d2/de8/group__core__array.html) y [correlación en filter2D](https://docs.opencv.org/4.x/d4/d86/group__imgproc__filter.html). Contrasté las operaciones en los binarios 4.10.0. [Go draw](https://pkg.go.dev/golang.org/x/image/draw) admite destino suministrado y [Skia](https://github.com/google/skia/blob/main/include/core/SkSamplingOptions.h) fija Catmull–Rom en B=0 y C=1/2.
- Usé [source-over de W3C](https://www.w3.org/TR/compositing-1/#porterduffcompositingoperators_srcover) con fracciones de cobertura, los [umbrales sRGB](https://www.w3.org/TR/css-color-4/#color-conversion-code) y los coeficientes abreviados de la propuesta. [ToTensor](https://docs.pytorch.org/vision/stable/generated/torchvision.transforms.ToTensor.html) puede escalar U8 y [Normalize](https://docs.pytorch.org/vision/stable/generated/torchvision.transforms.Normalize.html) opera por canal. La exportación con medias y escalas en unidades de byte permite conservar los índices de máscara.

### Vectores independientes

Con Python 3.12.14, NumPy 2.3.5, Pillow 13.0.0, pyvips 3.2.0, libvips 8.18.8, un trabajador y caché de operaciones desactivada, el vecino de `[0,1]` a tres columnas dio `011` por centros y Pillow, `001` en libvips. A siete columnas el cálculo por centros dio tres ceros y las dos bibliotecas cuatro. El halo de rojo oculto más azul opaco dio `[128,0,128,128]` sobre bytes rectos en Rust, OpenCV y libvips. Pillow dio `[0,0,255,128]` y libvips con asociación y desasociación dio `[0,0,255,127.5]`.

Para las 393.216 composiciones calculé con `Fraction` las coberturas efectivas de fuente y fondo. Dividí la suma de las dos contribuciones asociadas entre la cobertura resultante, conservando el fondo si la contribución de la fuente era cero. El resultado de las opacidades 255 y 128 en (128,128) fue respectivamente `[176,74,93,192]` y `[114,123,90,160]`. A 255 Pillow difirió en 274 rojos, 247 verdes y 19 azules por un nivel, con todos los alfas exactos.

| Opacidad | SHA-256 de RGBA por filas |
|---:|---|
| 0 | `3671f46ff3b139a12166b28fe2dbcc2048af1517c1ca842e4c702244003cb62e` |
| 1 | `5e452226a1a0c418af430024f109e33f3b3334635f26ed43ef9b1e718a7f9921` |
| 127 | `9efef4bdb3cd61a9921c94831ee83db413eebf279f9fceba32d4bbccbd2a8884` |
| 128 | `51e1b3f890627c092799ed649ac2d2b93ab9b3832324de374ab1e6fd3eefa78e` |
| 254 | `c0d6c6b89a59e0d58f8be43728576a8522d06e5a536eb75446cf1c28af2b792c` |
| 255 | `0523cf81142eb337e3e2344e3f5a8ac965244df6574712cf8b57e8a359994fef` |

## Piloto y calendario

Linux 6.18.64 x86-64, AMD EPYC 9V74, páginas de 4.096 bytes. Coordinador en CPU 0, hijos en 3, variables de concurrencia OpenBLAS, OpenMP y Rayon a 1. Usé GCC y g++ 14.2.0, Rust 1.99.1, el [lock del banco](../bench/rust/Cargo.lock), `cargo build --release --locked` con `image=0.25.10` sin opciones predeterminadas, OpenCV Debian 4.10.0+dfsg-5 con un hilo y OpenCL desactivado. Verifiqué los SHA-256 de las dos descargas Debian del §7. Compilé con `-std=c++17 -O3 -DNDEBUG` y las bibliotecas compartidas core e imgproc de la misma versión. Con la caché inicial de Cargo fue necesario obtener dependencias fijadas antes de compilar sin red.

Por trabajo ejecuté seis pares alternos mediante `launch`, con calentamiento, n operaciones y una operación adicional para el volcado. Cada ciclo devuelve una salida nueva. La CPU de proceso es la suma de usuario y sistema de `wait4`. Las cifras son medianas de cada motor en orden Rust / OpenCV.

| Trabajo | n | Intervalo interno, ms | CPU de proceso, ms | Pico RSS, KiB | Suma |
|---|---:|---:|---:|---:|---:|
| r | 4 | 10,954 / 5,958 | 28,271 / 27,523 | 7.392 / 11.648 | 568 |
| g | 8 | 139,809 / 3,952 | 174,819 / 14,018 | 5.736 / 6.586 | 903 |
| b | 4 | 125,507 / 9,775 | 196,605 / 29,044 | 10.226 / 8.416 | 589 |

Los 36 volcados coincidieron byte por byte con una transposición con inversión, una réplica de celdas y el modelo entero de cuatro vecinos con pesos en cuartos. Las huellas SHA-256 siguen el orden r, g, b.

```text
e8b8b2f97f62824f061011924bf193d769f2ce7f138e636d220528bd103f0457
6dc27dbda72afe6956b5d50bb9549615cb7cdb4eae212c2cae78f152cbdb2f20
d04559858f31a8dfbb3b6390ed6bc8e73850c68f6b6d277263491137f9c0c0bc
```

Verifiqué además **las otras nueve rutas externas** fuera del cronómetro. En `c` coincidieron los dos respaldos completos y OpenCV mantuvo el puntero del destino. El área `a` coincidió con suma de bloques de 4 × 4. En `i` Rust conservó alfa y recuperó el original en la segunda inversión. Contrasté `k,u,q` con SciPy 1.17.0 en F64, convolución con matriz asimétrica y extensión `mirror`. En OpenCV invertí la matriz y usé `REFLECT_101`. Las tres salidas coincidieron tras cuantizar. En `t` coincidieron los 921.600 patrones de bits F32 contra NumPy, usando el factor redondeado antes de multiplicar.

En `p` hubo diferencias de un nivel en 86.016, 99.072, 89.088 y 104.448 canales R, G, B y A. En `h` fueron 93.204, 94.569, 94.254 y 95.856. Inspeccioné el código fijado de `Blend for Rgba` en `image/src/color.rs`. Opera en F32 y convierte con `NumCast` a U8. No hubo diferencias mayores de un nivel. En `h` el giro, recorte y vecino coincidieron exactamente. También la inversión al alimentarla con la misma salida de composición. Las comparaciones de `x,z` quedan para los oráculos de C y D.

### Recuentos y controles

Regeneré por separado los sorteos con `Random(20731)` y los bloques con las semillas 9200+j y 9300+r. Obtuve 1.024 recetas, 4.089 pasos y SHA-256 `f2256df73d90563ce05c7a1fb5aa23f4bd45832c2ba3215f73bbc2696fbebb42`.

| Calendario ASCII con LF | Hijos | Ciclos | SHA-256 |
|---|---:|---:|---|
| Completo | 406 | 3.234 | `1ee8d863335be332b2e2c7d72ebb9cd02e497fb1233230610e10e818672b23bb` |
| Descartes | 58 | 462 | `80f456bf8b1f65a53958350610c89e774216f1ce20dc6339bd5ae30372a6f984` |
| Medidos | 348 | 2.772 | `6a05677f4106efdcb522fafcbaddbfc62082a6c77f89a9c4018c89761a5bc4f0` |

Hay 196 hijos N, 126 O y 84 R. Las 406 ternas de ronda, trabajo y motor son únicas. Los 58 grupos de ruta y escala contienen seis observaciones cada uno. Pasaron las 18 pruebas de los instrumentos y análisis anteriores, incluidas las fronteras de dispersión, espera, resolución, escala, signos y márgenes. En 0.2.0 deberán ejercitarse los verificadores reales contra omisiones, duplicados, orden de señales, tiempos, huellas y reutilización de una misma serie. El piloto de B no anticipa la duración de los 406 hijos de producto ni una diferencia reproducible de rendimiento.

## Compatibilidad y archivo

Ejecuté [tests/verify.py](../tests/verify.py) en la exportación de 0.1.0. Pasaron 36 pruebas, dos documentales, los cuatro consumidores en intérprete y ejecutable, 4.282 geometrías, 14.641 rectángulos, 67.304 píxeles, 201.912 prefijos, 42.000 traslados, 320 recortes, 10.000 operaciones de secuencia y los controles de almacenamiento. Las auditorías [principal](../bench/audit.py) y [por fases](../bench/fases/verify.py) validaron 3.960 rutas de corrección, 3.870 y 20.460 procesos archivados, seis de aplicaciones y 252 por fases. Comparé los 35 y 10 archivos de ambos directorios de resultados con el árbol revisado sin diferencias ni archivos añadidos. Obtuve las huellas de índices `abf802007c0553f2772a503797679e852f339db3a944e94befcf15ec8ea9a0d0` y `79eb8de5ccaafa121aa8437583f31ec407d92d86eb1a17ae805b5129a74ed799`.

En otra exportación cambié únicamente la versión del paquete a 0.2.0. Los seis `nexo lock --check` fallaron con 1. Tras `nexo lock`, los seis pasaron tanto `--check` como `nexo check`. La huella calculada para esa simulación fue `f23b2809e87e448e3ab2d5027296e3c5bf90f1c4470f65b3cd6cdfb5f02f2c5b`. La de UI permaneció intacta. Ambas auditorías detectaron el cambio de fuentes. El verificador de pruebas anterior exige la versión 0.1.0 en todos los proyectos. Procede separar la auditoría archivada por revisión y el verificador actual por manifiesto, con regeneración de bloqueos tras cerrar las fuentes.

**Para volver a B** basta fijar las decisiones numéricas de B1, añadir el control de R de B2 o uno equivalente y repetir sus reproducciones con la propuesta revisada. Los cinco usos previstos, la biblioteca de Nexo puro, la verificación de la API previa y la separación de instrumentos nuevos y archivo histórico son viables.
