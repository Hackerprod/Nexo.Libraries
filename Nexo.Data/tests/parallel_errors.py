"""Regresión C2 de errores en orden de archivo, con fallos concurrentes y de E/S."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("NEXO_DATA_WORK", ROOT / "bench" / ".work")).resolve() / "errors"
HEADER = b"id,account,ts,region,product,amount,status,channel,merchant,note\n"
ROW = b"1,1,0,0,1,1,1,pos,x,y\n"


def run(binary, directory, threads, status, message, trace=None):
    target = directory / "out"
    command = [binary, "C2", directory, target, str(threads)]
    capture = WORK / "trace.log"
    if trace:
        path, action = trace
        command = ["strace", "-f", "-yy", "-e", "trace=openat,read,close", "-e", "inject=read:"+action,
                   "-P", path, "-o", capture, *command]
    proc = subprocess.run(command, capture_output=True, timeout=10)
    if (proc.returncode, proc.stderr, proc.stdout) != (status, f"error: {message}\n".encode(), b""):
        raise AssertionError((threads, message, proc.returncode, proc.stderr, proc.stdout))
    if target.exists():
        raise AssertionError("Se produjo una salida parcial")
    if trace:
        log = capture.read_text()
        reads = [line for line in log.splitlines() if " read(" in line]
        if log.count(" close(") != 1 or not reads or "= 65536" not in reads[0]:
            raise AssertionError(log)
        return reads


def problem(path, code, offset=65, line=2, column=1, name="id"):
    return (f"{path} Error(Code: Code.{code}, Detail: Registro CSV inválido., Offset: Some({offset}), "
            f"Line: Some({line}), Record: Some({line}), Column: Some({column}), Name: Some({name}), Limit: None)")


def exercise(binary, directory, threads):
    paths = [directory / f"shard{i:03d}.csv" for i in range(64)]
    for path in paths:
        path.write_bytes(HEADER)
    first, second = paths[1:3]
    second.write_bytes(b"bad\n")
    first.write_bytes(HEADER + b"x" + ROW)
    first_error = problem(first, "InvalidValue")
    for _ in range(100):
        run(binary, directory, threads, 2, first_error)
    first.unlink()
    missing = f"no existe el archivo o la carpeta: {first} (-9201)"
    for _ in range(20):
        run(binary, directory, threads, 1, missing)

    # Al principio del archivo falla la conversión. El archivo excede 128 KiB,
    # pero el segundo read no debe llegar a ejecutarse.
    first.write_bytes(HEADER + b"x" + ROW*8000)
    trace = (first, "error=EIO:when=2")
    reads = run(binary, directory, threads, 2, first_error, trace)
    if len(reads) != 1:
        raise AssertionError(reads)

    # El mismo fallo de E/S sí ocurre con un primer fragmento correcto.
    first.write_bytes(HEADER + ROW*8000)
    reads = run(binary, directory, threads, 1, f"falló la operación de archivo: {first} (-9299)", trace)
    if len(reads) != 2 or "EIO" not in reads[1] or "INJECTED" not in reads[1]:
        raise AssertionError(reads)

    # Un error mucho más tarde que el de la tarea siguiente, después de entregar
    # un bloque entero. Se comprueba también el orden al avanzar la ventana.
    first.write_bytes(HEADER)
    second.write_bytes(HEADER)
    errors = [7, 62]
    for i in errors:
        lead, later = paths[i:i+2]
        prefix = HEADER + ROW*8192
        lead.write_bytes(prefix + b"bad" + ROW)
        later.unlink()
        run(binary, directory, threads, 2, problem(lead, "InvalidValue", len(prefix), 8194))
        lead.write_bytes(prefix + ROW[:-2] + b'"unfinished')
        run(binary, directory, threads, 2,
            problem(lead, "UnclosedQuote", lead.stat().st_size, 8194, 10, "note"))
        lead.unlink()
        run(binary, directory, threads, 1, f"no existe el archivo o la carpeta: {lead} (-9201)")
        lead.write_bytes(HEADER)
        later.write_bytes(HEADER)
    return dict(data_race=100, missing_race=20, stop_after_first_read=1,
                io_after_prefix=1, late_data=2, late_eof=2, both_missing=2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    binary = args.binary or WORK / "c2"
    if not args.binary:
        subprocess.run(["nexo", "build", "--no-hot", "bench", "-o", binary], cwd=ROOT, check=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        result = {n: exercise(binary, Path(tmp), n) for n in (1, 4)}
    (WORK / "summary.json").write_text(json.dumps(result, indent=2)+"\n")
    print(result)


if __name__ == "__main__":
    main()
