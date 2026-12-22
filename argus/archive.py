"""Public historical inputs for closed-candle research. Local cache outside git."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from market import get, candles, H, SYMBOLS, number

DAY = H*24
STEP = H*4


def utc(date):
    return int(datetime.strptime(date,"%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()*1000)


def history(sym, start, end, folder):
    if sym not in SYMBOLS or end>time.time()*1000 or end-start<DAY*30:
        raise ValueError("Tarih veya sözleşme geçersiz")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    def pages(kind):
        kline = kind=="bars"
        begin = start-500*STEP if kline else start
        cursor = end
        rows = []
        while cursor>begin:
            filename = folder/f"{sym}-{kind}-{cursor}.json"
            if filename.exists():
                part = json.loads(filename.read_text())
            else:
                endpoint = "klines?interval=4h&limit=1500" if kline else "fundingRate?limit=500"
                part = get(f"fapi/v1/{endpoint}&symbol={sym}&endTime={cursor-1}")
                if not isinstance(part,list) or not part:
                    raise ValueError(f"{sym} {kind} veri yok")
                filename.write_text(json.dumps(part))
            times = [r[0] if kline else r["fundingTime"] for r in part]
            if times!=sorted(set(times)) or times[-1]>=cursor:
                raise ValueError("Zaman sırası bozuk")
            rows = part+rows
            cursor = times[0]
        if kline:
            bars = candles([r for r in rows if r[0]>=begin], "4h", end)
            if bars[0]["end"]!=begin+STEP:
                raise ValueError("Isınma verisi eksik")
            return bars
        funding = [r for r in rows if r["fundingTime"]>=start]
        ts = [start]+[r["fundingTime"] for r in funding]+[end]
        if any(b-a>9*H for a,b in zip(ts,ts[1:])) or any(
                r["symbol"]!=sym or number(r["markPrice"])<=0 for r in funding):
            raise ValueError("Fonlama eksik")
        return funding

    with ThreadPoolExecutor(2) as pool:
        return tuple(pool.map(pages,["bars","funding"]))


if __name__=="__main__":
    for s in SYMBOLS[:2]:
        print(s,[len(v) for v in history(s,utc("2023-12-22"),utc("2026-12-22"),".history")])
