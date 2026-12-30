"""Contrastar la detección de dependencia de D con cálculos independientes."""
from collections import Counter, defaultdict
from fractions import Fraction as F
import json
from math import log
from pathlib import Path
from random import Random
from statistics import median
import sys
import numpy as np

from piloto import MODEL, lengths, rank, confidence
sys.path.insert(0,str(Path("bench/migration").resolve()))
import block_review
import block_stats
import tables

SAMPLES, BLOCK, BASE = 16384, 512, 1000000
SEED = 20261231
SIDES = ["old","new"]


def series(values, first):
    rows = []
    for i, x in enumerate(values):
        v = dict(old=F(BASE),new=F(x))
        rows.append({side:v[side] for side in (SIDES[::-1] if (i+first)%2 else SIDES)})
    return rows


def coefficients(x, lengths):
    """Cálculo directo por series completas para los cuatro retardos y las medianas."""
    def lag(data, k):
        centered = data-data.mean(axis=1)[:,None]
        return (centered[:,k:]*centered[:,:-k]).sum(axis=1) / (centered*centered).sum(axis=1)
    position, centers = 0,[]
    for w in lengths:
        centers.append(np.median(x[:,position:position+w],axis=1))
        position += w
    return np.array([lag(x,k) for k in range(1,5)] + [lag(np.stack(centers,axis=1),1)])


