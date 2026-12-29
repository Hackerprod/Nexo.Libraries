# Transformaciones 0.2.0. Observaciones de C

**La equivalencia funcional pasó en los 29 caminos. La dispersión impide declarar diferencias reproducibles de CPU.** En memoria, las seis comprobaciones de páginas fueron válidas. El crecimiento anónimo entre S y F mostró diferencias en cuatro contrastes a las dos escalas. En la cadena de cinco pasos fue mayor en Nexo que en Rust. En los cambios de tamaño por vecino y bilineal frente a Rust y en el enfoque frente a OpenCV fue menor en Nexo.

Producto e instrumentos de `6716196dc33609c3463b06a413426bb8f680ae84`. Se registraron 406 procesos en 42,35 s de principio a fin de la serie, con 196 de Nexo, 126 de OpenCV y 84 de Rust. El calendario incluyó 58 descartes y 348 observaciones útiles. Se ejecutaron las 3.234 operaciones previstas, de las que 2.772 corresponden a lotes medidos. No hubo reintentos. El [protocolo de reproducción](README.md) incluye la auditoría de datos, el control de una réplica y las rutas a los registros íntegros.

## Qué se comparó

En Linux x86-64 con AMD EPYC 9V74, el coordinador se fijó en CPU 0 y cada motor en CPU 2. Nexo 0.9.0 de `4badaa41` compiló con `--no-hot --stack 8`, GCC y g++ eran 14.2.0 y Rust 1.99.1. N es Nexo.Image, R es image 0.25.10 y O es OpenCV 4.10.0. OpenCV declaró SSE, SSE2 y las extensiones habilitadas SSE4.1, SSE4.2, FP16, AVX, AVX2 y AVX512-SKX. Esta lista informa de opciones disponibles. El uso de una instrucción concreta depende de la función. Se observaron dos hilos al inicio de cada N y uno en R y O. Todos estaban fijados en la CPU indicada. La lectura de CPU de proceso incluye todos los hilos.

- Las [comparaciones de píxeles](results/check.json) dieron igualdad completa en todos los caminos salvo `pR` y `hR`. La salida por planos de `t` coincidió bit a bit. Los centinelas y márgenes de `c`, el original recuperado en `i` y las huellas del piloto de `r`, `g` y `b` coincidieron. Para la inversión las sumas fueron 539 y 1.108 con cuatro y ocho ciclos.
- En `pR` difirieron 86.016, 99.072, 89.088 y 104.448 canales R, G, B y A. En `hR` fueron 93.204, 94.569, 94.254 y 95.856. La diferencia máxima fue un nivel. La discrepancia aparece al componer. En `h` las tres primeras etapas coincidieron y la inversión final coincidió con la inversión exacta de la composición de cada motor.
- Nexo cuantiza la razón entera con mitades hacia arriba. El modelo F32 que divide por 255, asocia, compone, desasocia y trunca al convertir a U8 coincidió exactamente con ambas salidas de Rust. Se conserva el contraste de la misma operación con esa diferencia de cuantización explícita. Los casos `x` y `z` son controles de Nexo sin comparador externo.

## Medianas por camino

Cada par es **n / 2n** y procede de seis observaciones por escala. CPU expresa ms de proceso por operación entre S y F. RSS es el pico absoluto de todo el hijo en KiB. Δ es el cambio de memoria anónima F−S en KiB. Los [grupos](results/groups.csv) incluyen también tiempo monotónico, ns por operación, megapíxeles por segundo, CPU de usuario y sistema, cuartiles inclusivos, MAD y las seis medidas originales. Las [diferencias por bloque](results/contrasts.csv) se calculan sobre pares de la misma ronda.

