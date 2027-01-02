# Informe C3 del piloto de estabilidad

## Identidad y ejecución

Piloto autorizado y ejecutado una sola vez bajo `ventana.sh`. El envoltorio inició `2027-01-02T16:37:44.765792465Z` y terminó `2027-01-02T17:13:07.021343950Z`; su estado fue 0. Ese código registra la terminación del proceso y no constituye un PASS del protocolo.
El instrumento fue `serie_estabilidad.py` SHA-256 `be0af88ca794d9b0f11587861d823d6b2a5087e70daa580e0482e160528de041`, configuración SHA-256 `1701a9e4b5769c0a8098f17c5bcbd6ba3daf71409bceff0841fd45651fbeb035` y wait4 SHA-256 `a9145918e9535879aec4b64313b4c2bed1a4f0892d213e3217d25a9552c05986`. La comprobación post-ejecución confirmó los ocho ELF y las 23 entradas frente a las mismas identidades; no se recompiló ningún ejecutable.
La comparación de compiladores fijó Nexo base `b87b8031c08f1e1afec119aa438cf64d5ae7d989` con generador C GCC (`--no-hot --cc gcc`) y objetivo `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024` con generador de producción predeterminado Linux x86-64 (`--no-hot`). El árbol original de Nexo.Libraries Math es `e90cee1804e935b4b62db79ace0d64a5e8b6e1d4`. El corte de preparación y lanzamiento C3 es `8fdde58b6f75f4ded635c68c7150b9aeea3ee265`. Dictamen B-PASS de la propuesta A3 [validación de estabilidad](https://github.com/Hackerprod/Nexo.Libraries/blob/aae21ebc8985249dee569828bf4acb09c52035b7/Nexo.Math/docs/validacion-propuesta-estabilidad-66b077bf.md).
La proyección fue `MM-32x32x32-nueva`, `MM-128x128x128-nueva`, `MM-256x256x256-nueva` y `QR-48`, en ese orden. La salida conserva muestras, contexto y resúmenes completos, además de las salidas del envoltorio. `identidades.json` no publica rutas locales.

## Protocolo observado

El piloto conservó 12 grupos y conteos de 600 muestras útiles, 64 calentamientos y 67 calibraciones, dentro del intervalo aprobado de 32 a 128. Cada grupo confirmó calibración en uno a tres intentos: cuatro grupos en un intento, tres en dos y cinco en tres. El mínimo de `t_fast` al considerar todos los intentos, incluidos los rechazados, fue 212.723.929 ns. El mínimo de `t_fast` de las doce calibraciones finales aceptadas fue 503.811.305 ns; cada una alcanzó el objetivo vinculante de 500.000.000 ns. Las 600 muestras útiles cumplieron el mínimo de 100.000.000 ns. No se registraron filas con fallo de invocación, salida inválida, retorno distinto de cero ni control distinto.
La aptitud exigía además MAD/mediana ≤5 % por participante en todos los grupos. Los doce grupos incumplieron ese umbral para al menos un participante. No se descartaron filas ni se repitió ningún grupo. El detalle de cada participante queda en los registros íntegros y `resumen.json`.

| Caso | Familia | Útiles observadas/esperadas | ¿Alguna <100 ms? | Participantes sobre MAD 5 % |
|---|---|---:|:---:|---|
| MM-32x32x32-nueva | compiladores | 60/60 | no | b87 11.45%; 66 9.45% |
| MM-32x32x32-nueva | eigen | 45/45 | no | b87 8.45%; 66 9.10%; Eigen 8.71% |
| MM-32x32x32-nueva | nalgebra | 45/45 | no | b87 7.96%; 66 13.56%; nalgebra 7.30% |
| MM-128x128x128-nueva | compiladores | 60/60 | no | b87 16.96%; 66 14.39% |
| MM-128x128x128-nueva | eigen | 45/45 | no | b87 7.76%; Eigen 8.33% |
| MM-128x128x128-nueva | nalgebra | 45/45 | no | b87 7.35%; 66 6.55%; nalgebra 14.98% |
| MM-256x256x256-nueva | compiladores | 60/60 | no | b87 12.57%; 66 12.72% |
| MM-256x256x256-nueva | eigen | 45/45 | no | b87 10.41%; 66 6.65%; Eigen 11.02% |
| MM-256x256x256-nueva | nalgebra | 45/45 | no | 66 7.81%; nalgebra 12.04% |
| QR-48 | compiladores | 60/60 | no | b87 11.97%; 66 13.42% |
| QR-48 | eigen | 45/45 | no | b87 5.85%; 66 5.29%; Eigen 11.10% |
| QR-48 | nalgebra | 45/45 | no | 66 6.30%; nalgebra 13.34% |

## Dictamen del piloto

**Resultado: fallido.** Los 12 grupos incumplieron MAD/mediana ≤5 % para al menos un participante. La regla aprobada impide PASS ante cualquier grupo fallido. El resultado bloquea una solicitud para C formal bajo esta configuración según la propuesta. No atribuye una causa a la dispersión y no publica comparaciones de rendimiento.

## Reproducción y artefactos

La ejecución real se hizo desde el directorio de la herramienta, con `LC_ALL=C`, `NEXO_CACHE=no`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `NEXO_PROPIO` y `NEXO_UNIT` sin definir, afinidad `taskset -c 2,3` y `--cpu 2`. La orden, con raíces privadas sustituidas por variables, fue:

```sh
"$R/coordinacion/66/ventana.sh" "$T/control-estabilidad-C3-01" taskset -c 2,3 python3 -B serie_estabilidad.py --config "$T/configuracion-C2.json" --wait4 "$T/wait4-66" --out "$T/piloto-C3-01" --cpu 2
```

Esta evidencia contiene `muestras.jsonl`, `contexto.jsonl`, `resumenes.jsonl`, `resumen.json`, `identidades.json`, `control-supervision.json`, stdout, stderr e `informe.md`. `SHA256SUMS` fija sus huellas. Los originales privados del wrapper y la configuración completa permanecen en el temporal coordinado para revisión independiente. Esta evidencia C queda separada de cualquier futura repetición D.
