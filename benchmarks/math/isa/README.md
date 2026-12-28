# Selección de ISA en la CLI de Nexo 0.9.0

La limitación se sigue en [Nexo#42](https://github.com/Hackerprod/Nexo/issues/42). Esta prueba independiente usa solo [base.n](base.n) y la biblioteca estándar. Comprueba si la interfaz permite pedir una ISA y qué cambia en un bucle al compilar el mismo C con otra opción. Los comparadores de bibliotecas se midieron con la configuración común del [banco principal](../README.md).

## Reproducción mínima

Con Nexo 0.9.0, revisión `b87b8031c08f1e1afec119aa438cf64d5ae7d989`, en el directorio de este ejemplo, las siguientes órdenes terminaron con código 2.

```sh
nexo build --no-hot --cc gcc base.n --target-cpu x86-64-v3
nexo build --no-hot --cc gcc base.n -- -mavx2
```

Se obtuvieron los mensajes `opción desconocida: --target-cpu` y `opción desconocida: --`. La selección de opciones de `compilador/src/main.rs` admite `--cc` para elegir el ejecutable. No expone por esta vía argumentos adicionales como los de `Options.extra` de `src/toolchain.rs`.

## Prueba controlada

En Linux x86-64 con AVX2 y GCC, desde la raíz del repositorio, se pueden reproducir los dos intentos de la serie inicial y la confirmación independiente con otra carga y afinidad. Ajusta los números de CPU a los permitidos por el equipo.

```sh
python benchmarks/math/isa/medir.py "$(mktemp -d)" --cpu 3
python benchmarks/math/isa/medir.py "$(mktemp -d)" --cpu 3
python benchmarks/math/isa/medir.py "$(mktemp -d)" --cpu 2 --pasos 3000000
python benchmarks/math/isa/medir.py "$(mktemp -d)" --cpu 2 --pasos 3000000
```

El núcleo `Axpy` suma `x*a` a 2.048 componentes de una salida reutilizada. El coeficiente varía con el índice de repetición. `nexo check --costs` indica cero reservas. La inicialización y la suma de control quedan fuera del reloj. Se comprueba el total analítico de cada ejecución.

Se mide el ejecutable normal de `nexo build --no-hot --cc gcc` y se compila el C obtenido con `nexo build --no-hot --emit-c base.n -o base.c` por dos vías. La primera conserva las opciones GNU de Nexo. La segunda añade únicamente `-mavx2`. El informe de GCC para el bucle de `Axpy` en la línea 7207 del C indica 16 bytes en la ruta base y 32 en AVX2. Se mantienen el orden de operaciones y `-ffp-contract=off`. Se usan dos calentamientos y 15 rondas con orden rotativo en una misma CPU por serie.

El [primer intento](resultados/inicial/resultado.json) y la [repetición](resultados/repetición/resultado.json) de un millón de pasos tuvieron dispersiones superiores al 5 %. Permanecen inconclusos. Se conservan sus muestras y los informes de vectorización.

En la [primera serie de tres millones de pasos](resultados/confirmación-1/resultado.json), el control de Nexo alcanzó 5,12 % de MAD y se repitió el ensayo completo. La [segunda serie](resultados/confirmación-2/resultado.json) pasó. Cada ejecución dio la misma suma de control. Las [muestras](resultados/confirmación-2/muestras.csv) incluyen también los calentamientos, con índices −1 y 0.

| Compilación | Mediana, ms | MAD relativa |
|---|---:|---:|
| Nexo con GCC | 1.150,46 | 3,92 % |
| GCC sobre el C emitido, opciones base | 1.152,25 | 1,71 % |
| GCC sobre el mismo C con AVX2 | 974,03 | 3,73 % |

El cociente base/AVX2 del mismo C fue 1,183. La CLI no ofreció una opción directa para solicitar esa ISA en esta revisión. El resultado está limitado a este núcleo de actualización y a este equipo. No explica por sí solo los cocientes de matrices o factorizaciones del banco principal.
