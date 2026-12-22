"""Closed 4h candles only. Zones approximate prior price liquidity, not orders."""
from statistics import mean
from swing import SIDE, sizes


def wilder(bars, n=14):
    if n<1 or len(bars)<=n:
        raise ValueError("RSI geçmişi yetersiz")
    diffs = [y["c"]-x["c"] for x,y in zip(bars,bars[1:])]
    up = mean(max(0,d) for d in diffs[:n])
    down = mean(max(0,-d) for d in diffs[:n])
    def value():
        return 100*up/(up+down) if up+down else 50.0
    result = [None]*n+[value()]
    for change in diffs[n:]:
        up = ((n-1)*up+max(0,change))/n
        down = ((n-1)*down+max(0,-change))/n
        result.append(value())
    return result


def zones(prior, key, pad):
    # Two completed bars on each side. Remove already breached pivots.
    sign = 1 if key=="h" else -1
    levels = [x[key]*sign for x in prior[-60:]]
    groups = []
    for i in range(2,len(levels)-2):
        x = levels[i]
        if x<=max(levels[i-2:i]) or x<max(levels[i+1:]):
            continue
        price = sign*x
        if groups and abs(groups[-1]["anchor"]-price)<=pad:
            groups[-1]["touches"]+=1
            continue
        groups.append(dict(anchor=price,low=price-pad,high=price+pad,touches=1))
    return groups[::-1]


def inspect(bars, rsi=None):
    if len(bars)<65:
        raise ValueError("En az 65 kapanış gerekli")
    prior, last = bars[:-1],bars[-1]
    atr = mean(max(x["h"],p["c"])-min(x["l"],p["c"])
               for p,x in zip(prior[-15:-1],prior[-14:]))
    avg = mean(b["v"] for b in prior[-20:])
    if min(atr,avg)<=0:
        raise ValueError("Geçersiz ATR veya hacim")
    r = (wilder(bars) if rsi is None else rsi)[-4:]
    vol = last["v"]/avg
    lower = zones(prior,"l",atr*.10)
    upper = zones(prior,"h",atr*.10)
    buy = [z for z in lower if last["l"]<z["low"] and last["c"]>z["high"]]
    sell = [z for z in upper if last["h"]>z["high"] and last["c"]<z["low"]]
    side = int(bool(buy))-int(bool(sell))
    turn = (min(r[:-1])<=40 and r[-1]>r[-2]) if side==1 else (
        max(r[:-1])>=60 and r[-1]<r[-2]) if side==-1 else False
    reasons = []
    if not side:
        reasons.append("İki taraf da süpürüldü" if buy and sell else "Tek yönlü süpürme ve geri kapanış yok")
    elif not turn:
        reasons.append("RSI dönüşü teyitsiz")
    if vol<1.2:
        reasons.append("Hacim 1,2× eşiğinin altında")
    return dict(side=side,rsi14=r[-1],previous=r[-2],rsi_ok=turn,volume_ratio=vol,
                volume_ok=vol>=1.2,atr=atr,lower_before=lower[:3],upper_before=upper[:3],
                swept=buy+sell,wait=reasons,lower=zones(bars,"l",atr*.1)[:3],
                upper=zones(bars,"h",atr*.1)[:3])


def levels(bar,side,atr):
    stop = (bar["l"] if side==1 else bar["h"])-side*.25*atr
    target = bar["c"]+2*(bar["c"]-stop)
    return dict(direction=SIDE[side],reference=bar["c"],stop=stop,target2R=target)


def integrate(report,d,capital,cost):
    bars = d["bars"]["4h"]
    s = inspect(bars)
    report.update(version=3,sweep=s,strategy="breakout" if report["plan"] else None)
    report["research_only"]=True
    roles = report["roles"]
    roles["08 Likidite"] = [SIDE[s["side"]],"4sa pivot bölgesi • tahmin, likidasyon haritası yok"]
    roles["15 RSI14"] = [SIDE[s["side"]] if s["rsi_ok"] else "NÖTR",
                         f"Wilder {s['previous']:.2f} → {s['rsi14']:.2f}"]
    roles["16 Göreli hacim"] = ["TEYİT" if s["volume_ok"] else "ZAYIF",
                              f"Önceki 20 mum ortalamasının {s['volume_ratio']:.2f} katı"]
    if s["wait"]:
        if report["plan"]:
            roles["14 Risk"][1]+=" • Yalnız kırılım. Üçlü süpürme teyidi yok."
        return
    side = s["side"]
    candidate = levels(bars[-1],side,s["atr"])
    mark = d["mark"]
    if report["plan"] and report["plan"]["direction"]!=candidate["direction"]:
        report.update(plan=None,strategy=None,decision="BEKLE")
        roles["13 Karşı tez"] = roles["14 Risk"] = ["VETO","Kırılım ve süpürme ters yönde"]
        return
    if report["plan"]:
        report["strategy"]="breakout+sweep"
        return
    if min(candidate["stop"],candidate["target2R"])<=0 or abs(mark-candidate["reference"])>.25*s["atr"]:
        s["wait"].append("Fiyat kapanıştan uzak veya seviye geçersiz")
    elif side*d["funding"]>=.0005:
        s["wait"].append("Fonlama vetosu")
    else:
        rows = sizes(d,capital,candidate["stop"],cost)
        if not any(x["qty"] for x in rows):
            s["wait"].append("Lot veya tutar sınırı")
    if s["wait"]:
        roles["14 Risk"] = ["BEKLE",s["wait"][-1]]
        return
    report["breakout_wait"]=roles["13 Karşı tez"][1]
    candidate.update(reference=mark,target2R=mark+2*(mark-candidate["stop"]),scenarios=rows,cost_bps=cost)
    if candidate["target2R"]<=0:
        s["wait"].append("Hedef geçersiz")
        return
    report.update(strategy="sweep",plan=candidate,decision="SANAL "+SIDE[side])
    roles["13 Karşı tez"]=["İNCELE","Trend dönüşü başarısız olabilir. Stop fitilin 0,25 ATR ötesinde."]
    roles["14 Risk"]=["SİMÜLASYON","Cross ve diğer pozisyonlar bilinmiyor. Canlı onay yok."]
