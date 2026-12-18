"""Bounded local charge samples. No serials or USB paths stored."""
import sqlite3, time, csv
from contextlib import closing
from statistics import median
from datetime import datetime,timezone

class History:
    def __init__(self,folder):
        self.path=folder/"battery.sqlite"
    def open(self):
        db=sqlite3.connect(self.path,timeout=.25)
        db.execute("CREATE TABLE IF NOT EXISTS readings (minute INTEGER PRIMARY KEY, charge INTEGER, state TEXT, drop_points INTEGER)")
        return db
    def record(self,charge,state,drop=None):
        now=int(time.time()//60)
        with closing(self.open()) as db, db:
            db.execute("DELETE FROM readings WHERE minute<=?",(now-43200,))
            db.execute("""INSERT INTO readings VALUES(?,?,?,?) ON CONFLICT(minute)
              DO UPDATE SET charge=excluded.charge,state=excluded.state,
              drop_points=coalesce(excluded.drop_points,readings.drop_points)""",(now,charge,state,drop))
    def baseline(self):
        with closing(self.open()) as db:
            return [r[0] for r in db.execute("SELECT drop_points FROM readings WHERE drop_points IS NOT NULL AND minute>? ORDER BY minute DESC LIMIT 12",(int(time.time()//60)-43200,))][::-1]
    def summary(self):
        now=int(time.time()//60)
        result=[]
        with closing(self.open()) as db:
            for days in [1,7,30]:
                n,lo,hi=db.execute("SELECT count(*),min(charge),max(charge) FROM readings WHERE minute>?",(now-days*1440,)).fetchone()
                result.append(f"{days}d   •   {lo}–{hi}%   •   {n} samples" if n else f"{days}d   •   No samples")
        drops=self.baseline()
        result.append(f"Median drain {median(drops):g} points/hour over {len(drops)} complete hours" if drops else "Waiting for a full hour on battery.")
        return "\n".join(result)
    def export(self,path):
        with closing(self.open()) as db, open(path,"w",newline="",encoding="utf8") as f:
            out=csv.writer(f)
            out.writerow(["UTC","charge_percent","state","hour_drop_points"])
            for t,p,s,d in db.execute("SELECT * FROM readings WHERE minute>? ORDER BY minute",(int(time.time()//60)-43200,)):
                out.writerow([datetime.fromtimestamp(t*60,timezone.utc).isoformat(),p,s,d])
