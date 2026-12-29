"""El consumidor compilado debe conservar resultados y códigos de E/S."""
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("NEXO_DATA_WORK", ROOT / "bench" / ".work")).resolve() / "sources"
WORK.mkdir(parents=True, exist_ok=True)
binary = WORK / "consumer"
source = WORK / "sales.csv"
rows = ('product,amount,state,note\r\ncafé,100,paid,"fila\nsegunda ""línea"""\n'
        'agua,900,void,x\nagua,120,paid,y\ncafé,50,paid,z').encode()
expected = ('product,count,valid_count,sum,min,max\ncafé,2,2,150,50,100\n'
            'agua,1,1,120,120,120\n').encode()
subprocess.run(["nexo", "build", "--no-hot", "examples/consumer", "-o", binary], cwd=ROOT, check=True)
source.write_bytes(rows)
assert subprocess.check_output([binary]) == expected
assert subprocess.check_output([binary, source]) == expected
assert subprocess.check_output([binary, "-"], input=rows) == expected
# Una segunda lectura positiva y corta. El salto en la nota sigue dentro de comillas.
prefix = b"product,amount,state,note\r\n"
large = prefix + b'water,900,void,"' + b"x" * (65536-len(prefix)-16) + b'\n"\n' + rows[len(prefix):]
assert len(large) > 65536
source.write_bytes(large)
assert subprocess.check_output([binary, source]) == expected
assert subprocess.check_output([binary, "-"], input=large) == expected
source.unlink()
error = subprocess.run([binary, source], capture_output=True)
assert error.returncode != 0 and b"-9201" in error.stderr and not error.stdout, error
error = subprocess.run([binary, "-"], input=rows + b'"', capture_output=True)
assert error.returncode == 2 and b"UnexpectedQuote" in error.stderr and not error.stdout, error
subprocess.run(["nexo", "test", "examples/consumer"], cwd=ROOT, check=True)
print("Memoria, archivo, tubería, lectura corta, EOF, errores de apertura, lectura y sintaxis verificados.")
