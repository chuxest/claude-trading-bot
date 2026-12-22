"""ARGUS 0.5 | On-demand, research only."""
import argparse
from watch import watch
from response import parse_time, timeline
import json
from pathlib import Path
import time

from market import load, SYMBOLS, number
from panel import codex, evaluate, veto
from sources import context


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbols",nargs="+",choices=SYMBOLS,default=SYMBOLS[:2])
    parser.add_argument("--capital",type=float,default=100)
    parser.add_argument("--cost-bps",type=float,default=15)
    parser.add_argument("--log",type=Path)
    parser.add_argument("--ai",action="store_true",help="Use 3 Codex calls per symbol")
    parser.add_argument("--offline-context",action="store_true",help="Only query Binance")
    parser.add_argument("--position", nargs=3, metavar=("SIDE", "PRICE", "ISO_TIME"),
                        help="Research an assumed open position for one symbol, with timezone")
    args = parser.parse_args()
    if args.position:
        direction, raw_price, when = args.position
        if len(args.symbols) != 1 or direction not in ("LONG", "SHORT"):
            parser.error("Tek sembol ve LONG veya SHORT gerekli")
        try:
            at = parse_time(when)
            price = number(raw_price)
            if price <= 0:
                raise ValueError("Giriş fiyatı pozitif olmalı")
        except ValueError as exc:
            parser.error(str(exc))
    if number(args.capital)<=0 or number(args.cost_bps)<0:
        parser.error("Bütçe veya maliyet geçersiz")
    sources = {} if args.offline_context else context()
    failed = False
    for sym in args.symbols:
        try:
            data = load(sym)
            report = evaluate(data,args.capital,args.cost_bps,codex if args.ai else None,sources)
            report.update(version=5,profile=watch(data))
            if args.position:
                report["position_review"] = timeline(
                    data["bars"]["4h"], 1 if direction == "LONG" else -1, price, at)
            if time.time()*1000-data["now"]>180000:
                veto(report,"Analiz üç dakikayı aştı, yeniden veri gerekiyor")
            failed |= any("error" in x for x in report["panel"].values())
        except Exception as exc:
            failed = True
            report = dict(version=5,symbol=sym,decision="VERİ HATASI • BEKLE",
                          error=f"{type(exc).__name__} {exc}",plan=None)
        print(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))
        if args.log:
            with args.log.open("a",encoding="utf8") as out:
                print(json.dumps(report,ensure_ascii=False,allow_nan=False),file=out)
    return int(failed)


if __name__=="__main__":
    raise SystemExit(main())
