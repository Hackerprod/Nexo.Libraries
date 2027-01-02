# Contratos de std que requieren controles separados

Estos controles comparan el paquete original con cada pin y documentan cambios del estándar. No permiten cambiar Image ni adaptar sus expectativas para ocultar un error. Deben guardar código de salida, stdout, stderr, trazas y estado físico. Si aparece una discrepancia atribuible al compilador, se conserva primero y se repite el mismo caso con 66 `--cc gcc` donde la CLI lo admita. Los resultados de ese diagnóstico van separados del ejecutable principal propio.

| Contrato | Control estático a preservar | Criterio de comparación |
| --- | --- | --- |
| Escritura de consola bajo `no_block` | Consumidor mínimo que llama `console.WriteBytes` en una función con `no_block`, tanto `check --json` como construcción cuando corresponda | Registrar por separado el rechazo `NX-E0413` documentado en 0.10.0; no rebajar la promesa ni cambiar la biblioteca. |
| Renombrado sin reemplazo | Destino preexistente, contenido original, permisos, identidad de archivo, stdout/estado y traza de syscalls en carpetas nuevas | Preservar resultado y bytes. El contrato observado de `fs.Rename` devuelve `Err(-9203)` en los tres binarios; 0.10 usa `renameat2` con `RENAME_NOREPLACE`. |
| Error de E/S | Inyección verificada en la llamada observada de cada runtime, con destino y temporal separados | No confundir EIO de una consulta de metadatos con EIO del movimiento. En la sonda documentada, bc58 llegó a reemplazar tras fallo de consulta; 66 devolvió `Err(-9299)` y preservó ambas entradas. |
| `OpenNew`, FIFO, cierres y consola | Creación exclusiva, salida tras cierre, `finish`, lectura/escritura parcial, EOF real frente a truncamiento, pipe sin lector y límite de descriptores | Mantener bytes, longitud, permisos y estado antes/después; distinguir espera, EIO y cierre real. La traza se filtra por los archivos temporales concretos. |

La raíz con 17 proyectos, los seis destinos de `pair_verify.py`, negativos de lock, consumidor aislado de Image y matriz Q1–B3 se mantienen en la batería de la pareja. No se sustituyen por las validaciones históricas del árbol o locks de otra versión. Estos controles todavía requieren preparación de copias privadas y captura nueva para la fase de ejecución.
