# Validación de la etapa 1

## Ejecución de C

- Nexo 0.9.0 compilado desde `b87b8031c08f1e1afec119aa438cf64d5ae7d989`. La consulta del clon de seguimiento confirmó la coincidencia de `origin/main` y `nexo.rev`.
- AetherUI en `8e40bce9006dee8a6cf98426c47b456ecbc02c25`.
- Huella de `ui` fijada en `tests/nexo.lock` tras ejecutar `nexo lock` desde `tests` con el paquete actualizado. SHA-256 `46a7e970763b6fa04c7d071949271a2a9345798e2a4dbc2004de2ac1e4f6b756`.

Comandos desde la raíz de Nexo.UI en el entorno de prueba.

```bash
export PATH=/workspace/scratch/target/debug:$PATH
NEXO_REPO=../scratch/seguimiento-c bash scripts/upstream.sh
bash scripts/check.sh
git -C ../Nexo status --porcelain
git -C ../AetherUI status --porcelain
```

| Comprobación | Resultado |
| --- | --- |
| `nexo check` y `nexo lock --check` del consumidor | Sin errores ni cambios pendientes en el lock |
| `nexo run` frente a C++ | 8 390 filas, 0 diferencias |
| Ejecutable de `nexo build` frente a C++ | 8 390 filas, 0 diferencias |
| Control negativo en el directorio temporal | El comparador rechazó el cambio de +0 a −0 en la fila 2 de `run` |
| Estado de ambos árboles originales | Ambos comandos de estado sin salida |

Cada modo incluye las 8 326 filas de la serie original, 23 de geometría, 29 de longitudes y 12 de cajas adicionales. Se comparan indicadores exactos y patrones de bits F32. Los casos adicionales incluyen NaN, desbordamientos con entradas finitas, cancelación en F64 y espacio libre no finito con uno y dos márgenes automáticos.

También se copió el paquete a una carpeta temporal con solo `ui.n`, `css.n`, `box.n` y `nexo.toml`. Desde un consumidor hermano se ejecutó el ejemplo del README con `nexo run` y `nexo build -o demo && ./demo`. Ambos dieron `20.0 8.0 160.0 64.0`. El listado de `ldd ./demo` mostró únicamente las bibliotecas del sistema y el cargador.

## Corrección tras la revisión de D

La primera revisión detectó que `Vmin` y `Vmax` conservaban el signo del ancho cuando las dimensiones eran ceros de signo opuesto. La referencia probada conserva el signo de la altura. C cambió el orden de los argumentos de `Min` y `Max` y mantuvo el uso de la otra dimensión cuando una es NaN. Las filas 8 387 a 8 390 cubren las dos unidades en ambos órdenes y dan −0, −0, +0, +0. Los resultados y la huella de arriba corresponden a la repetición completa tras la corrección.
