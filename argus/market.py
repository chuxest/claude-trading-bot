"""Public Binance USD-M data only. All timestamps are milliseconds UTC."""
from concurrent.futures import ThreadPoolExecutor
import json
import math
import time
from urllib.request import urlopen

H = 3600000
PERIOD = {"1h": H, "4h": 4*H, "1d": 24*H, "1w": 168*H}
SYMBOLS = ("BTCUSDT", "ETHUSDT", "XRPUSDT")
ROOT = "https://fapi.binance.com/"


def get(path):
    with urlopen(ROOT + path, timeout=18) as response:
        return json.load(response)


def number(value):
    x = float(value)
    if not math.isfinite(x):
        raise ValueError("Sonlu olmayan veri")
    return x


def candles(rows, interval, now):
    step = PERIOD[interval]
    offset = 96*H if interval == "1w" else 0  # Monday
    end = (now-offset)//step*step + offset
    bars = []
    for row in rows:
        t, close = int(row[0]), int(row[6])+1
        if close > now:
            continue
        o,h,l,c,v,b = map(number, [*row[1:6],row[9]])
        if not (close-t == step and 0 < l <= min(o,c) <= max(o,c) <= h and 0 <= b <= v):
            raise ValueError("Bozuk mum " + interval)
        if bars and bars[-1]["end"] != t:
            raise ValueError("Mum dizisi kesintili " + interval)
        bars.append(dict(end=close,o=o,h=h,l=l,c=c,v=v,b=b))
    if len(bars) < 80 or bars[-1]["end"] != end:
        raise ValueError("Eski veya yetersiz veri " + interval)
    return bars


def load(symbol):
    if symbol not in SYMBOLS:
        raise ValueError("Desteklenmeyen sözleşme")
    paths = {k:f"fapi/v1/klines?symbol={symbol}&interval={k}&limit={200 if k=='1w' else 500}"
             for k in PERIOD}
    paths.update(info="fapi/v1/exchangeInfo", clock="fapi/v1/time",
                 price=f"fapi/v1/premiumIndex?symbol={symbol}",
                 oi=f"futures/data/openInterestHist?symbol={symbol}&period=4h&limit=30",
                 funding=f"fapi/v1/fundingRate?symbol={symbol}&limit=30",
                 ratio=f"futures/data/globalLongShortAccountRatio?symbol={symbol}&period=4h&limit=30")
    with ThreadPoolExecutor(6) as pool:
        d = dict(zip(paths, pool.map(get,paths.values())))
    now = d["clock"]["serverTime"]
    p = d["price"]
    if abs(time.time()*1000-now)>90000 or abs(now-p["time"])>90000 or p["symbol"] != symbol:
        raise ValueError("Saat veya fiyat doğrulanamadı")
    market = next(s for s in d["info"]["symbols"] if s["symbol"] == symbol)
    if market["status"] != "TRADING" or market["contractType"] != "PERPETUAL":
        raise ValueError("Sözleşme uygun değil")
    f = {x["filterType"]:x for x in market["filters"]}
    bars = {k:candles(d[k],k,now) for k in PERIOD}
    for key in ("oi","ratio","funding"):
        series = d[key]
        field = "fundingTime" if key == "funding" else "timestamp"
        times = [x[field] for x in series]
        if (len(series)<7 or any(x["symbol"] != symbol for x in series)
                or times != sorted(set(times)) or times[-1]>now):
            raise ValueError("Geçersiz seri " + key)
        if key == "funding":
            if now-times[-1]>9*H:
                raise ValueError("Eski fonlama")
        elif times[-7:] != [bars["4h"][-1]["end"]-i*4*H for i in range(6,-1,-1)]:
            raise ValueError("Türev verisi 4 saatlik kapanışla eşleşmiyor " + key)
    oi = [number(x["sumOpenInterest"]) for x in d["oi"]]
    ratio = number(d["ratio"][-1]["longShortRatio"])
    price = number(p["markPrice"])
    if min(*oi,price,ratio)<=0:
        raise ValueError("Geçersiz fiyat veya türev verisi")
    return dict(symbol=symbol,now=now,bars=bars,mark=price,oi24=oi[-1]/oi[-7]-1,
                ratio=ratio,funding=number(d["funding"][-1]["fundingRate"]),
                funded=d["funding"][-1]["fundingTime"],lot=f["LOT_SIZE"],
                minimum=f["MIN_NOTIONAL"]["notional"])
