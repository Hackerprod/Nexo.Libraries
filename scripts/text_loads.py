"""Entradas y recetas compartidas por los dos paquetes de la comparación."""
from dataclasses import dataclass, asdict
from hashlib import sha256
from pathlib import Path
import json
import re


@dataclass(frozen=True)
class Job:
    name: str
    operation: str
    file: str
    count: int
    shape: str
    fields: int
    size: int
    build: int = 0
    run: int = 0
    material: bool = False

    @property
    def effective(self):
        """Bytes visibles para el lector, separados del relleno del archivo."""
        if self.operation == "prepare":
            return 0
        if self.shape in ("cut", "reduced"):
            return self.count * (49 if self.operation in ("block", "inline") else 24)
        if self.shape == "nul":
            return 26 if self.operation == "block" else 24
        if self.operation == "edit":
            return 3 * self.count * self.size
        if self.operation in ("manual", "repeat"):
            return self.count * self.size
        return self.size

    def row(self, repeats=1):
        return f"{self.name} {self.operation} {self.file} {self.count} {self.shape} {repeats} {int(self.material)}\n"


MIB = 1 << 20


def generate(root, aether):
    folder = root / "inputs"
    folder.mkdir()
    recipes = []
    digests = {}

    def save(name, value):
        if isinstance(value, str):
            value = value.encode()
        key = sha256(value).hexdigest()
        if name in digests:
            if key != digests[name]:
                raise ValueError(f"Entrada duplicada {name}")
        else:
            (folder / name).write_bytes(value)
            digests[name] = key

    def add(name, op, source, fields, count=1, shape="plain", loops=(0, 0), mat=False):
        data = source.encode() if isinstance(source, str) else source
        key = sha256(data).hexdigest()
        save(key, data)
        recipes.append(Job(name, op, key, count, shape, fields, len(data), *loops, mat))

    documents = [
        "native/examples/native_login_static/login.html",
        "native/examples/native_login_interactive/login.html",
        "examples/dotnet/RegistrationApp/Views/RegistrationView.view.html",
        "bindings/dotnet/tests/AetherUI.Tests/Fixtures/glass_dashboard.html",
    ]
    total = 0
    for i, path in enumerate(documents):
        data = (aether / path).read_bytes()
        total += len(data)
        save(f"doc{i}", data)
    recipes.append(Job("documents", "docs", "doc", 4, "plain", 216, total, 512, 15))
    css = (aether / "examples/dotnet/RegistrationApp/Views/RegistrationView.view.css").read_bytes().decode()
    rules = re.findall(r"^([^{}\n]+)\{([^{}]*)\}", css, re.M)
    if len(rules) != 11 or sum(body.count(";") for _, body in rules) != 45:
        raise ValueError("Revisar RegistrationView")
    total = 0
    for i, (prelude, body) in enumerate(rules):
        save(f"reg{2*i}", prelude)
        save(f"reg{2*i+1}", body)
        total += len((prelude + body).encode())
    recipes.append(Job("registration", "registration", "reg", 11, "plain", 101, total, 512, 12))
    p = "a" * 24
    style = r"COLOR:red;fo\6f :x;--A:var(--a);height:10px;"
    add("inline", "inline", style, 8, loops=(12000, 300))
    add("markup", "markup", f"<i style='{style}'>", 8, loops=(12000, 300))
    add("edit", "edit", p, 3 * 256, count=256, loops=(512, 16))
    add("queries", "queries", "card x", 2 * 4096, count=4096, loops=(256, 4))
    add("folded", "folded", ("A" * 24 + ":x;") * 1024, 2048, loops=(64, 1))
    add("escaped", "escaped", ("\\61 " + p + ":x;") * 1024, 2048, loops=(64, 1))
    for k in (1024, 2048, 4096):
        for n in (23, 24, 25):
            for comments in (False, True):
                tag = f"{k}-{n}" + ("-comment" if comments else "")
                mask = "/**/" if comments else ""
                name = "x" * n
                field = "v" * (n - len(mask)) + mask
                timed = k == 1024 and n in (23, 24) and not comments
                add("block-" + tag, "block", (mask + name + ":" + "v" * n + ";") * k, 2 * k,
                    loops=(64, 1) if timed else (0, 0), mat=n > 23)
                parts = ",".join([field] * k)
                add("split-" + tag, "split", parts, k, loops=(128, 1) if timed else (0, 0), mat=n > 23)
                add("late-" + tag, "late", parts + ",f(", 0,
                    loops=(128, 1) if timed and n == 24 else (0, 0))
    for k in (256, 512, 1024):
        n = k * 1024
        sample = "x" * n
        for op, source, copies in [
            ("html", sample, True), ("normalized", sample[:-2] + "\r\n", False),
            ("entities", sample[:-6] + "&amp;x", False), ("strip", sample, True), ("split", sample, True),
            ("source", "p/*" + sample[:-5] + "*/", True), ("list", "p/*" + sample[:-5] + "*/", False),
            ("value", "x:" + sample, True), ("name", sample + ":v", True),
            ("small", f"x:{p};y:{sample}", True), ("large", f"x:{p};y:{sample}", True),
        ]:
            timed = k == 256 and op not in ("small", "large")
            add(f"{op}-{k}k", op, source, 2 if op in ("value", "name") else 1,
                loops=(32, 1) if timed else (0, 0), mat=copies)
    for k in (8, 16, 32):
        add(f"reuse-{k}", "manual", "x" * MIB, k, count=k)
        add(f"repeat-{k}", "repeat", "x" * MIB, k, count=k, mat=True)
    for mib in (1, 2, 4):
        tail = "~" * (mib * MIB)
        for shape in ("cut", "reduced"):
            for op in ("prepare", "hold", "copy", "append", "manual", "html", "source", "decode",
                       "single", "strip", "split", "block", "inline"):
                fields = 0 if op == "prepare" else 8 if op in ("block", "inline") else 4
                copies = op in ("decode", "single", "strip", "split", "block", "inline")
                add(f"{shape}-{op}-{mib}m", op, tail, fields, 4, shape, mat=copies or
                    (shape == "reduced" and op in ("html", "source")))
        for op, visible, fields in (("html", p, 1), ("source", p, 1), ("block", f"x:{p}", 2)):
            add(f"nul-{op}-{mib}m", op, visible + "\x00" + tail, fields, shape="nul", mat=op == "block")
    if len({j.name for j in recipes}) != len(recipes):
        raise ValueError("Recetas de medida duplicadas")
    (root / "jobs.json").write_text(json.dumps([asdict(job) for job in recipes], indent=1))
    (root / "inputs.sha256").write_text("".join(f"{key}  {name}\n" for name, key in sorted(digests.items())))
    print(f"{len(recipes)} cargas y {len(digests)} entradas independientes")


def loads(root):
    for line in (root / "inputs.sha256").read_text().splitlines():
        key, name = line.split()
        if sha256((root / "inputs" / name).read_bytes()).hexdigest() != key:
            raise ValueError(f"Ha cambiado la entrada {name}")
    return [Job(**item) for item in json.loads((root / "jobs.json").read_text())]


def reference(job, mode):
    # run ya copiaba los intervalos completos suprimidos en la candidata.
    # Solo la división en varias partes largas añade copias a los cortes.
    extra = job.material if mode == "build" else job.name == "split-1024-24"
    return "material" if extra else "base"
