"""Rutas del paquete y lecturas locales de su historial."""
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
AETHER_REV = "8e40bce9006dee8a6cf98426c47b456ecbc02c25"


def _git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", repo, *args], text=True, stderr=subprocess.PIPE,
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
    ).removesuffix("\n")


def repository_root():
    # Una exportación del paquete puede carecer tanto de Git como de historial.
    if not any((p / ".git").exists() for p in (ROOT, *ROOT.parents)):
        return ROOT
    return Path(_git(ROOT, "rev-parse", "--show-toplevel")).resolve()


def _external(value, name, sibling):
    if value is None:
        value = os.environ.get(name)
    if value is None:
        return (repository_root().parent / sibling).resolve()
    if not value:
        raise SystemExit(f"{name} vacío. Indica la ruta de {sibling}.")
    return Path(value).resolve()


def aether_path(explicit=None, required="native"):
    ref = _external(explicit, "AETHER", "AetherUI")
    if not (ref / required).exists():
        raise SystemExit(f"Falta {ref / required}. Indica la raíz de AetherUI en AETHER.")
    return ref


def verify_aether(ref):
    """El mismo control al entrar y al salir de los dos arneses."""
    if Path(_git(ref, "rev-parse", "--show-toplevel")).resolve() != ref:
        raise SystemExit(f"{ref} no es la raíz del checkout. Revisa AETHER.")
    rev = _git(ref, "rev-parse", "--verify", "HEAD")
    if rev != AETHER_REV:
        raise SystemExit(f"AetherUI en {ref} está en {rev}. Ajusta AETHER a {AETHER_REV}.")
    if _git(ref, "status", "--porcelain=v1", "--untracked-files=all"):
        raise SystemExit(f"Hay cambios en {ref}. Indica un checkout limpio en AETHER.")
    return rev


def tracking_path():
    repo = _external(None, "NEXO_REPO", "Nexo-seguimiento")
    error = f"Revisa NEXO_REPO ({repo}). Usa un clon independiente de Hackerprod/Nexo para seguimiento."
    if not (repo / ".git").exists():
        raise SystemExit(error)
    top = repository_root()
    if repo == top or Path(_git(repo, "rev-parse", "--show-toplevel")).resolve() != repo:
        raise SystemExit(error)
    common = Path(_git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()
    if (common != Path(_git(repo, "rev-parse", "--absolute-git-dir")).resolve()
            or (common / "objects/info/alternates").exists()):
        raise SystemExit(error)
    # Proteger el original del entorno de desarrollo y el de la disposición documentada.
    for original in (Path("/workspace/Nexo"), top.parent / "Nexo"):
        if repo == original.resolve():
            raise SystemExit(error)
        if (original / ".git").exists():
            other = _git(original, "rev-parse", "--path-format=absolute", "--git-common-dir")
            if common == Path(other).resolve():
                raise SystemExit(error)
    origin = _git(repo, "remote", "get-url", "--all", "origin")
    if not re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                        r"Hackerprod/Nexo(?:\.git)?/?", origin, re.I):
        raise SystemExit(error)
    return repo


class LocalHistory:
    """Solo admite un clon completo. Ninguna consulta puede descargar objetos."""

    def __init__(self, ui, revision, tree):
        self.top = ui
        self.required = f"La base histórica {revision} requiere un clon completo con ese historial."
        try:
            self.read("--version")
        except ValueError as exc:
            raise ValueError(f"{self.required} Se requiere Git compatible con --no-lazy-fetch.") from exc
        self.top = Path(os.fsdecode(self.read("rev-parse", "--show-toplevel")).removesuffix("\n"))
        if self.read("rev-parse", "--is-shallow-repository") != b"false\n":
            raise ValueError(f"{self.required} Repositorio superficial.")
        keys = self.read("config", "--list", "--name-only", "-z").lower().split(b"\0")
        if any(re.fullmatch(rb"extensions\.partialclone|remote\..*\.(promisor|partialclonefilter)", k)
               for k in keys):
            raise ValueError(f"{self.required} Configuración parcial o promisor.")
        self.read("cat-file", "-e", f"{revision}^{{commit}}")
        if self.read("rev-parse", "--verify", f"{revision}^{{tree}}").strip() != tree.encode():
            raise ValueError(f"{self.required} El árbol de origen ha cambiado.")

    def read(self, *args, cwd=None):
        env = {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
               "GIT_ALLOW_PROTOCOL": ""}
        try:
            return subprocess.check_output(
                ["git", "--no-lazy-fetch", "-C", cwd or self.top, *args], env=env,
                stderr=subprocess.PIPE,
            )
        except subprocess.CalledProcessError as exc:
            raise ValueError(f"{self.required} {os.fsdecode(exc.stderr).strip()}") from exc
        except OSError as exc:
            raise ValueError(f"{self.required} {exc}") from exc


if __name__ == "__main__":
    try:
        action = sys.argv[1:]
        if action == ["aether"]:
            print(aether_path())
        elif action == ["tracking"]:
            print(tracking_path())
        elif len(action) == 2 and action[0] == "verify":
            print(verify_aether(Path(action[1])))
        else:
            raise SystemExit("Uso: ui_paths.py aether | tracking | verify RUTA")
    except subprocess.CalledProcessError as exc:
        print(exc.stderr, file=sys.stderr, end="")
        variable = "NEXO_REPO" if action == ["tracking"] else "AETHER"
        print(f"Revisa {variable} y el repositorio en {exc.cmd[2]}.", file=sys.stderr)
        raise SystemExit(exc.returncode) from exc
    except OSError as exc:
        raise SystemExit(str(exc)) from exc
