"""Órdenes prospectivas de la corrección. Una sola observación por identidad y vuelta."""
from itertools import chain

from common import SEED, require, same_record
import matrix

PHASE = "implementation"
LABELS = "ALBRTF"
MIXED = ["AL","BR","TF"]
ORIENTATIONS = {"isolated":["LA"], "combined":["RB","FT","TB","FR","FB"], "mixed":["FB"]}
C1 = [(n,"C1",1,"data") for n in (640000,SEED)]
M = [c for c in matrix.cells(PHASE,False) if c[3]=="integrated"]
ALL = list(chain(matrix.cells(PHASE,True),matrix.cells(PHASE,False)))
# En los brutos de la matriz antigua el segundo lado se llama B. Aquí se refiere siempre a F.
WIRE = {"A":"A","B":"F","O":"O"}


def role(group):
    return "F" if "F" in group else group[0]


def representatives(cell, partition):
    """El orden de los grupos y de sus miembros sigue la primera aparición."""
    require(type(partition) is list and all(type(g) is str and g for g in partition),partition)
    require(sorted("".join(partition))==sorted(LABELS), "Identidad duplicada o ausente")
    mapped = {x:g for g in partition for x in g}
    normalized = list(dict.fromkeys("".join(y for y in LABELS if y in mapped[x]) for x in LABELS))
    same_record(partition, normalized, "Orden de las clases")
    if cell[3]=="integrated":
        same_record(partition,MIXED,"Identidades del proceso de M")
    require(len(set(mapped[x] for x in "ABF"))==3, ("No hay A/F y B/F nuevos",matrix.key(cell)))
    if cell in C1:
        require(mapped["A"]=="A" and mapped["L"]=="L",
                "Revisar posible solapamiento de L/A o B/R/T/F con una pareja cerrada")
    return {x:role(mapped[x]) for x in LABELS}


def table(classes):
    require(set(classes)=={matrix.key(c) for c in ALL}, "Clasificación por condición incompleta")
    return {matrix.key(c):representatives(c,classes[matrix.key(c)]) for c in ALL}


def recipe(group, cell, reps, reverse):
    """Las razones se orientan como Y/X. Una identidad no tiene cociente medido."""
    labels = {"isolated":"AL", "combined":"BRTF", "mixed":"BF"}[group]
    samples = list(dict.fromkeys(reps[x] for x in labels))
    require(len(samples)>=2 and all(x in labels for x in samples), "Contraste sin dos identidades")
    arrows, pairs = {}, {}
    for edge in ORIENTATIONS[group]:
        mapped = "".join(reps[x] for x in edge)
        if mapped[0]==mapped[1]:
            arrows[edge] = dict(identity=mapped[0])
        else:
            pair = tuple(sorted(mapped))
            previous = pairs.setdefault(pair,mapped)
            arrows[edge] = dict(pair=previous,inverse=previous!=mapped)
    order = [samples if bool(i%2)!=reverse else samples[::-1] for i in range(7)]
    return dict(group=group,cell=list(cell),requested=labels,representatives=samples,edges=arrows,
                pairs=list(pairs.values()),order=order)


def orders(classes, reverse):
    mapped = table(classes)
    diagnostics = {}
    for group, cells in (("isolated",C1), ("combined",C1), ("mixed",M)):
        for cell in cells:
            name=matrix.key(cell)
            diagnostics[group+"-"+name]=recipe(group,cell,mapped[name],reverse)
    counts = {g:sum(len(turn) for row in diagnostics.values() if row["group"]==g
                    for turn in row["order"]) for g in ORIENTATIONS}
    require(counts["isolated"]==28 and 28<=counts["combined"]<=56 and counts["mixed"]==56,
            "Calendario de diagnóstico")
    final = {}
    for cell in ALL:
        name=matrix.key(cell)
        turns = [matrix.sequence(PHASE,cell,i,reverse) for i in range(2 if cell[0]==6400 else 7)]
        actual = [[WIRE.get(x,x) for x in turn] for turn in turns]
        if cell[3]=="integrated":
            expect=["FAO","OAF","FOA","AFO","OFA","AOF","FAO"]
            if reverse:
                expect=[t.translate(str.maketrans("AF","FA")) for t in expect]
            same_record(["".join(row) for row in actual],expect[:len(turns)],"Rotación de O")
        final[name]=dict(cell=list(cell),order=actual)
    for pilot,count,controls in ((True,84,8),(False,280,28)):
        turns=[t for row in final.values() if (row["cell"][0]==6400)==pilot for t in row["order"]]
        require(sum(map(len,turns))==count and sum(t.count("O") for t in turns)==controls,
                "Calendario decisivo")
        counts["pilot" if pilot else "formal"]=count
    require(476<=sum(counts.values())<=504,"Número de observaciones")
    return dict(reverse=reverse,wire=WIRE,counts=counts,diagnostics=diagnostics,final=final)


def schedule(row):
    return [(turn,side) for turn,order in enumerate(row["order"]) for side in order]


def final_sequence(plan,cell):
    encoded = matrix.schedule(PHASE,cell,plan["reverse"])
    expected = schedule(plan["final"][matrix.key(cell)])
    require([(i,WIRE.get(x,x)) for i,x in encoded]==expected,"Órdenes de la matriz")
    return encoded


def check(plan, classes, reverse):
    same_record(plan,orders(classes,reverse),"El calendario no se deriva de las identidades")
    # El serializador canónico no distingue el orden de las claves de un objeto.
    for key in ("diagnostics","final"):
        require(list(plan[key])==list(orders(classes,reverse)[key]),"Orden de las condiciones")
    return plan
