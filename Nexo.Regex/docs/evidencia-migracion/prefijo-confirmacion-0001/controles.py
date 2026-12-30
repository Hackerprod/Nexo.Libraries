"""Contraste de la primera serie con Replay y negativos en copias desechables."""
from fractions import Fraction as F
import gzip
import json
from pathlib import Path
import shutil
import sys
import tempfile

from verificar import ARCHIVE, ROOT, arena, continuation, load

sys.path.insert(0, str(Path("bench/migration").resolve()))
from block_trace import Replay
from power import stats
from tables import summary


def compare():
    row = json.loads(gzip.decompress((ARCHIVE/"records/0000.json.gz").read_bytes()))
    trace = Replay(row, {}).verify()
    assert len(trace.samples) == len(trace.rss) == 210
    ref = load(ARCHIVE/"resumen.json")
    assert arena(ARCHIVE, None) == ref
    counts = dict(pairs=len(trace.samples), aggregate_fields=0, ratio_groups=0)
    all_series = ref["descriptive"]["total"]
    for values in summary(row, 7152839, 10, trace.samples, trace.times(), trace.rss):
        side = values["side"]
        ns = all_series["ns_per_run"][side]
        rss = all_series["rss_kib"][side]
        assert F(ns["median"]) == F(values["exact_ns"])
        assert float(F(ns["mad"])) == values["mad_ns"]
        assert abs(float(F(ns["mib_s"]))-values["mib_s"]) < 1e-11
        assert abs(float(F(ns["mib_s_13"]))-values["mib_s_13"]) < 1e-11
        assert int(rss["max"]) == values["rss_max_kib"]
        assert F(rss["median"]) == F(values["rss_kib"])
        assert F(rss["mad"]) == F(values["rss_mad_kib"])
        counts["aggregate_fields"] += 7
    for field, samples in (("ns_per_run", trace.times()), ("rss_kib", trace.rss)):
        for label, side in (("total", None), ("AB", "old"), ("BA", "new")):
            ratios = [F(r["new"], r["old"]) for r in samples if side is None or next(iter(r)) == side]
            observed = ref["descriptive"][label][field]["new_over_old"]
            assert tuple(map(str, stats(ratios))) == (observed["median"], observed["mad"])
            counts["ratio_groups"] += 1
    return counts


def negatives(copy):
    errors = []
    def reject(name, check):
        try:
            check()
        except (AssertionError, ValueError, FileNotFoundError):
            errors.append(name)
        else:
            raise AssertionError(name)
    for path in ("ejecucion", "records", "prefixes"):
        shutil.copytree(ARCHIVE/path, copy/path)
    for path in ("attempts.jsonl", "diagnostico-bash.json"):
        shutil.copyfile(ARCHIVE/path, copy/path)
    assert arena(copy, None) == load(ARCHIVE/"resumen.json")
    for name, path in (("lost_series", "records/0000.json.gz"), ("lost_prefix", "prefixes/0001.json"),
                       ("lost_ledger", "attempts.jsonl"), ("lost_exit", "ejecucion/salida.txt")):
        target = copy/path
        saved = target.read_bytes()
        target.unlink()
        reject(name, lambda: arena(copy, None))
        target.write_bytes(saved)
    ledger = copy/"attempts.jsonl"
    original = ledger.read_bytes()
    for name, old, new in (("changed_identity", b'"previous":"9fa3', b'"previous":"0fa3'),
                            ("changed_cursor", b'"cursor":1', b'"cursor":2'),
                            ("changed_stop", b'"stop":420', b'"stop":419')):
        assert old in original
        ledger.write_bytes(original.replace(old, new))
        reject(name, lambda: arena(copy, None))
    ledger.write_bytes(original)
    # Solo la séptima entrada es sintética. La primera ventana conserva todos sus bytes.
    head = load(copy/"prefixes/0001.json")
    start = load(ROOT / "validacion-controlador/f467172/preparacion.json")
    link = dict(action="window-open", identity=start["identity"], seq=6, cursor=1,
                previous=head["previous"])
    def append(link):
        ledger.write_bytes(original + json.dumps(link).encode() + b"\n")
    append(link)
    continuation(copy, start, head)
    for key, value in (("action", "series-open"), ("identity", "changed"), ("seq", 7),
                       ("cursor", 0), ("previous", "changed")):
        append(dict(link, **{key: value}))
        reject("next_"+key, lambda: continuation(copy, start, head))
    return errors


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Se requieren aserciones")
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(dict(replay=compare(), rejected=negatives(Path(tmp))), indent=2))
