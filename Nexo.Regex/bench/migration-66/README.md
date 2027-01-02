# Contraste funcional C de Regex para 66b077bf

Matriz congelada para el árbol de producto `062e14463a1a2f614f000d8031d3a6fb7f1a790c`, contenido en 81 archivos. Ejecutar desde copias limpias del mismo árbol, bajo el mismo CPU y con caché desactivada. El contraste usa Nexo 0.9 base `b87b8031c08f1e1afec119aa438cf64d5ae7d989` y Nexo 0.10 `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`, generador propio por defecto.

## Matriz funcional

| Grupo | Controles por compilador | Resultado requerido |
|---|---|---|
| Identidad y recursos | SHA del árbol y fuentes, binario y versión; plataforma, CPU y afinidad; rutas/variables de compilador | Árbol igual a 062e; binarios exactos; `NEXO_CACHE=no`; generador propio confirmado para ejecutables primarios |
| API y CLI | `check`, `check --costs --json`, `check --trust --json`, `test`, `test --doc`, `fmt . --check`, consumidor `lock --check` y ejecución | Estado y salidas completas conservados por orden y versión; sin aceptar diferencias inesperadas |
| Contratos y corpus | `tests/differential.py --seed 20261228`; `tests/prefixes.py` | 12 525 entradas de la matriz diferencial, 42 432 prefijos; respuestas completas, cero discrepancias o abortos |
| Estrés y recursos | `tests/verify.py` en copia aislada de cada lado | contratos JSON, stress, cotas de trabajo, auditoría positiva del C emitido, igualdad funcional con ejecutable ordinario y reservas verificadas |
| LangArena funcional | `bench/run.py --suite langarena --mode test --functional` y `--mode run --functional` | controles y hashes de entrada/salida fijados, recuentos, sustituciones y DJB2 idénticos |
| Operaciones funcionales | 197 filas aplicables de `bench/cases.py`, las otras 18 identificadas como solo validación PCRE2 | salidas/control correctos por fila; esta superficie se prepara tras auditar el `--pilot` existente sin publicar tiempos |

Las 197 filas con participante Nexo se verifican una vez por caso con `operations-functional.py`, que descarta nanosegundos y no calibra lotes; las 18 filas exclusivas de PCRE2 quedan identificadas. Los lotes diferenciales y prefijos se regeneran con la semilla y código fijados en cada lado; se verificaron bytes idénticos por SHA-256 antes de comparar las respuestas. Cada registro conserva SHA de entradas, ejecutables y fuentes, comandos, opciones y códigos de salida. Diferencias inesperadas se repiten en el pin con `--cc gcc`, conservando el caso original. No se hacen ajustes del producto.

## Plazos y relojes

Antes de reloj formal se valida el controlador de vencimiento monotónico y `wait4` con scripts sintéticos: línea READY que se completa, línea incompleta que excede 90 s, error con stdout/stderr parcial, cierre de proceso y rechazo de prefijo roto. La prueba larga de 90 s requiere autorización para reloj; el controlador, sus límites y casos se verifican estáticamente hasta entonces. Se conserva toda evidencia sin recortar.

Estimación previa de coste funcional, sin incluir compilaciones ni oráculos de PCRE2/RE2: dos compilaciones de matrices aleatorias, 12 525 casos por lado, 42 432 prefijos por lado, stress, auditoría C y LangArena completo deben presupuestarse en 20–60 min de CPU de una sola unidad más el tiempo de compilación. Se registrará pared real de cada fase. El preflight no cronometrará operaciones como rendimiento. La ruta efectiva se verificó por fuente y ejecutable con wrappers para `gcc`, `cc` y versiones comunes de Clang. En 66, los cinco builds primarios no invocaron herramientas C; el control `--cc gcc` sí invocó GCC. En b87, los cinco builds por defecto invocaron GCC. El audit de reservas de `--emit-c` se conserva como C y no se atribuye al generador propio.

El preflight del watchdog se ejecutó con sondas sintéticas. Pasó el vencimiento READY parcial a 90 s reales, los límites internos en cinco etapas, líneas EOF parciales, fallo preservado, recuperación y verificación de prefijos. No es una muestra de rendimiento de Regex.

Cada corte se identifica por SHA de producto, herramienta y configuración. `verify_manifest.py` verifica la evidencia congelada y no ejecuta producto.
