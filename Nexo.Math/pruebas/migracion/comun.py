"""Identidad de cada revisión y registro de órdenes. Todas las rutas de salida son externas."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import tomllib


AQUI = Path(__file__).resolve().parent
INICIAL = "142e0be56c4ead06e9ec0c28fc455f3c37dfa58b"
ARBOL = "e90cee1804e935b4b62db79ace0d64a5e8b6e1d4"
HISTORICO = "100e8116db4e9efee190b48b4a743cc26a5c68f6"
INVENTARIO = "3c4f4e5897cf8ea80f974df46b8b0192ac7c10a4b191722a53fc1ede9d22258f"
PAQUETE = "sha256:51c2a34a14fdf1a2ab7d5ab6f315a06da846a6b5f6cba676580aa810c348666b"
COMPILADOR = {
    "base": ("b87b8031c08f1e1afec119aa438cf64d5ae7d989",
             "87f8b50026e370da41108a7a4265f82686685b05f261f0960e5e201db4515d68"),
    "intermedio": ("4badaa41d921902731fe644de9a8f8d27aefe680",
                   "42b99e4ad49159a7bf0f28cb6f775b11408a05d7eed3b063744931e225f43ea0"),
    "destino": ("07ac8865adada732f82f264d90a5fce9d33709a0",
                "186798a2e8b45c89a7bc3c95543a90baabedc97f73eb9110e7b0a173dc310d3d"),
}
CLIENTES = ("ejemplos", "pruebas/contratos", "pruebas/corpus", "benchmarks/nexo")
HILOS = {key + "_NUM_THREADS": "1" for key in ("OPENBLAS", "MKL", "OMP", "RAYON", "BLIS")}
GNU = ["gcc", "-std=gnu11", "-w", "-fno-strict-aliasing", "-ffp-contract=off", "-O3", "-DNDEBUG"]
LIBS = ["-pthread", "-lm", "-ldl"]


def exige(ok, detalle):
    if not ok:
        raise RuntimeError(detalle)


def ajustar():
    os.environ.update(HILOS, NEXO_CACHE="no", CARGO_NET_OFFLINE="true", PYTHONDONTWRITEBYTECODE="1")
    for key in ("CFLAGS", "CXXFLAGS", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "MMTEST_FEATURE"):
        os.environ.pop(key, None)


def externo(salida, fuente=None):
    # Se comprueba primero, antes de mkdir, de los bloqueos o de abrir un registro.
    salida = salida.resolve()
    roots = [p for base in [AQUI, Path.cwd()] for p in [base, *base.parents]
             if p.name == "Nexo.Math" and (p / "nexomath.n").is_file()]
    if fuente:
        roots.append(fuente.resolve())
    for root in roots:
        exige(not salida.is_relative_to(root.parent), "el destino debe quedar fuera del repositorio")
    return salida


def interior(root, nombre):
    """Evitar que enlaces en una salida previa apunten a archivos de otra ejecución."""
    exige(not Path(nombre).is_absolute() and ".." not in Path(nombre).parts, nombre)
    destino = root / nombre
    exige(destino.resolve() == destino, "el destino debe quedar fuera del repositorio y sin enlaces")
    return destino


def nuevo(path):
    path.mkdir(parents=True, exist_ok=False)
    return path


def huella(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def leer(path):
    return json.loads(path.read_bytes())


def guardar(path, objeto):
    exige(not path.is_symlink(), "el destino debe quedar fuera del repositorio")
    path.write_text(json.dumps(objeto, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def ahora():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def palabra(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def numero(w):
    return struct.unpack("<d", struct.pack("<Q", int(w)))[0]


def inventario(raiz):
    paths = sorted(raiz.rglob("*"), key=lambda p: p.as_posix().encode())
    exige(not any(path.is_symlink() for path in paths), "enlace en un proyecto")
    return {p.relative_to(raiz).as_posix(): sha(p) for p in paths if p.is_file()}


def total(archivos):
    return huella("".join(f"{h}  ./{nombre}\n" for nombre, h in archivos.items()).encode())


def identidad(rol):
    revision, esperado = COMPILADOR[rol]
    cli = Path(shutil.which("nexo")).resolve()
    ref = Path(os.environ["NEXO_REF"]).resolve()
    exige(sha(cli) == esperado, f"nexo en PATH no corresponde a {rol}")
    git = subprocess.check_output(["git", "-C", ref, "rev-parse", "HEAD"], text=True).strip()
    exige(git == revision, "árbol de Nexo distinto")
    version = subprocess.check_output([cli, "version", "--json"], text=True).strip()
    if rol == "destino":
        exige(json.loads(version) == {"version":"0.9.0", "revision": revision, "dirty": False},
              f"version --json inválida, {version}")
    else:
        exige(version == "nexo 0.9.0", version)
    opciones = ref / "compilador/src/toolchain.rs"
    ruta = opciones.read_text()
    for option in GNU[1:]:
        exige(f'"{option}"' in ruta, "opción GNU ausente " + option)
    return dict(revisión=revision, sha256=esperado, versión=version, opciones=sha(opciones),
                servicio=sha(ref / "compilador/rt/nx_core.h"), std_math=sha(ref / "compilador/std/math.n"))


def comprobar_locks(root, esperado=PAQUETE):
    def toml(file):
        return tomllib.loads(file.read_text())
    exige(toml(root/"nexo.toml") == dict(package=dict(name="nexomath", version="0.1.0",
                                                   root="nexomath.n")), "manifiesto")
    for carpeta, proyecto in zip(CLIENTES, ("ejemplos", "contratos", "oraculo", "medicion"), strict=True):
        primera = carpeta == "ejemplos"
        alias = "nexomath" if primera else "nm"
        dep = dict(version="0.1.0", path=".." if primera else "../..")
        cliente = toml(root / carpeta / "nexo.toml")
        exige(cliente == dict(package=dict(name=proyecto, version="0.1.0", root="main.n"),
                              dependencies={alias: dep}), "manifiesto de " + carpeta)
        lock = toml(root / carpeta / "nexo.lock")
        exacto = dict(format=1, package=[dict(name="nexomath", **dep, checksum=esperado)])
        exige(lock == exacto and type(lock["format"]) is int, "estructura o bloqueo " + carpeta)


def agente():
    return {p.name: sha(p) for p in sorted(AQUI.glob("*")) if p.is_file()
            and p.suffix in (".py", ".txt", ".c")}


class Entorno:
    """Una etapa por proceso. Las órdenes históricas se ejecutan en copias inmutables."""

    def __init__(self, destino, rol, nombre):
        self.destino = destino
        self.rol = rol
        self.raiz = interior(destino, rol)
        self.proyecto = interior(self.raiz, "fuentes/Nexo.Math")
        self.trabajo = interior(self.raiz, "trabajo")
        self.etapa = nuevo(interior(self.raiz, "registros/" + nombre))
        self.log = self.etapa / "órdenes.jsonl"
        self.n = 0
        self.id = identidad(rol)
        os.environ["TMPDIR"] = str(nuevo(self.etapa / "tmp"))
        os.environ["CARGO_TARGET_DIR"] = str(self.etapa / "cargo")
        self.fuentes = inventario(self.proyecto)
        exige(len(self.fuentes) == 253 and total(self.fuentes) == INVENTARIO, "inventario inicial")
        comprobar_locks(self.proyecto)
        guardar(self.etapa / "inicio.json", dict(UTC=ahora(), compilador=self.id,
                fuentes=total(self.fuentes), programa=agente(), hilos=HILOS,
                python=platform.python_version(), afinidad=sorted(os.sched_getaffinity(0))))
        for directorio in (*CLIENTES, "."):
            self.orden("nexo", "lock", directorio, "--check")

    def cerrar(self):
        al_terminar = inventario(self.proyecto)
        exige(al_terminar == self.fuentes, "árbol modificado")
        exige(self.id == identidad(self.rol), "identidad cambió durante la ejecución")
        guardar(self.etapa / "fin.json", dict(UTC=ahora(), fuentes=total(al_terminar),
                órdenes=self.n, sha256=sha(self.log)))

    def limpiar(self, valor):
        return (str(valor).replace(str(self.destino), "$OUT").replace(str(AQUI), "$DRIVER")
                .replace(os.environ["NEXO_REF"], "$NEXO_REF").replace(sys.executable, "$PYTHON"))

    def orden(self, *args, cwd=None, codigo=0, fichero=None):
        cwd = cwd or self.proyecto
        self.n += 1
        stdout = self.etapa / (fichero or f"{self.n:03d}.out")
        stderr = self.etapa / f"{self.n:03d}.err"
        inicio = ahora()
        with stdout.open("xb") as out, stderr.open("xb") as err:
            p = subprocess.run(args, cwd=cwd, stdout=out, stderr=err)
        registro = dict(inicio=inicio, fin=ahora(), cwd=self.limpiar(cwd),
                        argv=[self.limpiar(x) for x in args], estado=p.returncode,
                        stdout=stdout.name, salida=sha(stdout), stderr=stderr.name, error=sha(stderr))
        with self.log.open("a") as f:
            print(json.dumps(registro, ensure_ascii=False), file=f)
        exige(p.returncode == codigo, str(registro) + "\n" + stderr.read_text()[-2000:])
        return stdout


def extraer(destino, rol, repo):
    exige(repo.name == "Nexo.Math" and (repo/"nexomath.n").is_file(), "directorio de paquete")
    revision = HISTORICO if rol == "historico" else INICIAL
    arb = subprocess.check_output(["git", "-C", repo.parent, "rev-parse", revision + ":Nexo.Math"],
                                  text=True).strip()
    if rol != "historico":
        exige(arb == ARBOL, "árbol inicial distinto")
    carpeta = nuevo(interior(destino, rol + "/fuentes"))
    contenido = subprocess.check_output(["git", "-C", repo.parent, "archive", revision, "--", "Nexo.Math"])
    subprocess.run(["tar", "-xf", "-", "-C", carpeta], input=contenido, check=True)
    files = inventario(carpeta / "Nexo.Math")
    if rol != "historico":
        exige(len(files) == 253 and total(files) == INVENTARIO, "inventario inicial distinto")
        comprobar_locks(carpeta / "Nexo.Math")
    guardar(carpeta.parent / "fuentes.json",
            dict(revisión=revision, árbol=arb, sha256=total(files), archivos=files))
