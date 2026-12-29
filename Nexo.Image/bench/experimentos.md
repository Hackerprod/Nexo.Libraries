# Elección de los índices y control del trabajo efectivo

El ensayo formal usa la implementación de `9c67229`. Estos diagnósticos previos se hicieron con afinidad a la CPU 2 en la misma máquina, con carga variable. Sirven para buscar trabajo redundante o eliminado. La campaña de tiempos, CPU y RSS tiene su propio calendario y sus propios controles.

## Decisión de implementación

En el ejecutable de `6e4c3c8`, `Layout<Gray8>.Set` recomputaba el final del respaldo con cinco saltos por desbordamiento (`jo` en x86-64). La expresión dependía de campos privados, con rangos garantizados en funciones anteriores. Para `Buffer.Set` también se volvía a contrastar la longitud del dueño. Por otro lado, la suma por byte del primer uso (`j=13`) daba lugar a una reducción escalar comprobada. El compilador necesita respetar los errores de desbordamiento cuando no puede probar estos límites.

Probé seis alternativas sobre ese código. Todas conservan la validación de geometría al crear o recortar, la comparación de longitud al prestar y los límites de las coordenadas. Todas aprovechan la longitud fija en `Buffer.Set` y el rango de la suma de primer uso. Las diferencias adicionales son las siguientes.

| Nombre de registro | Cambio en los índices |
|---|---|
| `binaries` | Punto de partida sin modificaciones. |
| `minimum` | Aprovecha el rango ya conocido en el índice de píxel `At`. |
| `safe` | Guarda el final en un campo adicional y mantiene comprobaciones aritméticas en `At`. |
| `cached` | Guarda el final y aprovecha también el rango de `At`. |
| `thin` | Calcula el final a partir del índice de la última fila y su ancho, con operaciones de rango conocido. |
| `arithmetic` | Reutiliza las cotas de fila, intervalo, final e índice. Conserva el tamaño original del descriptor. |
| `direct` | Añade a `arithmetic` bucles por canal repetidos en los accesos al píxel. |

Las dos exploraciones de [variants.py](variants.py) comprenden 24 trabajos cada una, los cuatro formatos de las operaciones 0, 1, 2, 3, 12 y 13 del perfil completo. Para cada trabajo se tomaron siete muestras por alternativa, barajando el orden con `random.Random(127+i)`, con `i` entre 0 y 6. El primer grupo tiene cuatro programas y el segundo cinco. Cada uno incluye la base y `arithmetic`. Los ciclos son fijos por trabajo y se conservan con las salidas del lanzador. Las [1.512 muestras](results/diagnostics/variants.jsonl.gz), [huellas](results/diagnostics/variants.json) y [medianas](results/diagnostics/variants.csv) incluyen los resultados desfavorables.

| Trabajo | Grupo | Base, ns por operación | `arithmetic`, ns por operación |
|---|---:|---|---|
| Sub | 0 | 18,39 · 13,82 · 19,20 · 16,70 | 9,81 · 10,76 · 13,31 · 13,24 |
| Set | 0 | 34,17 · 18,85 · 44,62 · 27,98 | 12,98 · 6,74 · 15,87 · 12,05 |
| Set | 1 | 47,27 · 25,13 · 97,37 · 33,39 | 14,36 · 10,46 · 16,86 · 17,21 |
| Row | 1 | 9,15 · 10,43 · 11,81 · 13,21 | 14,16 · 9,38 · 12,05 · 14,16 |
| Get | 0 | 7,87 · 10,54 · 11,30 · 13,01 | 9,90 · 10,21 · 11,24 · 17,23 |

Cada cuarteto sigue el orden Gray, GrayAlpha, RGB, RGBA de los trabajos completos, que varían también en tamaño y paso. La operación `Set` incluye la lectura de vuelta. Se redujeron las medianas de `Set` y `Sub` en los dos grupos. En primer uso de RGB 1.920 × 1.080 se pasó de 4,63 a 1,29 ms en el grupo 0 y de 6,63 a 1,65 ms en el 1. En contraste, algunas lecturas empeoraron, y la creación lógica de GrayAlpha pasó de 963 a 1.186 ns y de 2.008 a 2.396 ns. Los dos grupos muestran bastante variabilidad incluso al repetir los mismos ejecutables. Una comparación puntual entre estas variantes no aísla la causa de cada diferencia.

