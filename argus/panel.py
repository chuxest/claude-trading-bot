"""Independent evidence packets and an optional, veto-only Codex panel."""
import json
from pathlib import Path
import subprocess
import tempfile
from statistics import mean

from sweep import inspect, integrate
from swing import analyze, delta, extremes, stamp, trend, SIDE

MANDATES = {
    "structure":"Süpürülen pivot, geri kapanış, Wilder RSI dönüşü ve trendi karşılaştır. Ters trende dikkat et.",
    "flow":"Hacim ve agresif alım farkının sürdürülebilirliğini sorgula.",
    "derivatives":"Açık pozisyon ile fiyatı, fonlama ve hesap yoğunluğunu birlikte tart.",
}
FIELDS = {"view":["LONG","SHORT","WAIT"], "evidence":None, "invalid_if":None}
SCHEMA = dict(type="object",additionalProperties=False,required=list(FIELDS),
              properties={k:dict(type="string",**({"enum":v} if v else {})) for k,v in FIELDS.items()})


def packets(d):
    b = d["bars"]
    a = b["4h"]
    sweep = inspect(a)
    common = dict(symbol=d["symbol"],as_of=stamp(a[-1]["end"]),horizon="48h")
    return {
        "structure":dict(common,sweep=sweep,ohlc=[[x[k] for k in "ohlc"] for x in a[-24:]],
                         trends={k:SIDE[trend(b[k])] for k in b}),
        "flow":dict(common,relative=sweep["volume_ratio"],volume=[x["v"] for x in a[-12:]],
                    buy_minus_sell=[2*x["b"]-x["v"] for x in a[-12:]],
                    delta24=delta(a[-6:])),
        "derivatives":dict(common,price24=a[-1]["c"]/a[-7]["c"]-1,
                           oi24=d["oi24"],long_short=d["ratio"],funding=d["funding"],
                           funding_time=stamp(d["funded"]))
    }


def codex(role,packet):
    prompt = ("Yalnız verilen sayısal veriyi kullan. Araç, dosya ve ağ kullanma. "
              "Emir verme. Türkçe, kısa bir yön tezi ve yanlışlanma koşulu bildir. "
              "Yetersiz kanıtta WAIT seç. "+MANDATES[role]+"\n"+json.dumps(packet))
    with tempfile.TemporaryDirectory() as tmp:
        schema = Path(tmp)/"schema.json"
        out = Path(tmp)/"response.json"
        schema.write_text(json.dumps(SCHEMA),encoding="utf8")
        subprocess.run(["codex","exec","--ephemeral","--ignore-user-config",
                        "--skip-git-repo-check","--sandbox","read-only","--output-schema",
                        str(schema),"-o",str(out),"-"],cwd=tmp,check=True,timeout=120,
                       input=prompt.encode(),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return json.loads(out.read_text(encoding="utf8"))


def panel(d,ask):
    reports = {}
    for role,packet in packets(d).items():
        try:
            answer = ask(role,packet)
            if (set(answer)!=set(FIELDS) or answer["view"] not in FIELDS["view"]
                    or not all(isinstance(x,str) and 0<len(x.strip())<=800 for x in answer.values())):
                raise ValueError("model response")
            reports[role] = answer
        except Exception as exc:
            reports[role] = dict(view="WAIT",error=type(exc).__name__)
    return reports


def patterns(a):
    last = a[-1]
    lo,hi = extremes(a[-21:-1])
    relative = last["v"]/mean(x["v"] for x in a[-21:-1])
    spring = last["l"]<lo<last["c"]<hi
    upthrust = last["h"]>hi>last["c"]>lo
    wy = ("LONG" if spring else "SHORT") if spring!=upthrust and relative>=1.2 else "NÖTR"
    gaps = []
    for i in range(len(a)-20,len(a)):
        left,right = a[i-2],a[i]
        after = a[i+1:]
        if left["h"]<right["l"] and all(x["l"]>left["h"] for x in after):
            gaps.append(("LONG",left["h"],right["l"]))
        if left["l"]>right["h"] and all(x["h"]<left["l"] for x in after):
            gaps.append(("SHORT",right["h"],left["l"]))
    pivots = []
    for i in range(len(a)-60,len(a)-2):
        window = a[i-2:i+3]
        for k,fn in [("h",max),("l",min)]:
            val = a[i][k]
            values = [x[k] for x in window]
            if val!=fn(values) or values.count(val)!=1:
                continue
            if pivots and pivots[-1][2]==i:
                continue
            if pivots and pivots[-1][0]==k:
                if fn(val,pivots[-1][1])!=val:
                    continue
                pivots.pop()
            pivots.append((k,val,i))
    wave = "NÖTR"
    if len(pivots)>=6:
        direction = 1 if pivots[-6][0]=="l" else -1
        p,q,r,s,t,u = [v*direction for _,v,_ in pivots[-6:]]
        if p<r<q<t<s<u and s-r>=min(q-p,u-t):
            wave = SIDE[direction]
    return {"gaps":gaps,"wyckoff":wy,"impulse":wave,"pivots":[x[1] for x in pivots[-6:]]}


def veto(report,reason):
    report.update(decision="BEKLE",plan=None)
    report["roles"]["14 Risk"]=["BEKLE",report["roles"]["14 Risk"][1]+" • "+reason]


def evaluate(d,capital,cost,ask=None,sources=None):
    report = analyze(d,capital,cost)
    report.update(version=2,context=sources or {},panel={})
    roles = report["roles"]
    a = d["bars"]["4h"]
    pat = patterns(a)
    report["patterns"] = pat
    roles["02 ICT • FVG"] = ["BAĞLAM",f"Son 20 mumda tam dolmamış boşluklar {pat['gaps'][-3:]}"]
    roles["03 Wyckoff • ön filtre"] = [pat["wyckoff"],"Bant içine dönüş, hacim eşiği 1,2×"]
    roles["04 Fibonacci"][1] = roles["04 Fibonacci"][1].split(" Dalga")[0]+f" Altı pivotlu itki adayı {pat['impulse']}"
    for name,keys in [("09 Makro",["DXY","BTC.D","BLS"]),("10 Haber",["Fed"]),
                      ("11 Zincir üstü",["BTC"] if d["symbol"]=="BTCUSDT" else [])]:
        entries = [f"{k} {sources[k]['time']} {sources[k]['text']}" for k in keys
                   if sources and sources.get(k,{}).get("ok")]
        if entries:
            roles[name] = ["BAĞLAM"," | ".join(entries)]
    integrate(report,d,capital,cost)
    if ask:
        report["panel"] = panel(d,ask)
        votes = {k:v["view"] for k,v in report["panel"].items()}
        if report["plan"]:
            side = report["plan"]["direction"]
            objections = [k for k,v in votes.items() if v!=side]
            if objections:
                veto(report,"Model onayı eksik • "+", ".join(objections))
    groups = {}
    for name,(view,_) in roles.items():
        if view in ("LONG","SHORT"):
            groups.setdefault(view,[]).append(name)
    for name,x in report["panel"].items():
        groups.setdefault(x["view"],[]).append(name)
    report["views"] = groups
    if "LONG" in groups and "SHORT" in groups:
        roles["13 Karşı tez"][1] += " • Çelişki "+str(groups)
    return report
