"""Score logged directional views against the first full 48h after the next hourly open."""
import argparse
from collections import defaultdict
from datetime import datetime
import json
from statistics import mean
from market import H, load


def score(records, bars):
    totals = defaultdict(list)
    index = {x["end"]: x for x in bars}
    used = set()
    for r in records:
        if "error" in r:
            continue
        t = int(datetime.fromisoformat(r["time"]).timestamp()*1000)
        start = (t//H+1)*H
        if start in used or start+H not in index or start+48*H not in index:
            continue
        used.add(start)
        move = index[start+48*H]["c"]/index[start+H]["o"]-1
        views = {k:v[0] for k,v in r["roles"].items()}
        views.update({"AI "+k:v["view"] for k,v in r.get("panel",{}).items()})
        for name,view in views.items():
            if view in ("LONG","SHORT"):
                totals[name].append(move if view=="LONG" else -move)
    return {k:(len(v),sum(x>0 for x in v),mean(v)) for k,v in totals.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log")
    args = parser.parse_args()
    with open(args.log,encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]
    for symbol in sorted({r["symbol"] for r in records}):
        result = score([r for r in records if r["symbol"]==symbol],load(symbol)["bars"]["1h"])
        print(symbol,"48 saatlik brüt yön ölçümü" if result else "Uygun gözlem yok")
        for name,(n,wins,avg) in result.items():
            print(f"{name} • {wins}/{n} pozitif • ortalama {avg:+.2%}")
