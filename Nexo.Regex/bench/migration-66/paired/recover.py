"""Solo calcula el siguiente cursor entre series cerradas; nunca reanuda una pareja."""
import json,sys
from pathlib import Path
from journal import verify

def need(ok,msg):
    if not ok: raise ValueError(msg)

def inspect(folder):
    root=Path(folder); schedule=json.loads((root/"schedule.json").read_text())
    items=schedule["items"]+schedule["rss_items"]
    if [x.get("index") for x in items]!=list(range(len(items))): raise ValueError("noncontiguous schedule")
    log=root/"attempts.jsonl"; verify(log)
    rows=[json.loads(x) for x in log.read_text().splitlines()]
    cursor=0; opened=None; pairs=[]; calibration=[]
    for row in rows:
        action=row.get("action")
        if action=="series-open":
            need(opened is None and row.get("series_index")==cursor,"unexpected/open series cursor")
            item=items[cursor]
            need((row.get("case"),row.get("kind"))==(item["case_id"],item["kind"]),"opened series identity")
            opened=row; pairs=[]; calibration=[]
        elif action=="series-close":
            need(opened is not None and row.get("series_index")==cursor,"close without matching open")
            need((row.get("case"),row.get("kind"))==(opened["case"],opened["kind"]),"closed series identity")
            kind=opened["kind"]
            if kind=="rss": need(len(pairs)==10,"incomplete RSS series")
            else:
                need(len(pairs)>=10 and len(pairs)%10==0,"incomplete time attempts")
                need(row.get("attempts",[{}])[-1].get("valid",True),"closed time series not valid")
            cursor+=1; opened=None; pairs=[]; calibration=[]
        else:
            if opened is None:
                raise ValueError("series data outside an open series")
            need(row.get("series_index")==cursor and row.get("case")==opened["case"],"event identity changed")
            if "pair" in row: pairs.append(row)
            if row.get("kind","").startswith("calibration"): calibration.append(row)
    if opened is not None:
        state={"status":"PARTIAL_BLOCKED","cursor":cursor,"open_case":opened["case"],"open_kind":opened["kind"],
               "completed_pairs":len(pairs),"calibration_events":len(calibration),"auto_resume":False}
    else:
        state={"status":"READY_BETWEEN_SERIES" if cursor<len(items) else "COMPLETE","cursor":cursor,
               "next":items[cursor] if cursor<len(items) else None,"auto_resume":False}
    return state

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("usage: recover.py RECORD_DIR")
    print(json.dumps(inspect(sys.argv[1]),ensure_ascii=False))
