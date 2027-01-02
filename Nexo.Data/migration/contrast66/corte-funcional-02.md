# Corte funcional C02: transporte M

## Alcance

C02 contrasta tubería, PTY en modo crudo y FIFO de consultas para el original y el adaptador integrado en base y pin. Usa los datos sintéticos conservados de C01 sin copiarlos ni regenerarlos. No contiene tiempos ni medidas de memoria.

La matriz se ejecutó con `run_m_transports.py`, afinidad CPU 0,2, timeout completo de 300 s por caso y supervisión de `coordinacion/66/ventana.sh`. La pareja base se construyó con el driver Nexo SHA-256 `42b99e4ad49159a7bf0f28cb6f775b11408a05d7eed3b063744931e225f43ea0`; C01 registra que su traza invocó `/usr/bin/gcc` y `cc1`. La pareja pin se construyó con el generador propio Nexo SHA-256 `7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7`, que su traza muestra como invocación de compilación. Véase [C01](corte-funcional-01.md) para las trazas y los hashes de los cuatro ejecutables. Los cuatro ejecutables corresponden a los SHA de C01: base original `9def01952cabda6596ca65f816e31ef33131f3ded326bf26366d132505ba49f9`, base integrada `9c24c2285de10030790533ce8dead4ff105f279ed9db8c21e675dbddb49b6070`, pin original `728cea6c4905400658651beb71b98e9e57dc49f1e369d98ebf8447d911be5dba` y pin integrada `0d515803bb3d44ecca7938e3ff89e0fd784f9b22d289efcee684855516b3df24`.

La matriz tiene 48 casos: cuatro ejecutables, escalas de 6.400 y 6.400.000 filas, uno y cuatro trabajadores y tres canales. En FIFO, el proceso escribe stdout sobre PTY crudo. El lanzador compara la línea `ready` observada con el oráculo antes de abrir el FIFO de consultas y observa y contrasta el orden entre ready, apertura del escritor y primer write. Tubería y PTY con archivo se ejecutan como canales independientes.

## Resultado

Los 48 casos terminaron con estado 0 y coincidieron byte por byte con el oráculo. No hubo stderr ni errores registrados. Los 16 casos FIFO comprobaron `ready_before_fifo_write`, apertura posterior del escritor y envío completo de las consultas. El instrumento comparó los instantes monotónicos observados para determinar el orden; el manifiesto guarda el booleano y los bytes de ready, no tiempos absolutos de ready. Las salidas fueron de 414.815 B para 6.400 filas y 850.282 B para 6.400.000 filas.

El manifiesto completo, stdout y stderr por caso y hashes de binarios/oráculos/consultas están en `$AGENT_TMP/m-transports-c03/results/`. El paquete portable y verificado está en `evidence-transport-c02/` con los 96 crudos dentro de `captures.tar.gz`. `evidence-transport-c02/verify_m_transport.py` se ejecutó sobre una extracción limpia del paquete y verificó de nuevo los 48 casos. La supervisión conserva invocación privada, inicio/fin, estado, stdout y stderr en `$AGENT_TMP/m-transports-c03/`.

## Trazabilidad del intento previo

`$AGENT_TMP/m-transports-c02/` conserva el intento separado que usó `stdout=PIPE` para FIFO, en contra de B-PASS. El registro `attempt-record.json` mantiene su invocación y las capturas parciales; no se usa como resultado funcional y no altera C03.
