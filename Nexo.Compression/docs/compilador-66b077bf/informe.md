# Validación independiente de Nexo 0.10.0 en Linux x86-64

**PASS del caso de contrato `p05_bits_de_un_decimal_escrito.n`**, 2 de enero de 2027. La revisión examinada fue `66b077bf1ca4f6a3aa5fb7de057ae2eed1f99024`. La salida completa de cada modo coincidió byte por byte con las tres líneas `//>` del caso oficial, incluidos espacios y LF final. `math.Bits32(0.1)` dio **1036831949** en los tres modos.

| Modo | Mandato en una copia literal del caso | Generador observado | Código |
|---|---|---|---|
| Intérprete | `nexo run --no-hot p05_bits_de_un_decimal_escrito.n` | Máquina virtual de Nexo | 0 |
| Depuración | `nexo build --debug --no-hot p05_bits_de_un_decimal_escrito.n -o depuracion-p05` y `./depuracion-p05` | Generador y enlazador propios de Nexo | 0 y 0 |
| Producción | `nexo build --no-hot p05_bits_de_un_decimal_escrito.n -o produccion-p05` y `./produccion-p05` | Generador y enlazador propios de Nexo, con optimización de producción | 0 y 0 |

Usé Linux 6.18.64 x86-64, glibc 2.41, páginas de 4096 bytes, strace 6.13 y GCC 14.2.0 disponible en el sistema. Fijé `LC_ALL=C` y desactivé caché y recarga con `NEXO_CACHE=no` y `--no-hot`. El entorno no fijaba un generador, un compilador de C ni rutas alternativas de biblioteca o runtime. `strace` pudo rastrear un hijo trivial. Una única ejecución por modo mostró que el intérprete y las dos compilaciones no lanzaron procesos por `execve` o `execveat`. La ruta de VM está en `compilador/nexo/orders.n` y la selección de generador en `compilador/nexo/toolchain.n`. Las cabeceras ELF coinciden con el enlazador propio en `compilador/nexo/own/link.n`, con tabla de símbolos para depuración y sin tabla de secciones para producción. `readelf` señaló que el ELF de depuración no tiene una sección llamada `.dynamic` dentro del segmento dinámico y terminó con código 0. El programa de depuración terminó con código 0 y sin stderr. Ambos builds y el intérprete también tuvieron stderr vacío. El control condicional con `--cc` no fue necesario.

La guía local de Nexo se contrastó con `compilador/GUIA.md` para los tres modos y sus opciones. `nexo version --json` indicó `dirty=false` y `git status --porcelain=v1 --untracked-files=all` dio salida vacía antes y después. La huella del ejecutable coincidió con la registrada al construirlo y se conservó durante la comprobación. La copia de trabajo del caso coincidió con el blob oficial de `compilador/contrato/valido/p05_bits_de_un_decimal_escrito.n`.

| Material | SHA-256 |
|---|---|
| `compilador/hecho/nexo` | `7f3ced1d27223021e936a622c2617cc1e14f9b06f8c876dc09f5b57b75f435a7` |
| Caso oficial | `ea8e5d93e757721f7b05e791226091317f198a6397c1d88414005e731e3d2ca0` |
| Ejecutable de depuración | `5f0a414af46844bfcab802005298b72259a39f6194b2a08b83074046ae854399` |
| Ejecutable de producción | `6118fb86629e056900467c5451c36055d0e0b00c97d127b9316f0ea6f475afd8` |
| Oráculo y cada salida obtenida, 123 bytes | `ee7a02d26ae7e3f1d5b84d049fd4bfc59180520c8e78b096e560dd03c77c1458` |

Los registros conservan las salidas completas, los mandatos, los códigos, las huellas y las trazas con marcadores para las rutas locales. [Oráculo](datos/esperado.stdout) · [Intérprete](datos/interprete-run.stdout) · [Depuración](datos/depuracion-run.stdout) · [Producción](datos/produccion-run.stdout) · [Mandatos y códigos](datos/mandatos.json) · [Metadatos](datos/resultados.json)

## Dictámenes anteriores

| Paquete | Registro D-PASS | Fuentes que identifica el dictamen | Configuración documentada |
|---|---|---|---|
| Nexo.Compression 0.2.0 | `21d076782fa7366942353c1609618c8b67202fbd` | `669502c5b74348bd3a6842eabe272697e986f168` | Réplica del banco con `nexo build --no-hot` y lanzador `gcc -O2 -std=gnu11`. La presión de memoria usó ejecutables sin recarga, pila de 8 MiB y límites por proceso calibrados. |
| Nexo.Image 0.3.0 | `4b106d596b30fe6e8f5576d7a9dccdbd8a33837d` | `9b17bcf45d35339af9b16ecd5c631606958622db` | Intérprete y ejecutables. Hijos nativos con `--no-hot --stack 8`. El banco añade `--map-path`. Los consumidores de códecs fijaron Compression 0.1.0. |

Las dos publicaciones tienen como padre directo la revisión de fuentes indicada. Ambas atribuyen el resultado a Nexo 0.9.0, revisión limpia `bc58b9b20bae1bdea09893579591d61b54f5f867`, SHA-256 `ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910`. El historial del compilador es distinto del de las bibliotecas. El cotejo de la revisión anterior procede de los expedientes versionados.

```sh
git show -s --format='%H %P %s' 21d0767 4b106d5 669502c 9b17bcf
git show 21d0767:Nexo.Compression/docs/validacion-implementacion-02.md
git show 21d0767:Nexo.Compression/bench/init/replica/build.json
git show 669502c:Nexo.Compression/nexo.toml
git show 4b106d5:Nexo.Image/docs/validacion-implementacion-03.md
git show 9b17bcf:Nexo.Image/nexo.toml
git show 9b17bcf:Nexo.Image/codecs/nexo.toml
git show 9b17bcf:Nexo.Image/codecs/nexo.lock
git show 9b17bcf:Nexo.Image/codecs/bench/build.py
```

Quedan pendientes el bloqueo y el consumidor con Image 0.3.0 y Compression 0.2.0 juntos, la integración PNG y las configuraciones de ambos paquetes con la revisión posterior del compilador. Las conclusiones publicadas de rendimiento corresponden a sus bancos y configuraciones originales. El cotejo fue documental.
