"""Comprobar las rutas que cambiaron tras comparar la segunda candidata."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

from text_measure import ALLOCATOR, check, verify
from text_process import execute
from text_summary import save
from text_work import prepare, phases


def catalogue(root):
    folder = root / "inputs"
    folder.mkdir(parents=True)
    jobs, lines = {}, []

    def store(value):
        data = value.encode()
        name = sha256(data).hexdigest()
        (folder / name).write_bytes(data)
        return name

    def add(case, op, source, expected=(), at=0, **other):
        name = op + "-" + case
        check(name not in jobs, name)
        lines.append(" ".join([name, op, store(source), str(at), *map(store, expected)]))
        jobs[name] = dict(op=op, size=len(source.encode()), effective=len(source.partition("\0")[0].encode()),
                          widths=[len(x.encode()) for x in expected], **other)

    def html(case, source, expected, op="text"):
        # Fill detiene el barrido en NUL. Solo la normalización anterior
        # crea una nueva entrada completa en vez de un intervalo parcial.
        visible = source.partition("\0")[0]
        whole = op == "text" and ("\0" not in source or "\r" in visible)
        normalized = visible.replace("\r\n", "\n").replace("\r", "\n")
        add(case, op, source, [expected], amp=len(normalized.encode()) if whole else 0,
            skip=len(normalized.partition("&")[0].encode()) if whole else 0)

    p = "ñ" * 12
    for case, source, expected in [
        ("first", "&amp;" + p, "&" + p), ("middle", p + "&amp;é", p + "&é"),
        ("lone", p + "&", p + "&"), ("unknown", p + "&bad;", p + "&bad;"),
        ("mixed", p + "&bad;&amp;", p + "&bad;&"),
        ("numeric", p + "&#65;&#x41;&#xD800;&#x;", p + "AA�&#x;"),
        ("cr", p + "\r", p + "\n"), ("crlf", p + "\r\n", p + "\n"),
        ("cr-entity", p + "\r&amp;", p + "\n&"), ("crlf-entity", p + "\r\n&amp;", p + "\n&"),
    ]:
        html(case, source, expected)
    html("quoted", "<i a='" + p + "&amp;'>", p + "&", "attribute")
    html("plain", "<!--" + p + "&amp;-->", p + "&amp;", "comment")
    for tag in ("script", "style", "textarea", "title", "p"):
        html(tag, f"<{tag}>{p}&amp;</{tag}>", p + ("&amp;" if tag in ("script", "style") else "&"), "nested")
    for mib in (1, 2, 4):
        tail = "\0" + "&" * (mib << 20)
        html(f"nul-{mib}", p + tail, p)
        html(f"cr-nul-{mib}", p + "\r\n" + tail, p + "\n")
    for kib in (256, 512, 1024):
        size = kib << 10
        plain = "x" * size
        html(f"plain-{kib}", plain, plain)
        html(f"suffix-{kib}", plain[:-6] + "&amp;x", plain[:-6] + "&x")
        html(f"dense-{kib}", "&amp;" * (size // 5) + "x" * (size % 5), "&" * (size // 5) + "x" * (size % 5))
    for delimiter, symbol in (("comma", ","), ("slash", "/")):
        for label, parts in [
            ("empty", [""]), ("unique", [p]), ("edges", ["", "", p, "", ""]),
            ("short", ["x" * 20 + "é", "é" + "x" * 21, "a"]),
            ("long", [p, "é" + "a" * 23, "z" * 24]),
            ("mixed", ["x" * 22, "z" * 23, p, "z" * 23 + "é"]),
            ("initial", [p, "b", ""]), ("middle", ["a", p, "z"]), ("last", ["a", "", p]),
            ("nested", ["  ", "f(" + symbol + ")", "\\" + symbol, "(x" + symbol + "y)", " " + p + "/**/"]),
            ("late", [p, "b" * 25, "f("]),
        ]:
            source = symbol.join(parts)
            rejected = label == "late"
            add(label, "split-" + delimiter, source, [] if rejected else parts, -1 if rejected else 0)
            add(label, "first-" + delimiter, source, at=len(parts[0].encode()) if len(parts) > 1 else -1)
    large = "x" * 262144
    add("256k", "token", large, token=["Ident", 0, 262144])
    add("256k", "strip", large, [large])
    add("256k", "split-comma", large, [large])
    add("256k", "first-comma", large, at=-1)

    def name(case, raw, decoded, start=0, end=None, kind="Ident", block=True, free=True):
        # La primera etiqueta significativa puede ocupar solo un intervalo.
        size = len(raw.encode())
        last = size if end is None else end
        add(case, "token", raw, at=start, token=[kind, start, last])
        add(case, "decode", raw, [decoded] if free and decoded is not None else [])
        folded = None if decoded is None else decoded.translate(str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"))
        add(case, "single", raw, [folded] if folded is not None else [], token_size=last-start if decoded is not None else 0)
        source = raw + ":v !important"
        wanted = []
        if block and decoded is not None:
            custom = decoded.startswith("--") and len(decoded) > 2
            wanted = [decoded if custom else folded, "v"]
        for op in ("parse", "inline"):
            add(case, op, source, wanted, colon=size if wanted else -1,
                token_size=last-start if wanted else 0, custom=bool(wanted and custom))

    for width in (23, 24, 8192):
        a = "a" * width
        for kind, raw, expected in [
            ("lower", a, a), ("upper-first", "A" + a[1:], "A" + a[1:]),
            ("upper-last", a[:-1] + "Z", a[:-1] + "Z"), ("custom", "--Z" + a[3:], "--Z" + a[3:]),
            ("escape", "\\41 " + a[4:], "A" + a[4:]),
            ("custom-escape", "--\\41 " + a[6:], "--A" + a[6:]),
        ]:
            name(f"{kind}-{width}", raw, expected)
    name("hyphens", "--", "--")
    name("cdc", "-->", None, kind="Other")
    name("early", "\\Zab", "Zab")
    name("middle", "é\\41 x", "éAx")
    name("hex", "a\\62 ", "ab")
    name("crlf", "a\\62\r\nx", "abx")
    name("hex-null", "\\0 a", "�a")
    name("literal-null", "x\0z", None, end=1)
    name("escaped-null", "x\\\0z", "x\0z", block=False)
    name("final", "x\\", "x�", block=False)
    name("broken", "x\\\n", None, end=1)
    name("other", "x y", None, end=1)
    name("malformed", "x/**/(", None, end=1)
    name("white", "  " + p + " ", p, start=2, end=26, free=False)
    name("comments", "/*é*/" + p + "/**/", p, start=6, end=30, free=False)
    name("outside", "/*\\*/" + p + "/**/", p, start=5, end=29, free=False)
    (root / "cases.txt").write_text("\n".join(lines) + "\n")
    (root / "jobs.json").write_text(json.dumps(jobs, indent=1))
    return jobs


def metadata(output, name, job):
    extra = []
    if job["op"] == "token":
        token = next(output, "").split()
        kind, start, end = job["token"]
        check(len(token) == 7 and token[:5] == ["T", name, "Kind." + kind, str(start), str(end)], f"Token {token}")
        extra.append(token)
    if job["op"] in ("parse", "inline"):
        present = int(job["colon"] >= 0)
        header = next(output, "").split()
        check(header == ["B", name, str(job["effective"]), "1", str(1-present), "0", "false", str(present)],
              f"Bloque {header}")
        extra.append(header)
        if present:
            row = next(output, "").split()
            check(row == ["D", name, "0", "0", str(job["colon"]), str(job["size"]),
                          str(job["custom"]).lower(), "true", "false", "true"], f"Declaración {row}")
            extra.append(row)
    return extra


def observed(name, job, version, trace, second):
    values, controls = trace["text"], trace["phases"]
    p = controls[1]
    check([v["size"] for v in values] == [job["size"], *job["widths"]], f"Longitudes {name}")
    if version != "base":
        for value in values[1:]:
            n = value["size"]
            check(not value["shared"], f"Origen retenido {name}")
            if "amp" in job:
                check(value["capacity"] <= 2 * (n+1), f"Crecimiento del HTML {name}")
            else:
                check(not value["offset"] and value["capacity"] == value["used"] == (n if n > 23 else 0),
                      f"Campo mal dimensionado {name}")
    if version == "second":
        second[name] = p
    if version != "candidate":
        check(not p["amp_search"] and not p["escape_search"], f"Búsquedas previas inesperadas {name}")
        return

    for label, width in (("amp", job.get("amp", 0)), ("escape", job.get("token_size", 0))):
        check((p[label+"_search"], p[label+"_bytes"]) == (int(bool(width)), width),
              f"Búsqueda fuera del token o del tramo HTML {name}")
    before = second[name]
    check(before["written"] == p["written"], f"Escritura adicional {name}")
    if "amp" in job:
        check(before["byte_at"] - p["byte_at"] == job["skip"], f"Prefijo de entidades {name}")
    if job["op"] in ("single", "parse", "inline", "decode", "token"):
        saved = before["plain_byte_at"] - p["plain_byte_at"]
        check(before["byte_at"] - p["byte_at"] == saved and saved >= 0, f"Relectura {name}")
        check(before["plain_bytes"] - p["plain_bytes"] in (0, job.get("token_size", 0)), f"Intervalo {name}")
    if job["op"].startswith("split"):
        lengths = job["widths"]
        count = len(lengths)
        check(not p["cloned_lists"] and p["singles"] == int(count == 1), f"Lista {name}")
        check(p["pushes"] == (2 if not count else count if count > 1 else 0), f"Inserciones {name}")
        check(p["replaced"] == sum(n > 23 for n in lengths[:-1]), f"Reemplazos {name}")
        check(p["concatenations"] == (1 if count == 1 else sum(n > 23 for n in lengths)), f"Copias {name}")
        check(p["written"] == sum(n for n in lengths if n > 23), f"Escrituras {name}")
    if job["op"].startswith("first") or job["op"] == "token":
        check(not p["born"] and not p["written"], f"Reserva inesperada {name}")


def analyse(output, jobs, mode, version, lines, second):
    source = iter(output)
    rows = []
    for name, job in jobs.items():
        extra = metadata(source, name, job)
        row = next(source, "").split()
        check(len(row) == 5 and row[:3] == ["R", name, str(len(job["widths"]))], f"Salida {name} {row}")
        result = dict(name=name, metadata=extra, read=int(row[3]), extract=int(row[4]))
        if mode == "observed":
            result["phases"], result["text"] = phases(lines, 5)
            observed(name, job, version, result, second)
        rows.append(result)
    check(next(source, None) is None and next(lines, None) is None, "Sobran datos de las rutas")
    return rows


def study(bench, root, jobs):
    second, signatures, work, times = {}, {}, [], []
    with (root / "samples.jsonl").open("x") as log:
        for mode, command in (("observed", ["./observed"]), ("build", ["./normal"]),
                              ("run", ["nexo", "run", "--no-hot", "main.n"])):
            for version in ("base", "second", "candidate"):
                path = root / f"{mode}-{version}.err"
                with path.open("wb") as err:
                    output, process = execute(bench, root / version, command, err)
                (root / f"{mode}-{version}.out").write_text("\n".join(output) + "\n")
                rows = analyse(output, jobs, mode, version, iter(path.read_text().splitlines()), second)
                for row in rows:
                    name = row["name"]
                    check(signatures.setdefault(name, row["metadata"]) == row["metadata"], f"Metadatos {name}")
                    if mode == "observed":
                        work.append(dict(version=version, name=name, **row["phases"][1]))
                    else:
                        times.append(dict(mode=mode, version=version, name=name, read=row["read"], extract=row["extract"]))
                log.write(json.dumps(dict(mode=mode, version=version, rows=rows, **process)) + "\n")
                log.flush()
                print(mode, version, len(rows), "rutas", flush=True)
    save(root, "work", work)
    save(root, "samples", times)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("benchmark", "focus", "dest"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    args = parser.parse_args()
    os.environ.update(ALLOCATOR, LC_ALL="C")
    os.sched_setaffinity(0, {args.cpu})
    bench, focus, root = args.benchmark.resolve(), args.focus.resolve(), args.dest.resolve()
    verify(bench)
    jobs = catalogue(root)
    check(len(jobs) == 250, "Cambió la selección de rutas")
    prepare(bench, focus, root, "textpaths", observe=True)
    study(bench, root, jobs)
