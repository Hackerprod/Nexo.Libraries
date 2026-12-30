"""Respuestas del consumidor a partir de filas propias y orden estable de Python."""
import operator
import random
import struct

from common import HERE, digest, require
from vectors import EXTREMES, MAX, MIN, floating, output


def raw(rows):
    return bytes.fromhex(output(rows, ",", "NA"))


def response(data):
    return str(len(data)).encode("ascii") + b" " + data + b"\n"


def ordered(rows, keys):
    result = rows
    for i, desc, first in reversed(keys):
        missing = [r for r in result if r[i] is None]
        present = sorted((r for r in result if r[i] is not None), key=lambda r: r[i], reverse=desc)
        result = missing+present if first else present+missing
    return result


def group(rows, keys):
    values = {}
    for r in rows:
        values.setdefault(tuple(r[i] for i in keys), []).append(r[4])
    for key, amounts in values.items():
        valid = [v for v in amounts if v is not None]
        yield (*key, len(amounts), len(valid), sum(valid) if valid else None,
               min(valid, default=None), max(valid, default=None))


def mixed():
    rows = []
    for j in range(257):
        values = [j, None if j % 6 == 0 else j % 7 - 3, None if j % 13 == 0 else j % 4,
                  j%2, None if j%5 == 0 else j%15-7, ["", None, 'ñ', "a,b", "NA", "é", 'é', "x\ny", '"'][j%9],
                  "", [None,False,True][j%3], bool(j % 2), [-0.,0.,None,-1.,2.][j%5], float(j%3)]
        length = 52 if j < 215 else 44
        need = length - len(raw([values]))
        require(need > 0, (j, need))
        values[6] = "q"*need
        require(len(raw([values])) == length, j)
        rows.append(values)
    results = [raw(rows)]
    for keys in [(), (1,), (2,), (5,), (7,), (5,8), (1,5,8), (0,), (1,2,3,5,6,7,8,0)]:
        results.append(raw(group(rows, keys)))
    cols = [1, 5, 7, 9]
    for col, ref in zip(cols, [0, "é", False, 0.0]):
        for cmp in [operator.eq, operator.ne, operator.lt, operator.le, operator.gt, operator.ge, None, True]:
            def selected(r):
                if cmp is None or cmp is True:
                    return (r[col] is not None) == bool(cmp)
                return r[col] is not None and cmp(r[col], ref)
            results.append(raw(([r[9], r[7], r[5], r[1], r[0]] for r in rows if selected(r))))
    for col in cols:
        for mode in range(8):
            ranked = ordered(rows, [(col, mode%2 == 1, mode%4 >= 2), (2, mode >= 4, False)])
            for k in [None, 0, 1, 7, 30, 100, 257, 258]:
                results.append(raw(ranked[:k]))
    require(len(results) == 298, len(results))
    return raw(rows), b"".join(map(response, results))


def integers():
    g = random.Random(1568808)
    vals = [MIN, MAX, 0, 1, 2, -1, 1, -2, -2, 9007199254740993]
    rows = [[i, g.choice(vals), g.choice(vals), *(g.choice(vals+[None]*4) for _ in range(3))] for i in range(257)]
    b, c, d, e, f = (1, True, False), (2, False, True), (3, False, True), (4, True, False), (5, False, False)
    expected = []
    for order in [(b,c), (c,b), (d,e,c), (e,f,b)]:
        ranked = ordered(rows, order)
        expected.extend(response(raw(ranked[:k])) for k in [None,0,1,7,30,100,257])
    require(len(expected)*11 == 308, "Tamaños de bloque")
    return raw(rows), b"".join(expected)*11


def precision():
    g = random.Random(0x7ac8865)
    literals = EXTREMES + [format(floating(g), ".17g") for _ in range(1024)]
    expected = [str(int.from_bytes(struct.pack(">d", float(x)), "big")) for x in literals]
    return "\n".join(literals).encode(), ("\n".join(expected)+"\n").encode()


def exercise(ctx, client):
    source = client / "main.n"
    source.write_bytes((HERE / "client.n.in").read_bytes())
    ctx.nexo("fmt", ".", cwd=client)
    ctx.nexo("check", "--costs", "--json", cwd=client, keep=False)
    ctx.nexo("build", "--no-hot", "-o", "contracts", cwd=client)
    result = {}
    for name, make in [("bounds", lambda: (b"", b"OK\n")), ("f64", precision), ("mixed", mixed), ("integers", integers)]:
        body, expected = make()
        path = client / (name + ".csv")
        path.write_bytes(body)
        modes = ["compiled"] if name == "integers" else ["compiled", "interpreted"]
        for mode in modes:
            cmd = ["./contracts"] if mode == "compiled" else ["nexo", "run", "--no-hot", "."]
            got = ctx.run([*cmd, name, path.name], cwd=client, keep=False)
            if got != expected:
                i = next((i for i, (x,y) in enumerate(zip(got,expected)) if x!=y), min(len(got), len(expected)))
                raise ValueError((name, mode, i, got[i:i+90], expected[i:i+90]))
        result[name] = dict(modes=modes, input=digest(body), output=digest(expected))
    return result
