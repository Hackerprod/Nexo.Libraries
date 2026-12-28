"""Ejecuta los ejemplos publicados con una copia aislada del paquete Nexo."""
from hashlib import sha256
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
examples = re.findall(r"^```nexo\n(.*?)^```$", (root / "README.md").read_text(), re.M | re.S)
expected = ["20.0 8.0 160.0 64.0", "0..<2 110.0 80.0", "192.0", "1.0 0.25 1.0 0.0", "Guardar true false",
            "Café & té 2 false", "true 1 save 1 1 2", "true 2 true", "2 color var(--Ink) true true true",
            "20px 90px 7px", "true false true 1 false", "12px 20px true 1"]
if len(examples) != len(expected):
    raise SystemExit("Revisar el número de ejemplos Nexo del README")


def files():
    """Solo el manifiesto y los módulos alcanzables desde la raíz de ui."""
    yield Path("nexo.toml")
    todo = [(Path("ui.n"), Path("."))]
    while todo:
        path, folder = todo.pop()
        yield path
        for module in re.findall(r"^(?:pub )?mod (\w+);", (root / path).read_text(encoding="utf-8-sig"), re.M):
            todo.append((folder / (module + ".n"), folder / module))


def fingerprint(paths):
    digest = sha256()
    for path in sorted(paths, key=lambda p: p.as_posix()):
        body = (root / path).read_bytes().removeprefix(b"\xef\xbb\xbf").replace(b"\r\n", b"\n")
        for part in (path.as_posix().encode(), body):
            digest.update(len(part).to_bytes(8, "little"))
            digest.update(part)
    return "sha256:" + digest.hexdigest()


def lock(path):
    return dict(format=1, package=[dict(name="ui", version="0.1.0", path=path, checksum=checksum)])


def command(app, args, state, text):
    proc = subprocess.run(["nexo", "lock", *args], cwd=app, capture_output=True)
    if (proc.returncode, proc.stdout, proc.stderr) != (state, (text + "\n").encode(), b""):
        raise SystemExit(f"Bloqueo inesperado de {app}, {proc}")


def unchanged(app, status=0, text="todo está como en nexo.lock"):
    file = app / "nexo.lock"
    before = file.read_bytes()
    command(app, ["--check"], status, text)
    if file.read_bytes() != before:
        raise SystemExit(f"Se modificó {file} con --check")


def setup(base, relative):
    package = base / relative
    for module in paths:
        destination = package / module
        destination.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy(root / module, destination)
    app = base / "demo"
    app.mkdir()
    path = "../" + relative
    manifest = app / "nexo.toml"
    manifest.write_text('[package]\nname = "demo"\nversion = "0.1.0"\nroot = "main.n"\n\n'
                        f'[dependencies]\nui = {{ path = "{path}" }}\n')
    dependency = tomllib.loads(manifest.read_text())["dependencies"]
    if dependency != dict(ui=dict(path=path)) or not (app / path).samefile(package):
        raise SystemExit(f"Dependencia inesperada {dependency}")
    (app / "main.n").write_text(examples[-1])
    file = app / "nexo.lock"
    command(app, ["--check"], 1, "falta nexo.lock")
    if file.exists():
        raise SystemExit(f"--check generó {file}")
    command(app, [], 0, "ui 0.1.0: fijado")
    if tomllib.loads(file.read_text()) != lock(path):
        raise SystemExit(f"Revisar {file}")
    unchanged(app)
    for index, name in ((11, "media"), (12, "cascade")):
        (app / "main.n").write_text(examples[index-1])
        subprocess.run(["nexo", "check"], cwd=app, check=True)
        direct = subprocess.check_output(["nexo", "run", "--no-hot"], cwd=app)
        subprocess.run(["nexo", "build", "--no-hot", "-o", name], cwd=app, check=True)
        binary = subprocess.check_output(["./"+name], cwd=app)
        if not direct == binary == (expected[index-1] + "\n").encode():
            raise SystemExit(f"Ejemplo {index} {path}, {direct!r}, {binary!r}")
        unchanged(app)
        print(f"README {index}, {path}, {checksum}, run y build")
    return app


paths = list(files())
checksum = fingerprint(paths)
if len(paths) != 41 or len(set(paths)) != len(paths) or tomllib.loads((root / "tests/nexo.lock").read_text()) != lock(".."):
    raise SystemExit("Revisar módulos y bloqueo de tests")
if re.findall(r"sha256:[0-9a-f]{64}", (root / "README.md").read_text()) != [checksum]:
    raise SystemExit("Revisar huella publicada")
for variable in ("AETHER", "NEXO_REPO"):
    os.environ.pop(variable, None)

