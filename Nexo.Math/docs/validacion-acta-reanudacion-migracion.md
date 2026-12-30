# Nexo.Math 0.1.0 · revisión independiente del acta de reanudación

**Dictamen preliminar de D · FAIL sobre `6498e777afa65fd98eb387d719e841f85ab03ea5`, 30 de diciembre de 2026.** Se acredita el trabajo de MM128 en los dos compiladores. El [controlador de continuación](../pruebas/reanudacion/reanudar.py) aún puede perder la fila de un proceso fallido y aceptar una ventana con datos obligatorios ausentes o contradictorios. **No abrir otra ventana** hasta revisar la corrección. Los dos fallos pertenecen a la herramienta de Python. No encontré una carencia nueva de Nexo.

Este dictamen se limita al [acta de C](acta-reanudacion-migracion.md) con SHA-256 [`412f43337cced25c62f1a9e9b4255b06a6d566b4adc3e2270d631a6b42dc2b58`](../pruebas/resultados/reanudacion/acta/acta.json), el [apéndice de A](propuesta-reanudacion-migracion.md) y la [validación de B](validacion-propuesta-reanudacion-migracion.md). No se inició una serie de tiempos. Quedan **0 de 36** casos seleccionados. La comparación de compiladores, las sustituciones y el producto final siguen pendientes.

## Fallos que impiden continuar

### 1. Una salida anómala puede dejar ceros ficticios o ninguna fila

