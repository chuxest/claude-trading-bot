"""ARGUS • read-only swing research. No exchange credentials or order code."""
import argparse
from datetime import datetime, timezone, timedelta
from decimal import Decimal as D
import json
from pathlib import Path
from statistics import mean
from market import load, SYMBOLS

TR = timezone(timedelta(hours=3))
SIDE = {1:"LONG",-1:"SHORT",0:"NÖTR"}


def stamp(ms):
    return datetime.fromtimestamp(ms/1000,TR).isoformat(timespec="seconds")


def sign(x):
    return (x>0)-(x<0)


def trend(bars):
    c = [b["c"] for b in bars]
    a, b = mean(c[-20:]), mean(c[-50:])
    return 1 if c[-1]>a>b else -1 if c[-1]<a<b else 0


def extremes(bars):
    return min(b["l"] for b in bars), max(b["h"] for b in bars)


def setup(bars):
    low,high = extremes(bars[-21:-1])
    c = bars[-1]["c"]
    return int(c>high)-int(c<low)


def delta(bars):
    volume = sum(b["v"] for b in bars)
    if not volume:
        raise ValueError("Hacim sıfır")
    return sum(2*b["b"]-b["v"] for b in bars)/volume


def history(bars):
    # Non-overlapping forward observations, entry on next bar open.
    samples = {-1:[],1:[]}
    i = 20
    while i+12 < len(bars):
        side = setup(bars[i-20:i+1])
        if side:
            samples[side].append(side*(bars[i+12]["c"]/bars[i+1]["o"]-1))
            i += 12
        else:
            i += 1
    return {SIDE[k]:dict(n=len(v),mean48h=mean(v) if v else None,
                         positive=sum(x>0 for x in v)) for k,v in samples.items()}


