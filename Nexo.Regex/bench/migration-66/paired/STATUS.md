# Estado de preparación de C

## Completado

- `plan.json` y `schedule.py` fijan 215/197/18 controles, 66 operaciones seleccionadas, 28 primitivas (56 series primitiva), dos LangArena grandes y calendario exacto de 96 tiempo + 96 RSS. `count.log.*` verifica sus 13 etiquetas y `original.log` de 7.152.839 bytes con SHA aprobado. Se cotejan los seis hashes históricos LangArena.
- `identity.py` produjo un manifiesto de 81 fuentes del árbol exacto 062e, seis rutas compiler/source/generator, SHA de seis workers y ambos compiladores, wait4 helper, datos y controladores. La identidad preparatoria refleja CPU 0–1 y se debe regenerar en CPU 2 antes del piloto.
- Workers, collect, journal, recover, statistics, confirmation, verifier, seal, launcher formal y `pilot.py` están implementados. Cubre cadenas truncadas, raw stdout/stderr, deadlines, calibra solo muestras cortas, no repite parciales, se niega a reanudar dentro de serie, y sella únicamente después de verificar el calendario entero.
- `preflight-report.json` v`regex-66-paired-preflight-2027-01-02.3` registra PASS normal, `-O`, `-OO` y rechazo del launcher antes de crear salida. El fixture íntegro verifica 192 series / 2304 eventos; rechaza un recorte coherentemente rehasheado a 60 series y un raw alterado con journal reencadenado. `flow_preflight.py` recorrió el calendario con shims, ejecutó el oráculo real de LangArena sobre los hashes esperados, selló evidencia y llegó a `COMPLETE`. No lanzó ningún binario de producto.
- Compiladores confirmados: base b87 SHA `87f8b50026e370da41108a7a4265f82686685b05f261f0960e5e201db4515d68`; 66 SHA `7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7`. Builds preparatorios en extracción limpia 062e, sin ejecutar workers.
- `confirm.py` separa estratos AB/BA, marca desacuerdo de dirección, y dimensiona confirmación independiente con bootstrap seeded de log-cocientes centrados, test de signos, n par >=20, empates no favorables y salida explícita de potencia insuficiente. `stats.py` usa fracciones exactas para dictámenes y puestos binomiales >=95% para n par.
- El corte publicable queda en 26 archivos, sin cachés, CSV de prueba ni outputs privados. El piloto tiene un lanzador separado y el mandato de `window.sh` quedó preparado; no se ejecutó. Duración provisional 20–40 minutos, basada en cuatro series piloto de 10 parejas de tiempo y RSS.

## Punto de continuación

1. Publicar el corte de herramientas/configuración; después regenerar identity en CPU 2 bajo la ventana aislada.
2. Revisar el primer piloto conforme a `pilot-plan.json`: diez parejas de tiempo y RSS por cada uno de cuatro casos; estimación provisional 20–40 min, aún no medida.
3. No iniciar piloto ni serie formal hasta autorización explícita. El piloto tiene carpeta/identidad propias y no aporta parejas al contraste formal.
4. Después del piloto, actualizar proyección de ventana. La campaña completa estima 2,5–4,5 h; pausas y recuperaciones solo entre series completas.

No se ejecutaron procesos de producto, no se lanzaron pilotos y no hubo mediciones formales.