with tempfile.TemporaryDirectory() as tmp:
    sibling = setup(Path(tmp) / "libraries", "Nexo.Libraries/Nexo.UI")
    bad = sibling / "nexo.lock"
    changed = checksum[:-1] + ("0" if checksum[-1] != "0" else "1")
    bad.write_text(bad.read_text().replace(checksum, changed))
    unchanged(sibling, 1, "ui 0.1.0: su código ha cambiado")
    print("Rechazo esperado del bloqueo con una cifra alterada")
    consumer = setup(Path(tmp) / "standalone", "Nexo.UI")
    modules = []
    calls = []
    for index, code in enumerate(examples, 1):
        # Comprobar cada consumidor exactamente como se publica. Construir
        # los módulos solo después de las doce comprobaciones individuales.
        (consumer / "main.n").write_text(code)
        subprocess.run(["nexo", "check"], cwd=consumer, check=True)
        name = f"example{index}"
        call = "Main()?;" if "fn Main() -> Result" in code else "Main();"
        wrapper = f"\npub fn Run() -> Result<(), I64> with unrestricted {{\n    {call}\n    return Ok(());\n}}\n"
        modules.append((name, code + wrapper))
        calls.append(f"    {name}.Run()?;")
    for name, source in modules:
        (consumer / f"{name}.n").write_text(source)
    main = [*(f"mod {name};" for name, _ in modules), "", "fn Main() -> Result<(), I64> {",
            *calls, "    return Ok(());", "}"]
    (consumer / "main.n").write_text("\n".join(main) + "\n")
    direct = subprocess.check_output(["nexo", "run", "--no-hot"], cwd=consumer)
    subprocess.run(["nexo", "build", "--no-hot", "-o", "example"], cwd=consumer, check=True)
    compiled = subprocess.check_output(["./example"], cwd=consumer)
    for mode, result in (("run", direct), ("build", compiled)):
        lines = result.splitlines(keepends=True)
        if len(lines) != len(expected):
            raise SystemExit(f"README {mode}, número de líneas incorrecto: {lines}")
        for index, (line, output) in enumerate(zip(lines, expected), 1):
            if line != (output + "\n").encode():
                raise SystemExit(f"README {index}, {mode}, esperado [{output}], resultado [{line}]")
            print(f"README {index} aislado, {mode}, {output}")

    # La privacidad y la propiedad se comprueban desde el consumidor.
    invalid = [
        ("NX-E0201", '''use ui.dom;
fn Main() {
    let d = dom.NewDocument();
    let copy = d;
    Print("{dom.Version(d)} {dom.Version(copy)}");
}
'''),
        ("NX-E1308", '''use std.arena;
use ui.dom;
fn Main() {
    var storage = arena.New<I64>();
    let owner = edit storage.Insert(0);
    let fake = dom.Node(owner, 0);
    Print(dom.IsValid(dom.NewDocument(), fake));
}
'''),
        ("NX-E1308", '''use ui.dom;
fn Main() {
    var d = dom.NewDocument();
    dom.html.Fill(edit d, "x");
}
'''),
        ("NX-E1308", '''use ui.selector;
fn Main() {
    let fake = selector.Selector(0, 0);
    Print(selector.StepCount(fake));
}
'''),
        ("NX-E1308", '''use ui.variable;
fn Main() {
    let fake = variable.Sources([], [], false);
    let scope = variable.Compute(variable.Empty(), fake, variable.Defaults());
    Print(variable.LocalCount(scope));
}
'''),
        ("NX-E1308", '''use ui.variable;
fn Main() {
    let fake = variable.Scope(0, 0, 0, None);
    Print(variable.LocalCount(fake));
}
'''),
        ("NX-E1308", '''use ui.media;
fn Main() {
    let fake = media.Condition(0);
    Print(media.Matches(fake, media.DefaultEnvironment()));
}
'''),
        ("NX-E1308", '''use ui.cascade;
fn Main() {
    let fake = cascade.Rules(0);
    Drop(fake);
}
'''),
        ("NX-E1308", '''use ui.cascade;
fn Main() {
    let fake = cascade.Winners(0);
    Print(cascade.CustomCount(fake));
}
'''),
    ]
    for code, source in invalid:
        (consumer / "main.n").write_text(source)
        check = subprocess.run(["nexo", "check"], cwd=consumer, capture_output=True, text=True)
        if check.returncode == 0 or code not in check.stdout + check.stderr:
            raise SystemExit(f"Falta rechazo {code}: {check.stdout}{check.stderr}")
        print(f"Rechazo esperado del consumidor aislado, {code}")
    unchanged(consumer)