| Trabajo y modo | Motor | n | CPU ms/op | RSS pico KiB | Δ KiB |
|---|---|---:|---:|---:|---:|
| `r` Giro a la derecha, nuevo | N | 4 | 5,257 / 6,808 | 7.236 / 7.238 | 3.072 / 3.072 |
| `r` Giro a la derecha, nuevo | R | 4 | 2,309 / 2,833 | 7.420 / 7.446 | 3.072 / 3.072 |
| `r` Giro a la derecha, nuevo | O | 4 | 2,125 / 1,869 | 11.784 / 11.784 | 3.068 / 3.068 |
| `g` Vecino 4×, nuevo | N | 8 | 0,263 / 0,203 | 2.072 / 2.038 | 900 / 900 |
| `g` Vecino 4×, nuevo | R | 8 | 19,618 / 21,508 | 5.876 / 5.874 | 4.500 / 4.500 |
| `g` Vecino 4×, nuevo | O | 8 | 0,455 / 0,544 | 6.720 / 6.720 | 900 / 900 |
| `b` Bilineal 2×, nuevo | N | 4 | 7,770 / 7,519 | 4.006 / 3.974 | 2.304 / 2.304 |
| `b` Bilineal 2×, nuevo | R | 4 | 28,850 / 33,034 | 10.332 / 10.354 | 8.448 / 8.448 |
| `b` Bilineal 2×, nuevo | O | 4 | 2,027 / 2,351 | 8.548 / 8.552 | 2.304 / 2.304 |
| `c` Recorte con paso, destino | N | 16 | 0,163 / 0,215 | 6.936 / 6.932 | 0 / 0 |
| `c` Recorte con paso, destino | O | 16 | 0,120 / 0,119 | 11.264 / 11.264 | 0 / 0 |
| `a` Área 4×4, destino | N | 8 | 3,036 / 2,945 | 3.224 / 3.224 | 0 / 0 |
| `a` Área 4×4, destino | O | 8 | 1,216 / 1,163 | 7.552 / 7.552 | 0 / 0 |
| `p` Composición, nuevo | N | 4 | 4,625 / 4,253 | 3.402 / 3.400 | 768 / 768 |
| `p` Composición, nuevo | R | 4 | 3,273 / 4,643 | 3.574 / 3.644 | 768 / 768 |
| `i` Inversión, local | N | 4 | 4,634 / 5,043 | 9.110 / 9.104 | 0 / 0 |
| `i` Inversión, local | R | 4 | 0,887 / 0,923 | 9.386 / 9.388 | 0 / 0 |
| `k` Convolución, destino | N | 4 | 30,426 / 28,802 | 5.656 / 5.656 | 0 / 0 |
| `k` Convolución, destino | O | 4 | 1,701 / 1,920 | 10.240 / 10.240 | 0 / 0 |
| `u` Gaussiano, destino | N | 2 | 14,652 / 14,972 | 3.002 / 2.968 | 0 / 0 |
| `u` Gaussiano, destino | O | 2 | 0,873 / 0,795 | 7.552 / 7.552 | 0 / 0 |
| `q` Enfoque, nuevo | N | 2 | 16,816 / 17,971 | 2.968 / 2.968 | 900 / 900 |
| `q` Enfoque, nuevo | O | 2 | 7,023 / 5,003 | 14.848 / 14.848 | 8.000 / 8.000 |
| `t` Planos F32, destino | N | 8 | 1,046 / 1,110 | 5.528 / 5.528 | 0 / 0 |
| `t` Planos F32, destino | O | 8 | 0,740 / 0,931 | 11.040 / 11.042 | 124 / 124 |
| `h` Cinco pasos, nuevo | N | 2 | 8,153 / 8,303 | 4.936 / 4.936 | 2.304 / 2.304 |
| `h` Cinco pasos, nuevo | R | 2 | 12,788 / 10,022 | 5.330 / 5.342 | 1.728 / 1.728 |
| `x` Giro +17°, destino | N | 4 | 8,023 / 9,245 | 1.196 / 1.176 | 0 / 0 |
| `z` Lanczos3 lineal, nuevo | N | 2 | 58,093 / 48,930 | 1.432 / 1.428 | 228 / 228 |

## CPU y límites de interpretación

La ronda 0 mantuvo 20 ms de espera en el intervalo vacío. El mayor consumo de CPU en ese control fue el 1,43 % del tiempo externo o menos. Todos los relojes notificaron 1 ns de resolución. Las razones de las medianas de los lotes brutos 2n/n fueron de 1,42 a 2,84. Se revisaron los cinco bucles en el [C emitido](results/build.json) mediante las llamadas que quedaron entre relojes y sus saltos de vuelta. La suma de consumo se verificó en cada proceso. Estos controles respaldan que el lote se ejecutó.

La desviación absoluta mediana respecto a la mediana del lote, MAD relativa, estuvo entre 4,64 % y 37,03 %. En **57 de los 58 grupos** superó el 5 %. Sólo `kN` a 2n quedó por debajo. Además, en `tN` a n y `uO` a ambas escalas, al menos un vacío alcanzó el 5 % del lote. El máximo relativo observado fue 9,34 %. Con una mediana mínima de 1,75 ms para el lote completo, una pequeña variación en el coste de la comunicación puede pesar mucho en ciertas rutas. El vacío no se descuenta. Los registros no aíslan una causa única de la dispersión. Se respetó la única serie fijada, sin repetir por ruido ni descartar valores extremos.

