"""Comprueba los códigos y la prioridad en la transición entre plan estrecho y ancho."""
import subprocess

from build import MANIFEST
from common import (DEST, HERE, compiler, digest, fingerprint, read, require, save, scrub, setup, utc)
from study_build import JOBS, OUT


def orders():
    return [["nexo","lock"],["nexo","check"],["nexo","run","--no-hot"],
            ["nexo","build","--no-hot","-o","guard"],["./guard","wide"]]


def main():
    setup()
    env, identity = compiler(DEST)
    template = (HERE/"guard.n.in").read_bytes()
    for name in ("base","lookup"):
        target = OUT / (name+"-guard.json")
        if target.exists():
            continue
        checks = read(OUT/"checks"/(name+".json"))
        require(checks["compiler"]==identity,name)
        folder = JOBS / name / "guard"
        folder.mkdir(exist_ok=True)
        (folder/"main.n").write_bytes(template)
        (folder/"nexo.toml").write_text(MANIFEST)
        history = []
        report = dict(start=utc(), label=name, compiler=identity, source=digest(template), commands=history)
        for cmd in orders():
            run = subprocess.run(cmd,cwd=folder,env=env,timeout=150,capture_output=True)
            require(run.returncode==0 and not run.stderr,(cmd,run.stdout,run.stderr))
            if cmd[1]=="run":
                require(run.stdout==b"OK\n",run.stdout)
            if cmd[0]=="./guard":
                require(run.stdout==b"1024\nOK\n",run.stdout)
            history.append(dict(cmd=cmd,status=run.returncode,stdout=scrub(run.stdout.decode())))
        report.update(executable=fingerprint([folder/"guard"]),end=utc())
        save(target,report)


if __name__=="__main__":
    main()
