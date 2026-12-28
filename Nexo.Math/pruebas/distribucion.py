"""Reglas de copia y de bloqueo comunes a las comprobaciones de Nexo.Math."""
import hashlib
from pathlib import Path
import subprocess
import tomllib

LIBRARY = Path(__file__).resolve().parent.parent
CONSUMERS = {"ejemplos": ("ejemplos", "nexomath", ".."),
             "pruebas/contratos": ("contratos", "nm", "../.."),
             "pruebas/corpus": ("oraculo", "nm", "../.."),
             "benchmarks/nexo": ("medicion", "nm", "../..")}


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def external(destination, root=LIBRARY):
    require(not destination.resolve().is_relative_to(root.parent),
            "el destino debe quedar fuera del repositorio")


def snapshot(root=LIBRARY, complete=False):
    files = [p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    require(not any(p.is_symlink() for p in root.rglob("*")), "enlace simbólico en el proyecto")
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(files) if complete or p.suffix in (".n", ".toml", ".lock")}


def unchanged(before, root=LIBRARY, complete=False):
    after = snapshot(root, complete)
    changes = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    require(not changes, f"archivos alterados durante las pruebas {changes}")


def read(file):
    return tomllib.loads(file.read_text())


def preflight(root=LIBRARY):
    """Comprobar todos los bloqueos antes de cualquier orden que pueda regenerarlos."""
    before = snapshot(root)
    pkg = read(root / "nexo.toml")
    require(pkg["package"] == {"name":"nexomath", "version":"0.1.0", "root":"nexomath.n"}
            and not pkg.get("dependencies"), "manifiesto de biblioteca")
    checksums = set()
    for folder, (project, alias, path) in CONSUMERS.items():
        manifest = read(root / folder / "nexo.toml")
        dep = {"version": "0.1.0", "path": path}
        require(manifest["package"] == {"name":project, "version":"0.1.0", "root":"main.n"}
                and manifest["dependencies"] == {alias:dep}, f"manifiesto de {folder}")
        packages = read(root / folder / "nexo.lock")["package"]
        expected = dict(name="nexomath", **dep)
        require(len(packages) == 1 and all(packages[0][k] == v for k, v in expected.items()),
                f"bloqueo de {folder}")
        checksums.add(packages[0]["checksum"])
        subprocess.run(["nexo", "lock", folder, "--check"], cwd=root, check=True)
    require(len(checksums) == 1, "huellas diferentes entre proyectos")
    subprocess.run(["nexo", "lock", "--check"], cwd=root, check=True)
    unchanged(before, root)
    return before
