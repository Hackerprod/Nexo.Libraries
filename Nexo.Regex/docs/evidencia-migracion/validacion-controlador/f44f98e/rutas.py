"""Diagnóstico de #64 separado de los binarios que se van a medir."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from funcional import EXPECTED
from piloto import C, digest, load
from primitivas import controls, sections


def main(work):
    if not __debug__:
        raise RuntimeError("Activar aserciones")
    new = work/"new"
    compiler = Path((new/"local.txt").read_text().splitlines()[0])
    assert digest(compiler)==EXPECTED["new"][1]
    initial = new/"index.n"
    assert digest(initial)==load(C/"new/instrument-nexo.json")["index_source"]
    original = digest(new/"bin/index")
    outputs = []
    with tempfile.TemporaryDirectory() as tmp:
        for location in ("a","directorio-distinto"):
            base = Path(tmp).resolve()/location
            base.mkdir()
            copy = base/"index.n"
            copy.write_bytes(initial.read_bytes())
            binary = base/"index"
            env = os.environ.copy()
            for key in ("NEXO_CACHE","TMPDIR","CARGO_TARGET_DIR","XDG_CACHE_HOME"):
                (base/key).mkdir()
                env[key] = str(base/key)
            cmd = [compiler,"build","--no-hot","--map-path",str(base)+"=verificacion",copy,"-o",binary]
            subprocess.run(cmd,cwd=new/"Nexo.Regex",env=env,capture_output=True,check=True,timeout=150)
            raw = binary.read_bytes()
            assert str(base).encode() not in raw and b"verificacion/index.n" in raw
            outputs.append(binary)
        a,b = outputs
        assert a.read_bytes()==b.read_bytes()
        checked = controls(work,outputs)
        assert original == digest(new/"bin/index")
        part = sections(a)[".text"]
        print(json.dumps(dict(mapped_sha256=[digest(a),digest(b)],source=digest(initial),
                              code_sha256=sha256(a.read_bytes()[part]).hexdigest(),
                              campaign_unmodified=original,controls=2*len(checked)),indent=2,sort_keys=True))


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
