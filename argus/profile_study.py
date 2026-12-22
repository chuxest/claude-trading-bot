"""Research only. One position per variant and symbol, hourly execution proxy."""
from collections import Counter
from statistics import mean
from archive import history, utc
from hourly import hourly
from market import H
from response import Response, frames
from watch import case, extreme_events, setup4, trigger, retest, wilder, wick_order, confirmed_path


def fill(h,i,candidate,mode):
    side=candidate["side"]
    if mode=="early":
        return i+1,h[i+1]["o"]
    for j in range(i,i+7):
        if j>i and any(h[j]["l"]<=p<=h[j]["h"] for p in (candidate["stop"],candidate["target"])):
            return None
        result=retest(h[j-5:j+1],side)
        if result:
            _,price=result
            if side*(price-candidate["stop"])<=0 or side*(candidate["target"]-price)<=0:
                return None
            for k in range(j+1,i+13):
                b=h[k]
                if side*(b["o"]-candidate["stop"])<=0:
                    return None
                if b["l"]<=price<=b["h"]:
                    return k,price
                if b["l"]<=candidate["target"]<=b["h"] or b["l"]<=candidate["stop"]<=b["h"]:
                    return None
            return None

    return None


def manage(h,j,price,c,readings,fund,protect=True,limit=None,fee=.0015,retest_fill=False,context=None):
    side,stop,target=c["side"],c["stop"],c["target"]
    risk=side*(price-stop)
    if risk<=0 or side*(target-price)<=0:
        return None
    n=limit or (168 if c["deep"] else 72)
    if j+n>len(h):
        return None
    start=h[j]["end"]-H
    monitor=Response(side,price,start,context) if context is not None else None
    why="time"
    armed=False
    for k in range(j,j+n):
        bar=h[k]
        adverse,favorable=(bar["l"],bar["h"]) if side==1 else (bar["h"],bar["l"])
        if side*(adverse-stop)<=0:
            exit_price=stop if side*(bar["o"]-stop)>0 else bar["o"]
            why="protected" if armed else "stop"
            break
        if side*(favorable-target)>=0 and not (retest_fill and k==j):
            exit_price=target
            why="zone"
            break
        exit_price=bar["c"]
        r=readings.get(bar["end"])
        if monitor and bar["end"] % (4*H) == 0:
            check=monitor.update(context[bar["end"]])
            if check["event"]=="supported":
                continue
            if check["event"]=="exit_review" and k+1<j+n:
                exit_price=h[k+1]["o"]
                why="weak_recovery"
                break
        if protect and r is not None and side*(r-50)>=15 and side*(exit_price-price)<.5*risk:
            if side*(exit_price-price)>price*fee:
                stop=price*(1+side*fee)
                armed=True
            elif k+1<j+n:
                exit_price=h[k+1]["o"]
                why="stalled"
                break
    end=bar["end"]
    until=end if why in ("time","stalled","weak_recovery") else end-H
    funding=sum(float(x["fundingRate"])*float(x["markPrice"])/price for x in fund
                if start<x["fundingTime"]<=until)
    return dict(start=start,end=end,net=side*((exit_price-price)/price-funding)-fee,
                why=why,deep=c["deep"],side=side)


def study(bars,h,fund,start):
    bars=[dict(x) for x in bars]
    mismatches=[]
    indices={x["end"]:i for i,x in enumerate(bars)}
    hour_map={x["end"]:x for x in h}
    for x in bars:
        if x["end"]<=start:
            continue
        seq=[hour_map[x["end"]-offset*H] for offset in (3,2,1,0)]
        if (seq[0]["o"],max(y["h"] for y in seq),min(y["l"] for y in seq),seq[-1]["c"])!=tuple(
                x[key] for key in ("o","h","l","c")):
            mismatches.append(x["end"])
        x.update(o=seq[0]["o"],h=max(y["h"] for y in seq),l=min(y["l"] for y in seq),
                 c=seq[-1]["c"],v=sum(y["v"] for y in seq),b=sum(y["b"] for y in seq))
    if mismatches:
        print("1h rollup • OHLC farkı",mismatches)
    r=wilder(bars)
    readings={x["end"]:v for x,v in zip(bars,r)}
    context=frames(bars)
    results={k:[] for k in ("2R","48h","zone","protect","response","fade","retest","wick")}
    for i in range(20,len(h)-180):
        t=h[i]["end"]
        idx=indices[(t-1)//(4*H)*(4*H)]
        if min(r[idx-2:idx+1])>30 and max(r[idx-2:idx+1])<70:
            continue
        state=setup4(bars[idx-63:idx+1],r[idx-2:idx+1])
        order=wick_order(state,h[i-20:i])
        early=results["wick"]
        if order and confirmed_path(order,h[i]) and (not early or early[-1]["end"]<=t-H):
            trade=manage(h,i,order["reclaim"],order,readings,fund,retest_fill=True)
            if trade:
                early.append(trade)
        c=trigger(state,h[i-20:i+1])
        if "target" not in c:
            continue
        for name,rows in results.items():
            if name=="wick":
                continue
            if rows and rows[-1]["end"]>t:
                continue
            if name=="fade" and not c["volume"]["fading"]:
                continue
            entry=fill(h,i,c,"retest" if name=="retest" else "early")
            if entry:
                spec=c
                if name=="2R":
                    spec=dict(c,target=entry[1]+2*(entry[1]-c["stop"]))
                trade=manage(h,*entry,spec,readings,fund,protect=name not in ("2R","48h","zone"),
                             limit=48 if name in ("2R","48h") else None,retest_fill=name=="retest",
                             context=context if name=="response" else None)
                if trade:
                    rows.append(trade)
    return extreme_events(bars,r,start),results


if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument("--events",action="store_true")
    cli.add_argument("--compare-response",action="store_true")
    args=cli.parse_args()
    start,end=utc("2023-12-22"),utc("2026-12-22")
    for sym in ("BTCUSDT","ETHUSDT"):
        bars,fund=history(sym,start,end,".history")
        if args.events:
            r=wilder(bars)
            for i in range(500,len(bars)-12):
                if r[i]<=15<r[i-1]:
                    for x in case(bars,r,i):
                        print(sym,x)
        h=hourly(sym,start,end)
        events,results=study(bars,h,fund,start)
        print(sym,len(events),sum(x["rsi"]<=10 for x in events),
              sum(x["next_min"]<=10 for x in events),min(x["low_return"] for x in events))
        if args.compare_response:
            from swing import stamp, SIDE
            before = {(x["start"],x["side"]): x for x in results["protect"]}
            after = {(x["start"],x["side"]): x for x in results["response"]}
            print("Eşleşen girişler", len(before.keys() & after.keys()))
            for key, new in after.items():
                if new["why"]=="weak_recovery" and key in before:
                    old=before[key]
                    print(stamp(key[0]),SIDE[key[1]],old["why"],
                          f'{old["net"]:+.3%} → {new["net"]:+.3%}')
        for name,rows in results.items():
            print(name,len(rows),f'{mean(x["net"] for x in rows):+.3%}' if rows else "—",
                  Counter(x["why"] for x in rows))
