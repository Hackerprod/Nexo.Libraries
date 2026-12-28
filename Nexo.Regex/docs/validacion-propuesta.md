# Validación de la propuesta de Nexo.Regex

**PASS para el diseño de la revisión `541df93`.** El apartado 3 resuelve el único bloqueo de `c216b7a`. Los apartados 4 a 6 incorporan la prioridad de las capturas anulables, la marca de visita antes de expandir transiciones sin consumo y la comparación de rangos que superan la capacidad de una lista. El dictamen cubre el diseño y los resultados de referencia. La aceptación de la biblioteca requiere las pruebas sobre la implementación de Nexo.

## Revalidación de `541df93`

- **Integración verificada.** Repetí la prueba con un paquete temporal limpio de cinco archivos Nexo. La raíz `regex.n` carga `engine.n`, que declara `mod parser;` y carga `engine/parser.n`. Pasaron `nexo check`, `nexo check --trust`, `nexo test` con `engine.parser.TestValue` y `nexo fmt . --check`. La salida del consumidor con dependencia local coincidió byte a byte con la de `bench/main.n` compilado mediante `nexo build --no-hot`. El intento de acceder a `regex.engine` desde otro programa produjo el error de privacidad `NX-E1308` previsto.
- **Capturas y corpus verificados.** El apartado 1 permanece idéntico. Volví a cotejar los intervalos de RE2 y PCRE2 con los resultados de Python para ambos tamaños, incluidas las capturas y la salida de plantilla. Reproduje la diferencia para `(a?){1,}` y `(a?)+` sobre `a`. El diseño exige el grupo 1 en `[0,1)` y prescribe la expansión de RE2 que lo conserva.
- **Límite de resultados verificado en el diseño.** Recorrí los tres corpus grandes con RE2 y PCRE2 desde el final de cada coincidencia hasta agotar el documento. Cada intervalo coincidió. Contrasté las sumas en bytes calculando en Python los intervalos de un bloque y desplazándolos por el ancho de cada repetición. Los valores siguientes permiten verificar el recorrido de `Find` de §6 y mantener por separado la prueba de `ResultLimit` con `FindAll`.

| Patrón | Bytes efectivos | Coincidencias | Suma de inicios | Suma de finales |
|---|---:|---:|---:|---:|
| `[A-Za-z]+` | 8 388 608 | 1 048 576 | 4 398 042 316 800 | 4 398 045 462 528 |
| `.` | 8 388 600 | 4 194 300 | 17 592 147 596 650 | 17 592 155 985 250 |
| `[^ ]+` | 8 388 600 | 2 097 150 | 8 796 070 652 600 | 8 796 076 944 050 |

## Historial de la revisión inicial de `c216b7a`

