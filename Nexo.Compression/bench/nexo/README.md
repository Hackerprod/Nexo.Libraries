# Trabajador Nexo del banco

El programa recibe del organizador del banco el modo, la operación, el formato, la estrategia, el tamaño de tramo, las repeticiones de la fuente, el tamaño esperado, el tiempo mínimo y el motor. Lee `input` y para el ensayo de archivos o la comprobación inicial crea `output` en el directorio de trabajo.

El modo de flujo consume cada fragmento con FNV-1a de 32 bits. Para memoria completa se obtiene la misma huella después del último intervalo. Esta prueba indica el resultado esperado para los bytes de `hello` repartidos en dos tramos.

```nexo
fn Main() {
    var hash: U32 = 2166136261;
    for part in ["he", "llo"] {
        for byte in part.ToBytes() {
            hash = hash.BitXor(U32(byte)).WrappingMul(16777619);
        }
    }
    Print(hash);
}
```
```salida
1335831723
```
