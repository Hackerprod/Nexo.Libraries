"""Orden alternado y reconstrucción de las observaciones pareadas."""
from __future__ import annotations

from math import sqrt
from statistics import median


def ordenes(bloques: int = 15):
    """Cada bloque contiene dos pares en órdenes complementarios."""
    if bloques < 1:
        raise ValueError("at least one block is required")
    for block in range(bloques):
        yield tuple("XYYX" if block % 2 == 0 else "YXXY")


def percentil(values, p: float = 0.90):
    series = sorted(values)
    if not series or not 0 <= p <= 1:
        raise ValueError("invalid percentile input")
    position = (len(series) - 1) * p
    i = int(position)
    return series[i] + (series[min(i + 1, len(series) - 1)] - series[i]) * (position - i)


def resumir(filas: list[dict], repeticiones: int, bloques: int = 15) -> dict:
    """Recalcula medianas y diferencias sin filtrar muestras lentas."""
    if len(filas) != 4 * bloques:
        raise ValueError("incomplete paired block")
    if repeticiones < 1 or repeticiones % 2:
        raise ValueError("repetitions must be a positive even number")
    times = {side: [] for side in "XY"}
    rss = {side: [] for side in "XY"}
    block_ratios, block_rss_delta = [], []
    for block in range(bloques):
        rows = filas[4 * block:4 * block + 4]
        expected = "XYYX" if block % 2 == 0 else "YXXY"
        if "".join(row["lado"] for row in rows) != expected:
            raise ValueError(f"unexpected pair order in block {block + 1}")
        pairs, deltas = [], []
        for row in rows:
            if row["estado"] != 0 or row["ns"] <= 0 or row["rss"] <= 0:
                raise ValueError(f"invalid sample in block {block + 1}")
            if row["repeticiones"] != repeticiones:
                raise ValueError("repetition count changed within series")
            times[row["lado"]].append(row["ns"])
            rss[row["lado"]].append(row["rss"])
        for first, second in ((rows[0], rows[1]), (rows[2], rows[3])):
            x, y = (first, second) if first["lado"] == "X" else (second, first)
            pairs.append(y["ns"] / x["ns"])
            deltas.append(y["rss"] - x["rss"])
        block_ratios.append(sqrt(pairs[0] * pairs[1]))
        block_rss_delta.append(median(deltas))
    medians = {}
    for side in "XY":
        center = median(times[side])
        medians[side] = {
            "mediana_ns": center,
            "MAD_ns": median(abs(t - center) for t in times[side]),
            "MAD_rel": median(abs(t - center) for t in times[side]) / center,
            "p90_ns": percentil(times[side]),
            "RSS_KiB_max": max(rss[side]),
        }
    return {
        "repeticiones": repeticiones,
        "bloques": bloques,
        "programas": medians,
        "razon_mediana_Y_X": medians["Y"]["mediana_ns"] / medians["X"]["mediana_ns"],
        "razon_bloques_Y_X": block_ratios,
        "mediana_razon_bloques": median(block_ratios),
        "delta_RSS_KiB_por_bloque": block_rss_delta,
        "mediana_delta_RSS_KiB": median(block_rss_delta),
    }