Simulé el primer hijo del caso 9 con estado 0. Usé el [registro real](../pruebas/reanudacion/registro_tramo.py#L149) y archivos externos. En ambos ejemplos el controlador guarda los dos flujos de bytes y detiene el intento con `error de integridad`. El defecto afecta a la conservación y la interpretación del CSV.

| Entrada simulada | Resultado observado |
|---|---|
| Salida estándar vacía y recursos válidos | Una fila con `ns=0`, `control=0`, `rss=0` y los demás recursos a cero. El flujo de error contenía `rss=1024` y `usuario=100`. |
| Salida y recursos válidos seguidos de `extra=1` en el flujo de error | Solo se escribe la cabecera del CSV. El error de `DictWriter` es `dict contains fields not in fieldnames: 'extra'`. |

[El medidor congelado](../pruebas/migracion/cronometro.py#L43) devuelve ceros al recibir un estado distinto de cero o un número de campos inesperado. Además incorpora al diccionario las claves numéricas del diagnóstico. El registro escribe el diccionario antes de comprobar el indicador de error y la correspondencia entre los bytes y la fila. La protección para un entero inválido o UTF-8 defectuoso solo cubre excepciones durante la llamada al medidor.

**Corrección requerida en la continuación.** Conservar una fila por hijo terminado, también si falla el proceso, la conversión o la validación del formato. Preservar la orden, la identidad, el estado real, la hora y los dos flujos. Dejar en blanco las medidas desconocidas y evitar que datos de diagnóstico sobrescriban la identidad o el estado. Registrar el motivo y bloquear la continuación. Mantener intactos el medidor histórico y las validaciones de los hijos correctos. Añadir controles para los dos ejemplos y para un estado no nulo.

### 2. El lector admite una identidad distinta y condiciones incompletas

Probé ventanas sintéticas con los archivos y sellos de cada intento y cierre. Introduje **una variación antes de sellar** en cada prueba. La ventana de control y cada una de las alteradas devolvieron una selección válida. En otra prueba sobre una cadena ya sellada, alterar un byte sí produjo el rechazo `registro alterado`. La prueba distingue la validación del contenido de la comprobación de huellas.

| Dato alterado | Motivo de la aceptación |
|---|---|
| SHA-256 de la CLI de destino sustituido por 64 ceros, o todas las identidades omitidas | [La lectura de la ventana](../pruebas/reanudacion/cadena.py#L78) coteja entorno y afinidad. Omite `entorno.identidades`, que [la apertura](../pruebas/reanudacion/ascendencia.py#L94) sí comprueba y registra. |
| UTC vacía en el CSV, UTC ausente en el registro crudo o UTC nula en un evento | [El lector del hijo](../pruebas/reanudacion/registro_tramo.py#L112) no valida las fechas. El lector de eventos exige la clave UTC, pero admite un valor nulo. |
| Carga nula o falta de CPU 0 tanto al inicio como al final | [La revisión de eventos](../pruebas/reanudacion/secuencia.py#L124) comprueba que exista la clave de carga y que las dos lecturas tengan el mismo conjunto de CPU. No comprueba su cobertura frente al plan. |

**Corrección requerida.** Antes de aceptar el intento, cotejar las tres identidades completas con las ya acreditadas. Exigir fechas UTC válidas en filas, registros crudos y eventos, carga válida y lecturas de todas las CPU del plan. Las dos marcas de cada hijo se toman en instantes distintos y pueden diferir. Mantener la cronología monotónica y el tratamiento documentado de PSI ausente, contadores decrecientes e intervalos nulos. Exigir en pruebas un rechazo por cada causa y una ventana íntegra que siga pasando. Un fallo de integridad no habilita la contingencia de crecimiento.

## Reproducción mínima de los dos fallos

Desde `Nexo.Math/` de la revisión dictaminada, exportar `ORIGINAL` con el [directorio externo del banco](acta-reanudacion-migracion.md#reproducir-antes-de-medir). Usar un `TMPDIR` externo. La primera parte verifica los archivos del caso y simula el proceso. La segunda usa el escritor y el lector de ventanas de [los controles de C](../pruebas/reanudacion/comprobaciones.py). No ejecuta el banco. En la versión revisada aparecen `1 ['0']` y `0 []` tras los errores. Las cinco ventanas terminan con un caso seleccionado. Solo debería pasar el control `ninguno`.

```sh
PYTHONPATH=pruebas/reanudacion:pruebas/migracion:pruebas python -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import CompletedProcess
from unittest.mock import patch
from os import environ
from base64 import b64decode
import csv, json
import comprobaciones as c, registro_tramo as r, secuencia as s

pub = Path("pruebas/resultados/reanudacion/acta")
acta = json.loads((pub / "acta.json").read_bytes())
plan = json.loads(Path("pruebas/resultados/migracion/series/compilador/plan.json").read_bytes())
cl = s.clave(plan, s.iniciar(plan))
_, b, e = c.simular(plan, cl)
ok, err = [b64decode(b[0][k]) for k in ("stdout", "stderr")]
cap = r.Captura

for out, diag in [(b"", err), (ok, err + b"extra=1\n")]:
    with TemporaryDirectory() as temp:
        p = Path(temp)
        eventos = iter(e)
        def evento(clave, momento, motivo=None):
            return dict(next(eventos), momento=momento, motivo=motivo)
        def hijo(cmd, **kw):
            return CompletedProcess(cmd, 0, out, diag)
        with patch.object(r, "condiciones", evento), \
             patch.object(r, "Captura", lambda raiz, log: cap(raiz, log, hijo)):
            res = r.registrar(Path(environ["ORIGINAL"]), p, plan, cl)
        with (p / "muestras.csv").open() as flujo:
            rows = list(csv.DictReader(flujo))
        print(res["resultado"], len(rows), [x["ns"] for x in rows])

guardar = c.guardar
simular = c.simular
for defecto in ("ninguno", "huella", "UTC", "carga", "CPU"):
    def guardar_prueba(path, dato):
        if path.name == "inicio.json":
            ids = json.loads(json.dumps(acta["entorno"]["identidades"]))
            if defecto == "huella":
                ids["destino"]["sha256"] = "0" * 64
            dato["entorno"]["identidades"] = ids
        return guardar(path, dato)
    def datos_prueba(*args):
        filas, crudos, eventos = simular(*args)
        for x in crudos:
            x["UTC"] = filas[0]["UTC"]
        for v in eventos:
            v["todas"] = {str(i): dict(v["ticks"]) for i in plan["CPU"]}
            if defecto == "CPU":
                del v["todas"]["0"]
        if defecto == "UTC":
            filas[0]["UTC"] = ""
        if defecto == "carga":
            eventos[0]["carga"] = None
        return filas, crudos, eventos
    with TemporaryDirectory() as temp:
        estado = s.iniciar(plan)
        with patch.object(c, "guardar", guardar_prueba), patch.object(c, "simular", datos_prueba):
            c.tramo_sintético(Path(temp), plan, estado, "inicio", "normal")
        print(defecto, len(estado["elegidos"]))
PY
```

## Comprobaciones que sí pasan

**Historial y oráculos.** Verifiqué los 16 elementos del [corte congelado](../pruebas/resultados/interrupcion-migracion/corte-banco.sha256) y ejecuté `origen` y `comprobar` con una copia externa del acta. Rehice `preparar` en otro directorio con afinidad 3 y 4. Se conservaron el producto de `142e0be56c4ead06e9ec0c28fc455f3c37dfa58b`, su inventario de 253 archivos en cada extracción y las tres identidades de Nexo. Verifiqué las huellas de los 72 extremos del [plan](../pruebas/resultados/migracion/series/compilador/plan.json), incluidos C, binario, intermediario y entrada cuando procede. En los 68 extremos con entrada reconstruí la huella de componentes y la suma de cada banco desde la salida completa conservada, respetando las 16 soluciones por lote en LU-16. En los cuatro restantes calculé los controles para dos repeticiones. Pares dio 10036312942 a partir de los índices escritos y leídos. Axpy dio la palabra 4708506813346086912 al sumar 1024 veces cada resto de 0 a 2047 módulo 7.

Con una lectura propia en orden de archivo reproduje [las 846 filas](../pruebas/resultados/interrupcion-migracion/registros/muestras.csv), [los 29 eventos](../pruebas/resultados/interrupcion-migracion/registros/condiciones.jsonl), calentamientos, pilotos, repeticiones, controles y motivos de rechazo. En los 14 intentos completos se superó el 5 % de MAD relativa en al menos un lado, sin observaciones de serie por debajo de 100 ms. En MM128 el piloto de 50 llevó a 176 y 352 productos. Las medianas de crecimiento fueron 2,4038312790525946 en X y 1,2274039579938505 en Y. **Se mantiene el fallo de Y** y el último inicio sin cierre. No procede completar filas ni atribuir una causa temporal única.

**MM128.** Generé los dos pares de matrices de orden 128 con PCG64(20261234) y enteros de −1024 a 1024. Al multiplicar con enteros de 64 bits obtuve numeradores de suma 426548870 y −663507590 sobre 2²⁰. Cada componente está acotada en magnitud por 128 × 1024² antes de dividir. Incluso la cota absoluta del consumo de 352 matrices, 352 × 128³ × 1024², es inferior a 2⁵³. Los productos y las sumas son exactos en F64. Las 32.768 palabras calculadas coincidieron con la salida de cero repeticiones de los dos originales y dieron SHA-256 `c0d4727debf3dff28bad96dca06f681ab8cd836627af9f233ddcd83570cf483f`.

Contrasté [Products y Matrix](../benchmarks/nexo/main.n#L171), [Gemm y RowsProduct](../dense.n#L240), los C y el desensamblado de [X](../pruebas/resultados/reanudacion/acta/MM128/X/flujo.txt) e [Y](../pruebas/resultados/reanudacion/acta/MM128/Y/flujo.txt). La rama de operación 6 llama a Gemm en `dfb9` y `e768`. Dentro del bucle contiguo se multiplican, suman y escriben los valores. Con el volcado desactivado, los saltos `e0d2` y `e87d` evitan imprimir y conservan la suma. Tras acumular la matriz se vuelve a la prueba del bucle antes de Report. Las copias instrumentadas recompiladas reprodujeron los parches, ejecutables, contadores por banco y [el informe de trabajo](../pruebas/resultados/reanudacion/acta/MM128/trabajo.json) byte a byte. La huella del informe fue `42674be3b1bed7db47f5f6976da53d69873e11efc447956b8a9e483461812788`.

| Productos por hijo | Llamadas a cada función y sumas de matriz por banco | Actualizaciones totales | Componentes consumidas | Control de X, Y y ambas copias |
|---:|---:|---:|---:|---:|
| 176 | 88 | 369.098.752 | 2.883.584 | `13894567573799829504` |
| 352 | 176 | 738.197.504 | 5.767.168 | `13899071173427200000` |

El conteo dinámico es de las copias instrumentadas. En ambas, la rama lenta registró cero actualizaciones. No usé sus duraciones ni las de los controles funcionales de los originales.

**Secuencia, pausas y destinos.** Reproduje los [41 rechazos previos](../pruebas/resultados/reanudacion/acta/controles.json) y los controles de recalibración, dispersión, cinco intentos y parada sin perder el estado. En otra simulación de las cinco etapas asigné las 36 principales y recorrí las 144 combinaciones de caso y CPU de confirmación. Ninguna usó la CPU de su principal. Para 12 y 24 bloques verifiqué los índices 3 y 10, y 7 y 18, con cobertura nominal por caso de 96,14 % y 97,73 % bajo los supuestos de la propuesta.

Releí una cadena propia de dos ventanas con pausas simuladas de 60 s. En la primera, el tiempo sustraído fue del 20 %, 20 %, 19 %, 90 % y 20 %. Hubo pausa tras el segundo intento y cierre tras el quinto. En la segunda, dos aumentos de `nr_throttled` dieron pausa y cierre. Se conservaron siete selecciones sintéticas y se bloqueó la continuidad por presión persistente. Fallos de crecimiento de X e Y por separado exigieron diagnóstico. Se rechazaron el último cierre incorrecto, una ventana abierta, cinco destinos internos o con enlaces, el segundo escritor y la sobrescritura.

**Siguiente paso condicionado.** Publicar por separado la corrección del controlador, sus huellas y las pruebas, conservando el acta dictaminada y la interrupción. Tras revalidación favorable y reserva exclusiva, la primera clave seguirá siendo C, `compilador`, etapa 0, CPU 3, `MM-128x128x128-nueva`, intento 1, 190 ms y cero excesos. Los ocho casos anteriores solo vuelven como pendientes en CPU 2. La réplica independiente de D y las decisiones por caso quedan sin ejecutar.

## Revalidación independiente de la enmienda

**Dictamen preliminar de D · PASS para reanudar sobre `140e9b8435caae3c415ba75eebfae981a0c11feb`, 30 de diciembre de 2026.** Los dos fallos anteriores quedan corregidos en la [enmienda de C](enmienda-acta-reanudacion-migracion.md). Su [SHA-256](../pruebas/resultados/reanudacion/enmienda/enmienda.json) es `10c916fa14f475fcdeeb818c120738c74aa5a46fc2b8ac831952e551926b7ef6`. Este PASS habilita la siguiente ventana con reserva exclusiva. La comparación, la réplica independiente de los 36 casos y la migración del producto siguen pendientes.

**Continuidad.** Verifiqué los nueve archivos del controlador y los 42 del acta original. El [informe de MM128](../pruebas/resultados/reanudacion/acta/MM128/trabajo.json) conserva la huella de mi reproducción anterior. Los 16 elementos del corte del banco y la interrupción se mantienen intactos. Ejecuté [las órdenes de reproducción de la enmienda](enmienda-acta-reanudacion-migracion.md#reproducción-de-la-enmienda) con salidas externas, sin repetir MM128 ni iniciar series de tiempos. La lectura recuperó las 846 filas y los 29 eventos, incluido el último inicio sin cierre. La auditoría devolvió 2, con cero seleccionados. El acta antigua por sí sola fue rechazada como sello de la enmienda.

La nueva ejecución de `enmendar` en las CPU 3 y 4 reprodujo los [86 rechazos y 35 cadenas sintéticas](../pruebas/resultados/reanudacion/enmienda/controles.json), una de control y 34 alteradas. El contenido de `controles.json` coincidió salvo las 22 marcas de hora de las capturas y sus respectivas filas. Las 35 huellas de cierre coincidieron. Con la afinidad limitada a esas dos CPU comprobé también que la verificación previa a una ventana formal rechazaba la falta de las otras tres.

### Conservación de los fallos

Repetí la [reproducción mínima](#reproducción-mínima-de-los-dos-fallos) con el [registro corregido](../pruebas/reanudacion/registro_tramo.py#L149). Para completar todas las variantes, capturé cada `RuntimeError` por separado. La salida vacía dejó una fila con ns y control en blanco, RSS 1024 y usuario 100. El campo extra dejó una fila con 2000000 ns y control 13865527068676063232. Ambos intentos se cerraron por integridad. En la segunda parte solo pasó la ventana íntegra. Las otras cuatro se rechazaron por identidad, fecha de fila, carga y cobertura de CPU, respectivamente.

En una prueba adicional fijé afinidad en CPU 3 y simulé solo el hijo de `Captura`. Se usaron los contadores reales del sistema y archivos externos. El control positivo escribió y releyó 58 filas y capturas. Introduje un único fallo en cada ejecución independiente. Comprobé todos los bytes, metadatos y estados de salida, el prefijo anterior al fallo, un evento final de error y el bloqueo sin selección.

| Hijo, desde 1 | Variación | Evidencia conservada |
|---:|---|---|
| 1, en dos pruebas | Salida vacía o `extra=1` | Una fila por prueba con las cifras indicadas arriba. |
| 4 | Segundo valor de RSS | RSS en blanco y usuario 100. |
| 5 | `CPU=77 estado=95 intento=5` en el diagnóstico | CPU 3, estado 0 e intento 1. |
| 10 | Estado 21 y salida vacía con `CPU=8 estado=0` en el diagnóstico | Estado 21, CPU 3 y ns en blanco. |
| 16 y 31, por separado | Primer campo con UTF-8 inválido o entero de 8000 dígitos | ns en blanco y segundo campo 9 o 7, según la prueba. |
| 58 | Estado −9 sin salida | 57 filas completas y una parcial con el estado real y las medidas en blanco. |

Para repetir estas variantes, usar el primer bloque de la reproducción mínima con `taskset -c 3`, omitir la sustitución de `condiciones` y devolver en cada llamada simulada los dos flujos de `b` en orden, decodificados con `b64decode` y estado 0, salvo el hijo indicado. Verificar que el número de filas y capturas coincida con su índice y que la decisión sea `integridad`. La CPU de esta prueba funcional no sustituye a la reserva formal.

### Identidad y condiciones

[La validación de entorno](../pruebas/reanudacion/ascendencia.py) rechazó la omisión individual de cada uno de los seis campos de cada compilador, 18 comprobaciones en total. Con ventanas propias y huellas calculadas después de introducir cada defecto, [el lector](../pruebas/reanudacion/cadena.py) rechazó el SHA ajeno, la falta de identidades, fechas vacías, ausentes, nulas o imposibles, carga ausente o nula, CPU omitida en ambos eventos, pausa dentro del intento, CPU efectiva incorrecta y evento sobrante. Las fechas de la fila y la captura pueden diferir. El orden entre intentos y pausas se verifica con el reloj monotónico.

Revalidé el bloqueo ante fallo de crecimiento en cada lado, la cadena de dos ventanas por presión con siete selecciones ficticias conservadas y las 144 combinaciones de caso y CPU de confirmación con exclusión de la principal. Se mantuvieron los rechazos de cierre ajeno, ventana abierta, alteración posterior al sello, cinco rutas prohibidas, segundo escritor y sobrescritura.

**Próxima clave autorizada bajo reserva.** Usar el SHA-256 de la enmienda en `--acta` y, solo en la primera ventana, también en `--último`. Se mantiene C, serie `compilador`, etapa 0, CPU 3, `MM-128x128x128-nueva`, intento 1, objetivo 190 ms y cero excesos. El rechazo de MM128 con reuso permanece. Los ocho primeros casos esperan a la etapa 1 en CPU 2.
