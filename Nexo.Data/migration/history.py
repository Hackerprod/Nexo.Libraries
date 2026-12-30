"""Prueba positiva y rechazos sobre una exportación íntegra de 0.1.0."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from common import (BASE, HISTORY, PY, RESULTS, ROOT, TREE, WORK, files, git, inventory,
                    read, require, save, scrub, setup, tree, utc)

CHANGES = [
    ("resources", ("fields",), []),
    ("resources", ("control_kib",), [200000, 200000]),
    ("resources", ("unit", "rss_kib"), 0),
    ("dialect", ("compiled", "count"), 0),
    ("csv-6400", ("environment", "code"), {}),
    ("csv-6400", ("series", 0, "samples", 0, "output", "bytes"), 3),
    ("csv-6400", ("series", 0, "before", "rss_kib"), 25000),
    ("csv-6400", ("environment", "code", "bench/requirements.txt"), "omit"),
    ("mixed-6400", (), "duplicate"),
    ("parallel-errors", ("4", "missing_race"), 19),
    ("parallel-errors", (), "omit"),
    ("reserve", ("256", "with"), []),
    ("reserve", ("1", "median_ns", "without"), 1),
]


def extract(revision, folder):
    code = inventory(revision)
    dest = folder / "Nexo.Data"
    dest.mkdir(exist_ok=False, parents=True)
    archive = git("archive", revision, "--", "Nexo.Data", cwd=ROOT.parent)
    subprocess.run(["tar", "-x", "-C", folder], input=archive, check=True)
    require(files(dest, code) == code, "Extracción incompleta")
    return dest


def main():
    setup()
    require(tree(BASE) == TREE, BASE)
    with TemporaryDirectory(dir=WORK) as folder:
        workspace = Path(folder)
        old = extract(BASE, workspace)
        history = old / "bench/results"
        checks = []
        report = dict(start=utc(), package=BASE, tree=TREE, files=files(history, [p.name for p in history.iterdir()]),
                      checks=checks)
        require(files(HISTORY, report["files"]) == report["files"], "Cambio de históricos")
        env = dict(os.environ, GIT_DIR=git("rev-parse", "--absolute-git-dir").decode().strip(),
                   GIT_WORK_TREE=folder, NEXO_DATA_WORK=str(workspace / "jobs"))
        env.pop("NEXO_DATA_RESULTS", None)

        def run(*args, expected=0):
            proc = subprocess.run([PY, "-B", *args], env=env, capture_output=True, cwd=old, text=True)
            def clean(text):
                return scrub(text.replace(folder, "$HIST"))
            record = dict(cmd=["python3", "-B", *(clean(str(p)) for p in args)], status=proc.returncode,
                          stdout=clean(proc.stdout), stderr=clean(proc.stderr))
            require(proc.returncode == expected, record)
            if expected:
                require(any(x + ":" in proc.stderr for x in ("ValueError", "FileNotFoundError")), record)
            checks.append(record)

        verify = "bench/verify_results.py"
        run(verify, "--pilot")
        run(verify)
        run("tests/verification.py")
        run("tests/profile_csv.py", "--check")
        run("tests/profile_mixed.py", "--check")
        run(verify, "--write")
        require(files(history, report["files"]) == report["files"], "Resumen alterado")
        for i, (name, keys, new) in enumerate(CHANGES):
            altered = workspace / f"negative-{i}"
            shutil.copytree(history, altered)
            source = altered / (name + ".json")
            if not keys:
                if new == "omit":
                    source.unlink()
                else:
                    source.write_bytes(b'{"complete":true,' + source.read_bytes().lstrip()[1:])
            else:
                node = original = read(source)
                for key in keys[:-1]:
                    node = node[key]
                if new == "omit":
                    del node[keys[-1]]
                else:
                    node[keys[-1]] = new
                save(source, original)
            run(verify, "--pilot", "--folder", altered, expected=1)
            checks[-1]["mutation"] = [name, keys, new]
        report["end"] = utc()
        save(RESULTS / "history.json", report)
        print("Histórico intacto. Se rechazaron 48 + 13 alteraciones.")


if __name__ == "__main__":
    main()
