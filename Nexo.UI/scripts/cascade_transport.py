"""Verificación binaria de entradas y salidas antes de normalizar líneas."""
from pathlib import Path
import sys

INPUTS = "flex lengths colors dom html selectors matches declarations variables media cascade".split()
OUTPUTS = ["geometry", *INPUTS]
# Máximos del transporte. En variables el registro admite hasta 2 MiB.
# Medios limita cada operación a 131200 bytes. Su diagnóstico más largo
# incluye dos campos hexadecimales de 1 MiB. En cascada G admite textos
# de 65537 bytes, el nombre puede triplicarse al decodificar escapes.
INPUT = {key: 2097152 for key in INPUTS}
INPUT.update(media=131200, cascade=131200)
OUTPUT = {key: 2*1048576 + 4096 for key in OUTPUTS}
OUTPUT.update(media=4*1048576 + 4096, cascade=2*(3+1+1)*65537+1024)


def require(test, reason):
    if not test:
        raise SystemExit("Transporte de cascada, " + reason)


def records(path, bound):
    with path.open("rb") as stream:
        count = 0
        while line := stream.readline(bound+2):
            require(len(line) <= bound + 1, "longitud")
            require(line.endswith(b"\n"), "falta LF")
            require(b"\r" not in line, "CR")
            require(b"\xef\xbb\xbf" not in line, "BOM")
            require(line != b"\n", "registro vacío")
            count += 1
            yield line
        require(count, "fichero vacío")


def header(key):
    return b"@" + key.encode() + b"\n"


def catalog(path, key="cascade"):
    for line in records(path, INPUT[key]):
        require(not line.startswith(b"@"), "cabecera en catálogo aislado")
        yield line


def combine(root):
    # Comprobar también las entradas exactas de cada referencia aislada.
    actual = records(root/"input", max(INPUT.values()))
    for i, key in enumerate(INPUTS):
        if i:
            require(next(actual, None) == header(key), "cabecera " + key)
        for line in catalog(root/(key+"-input"), key):
            require(next(actual, None) == line, "catálogo " + key)
    require(next(actual, None) is None, "entrada sobrante")


def output(path, keys=()):
    names = iter(keys)
    active = None
    count = 0
    bound = max((OUTPUT[k] for k in keys), default=OUTPUT["cascade"])
    for line in records(path, bound):
        if line.startswith(b"@"):
            require(not active or count, "sección vacía")
            active = next(names, None)
            require(active and header(active) == line, "orden de cabeceras")
            count = 0
        else:
            require(not keys or active, "primera cabecera")
            require(len(line) <= OUTPUT[active or "cascade"]+1, "registro largo")
            count += 1
    require(count and next(names, None) is None, "fin de secciones")


def seam(path, first, second, key):
    stream = records(path, max(INPUT.values()))
    for line in catalog(first, "variables" if key == "media" else "media"):
        require(next(stream, None) == line, "primer catálogo")
    require(next(stream, None) == header(key), "empalme")
    for line in catalog(second, key):
        require(next(stream, None) == line, "segundo catálogo")
    require(next(stream, None) is None, "fin del empalme")


if __name__ == "__main__":
    operation, *files = sys.argv[1:]
    paths = list(map(Path, files))
    if operation == "input":
        combine(*paths)
    elif operation in ("audit", "cascade", "variables", "media"):
        for path in paths:
            for _ in catalog(path, "cascade" if operation == "audit" else operation):
                pass
    elif operation == "seam":
        seam(*paths, "media")
    elif operation == "full":
        for path in paths:
            output(path, OUTPUTS)
    elif operation == "output":
        for path in paths:
            output(path)
    else:
        raise SystemExit("Operación de transporte desconocida")
