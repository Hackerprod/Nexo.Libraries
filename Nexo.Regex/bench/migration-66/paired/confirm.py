"""Estratos AB/BA y dimensionamiento reproducible de confirmación independiente."""
from fractions import Fraction
import json, math, random

def med(xs):
    ys=sorted(xs); n=len(ys)
    return ys[n//2] if n%2 else (ys[n//2-1]+ys[n//2])/2

def strata(pairs,kind):
    if kind not in ("time","rss"): raise ValueError("kind")
    buckets={"AB":[],"BA":[]}
    for p in pairs:
        order=p["order"]
        if order not in buckets: raise ValueError("invalid order")
        field="ns" if kind=="time" else "rss_kib"
        a=p["sides"]["A"][field]; b=p["sides"]["B"][field]
        if a<=0 or b<=0: raise ValueError("nonpositive observation")
        buckets[order].append(Fraction(b,a))
    if not buckets["AB"] or not buckets["BA"]: raise ValueError("missing order stratum")
    centers={k:med(v) for k,v in buckets.items()}
    reversal=(centers["AB"]-1)*(centers["BA"]-1)<0
    return {"kind":kind,"n_by_order":{k:len(v) for k,v in buckets.items()},"median_ratio_by_order":{k:str(v) for k,v in centers.items()},"order_disagreement":reversal,"ambiguous":reversal}

def _critical(n,alpha):
    # Smallest count whose one-sided binomial tail is <= alpha.
    for k in range(n+1):
        tail=sum(math.comb(n,j) for j in range(k,n+1))/(2**n)
        if tail<=alpha: return k
    return n+1

def power_size(ratios, effect="gain", seed=20270102, simulations=20000, alpha=0.05, target=0.80, max_n=200):
    if len(ratios)<10 or effect not in ("gain","deterioration") or simulations<1000 or max_n<20: raise ValueError("confirmation inputs")
    logs=[math.log(float(Fraction(x))) for x in ratios]
    center=med(logs); residual=[x-center for x in logs]
    shift=math.log(0.95) if effect=="gain" else math.log(1.05)
    favorable=sum((x+shift)<0 if effect=="gain" else (x+shift)>0 for x in residual)
    probability=favorable/len(residual); rng=random.Random(seed); answer=None
    for n in range(20,max_n+1,2):
        cutoff=_critical(n,alpha)
        mass=(1-probability)**n; cdf=mass; cdf_rows=[cdf]
        for k in range(n):
            mass=mass*(n-k)/(k+1)*probability/(1-probability) if probability<1 else 0.0
            cdf+=mass; cdf_rows.append(cdf)
        wins=0
        for _ in range(simulations):
            u=rng.random(); lo=0; hi=n
            while lo<hi:
                mid=(lo+hi)//2
                if u<=cdf_rows[mid]: hi=mid
                else: lo=mid+1
            if lo>=cutoff: wins+=1
        power=Fraction(wins,simulations)
        if float(power)>=target:
            answer={"n":n,"power":str(power),"target":str(target),"effect":effect,"alpha":str(alpha),"seed":seed,"simulations":simulations,"method":"centered log-ratios; seeded binomial bootstrap of sign count; one-sided exact sign test; ties are non-favorable; even n"}
            break
    if answer is None: answer={"n":None,"power":"<target through max_n","target":str(target),"effect":effect,"alpha":str(alpha),"seed":seed,"simulations":simulations,"max_n":max_n,"method":"centered log-ratios; seeded binomial bootstrap of sign count; one-sided exact sign test; ties are non-favorable; even n"}
    return answer

if __name__=="__main__":
    import sys
    d=json.load(open(sys.argv[1],encoding="utf-8"))
    print(json.dumps({"time":strata(d["pairs"],"time"),"rss":strata(d["pairs"],"rss"),"confirmation":power_size(d["ratios"],d.get("effect","gain"))},ensure_ascii=False,indent=2))
