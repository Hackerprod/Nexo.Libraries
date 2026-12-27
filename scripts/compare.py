"""Los indicadores b0 y b1 son exactos. Cada número se compara como IEEE 754 binary32."""
import struct
import sys
from itertools import zip_longest
from pathlib import Path

root = Path(sys.argv[1])


def fields(row):
    return [x if x in ("b0", "b1") else struct.pack("!f", float(x))
            for x in row.split()]


expected = (root / "expected").read_text().splitlines()
if len(expected) != 8326 + 64:
    raise SystemExit(f"AetherUI produjo {len(expected)} filas, se esperaban 8390")
for mode in ("run", "build"):
    actual = (root / mode).read_text().splitlines()
    for number, (a, b) in enumerate(zip_longest(expected, actual), 1):
        try:
            if a and b and fields(a) == fields(b):
                continue
        except (ValueError, OverflowError, struct.error):
            pass
        raise SystemExit(f"{mode}, fila {number}: AetherUI [{a}], Nexo.UI [{b}]")
    print(f"{mode}: {len(actual)} filas idénticas en F32 e indicadores")
