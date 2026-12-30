"""Vincula la elección nueva con el fallo inalterado del primer candidato."""
from fractions import Fraction
from statistics import median

from common import SEED, digest, git, read, require, same_record
from repair_schedule import PHASE
from repair_slices import HIST, PRIOR
import verify


def adverse():
    """Recalcula por separado el control de M y el efecto de C1 a partir de los pares rechazados."""
    base=HIST/PHASE
    names={"M":f"{SEED}-tty-1-integrated.1.json","C1":f"{SEED}-C1-1-data.1.json"}
    summary=read(base/"summary.json")
    records={}
    for name,file in names.items():
        path=base/"matrix"/file
        blob=git("show",f"{PRIOR}:Nexo.Data/migration/evidence/implementation/matrix/{file}")
        require(path.read_bytes()==blob,"Evidencia anterior cambiada")
        row=read(path)
        require(row["state"]=="valid","Se sustituyó un intento válido")
        samples=row["samples"]
        cell=tuple(row[k] for k in ("rows","case","workers","engine"))
        left=summary["cells"][file.removesuffix(".1.json")]
        same_record(verify.summarize_cell(cell,row),left,"Desenlace de la implementación anterior")
        def values(side,field):
            entries=[s for s in samples if s["turn"] and s["side"]==side]
            require([s["turn"] for s in entries]==list(range(1,7)),"Pares incompletos")
            return [s[field] for s in entries]
        if name=="M":
            b,o=(values(side,"answers_ns") for side in "BO")
            numerator=sum(sorted(b)[2:4])
            denominator=sum(sorted(o)[2:4])
            ratio=Fraction(numerator,denominator)
            alternative=median(Fraction(y,x) for x,y in zip(o,b,strict=True))
            require((numerator,denominator)==(609023901+624168808,532610619+576267750)
                    and alternative<Fraction(11,10)<ratio,"Fallo anterior oculto o denominador cambiado")
            decision=summary["decisions"]["goals"]["M-1-B-answers_s"]
            require(not decision["met"] and decision["limit"]==1.1 and
                    abs(decision["ratio"]-float(ratio))<1e-14,"La meta anterior debe seguir incumplida")
            records[name]=dict(bytes=digest(blob),median_sum=[numerator,denominator],
                               ratio=float(ratio),median_of_ratios=float(alternative),met=False)
        else:
            a,b=(values(side,"ns") for side in "AB")
            ratio=median(Fraction(y,x) for x,y in zip(a,b,strict=True))
            require(round(float(ratio),3)==1.361 and all(y>x for x,y in zip(a,b,strict=True)),
                    "Pérdida previa de C1")
            records[name]=dict(bytes=digest(blob),median_of_ratios=float(ratio))
    return records