def models(values, first, sizes):
    n = len(values)
    offsets = defaultdict(list)
    index = 0
    for w in sizes:
        offsets[w,(first+index)%2].append(index)
        index += w
    logs = np.array([log(x/BASE) for x in values])
    for begin in (0,1):
        logs[begin::2] -= median(logs[begin::2])
    actual = coefficients(logs[None,:],sizes)[:,0]
    threshold = abs(actual).max()
    hits = 0
    permute = np.random.default_rng(SEED)
    boot = np.random.default_rng(SEED)
    x = np.array(values,dtype=np.int64)
    midpoint = n//2
    center = int(sorted(values)[midpoint-1])*int(sorted(values)[midpoint])
    critical = n-rank(n)+1
    mc = Counter()
    medians = []
    for _ in range(SAMPLES//BLOCK):
        residuals = np.empty((BLOCK,n))
        times = np.empty((BLOCK,n),dtype=np.int64)
        for (w,turn),group in sorted(offsets.items()):
            positions = np.array(group,dtype=np.int32)
            m = len(group)
            take = boot.integers(m,size=(BLOCK,m),dtype=np.int32)
            for j in range(w):
                # El mismo bloque entero para la mediana. Sorteo independiente
                # por puesto para la permutación de residuos.
                times[:,positions+j] = x[positions[take]+j]
                shift = permute.permuted(np.repeat((positions+j)[None,:],BLOCK,axis=0),axis=1)
                residuals[:,positions+j] = logs[shift]
        hits += int((abs(coefficients(residuals,sizes)).max(axis=0) >= threshold).sum())
        sorted_x = np.sort(times,axis=1)
        medians.extend((sorted_x[:,midpoint-1] + sorted_x[:,midpoint]).tolist())
        for name,factor in MODEL.items():
            d = times**2*(factor.numerator**2) - center*(factor.denominator**2)
            if factor < 1:
                d = -d
            win = (d>0).sum(axis=1) >= critical
            if name=="null":
                win |= (d<0).sum(axis=1) >= critical
            mc[name] += int(win.sum())
    ordered = sorted(medians)
    bounds = [F(ordered[i],2*BASE) for i in (409,15974)]
    return actual,hits,mc,bounds


def check(values, first, capacity):
    n = len(values)
    partitions = lengths(n,capacity)
    data = series(values,first)
    spec = dict(group="nexo",case="simulado",n=n,sides=SIDES)
    original = tables.comparison(spec,"time",data,*SIDES,False)
    item = dict(index=first,kind="time",capacity=capacity,sizes=partitions,spec=spec)
    observed = block_stats.diagnostics(data,item,original,True)
    expected,hits,mc,bounds = models(values,first,partitions)
    detail = observed["lags"]
    assert np.allclose(detail["terms"],expected,rtol=0,atol=1e-12)
    assert detail["hits"] == hits
    assert detail["alert"] == ((hits+1)/16385 <= .05)
    boot = observed["bootstrap"]
    assert [F(boot[k]) for k in ("lo","hi")] == bounds
    for label,signal in boot["models"].items():
        assert signal["hits"] == mc[label]
        _,_,lo,hi = confidence(mc[label])
        assert signal["alert"] == (lo>.05 if label=="null" else hi<.80)
    groups = defaultdict(list)
    p = 0
    for w in partitions:
        for j in range(w):
            if w == capacity and capacity>1:
                groups[("AB" if (p+j+first)%2==0 else "BA",j)].append(F(values[p+j],BASE))
        p += w
    loc = observed["position"]
    for c in loc.get("cells",[]):
        samples = groups[c["order"],c["position"]]
        assert c["n"] == len(samples)
        assert F(c["ratio"]) == median(samples)
        assert F(c["times"]["old"]) == BASE and F(c["times"]["new"]) == BASE*median(samples)
    return dict(n=n,start=first,capacity=capacity,hits=hits,lag=detail["alert"],
                interval=[str(b) for b in bounds],models=mc,position=loc["alert"])


def decisions():
    spec = dict(group="nexo", case="umbral", n=40, sides=SIDES)
    item = dict(kind="time", index=0, spec=spec, sizes=lengths(40,4), capacity=4)
    scenarios = []
    for boundary in (F(1),F(21,20)):
        for step in (-1,0,1):
            x = boundary + F(step,10**22)
            row = tables.comparison(spec,"time",series([x*BASE]*40,0),*SIDES,False)
            r = block_review.decision(item,dict(row,planned=40,unresolved=""),row,dict(post_doubt=""),None)
            assert r["excludes_threshold"] == (x<F(21,20) and x <= 1)
            assert ("threshold" in r["pending"]) == (x>=F(21,20))
            if x == 1:
                assert row["ties"]==40 and row["n_sign"]==0 and row["sign_p"]==1
                d = block_stats.diagnostics(series([BASE]*40,0),item,row,False)
                assert d["lags"]["insufficient"] and d["lags"]["terms"] == [None]*5
                assert "incomplete" in block_stats.signals(dict(post_doubt=""),d)
            for other in (boundary-F(1,10**22),boundary,boundary+F(1,10**22)):
                assert block_stats.interval_disagrees((x,x),(other,other)) == (x!=other)
            scenarios.append(dict(limit=str(boundary),step=step,decision=r["pending"]))
    for step in (-1,0,1):
        x = F(21,20)+F(step,10**22)
        slopes = [x if i == 0 else 1 for w in item["sizes"] for i in range(w)]
        assert block_stats.positions(series([value*BASE for value in slopes],0),item["sizes"],4,SIDES)["alert"] == (step>=0)
        mix = tables.comparison(spec,"time",series([BASE,BASE*x]*20,0),*SIDES,False)
        assert ("order" in mix["reasons"]) == (step>=0)
    return scenarios


def main():
    if not __debug__:
        raise RuntimeError("Activar aserciones")
    rng = Random(120692)
    examples = []
    for first in (0,1):
        for cap in (1,2,4):
            n = 44 if cap==4 else 42
            ordinary = [rng.randint(972000,1028000) for _ in range(n)]
            dependent = [v+(100000 if i//9%2 else -100000) for i,v in enumerate(ordinary)]
            for seq in (ordinary,dependent):
                examples.append(check(seq,first,cap))
    assert all(e["lag"] for e in examples[1::2])
    assert any(not e["lag"] for e in examples[0::2])
    print(json.dumps(dict(controls=examples,decisions=decisions(),replicas=SAMPLES,seed=SEED),indent=2))


if __name__ == "__main__":
    main()
