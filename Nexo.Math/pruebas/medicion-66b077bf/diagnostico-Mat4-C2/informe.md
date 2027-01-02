# Diagnóstico mínimo Mat4

`minimo_mat4.n` compara el operador `Mat4 * Mat4` de Nexo.Math con un triple bucle que usa los mismos `Mat4`, datos y orden de acumulación. El programa crea los mismos dos operandos en cada iteración y suma los 16 resultados. El modo 0 usa el operador. El modo 1 lee los mismos elementos con `Get` y ejecuta explícitamente los 64 productos y acumulaciones. El programa publica los bits del total, así que la salida no se elimina. No contiene lecturas de reloj.

Se usaron N=128 y N=256 con el backend propio 66 y con `--cc gcc`. Cada configuración se ejecutó dos veces bajo Callgrind. En las dos compilaciones y en ambos modos los dos controles por N fueron iguales. Todos los códigos fueron 0 y las dos réplicas de cada celda tuvieron idéntico `Ir`.

|N|modo|Ir propio|Ir GCC|razón Ir|
|---:|---|---:|---:|---:|
|128|operador Mat4|323932|187053|1.732|
|128|bucle explícito|410844|187437|2.191|
|256|operador Mat4|431196|212909|2.026|
|256|bucle explícito|605020|213677|2.831|

El mínimo escalar `minimo_nexo.n` queda como control por separado. Sus conteos fueron 287539 frente a 225025 para N=8192 y 361267 frente a 290568 para N=16384, siempre propio frente a GCC. Mide un bucle aritmético autónomo sin structs Mat4 y no explica por sí solo el conteo de M4-MM. Estos conteos corresponden al proceso completo bajo Callgrind. No son tiempos ni RSS. La diferencia de instrucciones repetida es una señal concreta para revisar el código generado, no una estimación del tiempo de pared ni una regresión cronometrada.

`registros.csv` contiene SHA, bytes de salida instrumentada y sin instrumentar, códigos y controles por ejecución. `resumen.csv` vuelve a calcular sus cuatro filas desde las 16 observaciones originales, conserva las dos réplicas y muestra deltas N256−N128 por ruta. Los deltas son 107264 instrucciones para el operador propio y 25856 para GCC. En el bucle explícito son 194176 y 26240. Son diferencias descriptivas de conteo, no velocidad. `registros.csv` incluye SHA de perfil y stderr crudos y también SHA de sus versiones publicadas normalizadas. Así se puede distinguir el archivo original privado de la cápsula publicada. La cápsula `mat4-callgrind-capsule.tar.zst` incluye perfiles y salidas normalizados. Los crudos sin normalizar permanecen en el temporal privado.

La reproducción usa un proyecto temporal con `$PROJECT/nexo.toml` y una ruta local al paquete objetivo.

```sh
mkdir -p "$PROJECT"
cp minimo_mat4.n "$PROJECT/minimo_mat4.n"
cat > "$PROJECT/nexo.toml" <<EOF
[package]
name = "diag_mat4"
version = "0.1.0"
root = "minimo_mat4.n"

[dependencies]
nm = { path = "$PKG", version = "0.1.0" }
EOF
(cd "$PROJECT" && nexo lock)
(cd "$PROJECT" && nexo build --no-hot -o "$OUT/mat4-own")
(cd "$PROJECT" && nexo build --no-hot --cc gcc -o "$OUT/mat4-gcc")
```

Para probar salida sin instrumentar, ejecutar cada binario con los argumentos N y modo de la tabla y comparar stdout y código. Para Callgrind, activar la herramienta privada de Valgrind y ejecutar con dos réplicas por celda.

```sh
source "$VALGRIND_TOOLS/activate"
for N in 128 256; do
  for MODE in 0 1; do
    for COMP in own gcc; do
      for REP in 1 2; do
        valgrind --tool=callgrind --enable-debuginfod=no \
          --extra-debuginfo-path="$SYMBOLS" --cache-sim=no --branch-sim=no \
          --collect-jumps=no --callgrind-out-file="$OUT/mat4-$N-$MODE-$COMP-$REP.out" \
          "$OUT/mat4-$COMP" "$N" "$MODE" >"$OUT/mat4-$N-$MODE-$COMP-$REP.stdout" \
          2>"$OUT/mat4-$N-$MODE-$COMP-$REP.stderr"
      done
    done
  done
done
```

`registros.csv` contiene SHA de cada perfil y stderr crudo y normalizado. Los perfiles del tar solo sustituyen rutas locales. El SHA del perfil crudo no se compara con el SHA de su versión publicada. `SHA256SUMS` dentro de cada tar verifica su contenido publicado. Para inspeccionar la cápsula usar `zstd -t`, listar con `zstdcat archivo.tar.zst | tar -tf -` y verificar un archivo extraído con el SHA de su manifiesto interno. Las huellas de fuente, lock y ejecutables están en `identidades.json`.
