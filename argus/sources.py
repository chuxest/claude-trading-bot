"""Optional public context. Errors stay visible and never become trading votes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.utils import parsedate_to_datetime
import json
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from market import H, number

URL = {
    "DXY": "https://query1.finance.yahoo.com/v8/finance/chart/DX-Y.NYB?interval=1d&range=1mo",
    "BTC.D": "https://api.coingecko.com/api/v3/global",
    "Fed": "https://www.federalreserve.gov/feeds/press_all.xml",
    "BLS": "https://www.bls.gov/schedule/news_release/bls.ics",
    "BTC": "https://mempool.space/api/blocks",
}


def parse(key, raw, now):
    if key == "Fed":
        items = ElementTree.fromstring(raw).findall("./channel/item")
        for item in items:
            ts = int(parsedate_to_datetime(item.findtext("pubDate")).timestamp()*1000)
            if 0 <= now-ts < 7*24*H:
                return ts, item.findtext("title").strip()[:180]
        raise ValueError("Son 7 günde duyuru bulunamadı")
    if key == "BLS":
        events = []
        for event in raw.decode().split("BEGIN:VEVENT")[1:]:
            t = re.search(r"DTSTART;TZID=US-Eastern:(\d{8}T\d{6})",event)
            title = re.search(r"SUMMARY:([^\r\n]+)",event)
            if t and title:
                dt = datetime.strptime(t[1],"%Y%m%dT%H%M%S").replace(tzinfo=ZoneInfo("America/New_York"))
                if dt.timestamp()*1000 > now:
                    events.append((int(dt.timestamp()*1000),title[1][:120]))
        if not events:
            raise ValueError("Gelecek etkinlik bulunamadı")
        return min(events)
    d = json.loads(raw)
    if key == "BTC.D":
        ts = d["data"]["updated_at"]*1000
        msg = f"CoinGecko BTC payı %{number(d['data']['market_cap_percentage']['btc']):.2f}"
        limit = 6*H
    elif key == "DXY":
        meta = d["chart"]["result"][0]["meta"]
        ts = meta["regularMarketTime"]*1000
        msg = f"Dolar endeksi {number(meta['regularMarketPrice']):.3f}"
        limit = 80*H
    else:
        ts = d[0]["timestamp"]*1000
        msg = f"Bitcoin blok {int(d[0]['height'])}, {int(d[0]['tx_count'])} işlem"
        limit = 2*H
    if not 0 <= now-ts <= limit:
        raise ValueError("Zaman damgası uygun değil")
    return ts,msg


def context():
    import time
    from swing import stamp

    def fetch(key):
        try:
            with urlopen(Request(URL[key],headers={"User-Agent":"Mozilla/5.0"}),timeout=10) as res:
                raw = res.read(1000000)
            ts,msg = parse(key,raw,int(time.time()*1000))
            return dict(ok=True,time=stamp(ts),text=msg,url=URL[key])
        except Exception as exc:
            return dict(ok=False,text=str(exc),url=URL[key])

    with ThreadPoolExecutor(5) as pool:
        return dict(zip(URL,pool.map(fetch,URL)))