def sizes(data, capital, stop, cost_bps):
    lot = data["lot"]
    entry,stop,capital,step,cost = map(lambda x:D(str(x)),
        [data["mark"],stop,capital,lot["stepSize"],cost_bps])
    if not all(v.is_finite() for v in [capital,cost,entry,step,stop]) or min(
            capital,entry,step,stop)<=0 or cost<0 or stop==entry:
        raise ValueError("Risk girdisi geçersiz")
    loss = abs(entry-stop)+entry*cost/10000
    rows = []
    for pct in (1,2,3):
        budget = capital*pct/100
        qty = (budget/loss//step)*step
        ok = D(lot["minQty"])<=qty<=D(lot["maxQty"]) and qty*entry>=D(data["minimum"])
        rows.append(dict(percent=pct,budget=float(budget),qty=float(qty) if ok else None,
                         notional=float(qty*entry) if ok else None,
                         loss=float(qty*loss) if ok else None))
    return rows


def analyze(d,capital=100,cost_bps=15):
    b = d["bars"]
    a = b["4h"]
    p = a[-1]
    c = p["c"]
    low,high = extremes(a[-21:-1])
    side = setup(a)
    flows = delta(a[-6:])
    w,day,hour = [trend(b[k]) for k in ("1w","1d","1h")]
    atr = mean(max(x["h"],y["c"])-min(x["l"],y["c"]) for x,y in zip(a[-14:],a[-15:-1]))
    if atr<=0:
        raise ValueError("ATR sıfır")
    gap = int(p["l"]>a[-3]["h"])-int(p["h"]<a[-3]["l"])
    sweep = int(p["l"]<low<c)-int(p["h"]>high>c)
    vol = p["v"]/mean(x["v"] for x in a[-21:-1])
    lo,hi = extremes(a[-50:])
    momentum = c/a[-7]["c"]-1
    oi = d["oi24"]
    stats = history(a)
    roles = {}
    def role(name,view,reason):
        roles[name] = [SIDE[view] if isinstance(view,int) else view,reason]
    role("01 Fiyat",side,f"4 saatlik kapanış {c:.3f}, önceki 20 mum {low:.3f} – {high:.3f}, hafta/gün/1sa {SIDE[w]}/{SIDE[day]}/{SIDE[hour]}")
    role("02 ICT • FVG",gap,"Son üç mumda birinci ve üçüncü mum aralığı")
    role("03 Wyckoff • ön filtre",sweep if vol>1 else 0,
         f"Bant dışından geri dönüş {SIDE[sweep]}, göreli hacim {vol:.2f}×")
    role("04 Fibonacci","BAĞLAM",f"50 mumluk aralıkta %38,2 ve %61,8 seviyeleri {lo+.382*(hi-lo):.3f} / {lo+.618*(hi-lo):.3f}. Dalga sayımı yok.")
    role("05 Momentum",sign(momentum),f"24sa fiyat değişimi {momentum:+.2%}")
    role("06 Hacim",sign(flows),f"24sa net agresif alım / hacim {flows:+.2%}")
    role("07 Türev",sign(momentum) if oi>0 else 0,
         f"24sa açık pozisyon {oi:+.2%}, son fonlama {d['funding']:+.5%} ({stamp(d['funded'])}), hesap L/S {d['ratio']:.3f}")
    role("08 Likidite","BAĞLAM",f"Son 6 mumun dip/tepesi {extremes(a[-6:])}. Likidasyon haritası yok.")
    for name in ("09 Makro","10 Haber","11 Zincir üstü"):
        role(name,"VERİ YOK","Harici kaynak bağlı değil, oy kullanmaz")
    details = []
    for k,v in stats.items():
        details.append(f"{k} {v['positive']}/{v['n']} pozitif" +
                       (f", ortalama {v['mean48h']:+.2%}" if v["n"] else ""))
    role("12 İstatistik","BAĞLAM","48sa brüt kırılım çalışması • "+" | ".join(details))
    reasons = []
    if not side:
        reasons.append("4 saatlik kapanış 20 mumluk bandı kırmadı")
    else:
        checks = [(day==side,"Günlük trend teyit etmiyor"),(w!=-side,"Haftalık trend ters"),
                  (hour==side,"Saatlik trend teyit etmiyor"),(side*flows>0,"Hacim teyidi yok"),
                  (oi>0 and side*momentum>0,"Türev teyidi yok"),
                  (side*d["funding"]<.0005,"Fonlama kalabalık pozisyona işaret ediyor"),
                  (abs(d["mark"]-c)<=.5*atr,"Fiyat kapanıştan uzaklaştı"),
                  (side*(d["mark"]-(high if side==1 else low))>0,"Kırılım geri alındı")]
        reasons.extend(msg for ok,msg in checks if not ok)
    role("13 Karşı tez","VETO" if reasons else "GEÇTİ"," • ".join(reasons) or "Ana teyitler tutarlı")
    plan = None
    if not reasons:
        entry = d["mark"]
        stop = (high if side==1 else low)-side*atr
        target = entry+2*(entry-stop)
        if min(stop,target)<=0:
            reasons.append("Seviye geçersiz")
        else:
            rows = sizes(d,capital,stop,cost_bps)
            if not any(x["qty"] for x in rows):
                reasons.append("Hiçbir risk senaryosu lot ve tutar sınırına uymuyor")
            else:
                plan = dict(direction=SIDE[side],reference=entry,stop=stop,target2R=target,
                            scenarios=rows,cost_bps=cost_bps)
    role("14 Risk","BEKLE" if reasons else "SİMÜLASYON",
         " • ".join(reasons) or "Cross bakiyesi ve açık işlemler bilinmiyor. Canlı onay yok.")
    return dict(version=1,symbol=d["symbol"],time=stamp(d["now"]),mark=d["mark"],
                closed={k:stamp(v[-1]["end"]) for k,v in b.items()},
                decision="BEKLE" if reasons else "SANAL "+SIDE[side],roles=roles,plan=plan,
                stats=stats,range4h=[low,high],atr14=atr)


def run(symbol,capital,cost):
    try:
        return analyze(load(symbol),capital,cost)
    except Exception as exc:
        return dict(symbol=symbol,decision="VERİ HATASI • BEKLE",plan=None,
                    error=f"{type(exc).__name__} {exc}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbols",nargs="+",choices=SYMBOLS,default=SYMBOLS[:2])
    parser.add_argument("--capital",type=float,default=100)
    parser.add_argument("--cost-bps",type=float,default=15)
    parser.add_argument("--log",type=Path,help="Yerel JSONL günlüğü")
    args = parser.parse_args()
    failed = False
    for sym in args.symbols:
        r = run(sym,args.capital,args.cost_bps)
        print(sym,r["decision"],r.get("time",""),r.get("mark",""))
        if "error" in r:
            failed = True
            print(r["error"])
        for k,(v,msg) in r.get("roles",{}).items():
            print(f"  {k} [{v}] {msg}")
        if r["plan"]:
            print(json.dumps(r["plan"],indent=2))
        if args.log:
            with args.log.open("a",encoding="utf-8") as file:
                print(json.dumps(r,ensure_ascii=False,allow_nan=False),file=file)
    raise SystemExit(int(failed))
