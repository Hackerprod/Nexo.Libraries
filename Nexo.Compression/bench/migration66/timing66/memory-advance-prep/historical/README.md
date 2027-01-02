# Registro de la revisión v4

`memory-state-advance-probe-v4.n` es la fuente que se usó para las 24 capturas privadas en `raw-v4`. SHA-256: `45611635b0e2553e37627fd1f8601adb5e6f08466e029d41edc297e73e36c46f`. Se conserva solo para distinguir esa ejecución de la sonda v2 actual; no se usa para aprobar el inspector completo.

Los workers capturados fueron A `72b695fa18368e99d384a2a3ded5044ba19f86da80a854e1d00b690fc9ac0f6d` (bc58, C/GCC por defecto) y B `45cd13e7005394d79b61dbe0acb01db7b268a39838f07ea3548fe87ad1be5e6e` (66, generador propio). Los ejecutables y registros crudos quedan en el temporal del agente; este expediente conserva fuente, revisión del control y hashes de worker. No incluir los ELF ni la cápsula privada `raw-v4` como si fueran evidencia de la sonda v2.
