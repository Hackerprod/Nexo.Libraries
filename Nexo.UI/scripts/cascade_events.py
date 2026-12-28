"""Proyectar los eventos del adaptador de ofertas que Core permite observar."""
from pathlib import Path
import sys
from cascade_cases import audits, encode
from media_cases import env


def check(test):
    if not test:
        raise SystemExit("Traza de auditoría incoherente")


def read(path):
    with Path(path).open() as stream:
        rows = {}
        for line in stream:
            i, j, op, *data = line.split()
            if op == "W":
                continue
            rows.setdefault((int(i), int(j)), []).append((op, data))
    return rows


def main(path):
    rows = read(path)
    for i, scenario in enumerate(audits()):
        check(rows.pop((i, 0)) == [("C", [scenario.label, str(len(scenario.ops))])])
        sheets = []
        state = 0
        for j, line in enumerate(scenario.ops, 1):
            op, *fields = line.split()
            results = rows.pop((i, j))
            check(all(kind == op for kind, _ in results))
            if op == "D":
                html = fields[1]
                attr = "-"
            elif op == "A":
                check(fields[:3] == ["0", "0", encode("style")])
                attr = fields[-1]
            elif op == "E":
                check(" ".join(fields[1:]) == env(500 if fields[0] == "0" else 800))
            elif op == "G":
                _, layer, _, _, selector, body, *conditions = fields
                css = bytes.fromhex(selector) + b"{" + bytes.fromhex(body) + b"}"
                for prelude in conditions[::-1]:
                    css = b"@media " + bytes.fromhex(prelude) + b"{" + css + b"}"
                sheets.append((layer, css.hex()))
            elif op == "V":
                check(list(map(int, fields[1:])) == list(range(len(sheets))))
                print(scenario.label, html, attr, len(sheets))
                for layer, css in sheets:
                    print(layer, css)
            elif op == "S":
                state = int(fields[-1])
            elif op == "K":
                count = int(results[0][1][0])
                current, known, events = int(fields[0]), [], []
            elif op == "T":
                node = current % 2
                key = bytes.fromhex(fields[1]).decode()
                normal, backdrop = [r[1] for r in results]
                check(normal[0] == "0" and backdrop[0] == "1" and len(normal) == len(backdrop) == 10)
                if normal[1] != "-":
                    known.append((fields[1], normal[1], normal[2]))
                if key == ("--alias" if node else "--v"):
                    events.append(("width", fields[2], normal[8] if normal[7] == "0" else "-"))
                if key == "--filter":
                    check(backdrop[7] == "0" and normal[8] != backdrop[8])
                    events.append(("backdrop-filter", fields[2], backdrop[8]))
                    check(len(known) == count and len(events) == 2)
                    print(current, state, count)
                    for item in known + events:
                        print(*item)
    check(not rows)


if __name__ == "__main__":
    main(sys.argv[1])