Para una etapa futura conviene dimensionar los lotes cortos con un piloto independiente hasta que el vacío quede ampliamente por debajo del umbral. Hay que fijar entonces el calendario antes de medir y conservar los dos tamaños para comprobar la escala. Los valores de esta tabla describen las muestras recogidas y ninguna pareja permite clasificar motores por CPU en ambas escalas.

### Rutas que superaron el doble de la mediana externa

Las razones son descriptivas. Se inspeccionó el trabajo ejecutado aunque los controles de dispersión impiden atribuciones causales o una conclusión general sobre el compilador.

| Ruta N/exterior | n / 2n | Trabajo observado y decisión |
|---|---|---|
| `r` frente a R y O | 2,28 / 2,40 y 2,47 / 3,64 | [Orient](../../sampling.n) aplica el mapa inverso a cada píxel de destino y lee por columnas del original. Los otros motores tienen operaciones exclusivas de cuarto de vuelta. Queda como candidato el recorrido por bloques que conserve las mismas coordenadas globales. |
| `b` frente a O | 3,83 / 3,20 | [Twice](../../interior.n) reutiliza la combinación vertical de dos columnas y redondea una vez, con cálculo I64 por canal y recorridos intercalados. Se mantiene la cuantización exacta, incluidos los empates. |
| `a` frente a O | 2,50 / 2,53 | [Reduce](../../sampling.n) recorre bloques 4 × 4 con suma I64 y división final. La ruta de OpenCV es INTER_AREA. Los bloques son disjuntos y el coste lógico del estimador sigue siendo la cota conservadora general. |
| `i` frente a R | 5,23 / 5,46 | El [bucle de Nexo](../../color.n) edita tres bytes por píxel y conserva alfa. El C emitido incluye una ruta con límites comprobados para el tramo y operaciones XOR por byte. Rust reconstruye el RGBA con el alfa anterior. No se introdujeron escrituras nativas. El empaquetado está relacionado con [Nexo#69](https://github.com/Hackerprod/Nexo/issues/69). |
| `k` frente a O | 17,89 / 15,00 | La convolución de Nexo realiza nueve productos F64 por canal incluso para coeficientes cero. Respeta el orden de suma de la máscara arbitraria. O usa filter2D con K girada. La ruta interior separa bordes y evita recalcular cada índice de vecino. |
| `u` y `q` frente a O | 16,78 / 18,84 y 2,39 / 3,59 | En Nexo ambos cálculos conservan el anillo F64 y recorren los siete pesos en orden por eje. O pide salida U8 directa en `u`, mientras que `q` crea un plano F64 completo y combina con addWeighted. Se mantiene precisión antes de cuantizar y la cota de memoria del anillo. |

## RAM por fases

Las señales se toman en el PID del motor con los respaldos todavía vivos. P−B mide la preparación, W−P el cambio durante el primer ciclo, S−E la deriva entre dos señales sin trabajo y F−S el cambio durante el lote tras restaurar los datos. Cada diferencia corresponde a dos lecturas de **Anonymous** en `smaps_rollup`. El pico RSS de `wait4` comprende inicio, comprobaciones, volcados y cierre. No se resta un pico de otro momento del proceso. La base B incluye el motor y sus bibliotecas cargadas.

- **Nexo.** En destino, P ya incluye la salida y los auxiliares. En `u` hay 8.967 valores F64 de anillo y pesos. En salida nueva F conserva sólo el resultado de la última ejecución entre las salidas públicas. En `h` las dos listas de alternancia se reservan dentro de cada llamada a Run y pueden dejar memoria en el asignador al liberarse. En `i` se usa un único dueño tanto al calentar como en el lote.
- **Rust.** Las salidas nuevas se descartan antes del siguiente ciclo. `imageops::resize` pasa por un temporal RGBA F32 entre las pasadas vertical y horizontal. En `h` se liberan la rotación y el recorte al consumirlos y se compone e invierte sobre la ampliación. `i` conserva el mismo vector sin una salida auxiliar.
- **OpenCV.** En destino se comprueba que no cambie el puntero de la salida. En `t` se incluye split y la conversión de los tres planos. En `q` se libera el desenfoque F64 después de combinarlo con el original. Una lectura tras la llamada puede reflejar páginas que el asignador conservó o perder un temporal ya liberado.

Las medianas P−B de `c` en N y O fueron 6.017.024 bytes en ambas escalas, frente a 6.011.638 bytes previstos, desviación de 0,090 %. En `i` de R fueron 8.298.496 frente a 8.294.400, desviación de 0,049 %. Los seis controles cumplieron el 10 %. No se observó intercambio. El margen de cada ruta fue 64 KiB, de modo que una diferencia por pareja debía superar 128 KiB. En ningún contraste Nexo superó en 25 % el pico mediano del motor externo.

### Qué superó el margen en C

Se exigen al menos cinco de los seis signos fuera del margen por escala. En W−P ningún contraste lo logró en ambas escalas. En F−S lo lograron cuatro y en cada uno coincidieron los doce pares. El signo corresponde a Nexo menos el otro motor.

| Pareja | F−S de N, KiB | F−S externo, KiB | Diferencia, KiB | Cómo interpretarla |
|---|---:|---:|---:|---|
| Vecino `gR` | 900 | 4.500 | −3.600 | Coincide con el tamaño de 320 × 720 × 16 bytes del temporal RGBA F32 de Rust. |
| Bilineal `bR` | 2.304 | 8.448 | −6.144 | Coincide con 512 × 768 × 16 bytes del mismo tipo de temporal. |
| Cadena `hR` | 2.304 | 1.728 | +576 | La receta de Nexo tiene dos auxiliares de 768 KiB además de la salida de 768 KiB. Rust consume y suelta los intermedios por otra secuencia. |
| Enfoque `qO` | 900 | 8.000 | −7.100 | El plano F64 de O tiene 7.200 KiB. El orden de magnitud concuerda con su materialización. La lectura no equivale exactamente a su tamaño. |

El cambio de −124 KiB de `tO` queda dentro del margen combinado. Los picos absolutos de `bR`, `cO`, `hR`, `iR`, `qO`, `rO`, `rR` y `tO` tuvieron signo negativo aceptado en las dos escalas de C. El verificador deja fuera de esa clasificación los casos donde B alcanza al menos la mitad del pico en algún proceso. En `hR` el pico de N fue menor pese a su mayor crecimiento F−S. Ambas observaciones pueden coexistir, porque el pico puede producirse durante un temporal que ya se soltó en F. Se necesita el mismo signo válido en una réplica independiente para hablar de una diferencia reproducible.

## Control separado de las optimizaciones

En [diagnosis.json](results/diagnosis.json) se conservaron seis pares alternos por fila frente a `04076a2f`. Se recompiló ese producto con el mismo adaptador. Se verificaron todos los volcados de calentamiento y lote, las longitudes, capacidades y sumas. Las dos primeras columnas numéricas son medianas de tiempo monotónico interno para **el lote de n operaciones** en ms. Las siguientes son los picos RSS medianos de proceso en KiB. El último recuento indica en cuántos pares se redujo el intervalo interno. Este diagnóstico difiere de los intervalos de CPU por señales y queda fuera de las 406 observaciones.

| Trabajo | Inicial ms | Actual ms | Inicial KiB | Actual KiB | Pares |
|---|---:|---:|---:|---:|---:|
| `g` | 37,010 | 2,223 | 2.038 | 2.046 | 6/6 |
| `b` | 51,753 | 37,971 | 3.980 | 3.978 | 5/6 |
| `k` | 254,317 | 115,628 | 5.656 | 5.676 | 6/6 |
| `u` | 172,596 | 28,382 | 2.860 | 2.860 | 6/6 |
| `q` | 167,986 | 38,921 | 2.954 | 2.958 | 6/6 |

Las rutas conservadas en [interior.n](../../interior.n) reducen divisiones de índices para réplicas enteras, reutilizan cálculos bilineales, separan el borde de la convolución y procesan el filtro vertical en tramos de 128 valores de pila. El anillo reutiliza el mismo número de filas. En `q` se calcula el color original como `F64(byte)/255.0`. El acceso a la tabla de esa misma razón dentro de una función que prestaba otro corte editable podía reconstruir 2 KiB por consulta. Se aisló con un programa independiente y controles de trabajo y memoria en [Nexo#77](https://github.com/Hackerprod/Nexo/issues/77). La atribución al compilador se limita a ese caso aislado.
