"""Cálculo exacto de señales pareadas; sin importar datos ni herramientas."""
from fractions import Fraction

def median(values):
    xs=sorted(values); n=len(xs)
    if n==0: raise ValueError("empty sample")
    return xs[n//2] if n%2 else (xs[n//2-1]+xs[n//2])/2

def summarize(base,candidate,kind):
    if len(base)!=len(candidate) or len(base)<10 or len(base)%2: raise ValueError("pair count")
    if kind=="time":
        ratios=[Fraction(c,b) for b,c in zip(base,candidate,strict=True)]
    elif kind=="rss":
        ratios=[Fraction(c,b) for b,c in zip(base,candidate,strict=True)]
    else: raise ValueError("kind")
    center=median(ratios); mad=median([abs(x-center) for x in ratios])
    ordered=sorted(ratios); n=len(ordered)
    from math import comb
    edge=0; coverage=Fraction(sum(comb(n,j) for j in range(1,n)),2**n)
    for candidate_edge in range(1,n//2):
        trial=Fraction(sum(comb(n,j) for j in range(candidate_edge+1,n-candidate_edge)),2**n)
        if trial>=Fraction(95,100): edge=candidate_edge; coverage=trial
        else: break
    lo,hi=ordered[edge],ordered[n-edge-1]
    if lo>Fraction(95,100) and hi<Fraction(105,100): decision="equivalent"
    elif center<Fraction(95,100) and hi<Fraction(95,100): decision="gain"
    elif center>Fraction(105,100) and lo>Fraction(105,100): decision="deterioration"
    else: decision="inconclusive"
    return {"n":len(ratios),"ratios":[str(x) for x in ratios],"median":str(center),"mad":str(mad),
            "interval_positions":[edge+1,n-edge],"coverage":str(coverage),"interval":[str(lo),str(hi)],"decision":decision}
