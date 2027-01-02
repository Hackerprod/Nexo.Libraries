# Contraste funcional de Image 0.3.0 y Compression 0.2.0

## Identidades fijadas

El contraste usa la pareja `ff2f3c4102852ac694d0ac99cef07fb9950d7f07`, con Image `2b8cb28a79a135f9fcd0df14cec7bd1e9fdb7814` y Compression `ccfea930d10c9d0f1ac21b13c909d3853d2548ec`. El inventario SHA-256 de los 567 archivos rastreados de ambos paquetes se registra en `evidence/identities-functional.json`. En ambos lados permanecieron idénticos fuentes, manifiestos, bloqueos y datos.

| Lado | Nexo | Ejecutable SHA-256 | Configuración |
| --- | --- | --- | --- |
| Base | `bc58b9b20bae1bdea09893579591d61b54f5f867` | `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910` | Producción de bc58b9b |
| Destino | `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024` | `7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7` | Generador nativo propio, opción predeterminada en Linux x86-64 |

Los ejecutables del corpus confirman la diferencia de formato. `evidence/product-inventory.sha256` registra las huellas individuales de los 567 archivos rastreados. La receta para reconstruirlo usa `git ls-tree -r "$REV" -- Nexo.Image Nexo.Compression` y, para cada ruta, `git show "$REV:$ruta"`, con `REV=ff2f3c4102852ac694d0ac99cef07fb9950d7f07`. El de 66 tiene nueve encabezados de programa y cero secciones ELF, como el generador propio documentado. Las capturas están en `evidence/{old,new}-corpus-file.txt` y `evidence/{old,new}-corpus-elf-header.txt`. Los comandos y procesos se fijaron a CPU 2. Se usó `NEXO_CACHE=no`. No se ejecutaron pruebas P05.

## Verificaciones ejecutadas

`nexo lock --check` pasó en ambos lados. `python3 -B codecs/pair_verify.py --profile pair` pasó en ambos y resolvió las seis raíces previstas, incluida `examples/flow`. Los registros completos son `evidence/{old,new}-lock.out` y `evidence/{old,new}-pair.out`, con stderr separado.

Desde `codecs/tests`, `nexo test --json` dio 21 pruebas aprobadas, cero fallidas y ningún error o warning en ambos lados. La matriz incluye Q1–B3. `nexo test --doc` aprobó cuatro ejemplos en cada lado. El JSON conserva tiempos observacionales, que varían; las aserciones, nombres, stdout, errores y estados de las 21 pruebas coinciden. Ambos comandos, sin normalizar, están guardados por lado.

`python3 -B codecs/tests/exercise.py <temporal-nuevo>` pasó en ambos lados. Corrió los 4.402 casos BMP, 478 QOI, cuatro grupos de 2.000 mutaciones con las semillas fijadas, cortes y prefijos dirigidos, más `bounds` y `policy`. El ejecutable de bc58 usó el backend C/GCC predeterminado, confirmado por el ELF con secciones y BuildID; GCC reportó `14.2.0`. El ejecutable de 66 usó el generador propio, confirmado por sus nueve encabezados de programa y cero secciones. Las huellas SHA-256 de ambos ejecutables de corpus figuran en `evidence/identities-functional.json` y `evidence/corpus-executables.sha256`. La salida íntegra de resumen es idéntica byte a byte y tiene SHA-256 `0cd73293411208baf62daf5ea8ae0c7bbb2be271e58e2f046587f3d6811a092d`. Los binarios y archivos de casos siguen fuera de Git.

En la raíz `codecs`, `check --json`, `check --costs --json`, `check --trust --json`, `doc --json` y `fmt . --check` terminaron con estado 0 en ambos. El resultado de costes y el JSON de documentación son iguales. Confianza conserva las diferencias de versión y localización del estándar de cada compilador, sin cambios de promesas o firmas del paquete. Se conservaron las salidas y stderr completos bajo `evidence/`.

## Resultado y límites

No apareció diferencia funcional en los controles ejecutados. Esto no es dictamen D ni equivale todavía a completar la propuesta: faltan los controles funcionales restantes de Image, los contrastes de E/S y memoria, las verificaciones exhaustivas de contratos y la validación independiente D. El banco de tiempo no se abrió.

## Reproducción

En shells separadas, activar el compilador que corresponda en `PATH`. Desde la raíz del checkout fijado, ejecutar con `NEXO_CACHE=no` y `taskset -c 2`:

```sh
export NEXO_CACHE=no
cd Nexo.Image/codecs
taskset -c 2 nexo lock --check
taskset -c 2 python3 -B pair_verify.py --profile pair
cd tests
taskset -c 2 nexo test --json
taskset -c 2 nexo test --doc
DEST="$(mktemp -d)"
taskset -c 2 python3 -B exercise.py "$DEST"
```

Los JSON y stdout/stderr originales y sus huellas se conservan en `evidence/`. En las dos capturas `corpus-file.txt` se sustituyó el prefijo del temporal por `<TEMPORAL_DE_TRABAJO>`. En los registros iniciales de memoria se normalizaron el prefijo del temporal y el del checkout como `<TEMPORAL_DE_TRABAJO>` y `<CHECKOUT>`. Los bytes originales quedan fuera del árbol de Git. Las sondas iniciales de memoria, separadas de este corte, están en `evidence/memory/`. El registro `evidence/functional-SHA256SUMS` permite verificar las capturas que forman este corte.
