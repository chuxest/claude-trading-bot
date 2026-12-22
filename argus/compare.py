"""Matched 4h signal study, fixed window, no wallet simulation."""
import argparse
from bisect import bisect_right
from statistics import mean
from archive import history, utc, STEP
from market import number
from replay import settle
from sweep import inspect, wilder, levels
from swing import setup


def study(bars,funding,start,bps):
    if number(bps)<0:
        raise ValueError("Maliyet negatif olamaz")
    rsi = wilder(bars)
    times = [r["fundingTime"] for r in funding]
    trades = {k:[] for k in ("break20","sweep","sweep+rsi","sweep+vol","all")}
    for i in range(64,len(bars)-12):
        t = bars[i]["end"]
        if t<start:
            continue
        window = bars[i-64:i+1]
        s = inspect(window,rsi[i-3:i+1])
        side = s["side"]
        variants = dict(break20=setup(window),sweep=side)
        if s["rsi_ok"]:
            variants["sweep+rsi"]=side
        if s["volume_ok"]:
            variants["sweep+vol"]=side
        if not s["wait"]:
            variants["all"]=side
        for key,signal in variants.items():
            if not signal or (trades[key] and t<trades[key][-1]["end"]):
                continue
            plan = levels(bars[i],signal,s["atr"])
            if min(plan["stop"],plan["target2R"])<=0:
                continue
            future = bars[i+1:i+13]
            paid = funding[bisect_right(times,t):bisect_right(times,t+12*STEP)]
            x = settle(plan,future,paid,bps)
            if x:
                trades[key].append(dict(x,start=t,side=signal))
    return trades


def summary(rows):
    if not rows:
        return "0"
    nets = [x["net"] for x in rows]
    return f"{len(nets)} | {sum(v>0 for v in nets)/len(nets):.1%} | {mean(nets):+.3%}"


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start",default="2023-12-22")
    parser.add_argument("--end",default="2026-12-22")
    parser.add_argument("--cost-bps",type=float,default=15)
    args = parser.parse_args()
    start,end = utc(args.start),utc(args.end)
    for sym in ("BTCUSDT","ETHUSDT"):
        bars,fund = history(sym,start,end,".history")
        results = study(bars,fund,start,args.cost_bps)
        print(sym,"n | pozitif | ortalama net • tam dönem / son üçte bir")
        for k,v in results.items():
            print(k,summary(v),"/",summary([x for x in v if x["start"]>=(start+2*end)//3]))
