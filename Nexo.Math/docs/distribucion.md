# Nexo.Math 0.1.0 · enmienda de distribución

**Propuesta para revisión.** El proyecto completo ocupará una sola carpeta `Nexo.Math/` en la raíz del repositorio. El punto de entrada seguirá siendo `Nexo.Math/nexo.toml`. Esta enmienda sustituye únicamente las indicaciones de ubicación, copia y ejecución de la [propuesta aprobada](propuesta.md) (SHA-256 `6fdc1b86a508e8d83dbae3c7049e4b8c0b4ed2e59f302352aa61e30e5067b3aa`). Siguen vigentes la API, los contratos, las tolerancias, las regresiones, las entregas M1–M6 y el protocolo de medición. La [validación de diseño](validacion-propuesta.md) conserva su alcance original.

## Un directorio distribuible y cinco proyectos

| Origen en el repositorio | Ubicación definitiva | Contenido |
|---|---|---|
| `Nexo.Math/` | `Nexo.Math/` | Manifiesto, `README.md`, `nexomath.n`, todos los módulos públicos y privados, incluido `dense/factor.n`. |
| `docs/math/` | `Nexo.Math/docs/` | Propuesta, esta enmienda, dictámenes, verificaciones e historial de correcciones. |
| `ejemplos/math/` | `Nexo.Math/ejemplos/` | Consumidor independiente, módulos de ejemplo, manifiesto y bloqueo. |
| `pruebas/math/` | `Nexo.Math/pruebas/` | Documentación, comprobadores, requisitos, proyectos `contratos/` y `corpus/`, informes, manifiestos y resultados. |
| `benchmarks/math/` | `Nexo.Math/benchmarks/` | Banco completo con `nexo/`, `cpp/`, `rust/`, `isa/`, lanzadores, requisitos, bloqueos, muestras, diagnósticos e informes. |

Trasladar cada subárbol íntegro, incluidos los artefactos de revisiones posteriores. Conservar una sola copia activa de cada archivo. No crear manifiestos ni lanzadores compartidos en la raíz, enlaces de compatibilidad o dependencias de `Nexo.UI/`. Las demás carpetas y proyectos se dejan intactos. La revisión del cambio debe contabilizar cada ruta original y comprobar que todos los destinos de Math quedan dentro de `Nexo.Math/`.

El paquete `nexomath` conserva `version = "0.1.0"`, `root = "nexomath.n"` y ninguna dependencia externa. Python, Eigen y Rust son herramientas de comprobación ajenas al grafo de producción. Cada consumidor tiene su propio `nexo.toml`, `root = "main.n"` y `nexo.lock`. Las rutas parten del manifiesto del consumidor.

| Directorio desde `Nexo.Math/` | Paquete | Entrada de `[dependencies]` |
|---|---|---|
| `ejemplos/` | `ejemplos` | `nexomath = { path = "..", version = "0.1.0" }` |
| `pruebas/contratos/` | `contratos` | `nm = { path = "../..", version = "0.1.0" }` |
| `pruebas/corpus/` | `oraculo` | `nm = { path = "../..", version = "0.1.0" }` |
| `benchmarks/nexo/` | `medicion` | `nm = { path = "../..", version = "0.1.0" }` |

Para una aplicación hermana basta copiar `Nexo.Math/` junto a ella, añadir al manifiesto de la aplicación la entrada siguiente, ejecutar allí `nexo lock` y guardar su bloqueo.

```toml
[dependencies]
nexomath = { path = "../Nexo.Math", version = "0.1.0" }
```

## Contraste con Nexo 0.9.0

Ensayos en copias temporales del candidato `ba102e2903990fefcb191aaf5e6c52f744b6d19e` con el [compilador b87b8031](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador). Las cifras de esta sección describen ese candidato y permiten identificar omisiones al trasladarlo. La aceptación se verifica de nuevo contra la revisión definitiva.

