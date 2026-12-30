"""Comprueba el corte B/T₂ de tramos, independiente de los controles y tiempos posteriores."""
from argparse import ArgumentParser
from pathlib import Path

from common import RESULTS, SEED, SETS, read, same_record
import repair_slice_counts as counters
import repair_slice_files as csv
import repair_slice_route as route
from repair_slice_code import sources
from repair_text import check as text

CHANGED = {"Span","Appends","AppendsEsc","Grew","GrewEsc","Search","Slices","SliceBytes","Replaces","ReplaceBytes"}


def trace(root, label, case, n):
    kind=case if case in ("M","own") else "C"
    build=read(root/"counts"/f"{label}-{kind}-build.json")
    counters.check_build(build,label,kind,root)
    row=read(root/"counts"/f"{label}-{case}-{n}-1.json")
    counters.validate(row,build,case,n,1,label)
    return row


def match(b,t,changed):
    for key in ("parts","order","primary","capacity","output","inputs"):
        same_record(b.get(key),t.get(key),key)
    same_record(sorted(b["counters"]),sorted(t["counters"]),"Partes comparables")
    for i,first in b["counters"].items():
        for key in counters.FIELDS:
            if not changed or key not in CHANGED:
                same_record(first.get(key),t["counters"][i].get(key),key)


def verify(root,local=False):
    with sources():
        for name in SETS:
            csv.check(read(root/"csv-inputs"/(name+".json")),name)
        for label in "BT":
            for kind in "MC":
                route.run(label,kind,root,True,local)
            text(label,read(root/"text"/(label+".json")),root)
        for case,n in [("own",0),("C2",6400),("C2one",6400),("C3",6400),("C4",6400)]:
            match(*(trace(root,label,case,n) for label in "BT"),False)
        for kind,profile in [("M","mixed"),("C1","csv")]:
            for n in (6400,SEED):
                inputs=read(root/"csv-inputs"/f"{profile}-{n}.json")
                pair=[trace(root,label,kind,n) for label in "BT"]
                for row in pair:
                    csv.align(inputs,row)
                match(*pair,True)
                print(kind,n,[{k:v for k,v in counters.totals(x).items() if k in CHANGED} for x in pair])


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--check",type=Path, default=RESULTS)
    parser.add_argument("--local",action="store_true")
    args=parser.parse_args()
    verify(args.check,args.local)
