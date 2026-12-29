"""Copia los consumidores del banco, añade las barreras y usa su compilación original."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
ROOT = BENCH.parent
sys.path.insert(0, str(BENCH))
import build

BASELINE = BENCH / "results/completo/environment.json"
CORRECTION = BENCH / "results/correction/correction.csv"
REVISION = "4badaa41d921902731fe644de9a8f8d27aefe680"
FIXED = {
    BASELINE: "722297535549f9403aeabb3aef5717de72b5c5a939d927521833aef215870055",
    CORRECTION: "3079b18dc16b334c9e2e109c1e6c53811a6cd240e0ba1e7eff45b030b6890ff2",
    ROOT / "docs/propuesta-medicion.md": "5e7033d1abfec8dac679928b28b4df87aedb6bd454628f28568eb29d8a3d7154",
    BENCH / "build.py": "d0895188c544716b429bfbaec53778f512dbe871463facaa17ef2c6c2e2dc7ef",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def baseline():
    require(__debug__ and sys.version_info[:3] == (3, 12, 14), "Usa Python 3.12.14 sin -O.")
    for path, expected in FIXED.items():
        require(build.digest(path) == expected, f"Cambió {path}")
    original = json.loads(BASELINE.read_text())
    require(build.sources() == original["build"]["sources"], "Cambió el banco original")
    return original


# Cada ancla identifica una línea única en el punto de entrada. Se conservan
# las funciones de trabajo, los relojes internos y los cotejos finales.
NEXO = '''use std.console;
use std.test;

fn Barrier(mode: view String, mark: view String) {
    if mode != "prueba" {
        test.Value(console.Println(mark));
        AssertEq(test.Value(console.ReadLine()), Some("GO"));
    }
}

'''
RUST = r'''    fn barrier(mark: char) {
        use std::io::{self, Write};
        println!("{mark}");
        io::stdout().flush().unwrap();
        let mut ack = String::new();
        io::stdin().read_line(&mut ack).unwrap();
        assert_eq!(ack, "GO\n");
    }
'''
GO = r'''	barrier := func(mark string) {
		fmt.Println(mark)
		var ack [3]byte
		if _, err := io.ReadFull(os.Stdin, ack[:]); err != nil || string(ack[:]) != "GO\n" {
			panic("acuse")
		}
	}
'''


def insert(text, anchor, extra):
    require(text.count(anchor) == 1, f"Ancla ambigua o ausente: {anchor}")
    return text.replace(anchor, extra + anchor)


def entries():
    data = {}
    name = "bench/nexo/main.n"
    src = insert((ROOT / name).read_text(), "fn One<", NEXO)
    for anchor, marks in [
        ("    var src: Bytes", "AB"), ("    let warm =", "P"),
        ("    AssertEq(warm.Sum", "W"), ("    let out = work.Run", "ES"),
        ("    let elapsed = out.Elapsed", "F"),
    ]:
        src = insert(src, anchor, "".join(f'    Barrier(mode, "{m}");\n' for m in marks))
    data[name] = src.encode()

    name = "bench/rust/src/main.rs"
    src = insert((ROOT / name).read_text(), "    let pages =", RUST)
    for anchor, marks in [
        ("    let pages =", "AB"), ("    let (elapsed, total) = if", "P"),
        ("        assert_eq!(warm", "W"), ("        dispatch(j, &mut src, &mut dst, n)", "ES"),
        ("    assert_eq!(total,", "F"),
    ]:
        indent = anchor[:len(anchor) - len(anchor.lstrip())]
        src = insert(src, anchor, "".join(f"{indent}barrier('{m}');\n" for m in marks))
    data[name] = src.encode()

    name = "bench/go/main.go"
    src = insert((ROOT / name).read_text(), '\t"os"', '\t"io"\n')
    src = insert(src, "\tpages :=", GO)
    for anchor, marks in [
        ("\tpages :=", "AB"), ("\telapsed := time.Since", "P"),
        ("\t\tif total != expected", "W"), ("\t\tsrc, dst, elapsed, total =", "ES"),
        ("\t\tif total != int64", "F"),
    ]:
        indent = anchor[:len(anchor) - len(anchor.lstrip())]
        src = insert(src, anchor, "".join(f'{indent}barrier("{m}")\n' for m in marks))
    data[name] = src.encode()
    return data


def sources(original):
    return {**original["build"]["sources"],
            **{k: sha256(v).hexdigest() for k, v in entries().items()}}


def validate(meta, original):
    reference = original["build"]
    require(meta["sources"] == sources(original), "Fuentes instrumentadas distintas")
    require(meta["options"] == reference["options"], "Opciones de compilación distintas")
    require(meta["versions"] == reference["versions"], "Versiones de herramientas distintas")
    require(meta["revision"] == REVISION, "Revisión de Nexo distinta")
    require(meta["offline"] is True, "Cargo sin --offline")
    require(set(meta["executables"]) == set(reference["executables"]), "Faltan ejecutables")
    for value in [*meta["executables"].values(), meta["nexo_sha256"], meta["c_sha256"]]:
        require(len(value) == 64 and bytes.fromhex(value).hex() == value, "Huella inválida")


def check(folder):
    original = baseline()
    meta = json.loads((folder / "build.json").read_text())
    validate(meta, original)
    require(build.binaries(folder) == meta["executables"], "Ejecutables distintos")
    require(build.digest(folder / "nexo.c") == meta["c_sha256"], "Cambió el C emitido")
    return meta


def prepare(folder, compiler):
    original = baseline()
    revision = build.run("git", "-C", compiler, "rev-parse", "HEAD")
    require(revision == REVISION, "Se requiere el repositorio Nexo en " + REVISION)
    compiler_hash = build.digest(Path(shutil.which("nexo")))
    folder.mkdir(parents=True)
    temp = folder / "source"
    for name in [*original["build"]["sources"], "bench/build.py"]:
        path = temp / name
        path.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / name, path)
    for name, data in entries().items():
        (temp / name).write_bytes(data)
    subprocess.run([sys.executable, "-B", temp / "bench/build.py", folder, "--offline"], check=True)
    path = folder / "build.json"
    meta = json.loads(path.read_text())
    meta.update(revision=revision, offline=True, nexo_sha256=compiler_hash,
                c_sha256=build.digest(folder / "nexo.c"))
    path.write_text(json.dumps(meta, indent=2) + "\n")
    check(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bin", type=Path)
    parser.add_argument("nexo", type=Path, help="Repositorio de Nexo usado al compilar nexo")
    args = parser.parse_args()
    prepare(args.bin.resolve(), args.nexo.resolve())