- **Manifiesto en la raíz o en un subdirectorio.** Se probaron ambas distribuciones con los cuatro consumidores y otra aplicación hermana. Las dos funcionaron al indicar la ruta exacta. Con `Nexo.Math/paquete/nexo.toml`, la ruta pública `../Nexo.Math` produjo `NX-E1321` y `nexo check` en `Nexo.Math/` salió con código 2. Situar el manifiesto en la raíz conserva la importación y los comandos aprobados. En la aplicación hermana el intérprete y ambos ejecutables dieron `Nexo.Math 0.1.0`.
- **Bloqueos.** En `src/package.rs`, `find` elige el manifiesto más próximo y `checksum` recorre el manifiesto, los módulos alcanzables y el C enlazado. Mover los consumidores conservó la huella `b48dc1ad1d6b2043ef5dbe1c4257630928972d2009a896dbf3c17f1fea91666e`. En una copia, añadir un comentario a `ejemplos/main.n` dejó válido el bloqueo. Añadirlo a `valores.n` hizo fallar `nexo lock ejemplos --check` con código 1 aunque `nexo check ejemplos` pasó. Con una ruta obsoleta en el bloqueo, `check` llegó a reescribirlo. La raíz sin dependencias admite `lock --check` sin crear archivo y no valida los cuatro bloqueos hijos.
- **Descubrimiento recursivo.** `src/main.rs` y `src/testing.rs` recorren carpetas visibles, incluidos los proyectos anidados. Desde `Nexo.Math/`, `nexo fmt . --check` examinó 28 fuentes y `nexo test` pasó 40 pruebas, 26 de la biblioteca, ocho de ejemplos y seis de contratos. Se puede aislar la biblioteca con `nexo test nexomath.n` y sus cinco ejemplos con `nexo test --doc README.md`. Los recuentos agregados no reemplazan los controles por proyecto.
- **Documentación ejecutable.** Tras mover `docs/`, `nexo test --doc` pasó nueve de diez casos. En `validacion-implementacion.md`, `use nm.{dense, numeric};` dio `NX-E0101` porque el alias pertenece al consumidor de contratos. Con las tres importaciones del bloque bajo `nexomath.` pasaron los diez. Ajustar también la reproducción manual de ese bloque para guardarlo en una copia de `ejemplos/`, donde se declara `nexomath`. Conservar las salidas históricas identificadas por revisión y los controles de `nm` en contratos. Mantener ejecutables todos los bloques Nexo, incluidos los negativos.

## Comprobaciones para aceptar el traslado

1. Tras ajustar las cuatro dependencias, regenerar cada bloqueo con `nexo lock` desde su directorio y revisarlo. En cada verificación limpia, comprobar primero los cuatro bloqueos, antes de cualquier orden que pueda escribirlos. Exigir nombre real `nexomath`, versión, ruta y huella del paquete definitivo coincidentes. Comprobar al terminar que ningún bloqueo ni fuente cambió. Conservar `Cargo.lock`, `eigen.lock` y los dos `requirements.txt`.
2. Actualizar las rutas de los comprobadores y lanzadores a partir de su propio archivo. En `pruebas/comprobar.py` y `benchmarks/medir.py` la biblioteca queda un nivel por encima del directorio del script. Mantener la protección contra destinos dentro del repositorio. Guardar ejecutables, cachés y datos de trabajo en directorios limpios externos. Usar en los manuales una base explícita para cada orden. Revisar enlaces relativos, anclas y rutas de reproducción en Markdown, incluidos informes e ISA. Conservar las huellas de la propuesta y de la evidencia histórica, con la correspondencia de rutas de esta enmienda.
3. Ejecutar desde la raíz del repositorio las órdenes siguientes con las herramientas de las secciones 4 y 5 de la propuesta. Usar `OUT` como ruta absoluta externa. El lanzador completo conserva la ejecución en una sola orden.

