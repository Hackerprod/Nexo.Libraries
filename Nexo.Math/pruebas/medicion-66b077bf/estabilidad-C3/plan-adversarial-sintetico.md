# Matriz sintética y resultados

`test_serie_estabilidad.py` ejecuta esta matriz con entradas sintéticas e invocaciones falsas. Se completaron 19 pruebas en modo normal y modo optimizado, ambas pasadas. El primer ensayo falló tres aserciones de conteo/base64, se conservaron sus salidas y se corrigieron; las últimas dos ejecuciones cubren la matriz y pasan. No ejecutan ELF, datos de banco, compilaciones ni medidas.

| Área | Entrada sintética | Esperado |
|---|---|---|
| Aritmética de lote | 250 ms con lote 4 | siguiente lote par 8 |
| Borde objetivo | 500.000.000 ns exactos | lote aceptable por regla `>=`; el ajuste no lo hace crecer artificialmente |
| Debajo del borde | 499.999.999 ns | próximo lote par mayor |
| Casos inválidos | cero/negativo, división por cero o máximo común excedido | bloqueado antes de invocar otro participante |
| Tope de intentos | cuatro intentos completos con el último `<500 ms` | inconcluso, sin útil y sin quinto intento |
| Lote común | participantes con duraciones dispares en un intento | todos usan mismo lote; aceptación por el mínimo de los `ns` |
| Orden/pareo | XYYX y YXXY, 15 rondas | separar MAD por programa, posición y orden; conservar 30 referencias pareadas X/Y etiquetadas por dirección |
| Umbral MAD | MAD/mediana exactamente 0,05 y apenas superior | borde pasa; mayor falla |
| Umbral duración | útiles exactamente 100.000.000 ns y 99.999.999 ns | borde pasa; corta falla aunque MAD sea cero |
| Error de ejecución | retorno no cero, señal traducida, salida rota, control distinto o wait4 incompleto | fila íntegra registrada y ejecución se detiene sin útiles para ese bloque |
| Identidad | quitar una entrada, cambiar hash, reordenar nombres piloto o sustituir programa | rechazo antes de las invocaciones |
| Conteos | 4 casos × 3 series | 600 útiles, 64 calentamientos, 32 calibraciones mínimo, hasta 128 |


Los registros de reproducción y las salidas completas de las tres ejecuciones se conservaron en el temporal coordinado de C3. Los comandos fueron `NEXO_TEST_TMP="$T" taskset -c 1 python3 -B -m unittest -v test_serie_estabilidad` y `NEXO_TEST_TMP="$T" taskset -c 1 python3 -B -O -m unittest -v test_serie_estabilidad`, ejecutados desde `D` con `T` como temporal coordinado vacío.
