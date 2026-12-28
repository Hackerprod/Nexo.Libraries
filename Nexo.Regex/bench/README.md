# Casos de LangArena

[main.n](main.n) importa `regex` por su nombre de paquete. Genera los documentos y el mapa en Nexo. La adaptación se basa en [LangArena 644f217](https://github.com/kostya/LangArena/tree/644f21748789036a9b8fd11322396fffa8b86d93), con su [licencia MIT](LICENSE-LangArena). El archivo [patterns.tsv](patterns.tsv) conserva cada expresión en el primer campo, incluidos los espacios del patrón de estados HTTP.

## Reproducción

Ejecutar en Linux desde `Nexo.Regex/`. La validación usa Python 3.12, GCC, `taskset` y Nexo 0.9.0.

```sh
mkdir -p bench/.work
nexo build --no-hot bench/main.n -o bench/.work/nexo-regex
python3 bench/run.py --suite langarena --mode test
python3 bench/run.py --suite langarena --mode run
```

El controlador recompila la biblioteca con el consumidor, fija la afinidad al primer procesador disponible y acepta `--cpu N` para elegir otro. [corpora.py](corpora.py) genera y valida de forma independiente los bytes y [run.py](run.py) compara los documentos completos fuera del intervalo medido. [measure.c](measure.c) inicia un proceso separado para leer su RSS máximo con `wait4` sin arrastrar el máximo del generador Python.

En cada vuelta de `Etc::LogParser`, `Count` recorre el documento completo por separado con cada una de las trece expresiones. En `Template::Regex`, `ReplaceWith` recorta la captura 1 mediante `Trim`, la consulta en el mapa y usa cadena vacía cuando falta. El código conserva las llaves simples de comentarios y balances. Se compila una sola vez antes de iniciar las vueltas.

| Caso | Escala | Calentamiento | Medidas | Control final |
|---|---:|---:|---:|---:|
| Registros | 10 líneas | 1 | 2 | 117 |
| Registros | 52 000 líneas | 2 | 10 | 2 439 432 |
| Plantilla | 12 filas | 1 | 2 | 1 554 169 905 |
| Plantilla | 50 000 filas | 10 | 50 | 3 554 506 535 |

El tiempo con `std.time.Ticks` excluye preparación, calentamiento, comprobación de huellas, cálculo de DJB2, recuento de sustituciones y E/S. El control sí incluye las vueltas de calentamiento. Las medidas se guardan en `bench/.work/test/results.json` y `bench/.work/run/results.json`. Para registros, `values` conserva trece recuentos por vuelta, `mib_s` usa los bytes de un documento por vuelta y `mib_s_13` los multiplica por trece. Para plantilla, `values` guarda la longitud de cada resultado. Las muestras funcionales publicadas en [evidencia](../docs/evidencia) son controles individuales. La comparación de rendimiento requiere repeticiones adicionales y lotes independientes por operación.