```sh
set -eu
OUT=$(mktemp -d)
cd Nexo.Math
for p in ejemplos pruebas/contratos pruebas/corpus benchmarks/nexo
do
    nexo lock "$p" --check
done
nexo lock --check
nexo check
nexo check --costs
nexo check --trust
nexo fmt . --check
nexo test
nexo test --doc
nexo test nexomath.n
nexo test --doc README.md
nexo doc --json > "$OUT/publica.json"
(cd pruebas/contratos && nexo doc nm --json > "$OUT/alias.json")
python -B pruebas/comprobar.py "$OUT/distribucion"
python -B pruebas/verificar.py "$OUT/oraculo"
python -B benchmarks/ejecutar.py "$OUT/banco"
```

4. En los cuatro consumidores exigir `check` y `fmt . --check`. Ejecutar por separado `nexo test` en ejemplos y contratos. Contrastar los documentos públicos normalizando solo las rutas y el alias, comprobar contratos y costes desde fuera y separar la confianza de `std`. En contratos conservar `// compile_fail` en la primera línea y verificar cada rechazo también con `nexo check archivo.n --json`. Exigir el diagnóstico de la regla y ejecutar su positivo con `nexo run --no-hot`. Los pares son `privado/publico` (NX-E1308), `alias/separado` (NX-E1105), `escapa/prestado` (NX-E1318) y `reserva/copia` (NX-E0412). Un error de importación o de sintaxis invalida la prueba.
5. Probar dos copias aisladas sin el árbol del compilador, Git ni otros proyectos. En una copiar solo la distribución completa y comprobar los cuatro bloqueos y las órdenes de Nexo. En otra copiar únicamente el manifiesto de biblioteca, los `.n` de la raíz, `dense/`, `README.md` y el proyecto `ejemplos/` con su bloqueo intacto. Comprobar biblioteca y consumidor, sus pruebas y la misma salida interpretada, compilada normal y con `--debug`, siempre con `--no-hot`. Probar además la entrada pública desde un consumidor hermano independiente. La copia de la carpeta completa ya incluye `ejemplos/`. Evitar copiarlo dos veces.

## Evidencia y vigencia de las mediciones

La huella del paquete por sí sola no identifica el ejecutable. Desde el consumidor del banco, antes y después del traslado de prueba, se ejecutaron `nexo build --no-hot --emit-c -o "$OUT/nexo.c"` y `nexo build --no-hot --cc gcc -o "$OUT/Nexo"` con salidas separadas. Al comparar los dos archivos C, solo cambió la tabla `nx_files`, de `../../../Nexo.Math/nexomath.n` a `../../nexomath.n` y análogamente para los módulos. Los prefijos SHA-256 del C fueron `2f5fd5ff` y `1062579b`. Los de los ejecutables fueron `21444905` y `167a668d`. También cambia la huella del lanzador al corregir su ruta.

- Conservar los registros originales y sus revisiones como históricos. Repetir en la distribución definitiva la campaña completa de los 20 casos con los tres programas, incluidos controles, calentamientos, rondas, repeticiones, diagnósticos y auditoría de la sección 5. Publicar las huellas efectivas del paquete, fuentes, compiladores, C y binarios junto a las condiciones, datos brutos y resultados. Mantener separado el ensayo de ISA. No mezclar campañas ni asignar huellas nuevas a muestras antiguas.
- En una segunda copia limpia, repetir `python -B pruebas/verificar.py "$OUT/oraculo2"` y `python -B benchmarks/medir.py "$OUT/banco2" --solo-validar` desde `Nexo.Math/`. Contrastar entradas, manifiestos, salidas y veredictos con la primera ejecución. Regenerar las evidencias de distribución, exactitud y reproducción, el registro por etapa y los informes vinculados a la nueva revisión. La validación corta no mide tiempos.
- El [dictamen de implementación](validacion-implementacion.md) corresponde a su revisión. Preservar D1–D3 y toda regresión posterior. La aprobación de estas rutas no resuelve discrepancias numéricas ni acredita M6. Para cerrar cada entrega siguen aplicándose los estados y las condiciones de la sección 6 de la propuesta.
