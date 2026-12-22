from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
import json
from market import ROOT,H,SYMBOLS,candles
from archive import utc


def hourly(sym,start,end):
    if sym not in SYMBOLS:
        raise ValueError(sym)
    def page(stop):
        path = Path(".history")/f"{sym}-hourly-{stop}.json"
        path.parent.mkdir(exist_ok=True)
        if path.exists():
            return json.loads(path.read_text())
        url=ROOT+f"fapi/v1/klines?interval=1h&limit=1500&symbol={sym}&endTime={stop-1}"
        with urlopen(url,timeout=60) as response:
            data=json.load(response)
        if len(data)!=1500 or data[-1][6]!=stop-1:
            raise ValueError("Saatlik veri eksik")
        path.write_text(json.dumps(data))
        return data
    with ThreadPoolExecutor(5) as pool:
        parts=list(pool.map(page,reversed(range(end,start,-1500*H))))
    bars=candles([r for part in parts for r in part if r[0]>=start],"1h",end)
    if len(bars)*H!=end-start:
        raise ValueError("Saatlik seri eksik")
    return bars


if __name__=="__main__":
    for symbol in SYMBOLS[:2]:
        print(symbol,len(hourly(symbol,utc("2023-12-22"),utc("2026-12-22"))))
