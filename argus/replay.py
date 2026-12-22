"""Point-in-time replay for the deterministic breakout filter."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json

from market import H, get, load, number
from panel import evaluate
from swing import stamp, analyze


def dataset(sym):
    paths = [f"futures/data/{key}?symbol={sym}&period=4h&limit=180"
             for key in ("openInterestHist","globalLongShortAccountRatio")]
    paths.append(f"fapi/v1/fundingRate?symbol={sym}&limit=100")
    with ThreadPoolExecutor(4) as pool:
        live = pool.submit(load,sym)
        oi,ratio,fund = pool.map(get,paths)
        data = live.result()
    for series in (oi,ratio,fund):
        if not series or any(x["symbol"]!=sym for x in series):
            raise ValueError("Seri eksik veya farklı sözleşme")
    return data,oi,ratio,fund


def settle(plan, future, funding, bps):
    side = 1 if plan["direction"]=="LONG" else -1
    start = future[0]["end"]-4*H
    entry = future[0]["o"]
    stop,target = plan["stop"],plan["target2R"]
    if side*(entry-stop)<=0 or side*(target-entry)<=0:
        return None
    reason = "48sa"
    for bar in future:
        low,high = (bar["l"],bar["h"]) if side==1 else (bar["h"],bar["l"])
        if side*(low-stop)<=0:
            exit_price = min(stop,bar["o"]) if side==1 else max(stop,bar["o"])
            reason = "stop"
            break
        if side*(high-target)>=0:
            exit_price = target
            reason = "2R"
            break
        exit_price = bar["c"]
    # Only charge settlements already known at the exit bar's open for intrabar exits.
    until = bar["end"]-(4*H if reason!="48sa" else 0)
    fee = sum(number(x["fundingRate"])*number(x["markPrice"])/entry for x in funding
              if start<x["fundingTime"]<=until)
    net = side*((exit_price-entry)/entry-fee)-bps/10000
    return dict(entry=entry,exit=exit_price,end=bar["end"],reason=reason,net=net)


def replay(data,oi,ratio,fund,capital=100,bps=15,engine=evaluate):
    if number(capital)<=0 or number(bps)<0:
        raise ValueError("Bütçe veya maliyet geçersiz")
    positions = {x["timestamp"]:number(x["sumOpenInterest"]) for x in oi}
    ratios = {x["timestamp"]:number(x["longShortRatio"]) for x in ratio}
    bars = data["bars"]["4h"]
    times = [x["fundingTime"] for x in fund]
    if not times or times!=sorted(set(times)) or any(b-a>9*H for a,b in zip(times,times[1:])):
        raise ValueError("Fonlama serisi kesintili")
    counts = Counter()
    trades = []
    busy = 0
    eligible = []
    for i in range(49,len(bars)-12):
        t = bars[i]["end"]
        if t < min(positions)+24*H:
            continue
        if t < busy:
            counts["open"] += 1
            continue
        hist = {k:[x for x in seq if x["end"]<=t] for k,seq in data["bars"].items()}
        if min(map(len,hist.values()))<50:
            counts["warmup"] += 1
            continue
        past = [x for x in fund if x["fundingTime"]<=t]
        if (not past or t-past[-1]["fundingTime"]>9*H or bars[i+12]["end"]-times[-1]>9*H
                or min(positions.get(t,0),positions.get(t-24*H,0),ratios.get(t,0))<=0):
            counts["missing"] += 1
            continue
        snap = dict(data,now=t,bars=hist,mark=bars[i]["c"],ratio=ratios[t],
                    oi24=positions[t]/positions[t-24*H]-1,funded=past[-1]["fundingTime"],
                    funding=number(past[-1]["fundingRate"]))
        eligible.append(t)
        r = engine(snap,capital,bps)
        if not r["plan"]:
            counts["wait"] += 1
            continue
        trade = settle(r["plan"],bars[i+1:i+13],fund,bps)
        if trade:
            busy = trade["end"]
            trades.append(dict(trade,time=stamp(t),side=r["plan"]["direction"]))
        else:
            counts["gap"] += 1
    if not eligible:
        raise ValueError("Test için yeterli ortak veri yok")
    return dict(symbol=data["symbol"],first=stamp(eligible[0]),last=stamp(eligible[-1]),
                evaluated=len(eligible),counts=dict(counts),trades=trades,
                mean_net=sum(x["net"] for x in trades)/len(trades) if trades else None)


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--capital",type=float,default=100)
    parser.add_argument("--cost-bps",type=float,default=15)
    parser.add_argument("--baseline",action="store_true",help="Use the v0.2 breakout rules alone")
    args = parser.parse_args()
    for symbol in ("BTCUSDT","ETHUSDT"):
        print(json.dumps(replay(*dataset(symbol),args.capital,args.cost_bps,engine=analyze if args.baseline else evaluate),indent=2))