**FAIL por un bloqueo de integración en el apartado 3.** Revisé [la propuesta](propuesta.md) en `c216b7a` con Nexo 0.9.0, revisión [b87b803](https://github.com/Hackerprod/Nexo/tree/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador). El motor propuesto cubre la búsqueda y el reemplazo de los dos casos reales. La estructura de módulos indicada impide cargar los archivos privados. La corrección se limita al diseño del paquete.

### Bloqueante inicial y condición de cierre

1. **Corregir la ubicación de los módulos privados** en [§3](propuesta.md#3-integración-y-api-pública). Con `root = "regex.n"`, una raíz que contiene `mod probes;` y el único módulo en `regex/probes.n`, tanto `nexo check` como la comprobación desde un consumidor devuelven `NX-E1321` porque buscan `probes.n` junto a la raíz. Usar `mod regex;` vuelve a cargar la propia raíz y termina buscando `regex/regex.n`. Es el comportamiento documentado en la [guía](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/GUIA.md#L2375-L2376) y en [`load_children`](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/src/check.rs#L812-L838).

   Para cerrar este punto basta especificar módulos hermanos de `regex.n` o un módulo intermedio. Comprobé la segunda solución con `mod engine;` en `regex.n`, `mod probes;` en `engine.n` y el módulo en `engine/probes.n`. Pasaron `nexo check`, `nexo test` con una prueba del submódulo, `nexo fmt . --check`, el consumidor local y la compilación de `bench/main.n`. Un intento externo de acceder a `regex.engine` produjo `NX-E1308`, como corresponde a un módulo privado.

### Reproducción independiente de LangArena

**PASA la referencia.** Obtuve [test.js](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/test.js#L129-L140), [run.js](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/run.js#L129-L140) y [python/main.py](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/python/main.py#L4116-L4297) de la revisión `644f217`. En CPython 3.12.14 cargué el archivo con `runpy.run_path`. Para cada configuración usé `Helper.load_config` e instancias nuevas de `LogParser` y `TemplateRegex`, ejecutando `prepare()`, `warmup()`, `run_all()` y `checksum()` en ese orden. Se ejecutaron todas las vueltas.

| Caso | Bytes de entrada | Calentamiento + medidas | Resultado por vuelta | Control observado |
|---|---:|---:|---|---:|
| Registro corto | 1 344 | 1 + 2 | 39 coincidencias | 117 |
| Registro grande | 7 152 839 | 2 + 10 | 203 286 coincidencias | 2 439 432 |
| Plantilla corta | 1 500 | 1 + 2 | 37 sustituciones, 1 198 bytes | 1 554 169 905 |
| Plantilla grande | 6 011 872 | 10 + 50 | 150 001 sustituciones, 4 199 375 bytes | 3 554 506 535 |

Comprobé las seis huellas SHA-256 de §1, los 26 recuentos parciales y los dos DJB2. Las trece expresiones de la propuesta coinciden literalmente con las de [Go](https://github.com/kostya/LangArena/blob/644f21748789036a9b8fd11322396fffa8b86d93/golang/log_parser.go#L50-L68), incluidos espacios y alternativas repetidas. En una pasada adicional por tamaño comparé cada intervalo de RE2 20240702 y PCRE2 10.46 de 8 bits sobre el documento original. Ambos aceptaron también `{{(.*?)}}` sin traducción. Coincidieron los intervalos del grupo 1 y el renderizado completo con el original de Python al recortar los espacios de la clave y consultar el mapa. Los corpus se validaron como ASCII antes de omitir comprobaciones UTF-8 repetidas en PCRE2.

### Viabilidad y pruebas de cierre

**PASA la API ensayada.** En un paquete temporal con dependencia local probé la firma genérica de §3 mediante una función que entrega una captura de prueba al cierre. Funcionaron `view F`, las cuatro cláusulas de efectos, el parámetro opcional, `SliceBytes`, `Trim` y `Map.Get(...).Or("")` tanto en `nexo run --no-hot` como en el binario de `nexo build --no-hot`. El valor devuelto conservó `$1`. Los dos literales de patrón de §3 produjeron los bytes previstos. La [biblioteca estándar](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/std/prelude.n#L217-L382) permite usar `ByteAt` y `ByteLen`. Confirmé `NX-E1402` al invocar desde fuera [`ScalarAt`](https://github.com/Hackerprod/Nexo/issues/8), [`FindByte`](https://github.com/Hackerprod/Nexo/issues/16) e [`IsBoundary`](https://github.com/Hackerprod/Nexo/issues/55). Se justifica un lector privado mínimo. Las operaciones literales y la propiedad [`Alphabetic`](https://github.com/Hackerprod/Nexo/blob/b87b8031c08f1e1afec119aa438cf64d5ae7d989/compilador/std/text.n#L89-L99) quedan en la biblioteca estándar.

**PASA el enfoque del motor.** La prioridad y el descarte de caminos posteriores coinciden con [RE2](https://github.com/google/re2/blob/2024-07-02/re2/nfa.cc#L395-L424) y [Pike](https://swtch.com/~rsc/regexp/regexp2.html#pike). El tratamiento de estrellas anulables coincide con [Go](https://github.com/golang/go/blob/master/src/regexp/syntax/compile.go#L252-L259). La cota de visitas por búsqueda individual se sostiene si cada instrucción se marca antes de continuar la expansión sin consumo. El presupuesto común cubre el [caso cuadrático de iteración](https://docs.rs/regex/latest/regex/#iterating-over-matches). Verifiqué los 16,5 MiB de los dos bancos de capturas. Faltará medir la suma de bancos y auxiliares contra los 32 MiB.

Dos precauciones para ejecutar §6 sin alterar el contrato son especialmente relevantes.

- Para `(a?){1,}` y `(a?)+` sobre `a`, observé el grupo 1 en `[0,1)` con RE2 y en `[1,1)` con PCRE2. Debe prevalecer RE2 según §6. Conviene fijar la regresión y seguir [su expansión de repeticiones](https://github.com/google/re2/blob/2024-07-02/re2/simplify.cc#L614-L631) con `n-1` copias y un `+` final cuando `n ≥ 1`. Añadir una estrella tras `n` copias puede sobrescribir una captura con un vacío.
- A 8 MiB, `[A-Za-z]+` sobre bloques de `abc 123 ` da 1 048 576 rangos. En 699 050 bloques de `ñ 漢 🙂 `, `.` da 4 194 300 y `[^ ]+` da 2 097 150. Los tres superan el millón de `FindAll`. Para comparar sumas de posiciones se puede reiterar `Find` desde el final anterior en estos patrones de anchura positiva. Medir la materialización aparte y comprobar `ResultLimit` sin truncar. Esto respeta la separación de operaciones de [rebar](https://github.com/BurntSushi/rebar/blob/master/MODELS.md) y la validación UTF-8 de [PCRE2](https://www.pcre.org/current/doc/html/pcre2api.html).

**Pendiente de implementación.** La revisión verifica la propuesta y sus oráculos. Las pruebas diferenciales sobre Nexo, los umbrales de trabajo, las reservas en los bucles, los controles con el motor nativo y las medianas frente a RE2 y PCRE2 siguen siendo criterios de cierre de la biblioteca. El umbral de 5× obliga a investigar la diferencia medible y aislar la causa antes de atribuirla al compilador.
