"""Pivotes tardíos de QR con hasta 32 columnas. Se invoca desde reproducir.py."""
from collections import Counter
from math import fsum
import subprocess

import numpy as np
from scipy.linalg import hadamard

import qr
import verificar as v

SEED = 289371


def expected_order(permutation, perturbed, offset):
    """Pivotes analíticos después de retirar la dirección de la primera columna."""
    n = len(permutation)
    weights = [0, *range(n-3, 0, -1)]
    if not perturbed or offset < 0:
        weights.append(n-2)
    elif offset > 0:
        weights.append(n-1)
    # Con offset cero las dos últimas normas son iguales y no se intercambian.
    order = list(range(n))
    original = permutation.tolist()
    for i, label in enumerate(weights):
        j = order.index(original.index(label))
        order[i], order[j] = order[j], order[i]
    return order


def cases():
    rng = np.random.Generator(np.random.PCG64(SEED))
    for n in (10, 12, 16, 20, 24, 32):
        m = 1 << (n-1).bit_length()
        h = hadamard(m).astype(float)[:, :n]
        z = h.copy()
        z[:, 0] *= 4
        for i in range(1, n-2):
            z[:, i] *= 2 + i/32
        z[:, 1:] += h[:, :1]/8
        for power in (-800, 0, 800):
            for family, offsets in (("empate tardío", (-1, 0, 1)), ("rango", (-1, 0, 1)), ("dependencia", (0,))):
                for offset in offsets:
                    a = z.copy()
                    if family == "empate tardío":
                        # El signo del paso en la fila 0 determina el orden de
                        # las dos últimas columnas incluso tras la proyección.
                        a[0, -1] = qr.word(qr.bits(a[0, -1])+offset)
                    elif family == "rango":
                        d = qr.word(qr.bits(4*m*qr.EPS)+offset)
                        a[:, -1] = d*h[:, -1]
                    else:
                        a[:, -1] = a[:, 2]+a[:, 3]
                    rows, columns = rng.permutation(m), rng.permutation(n)
                    a = np.ldexp(a[rows][:, columns], power)
                    b = np.zeros(m)
                    if family != "rango":
                        x = rng.choice([-1., 1.], n)
                        b = np.array([fsum(row*x) for row in a])
                    case = qr.record(v.Case, family, a, b, False)
                    rank = n - int(family == "dependencia" or (family == "rango" and offset <= 0))
                    v.check(case.expected["rango"] == rank, "rango analítico y racional")
                    if family != "dependencia":
                        order = expected_order(columns, family == "empate tardío", offset)
                        v.check(case.expected["orden"] == order, "pivotes analíticos y racionales")
                    yield case


def run(folder, debug):
    corpus = list(cases())
    source = folder/"bloques.bin"
    source.write_bytes(b"".join(c.pack() for c in corpus))
    result = dict(semilla=SEED, casos=len(corpus), columnas=Counter(c.n for c in corpus),
                  familias=Counter(c.expected["familia"] for c in corpus),
                  ajustes=Counter(c.expected["ajuste"] for c in corpus),
                  entrada=v.digest(source.read_bytes()), salidas={})
    programs = {"Nexo":folder/"oráculo-Nexo", "Ampliada":folder/"oráculo-Ampliada", "debug":debug}
    for program, path in programs.items():
        out = folder/("bloques-"+program+".txt")
        with out.open("wb") as stream:
            subprocess.run([path, source], stdout=stream, check=True)
        verdict = v.compare(corpus, out)
        result["salidas"][program] = dict(estado="verificado", sha256=v.digest(out.read_bytes()),
                                           peores=verdict.worst)
    outputs = result["salidas"]
    v.check(outputs["Nexo"]["sha256"] == outputs["debug"]["sha256"], "modos de QR")
    v.save(folder/"bloques.json", result)
    print(len(corpus), "casos con 10 a 32 columnas por variante verificados")
