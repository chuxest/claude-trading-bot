"""Research-only event counts. Crossings are reference points, never trades."""
from statistics import mean
from archive import history, utc
from response import Response, frames, WATCH_BARS, STEP
from swing import SIDE, stamp


def events(data, start, side, window=18, horizon=6):
    """One anchor per non-overlapping observation window; all horizons in 4h bars."""
    bars = list(data.values())
    busy_until = start-1
    for i in range(1, len(bars)-window-WATCH_BARS-horizon):
        x = bars[i]
        anchor = x["end"]
        if anchor <= busy_until or anchor < start:
            continue
        limit = 30 if side == 1 else 70
        if not (side*(x["rsi"]-limit) <= 0 < side*(bars[i-1]["rsi"]-limit)):
            continue
        manager = Response(side, x["c"], anchor, data)
        observation = dict(start=stamp(anchor), change=None, counter=None)
        deadline = i + window
        for j in range(i+1, deadline+WATCH_BARS+1):
            if j > deadline and manager.exit is None:
                break
            bar = bars[j]
            event = manager.update(bar)["event"]
            if event == "exit_review":
                observation["change"] = side*(bars[j+horizon]["c"]/bar["c"]-1)
            if event == "counter_bias":
                observation["counter"] = -side*(bars[j+horizon]["c"]/bar["c"]-1)
            if manager.done:
                break
        busy_until = anchor + STEP*(window+WATCH_BARS+horizon)
        yield observation


if __name__ == "__main__":
    start, end = utc("2023-12-22"), utc("2026-12-22")
    for symbol in ("BTCUSDT","ETHUSDT"):
        data = frames(history(symbol, start, end, ".history")[0])
        for side in (1,-1):
            records = list(events(data,start,side))
            print(symbol,SIDE[side],"anchors",len(records))
            for key in ("change","counter"):
                moves=[x[key] for x in records if x[key] is not None]
                print(key,len(moves),"positive",sum(x>0 for x in moves),
                      "avg",f"{mean(moves):+.3%}" if moves else "—")
