"""Ejecuta los ejemplos publicados con una copia aislada del paquete Nexo."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
examples = re.findall(r"^```nexo\n(.*?)^```$", (root / "README.md").read_text(), re.M | re.S)
expected = ["20.0 8.0 160.0 64.0", "0..<2 110.0 80.0", "192.0", "1.0 0.25 1.0 0.0", "Guardar true false"]
if len(examples) != len(expected):
    raise SystemExit("Revisar el número de ejemplos Nexo del README")

with tempfile.TemporaryDirectory() as tmp:
    package = Path(tmp) / "Nexo.UI"
    consumer = Path(tmp) / "demo"
    package.mkdir()
    consumer.mkdir()
    for source in [root / "nexo.toml", *root.glob("*.n")]:
        shutil.copy(source, package)
    for module in ("css", "dom"):
        for source in (root / module).rglob("*.n"):
            destination = package / source.relative_to(root)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, destination)
    (consumer / "nexo.toml").write_text('''[package]
name = "demo"
version = "0.1.0"
root = "main.n"

[dependencies]
ui = { path = "../Nexo.UI" }
''')
    for index, (code, output) in enumerate(zip(examples, expected), 1):
        (consumer / "main.n").write_text(code)
        subprocess.run(["nexo", "check"], cwd=consumer, check=True)
        direct = subprocess.check_output(["nexo", "run", "--no-hot"], cwd=consumer, text=True)
        subprocess.run(["nexo", "build", "-o", "example"], cwd=consumer, check=True)
        compiled = subprocess.check_output(["./example"], cwd=consumer, text=True)
        if direct != compiled or direct.rstrip("\n") != output:
            raise SystemExit(f"README {index}, esperado [{output}], run [{direct}], build [{compiled}]")
        print(f"README {index} aislado, run y build, {output}")

    # La privacidad y la propiedad se comprueban desde el consumidor.
    invalid = {
        "NX-E0201": '''use ui.dom;
fn Main() {
    let d = dom.NewDocument();
    let copy = d;
    Print("{dom.Version(d)} {dom.Version(copy)}");
}
''',
        "NX-E1308": '''use std.arena;
use ui.dom;
fn Main() {
    var storage = arena.New<I64>();
    let owner = edit storage.Insert(0);
    let fake = dom.Node(owner, 0);
    Print(dom.IsValid(dom.NewDocument(), fake));
}
''',
    }
    for code, source in invalid.items():
        (consumer / "main.n").write_text(source)
        check = subprocess.run(["nexo", "check"], cwd=consumer, capture_output=True, text=True)
        if check.returncode == 0 or code not in check.stdout + check.stderr:
            raise SystemExit(f"Falta rechazo {code}: {check.stdout}{check.stderr}")
        print(f"Rechazo esperado del consumidor aislado, {code}")