Elegí `arithmetic` porque conserva una única definición de la geometría y de la lectura y escritura por canal, evita ampliar cada descriptor y reduce las verificaciones repetidas de `Set`. La [demostración de los índices](../README.md#por-qué-los-índices-siguen-dentro-de-i64) cubre también límites elegidos por el consumidor. La entrega añade comentarios, formato y una guarda del máximo de ciclos en el ejecutable de Nexo. Los tres motores usan ahora sumas de 64 bits con signo, con la [cota del acumulador](README.md#acumuladores-y-primer-uso). La matriz de 3.960 rutas produjo el mismo CSV antes y después.

Para revisar el código generado de primer uso, el siguiente ejemplo muestra la función del formato RGB en Linux x86-64. En la entrega, el cuerpo interior tiene cargas de 16 bytes, extensión de los canales y sumas vectoriales `paddq`. El mismo campo de trabajo conserva la lectura y sustitución byte a byte en los tres códigos fuente.

```sh
exe="$work/bin/nexo"
symbol=$(nm "$exe" | awk '/_Create_Rgb8$/ {print $3}')
objdump --disassemble="$symbol" "$exe"
```

Para validar los datos guardados basta con el primer comando, desde `Nexo.Image/`. Los restantes reconstruyen las variantes a partir del corte anterior en una carpeta nueva.

```sh
python -B bench/variants.py bench/results/diagnostics
mkdir -p "$work/anterior"
git -C .. archive 6e4c3c89a7b255add95d40ba4ee97c4149b677a0 -- Nexo.Image | tar -C "$work/anterior" -xf -
python -B bench/variants.py "$work/exploracion" --base "$work/anterior/Nexo.Image" --work "$work/variantes" --cpu 2
```

## Duplicar las 258 rutas

[scaling.py](scaling.py) hace un piloto por ruta. Elige `n = max(1, min(8192, floor(5 ms / τ)))` para el tiempo por ciclo estimado. Mide lotes independientes de `n` y `2n` ciclos completos. Cuando el cociente de tiempos internos sale de [1,25, 3], toma otras cinco parejas con objetivo de 15 ms, alternando el sentido, y considera la mediana de esas cinco. El intervalo amplio solo sirve para detectar posibles eliminaciones de trabajo. La suma y el estado final se verifican en todos los hijos.

| Compilación | Parejas iniciales | Rutas con otras cinco parejas | Hijos con pilotos | Mediana inicial | Mediana tras los controles |
|---|---:|---:|---:|---:|---:|
| [Antes](results/diagnostics/before/scaling.json) | 258 | 60 | 1.374 | 2,000 | 1,982 |
| [Después](results/diagnostics/after/scaling.json) | 258 | 65 | 1.424 | 2,033 | 2,014 |

En la última compilación quedaron tres rutas fuera del intervalo. [contrast.py](contrast.py) ensaya esos mismos identificadores con lotes de `n`, `2n` y `4n`, barajados con `random.Random(1111+i)` en nueve rondas. Toma el entero más cercano a 60 ms dividido por la mediana de tiempo por ciclo de los cinco lotes cortos adicionales y lo acota entre 1 y 4.096. Se conservan [las 81 muestras completas](results/diagnostics/after/contrast.jsonl.gz) y el [resumen](results/diagnostics/after/contrast.json). Los dos últimos cocientes de cada fila son de medianas sobre nueve procesos por escala.

| Trabajo y ruta | Cociente dudoso al duplicar | n | Medianas de n, 2n y 4n en ms | 2n / n | 4n / n |
|---|---:|---:|---|---:|---:|
| `3,0,3,1,1` Rust | 3,231 | 4.096 | 34,62 · 73,07 · 142,18 | 2,111 | 4,107 |
| `5,1,1,0,0` Go | 1,221 | 568 | 38,78 · 75,11 · 147,64 | 1,937 | 3,807 |
| `13,3,3,0,0` Nexo | 3,539 | 3 | 55,31 · 116,96 · 213,51 | 2,115 | 3,860 |

El crecimiento observado con lotes más largos es compatible con ejecutar el trabajo en cada vuelta. La dispersión de las parejas cortas se conserva para revisión. Estos controles no intervienen en las medianas ni en la calibración de los perfiles publicados.

```sh
python -B bench/scaling.py --verificar bench/results/diagnostics/before
python -B bench/scaling.py --verificar bench/results/diagnostics/after
python -B bench/contrast.py bench/results/diagnostics/after
python -B bench/scaling.py "$work/bin" "$work/pares.jsonl" --cpu 2 --publicar-en "$work/diagnostico"
python -B bench/contrast.py "$work/diagnostico" --bin "$work/bin"
```

Para repetir la primera exploración se pueden usar los tres ejecutables de `6e4c3c8` y la versión actual del comprobador de lotes. Copia `scaling.py`, `measure.py` y `protocol.py` a la extracción temporal del corte anterior para que los módulos locales de Python y la comprobación de huellas correspondan a esas fuentes.
