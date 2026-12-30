# Réplica de D del contraste de compiladores de Image

La revisión auditada es [36e2007](https://github.com/Hackerprod/Nexo.Libraries/tree/36e2007e90407934beeb3dcda1c7c270a56808c2/Nexo.Image). La [validación del paso 1](../../docs/validacion-comparacion-migracion.md) se limita a Image y codecs 0.3.0, Compression 0.1.0 y los ejemplos anteriores a las adaptaciones. El producto se exporta de [4b106d5](https://github.com/Hackerprod/Nexo.Libraries/tree/4b106d596b30fe6e8f5576d7a9dccdbd8a33837d). El calendario de C se conserva en su publicación. Todos los informes y las observaciones de D se generan por separado.

## Revisar sin medir

Desde `Nexo.Image` con Python 3.12.14, sin `-O`, en una copia de este corte con los objetos Git originales y espacio temporal privado, ejecutar las órdenes siguientes. La ruta de la réplica de D y la de C son distintas.

```bash
first=migration/results/compiler
second=migration/replica/compiler
evidence=migration/review/evidence
python -B migration/test_analysis.py
python -B migration/functional.py migration/evidence/compiler.json.gz
python -B migration/functional.py "$evidence/compiler.json.gz"
python -B migration/review/diagnostic.py migration/review/observations.json.gz
python -B migration/review/calls.py "$evidence/calls.json.gz"
python -B migration/review/evidence.py "$evidence"
python -B migration/audit.py "$first" --replica "$second"
python -B migration/review/replay.py "$first" C
python -B migration/review/replay.py "$second" D
python -B migration/review/mutations.py "$second"
python -B migration/tablas.py "$first" docs/comparacion-migracion.md --why
python -B migration/tablas.py "$second" docs/validacion-comparacion-migracion.md --owner D --why
```

- [evidence.py](evidence.py) exige las dos colecciones y los índices exactos de [9380c23](https://github.com/Hackerprod/Nexo.Libraries/tree/9380c23c3d83ac889c299735e386776d939ee4e5/Nexo.Image/migration). Revisa las API, recursos y pruebas de D frente a los informes de las mismas versiones. Verifica los fallos originales de publicación y los controles independientes del consumidor y del banco.
- [diagnostic.py](diagnostic.py) coteja las predicciones independientes con los controles, identifica los programas usados y comprueba los informes de reservas, ramas y precisión. Prueba tres alteraciones por revisión. Retirar un grupo de cuatro escrituras de Tg, cambiar una instrucción de A7 o borrar la cuenta de reservas de A4 debe dar error.
- [replay.py](replay.py) lee directamente las muestras y los pilotos de cada serie. Reconstruye las permutaciones, los lotes y las unidades, verifica las señales, los relojes y los respaldos, recalcula las tasas, los estadísticos, las advertencias y las decisiones. Compara los números de coma flotante con tolerancia absoluta y relativa de 10⁻¹³ en este segundo cálculo. La [auditoría del banco](../audit.py) exige además igualdad del registro canónico completo.
- [mutations.py](mutations.py) recalcula índices, identificadores y huellas en copias de prueba. Conserva las verificaciones del instrumento y exige el rechazo de controles incoherentes incluso cuando el índice parece válido. Las dos series originales quedan intactas.

## Reproducir los controles en copias privadas

Seguir [la preparación de ambos lados y los ensayos funcionales](../README.md#preparación-de-los-dos-lados) con las herramientas fijadas, `W` nuevo, las funciones de shell `left` y `right`, la cabecera `QOI_H` y la fotografía `PHOTO`. Cada lado necesita cachés privadas. Usar una CPU permitida para cada preparación, limitar los trabajadores a uno y mantener las sondas fuera de los árboles exportados. Conservar los rechazos históricos antes de activar los verificadores correspondientes al destino.

Ejecutar las fases `io` y `publication` antes de [files.py](files.py) y construir los adaptadores con [instrument.py](../instrument.py) antes de los controles y del desensamblado. El script [contract.py](contract.py) copia [el consumidor de D](contract.n.txt) al temporal, crea un manifiesto propio con las dos dependencias directas y compara la salida del programa en ambos motores con los valores calculados en Python.

```bash
plan=migration/results/compiler/calendar.json
for side in L R
do
    run=left
    if [ "$side" = R ]; then run=right; fi
    "$run" python -B migration/review/contract.py "$W/$side"
    "$run" python -B migration/review/files.py "$W/$side"
    "$run" python -B migration/instrument.py "$W/$side" --header "$QOI_H"
    "$run" python -B migration/controls.py "$W/$side"
    "$run" python -B migration/controls.py "$W/$side" --calendar "$plan"
    "$run" python -B migration/review/oracle.py "$W/$side" "$plan"
    "$run" python -B migration/vector.py "$W/$side" --prepare --verify
    "$run" python -B migration/review/counts.py "$W/$side" "$plan"
done
python -B migration/review/diagnostic.py "$W/observations.json.gz" --save "$W"
python -B migration/review/calls.py "$W/calls.json.gz" --save "$W"
export QOI_H PHOTO
python -B migration/functional.py "$W/functional.json.gz" --save "$W/L" "$W/R"
python -B migration/review/evidence.py "$W/evidence" --save "$W"
```

La cabecera y la fotografía continúan fuera de los datos publicados. [Los registros de las sondas de D](observations.json.gz) contienen por lado la salida del consumidor en `contract`, las previsiones para los 35 trabajos a las longitudes inicial, n y 2n en `oracle`, y las reservas, los bucles y las operaciones en `counts`. También incluyen las huellas de los controles de contenido, del registro de construcción y de la [captura de vectorización](../vector.json.gz) reconstruida. [Las trazas de archivos](evidence/files.json.gz) incluyen los bytes en hexadecimal y las operaciones de consulta y apertura en un directorio privado y desechable por caso.

[oracle.py](oracle.py) calcula las superficies por coordenadas, propaga solapamiento y márgenes, genera los canales F32 y las etapas de composición. Usa enteros de precisión arbitraria para la rotación y calcula los núcleos de filtrado a partir de las funciones matemáticas del anfitrión. Reconstituye los rásteres de formatos, los compara con las lecturas de Pillow y revisa separadamente el redondeo de RGB565. La identidad de cada archivo empleado también se coteja contra el oráculo de 0.3.0 en el banco.

[counts.py](counts.py) sustituye las parejas de lecturas interiores de CPU por la diferencia de `nx_allocs` en una copia del C de cada cliente. Verifica el número de anclas por función. En la copia de T cuenta las escrituras de grupos completos en la rama rápida de `f187_Repeat` e imprime el número por llamada. Permite comprobar qué peticiones llegan al atajo de [vecino](../../sampling.n) que [escribe grupos de cuatro bytes](../../interior.n). Compila con `-DNX_AUDIT` y comprueba sumas, capacidades y volcados en los lotes iniciales. Se descartan los relojes. Son incrementos del contador del runtime en la región indicada. Quedan fuera las reservas del arranque, la preparación, el primer uso previo al lote y los volcados posteriores. Este control no da el tamaño de las reservas ni el consumo físico de memoria.

[calls.py](calls.py) prepara una tercera copia, de diagnóstico, a partir del código con contadores. Verifica la huella de entrada, inserta una cuenta por función emitida por Nexo y sustituye los relojes interiores restantes por constantes. Compila a `-O1` con GCC, exige igualdad de reservas, operaciones y respaldos y registra por separado las entradas en cada función dentro de los intervalos. También cuenta una vez la función que los contiene. En A separa el uso de calentamiento del lote. Las claves ausentes de cada registro tuvieron cero entradas. El [desglose por trabajo y revisión](evidence/calls.json.gz) distingue funciones activas y diferencias de código. Su objeto es identificar el camino seguido. La instrumentación puede alterar las decisiones de optimización de GCC y no sirve para contar instrucciones del binario original ni medir tiempos.

## Registrar una réplica nueva

Estas órdenes describen la ejecución de D. La revisión de los resultados existentes solo necesita el primer apartado. Usar la misma pareja de CPU permitida en pilotos y serie, con `CPU` para el hijo y `SUP` para el supervisor, en ventanas exclusivas. En caso de interrupción conservar el intento y usar únicamente `--resume` sobre los identificadores pendientes con el mismo entorno. La calibración propia se conserva como diagnóstico. La serie emplea los ciclos publicados por C.

```bash
bank=59263b02ace5c9f675be210d8232ce7c62881845
cal=c981a27814374a4445a78b56dc9867bf4c3997f3
plan=migration/results/compiler/calendar.json
python -B migration/bank.py "$W/L" "$W/R" "$W/run/pilot" \
    --contrast compiler --owner D --commit "$bank" --cpu "$CPU" --coordinator "$SUP"
python -B migration/audit.py "$W/run" --owner D --pilot --calendar "$plan" --publish "$W/pilots"
python -B migration/audit.py "$W/pilots" --owner D --pilot
python -B migration/bank.py "$W/L" "$W/R" "$W/run/series" \
    --contrast compiler --owner D --commit "$bank" --cpu "$CPU" --coordinator "$SUP" \
    --calendar "$plan" --published "$cal"
python -B migration/audit.py "$W/run" --owner D --calendar "$plan" --publish "$W/results"
python -B migration/audit.py migration/results/compiler --replica "$W/results"
python -B migration/review/replay.py "$W/results" D
python -B migration/review/mutations.py "$W/results"
```
