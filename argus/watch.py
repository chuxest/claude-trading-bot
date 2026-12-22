"""Causal watchlist. Uses confirmed 4h RSI and completed hourly bars."""
from statistics import mean
from market import H
from sweep import wilder, zones
from swing import stamp, SIDE


def extreme_events(a, rsi, start):
    events=[]
    for i in range(14,len(a)-12):
        if a[i]["end"]>=start and rsi[i]<=15<rsi[i-1]:
            events.append(dict(time=stamp(a[i]["end"]),rsi=rsi[i],
                               next_min=min(rsi[i+1:i+13]),
                               low_return=min(x["l"] for x in a[i+1:i+13])/a[i]["c"]-1))
    return events


def setup4(bars, readings):
    last=readings[-3:]
    side=int(min(last)<=30)-int(max(last)>=70)
    atr=mean(max(b["h"],p["c"])-min(b["l"],p["c"])
             for p,b in zip(bars[-15:-1],bars[-14:]))
    if atr<=0:
        raise ValueError("ATR sıfır")
    deep=min(last)<=20 if side==1 else max(last)>=80 if side==-1 else False
    return dict(side=side,deep=deep,rsi=last[-1],atr=atr,
                low=zones(bars,"l",.1*atr),high=zones(bars,"h",.1*atr))


def volume(hours,side):
    # Exclude the reversal candle when measuring declining participation.
    recent=hours[-4:-1]
    base=mean(b["v"] for b in hours[-21:-1])
    prev=mean(b["v"] for b in hours[-7:-4])
    if min(prev,base)<=0:
        raise ValueError("Hacim yetersiz")
    x=hours[-1]
    fade=mean(b["v"] for b in recent)/prev
    ratio=x["v"]/base
    weakening=(fade<1 and side*(recent[-1]["c"]-recent[0]["o"])<0)
    absorption=ratio>=1.2 and abs(x["c"]-x["o"])<=.3*(x["h"]-x["l"])
    return dict(fading=weakening,fade_ratio=fade,relative=ratio,
                spike=ratio>=1.5,absorption_proxy=absorption)


def trigger(state,hours):
    side=state["side"]
    if not side:
        return {"status":"RSI izleme aralığı dışında"}
    x=hours[-1]
    v=volume(hours,side)
    info=dict(volume=v,status="Fitil ve geri dönüş bekleniyor")
    prior=[b for b in hours[:-1] if b["end"]>(x["end"]-1)//(4*H)*(4*H)]
    lower=[z for z in state["low"] if all(b["l"]>=z["anchor"] for b in prior)]
    upper=[z for z in state["high"] if all(b["h"]<=z["anchor"] for b in prior)]
    longs=[z for z in lower if x["l"]<z["low"] and x["c"]>z["high"]]
    shorts=[z for z in upper if x["h"]>z["high"] and x["c"]<z["low"]]
    if longs and shorts:
        return dict(info,status="Çift yönlü süpürme")
    if not (longs if side==1 else shorts):
        return info
    if not (v["fading"] or v["spike"] or v["absorption_proxy"]):
        return dict(info,status="Hacim teyidi yok")
    targets=([z["low"] for z in upper if z["low"]>x["h"]] if side==1
             else [z["high"] for z in lower if z["high"]<x["l"]])
    if not targets:
        return dict(info,status="Karşı bölge yok")
    stop=(x["l"] if side==1 else x["h"])-side*.25*state["atr"]
    return dict(info,status="Araştırma adayı",target=targets[0],stop=stop,
                side=side,deep=state["deep"],time=x["end"])


def retest(hours,side):
    first,mid,last=hours[-3:]
    if side==1 and first["h"]<last["l"]:
        return "FVG",(first["h"]+last["l"])/2
    if side==-1 and first["l"]>last["h"]:
        return "FVG",(first["l"]+last["h"])/2
    for bar in reversed(hours[-6:-1]):
        edge=bar["h"] if side==1 else bar["l"]
        if side*(bar["c"]-bar["o"])<0 and side*(last["c"]-edge)>0:
            return "OB proxy",(bar["c"]+bar["o"])/2
    return None


def watch(data):
    bars=data["bars"]["4h"]
    hours=data["bars"]["1h"]
    state=setup4(bars,wilder(bars))
    # A completed hourly bar may use only the 4h closes known at its open.
    prior=[b for b in bars if b["end"]<hours[-1]["end"]]
    known=setup4(prior,wilder(prior))
    result=trigger(known,hours)
    return dict(watch=SIDE[state["side"]],rsi=state["rsi"],extreme=state["deep"],
                hourly_close=stamp(hours[-1]["end"]),hourly_bias=SIDE[known["side"]],
                volume4h=volume_context(bars),last_hour=result,next_hour_if_fading=wick_order(state,hours),reference_only=True)


def wick_order(state,history):
    """Conditional simulation threshold fixed before the next hourly bar."""
    side=state["side"]
    if not side or len(history)<6:
        return None
    v=volume(history+[history[-1]],side)
    if not v["fading"]:
        return None
    inside=[b for b in history[-3:] if b["end"]>history[-1]["end"]//(4*H)*(4*H)]
    lower=[z for z in state["low"] if all(b["l"]>=z["anchor"] for b in inside)]
    upper=[z for z in state["high"] if all(b["h"]<=z["anchor"] for b in inside)]
    if not lower or not upper:
        return None
    near=lower[0] if side==1 else upper[0]
    edge=near["low"] if side==1 else near["high"]
    reclaim=near["high"] if side==1 else near["low"]
    target=upper[0]["low"] if side==1 else lower[0]["high"]
    if side*(target-reclaim)<=0 or side*(history[-1]["c"]-reclaim)<=0:
        return None
    return dict(side=side,edge=edge,reclaim=reclaim,target=target,
                stop=edge-side*.25*state["atr"],deep=state["deep"])


def confirmed_path(order,x):
    # A close back inside proves a return after the excursion, not an exact fill.
    s=order["side"]
    wick=x["l"] if s==1 else x["h"]
    return s*(wick-order["edge"])<0 and s*(x["c"]-order["reclaim"])>=0


def volume_context(bars):
    last=bars[-1]
    v=last["v"]
    base=mean(x["v"] for x in bars[-21:-1])
    same=mean(x["v"] for x in bars[-121:-1:6])
    short=mean(x["v"] for x in bars[-4:-1])
    if min(base,same,short)<=0:
        raise ValueError("Geçersiz hacim")
    return dict(base_units=v,relative20=v/base,same_hour20=v/same,
                vs_prior3=v/short,falling3=all(x["v"]>y["v"] for x,y in zip(bars[-4:-1],bars[-3:])),
                price_change3=last["c"]/bars[-4]["c"]-1)


def case(bars,rsi,i):
    j=min(range(i+1,i+13),key=lambda k:bars[k]["l"])
    rows=[]
    for k in range(i,j+1):
        b=bars[k]
        low_rsi=wilder(bars[:k]+[dict(c=b["l"])])[-1]
        rows.append(dict(time=stamp(b["end"]),close=b["c"],low=b["l"],rsi=rsi[k],
                         at_low=low_rsi,**volume_context(bars[:k+1])))
    return rows
