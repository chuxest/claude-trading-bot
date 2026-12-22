"""Read-only position research. The source of every decision is a closed 4h bar."""
from datetime import datetime
from statistics import mean

from market import H, number
from swing import SIDE, stamp
from sweep import wilder

STEP = 4 * H
RECOVERY = 10
ENTRY_BAND = .25
MIN_REL_VOLUME = 1.2
MAX_STEP = 6
WATCH_BARS = 3


def parse_time(value):
    when = datetime.fromisoformat(value)
    if when.tzinfo is None:
        raise ValueError("Saat dilimi gerekli, örnek 2026-06-02T19:00:00+03:00")
    return int(when.timestamp() * 1000)


def frames(bars):
    """Precompute backward-looking features, keyed by exclusive UTC close time."""
    rsi = wilder(bars)
    out = {}
    for i in range(20, len(bars)):
        x = bars[i]
        prev = bars[i-1]
        avg = mean(y["v"] for y in bars[i-20:i])
        atr = mean(max(b["h"], a["c"]) - min(b["l"], a["c"])
                   for a, b in zip(bars[i-14:i], bars[i-13:i+1]))
        if x["end"] % STEP or x["end"] - prev["end"] != STEP:
            raise ValueError("4 saatlik kapanış eksik")
        if not (0 <= x["b"] <= x["v"] and min(atr, avg, x["v"]) > 0):
            raise ValueError("ATR veya hacim geçersiz")
        out[x["end"]] = dict(x, rsi=rsi[i], atr=atr, relative=x["v"]/avg,
                             buy=x["b"]/x["v"])
    return out


class Response:
    """Study the original side, then watch for independent evidence after exit."""
    def __init__(self, side, price, at, data):
        if side not in (-1, 1) or number(price) <= 0:
            raise ValueError("Yön veya giriş geçersiz")
        anchor = at // STEP * STEP
        if anchor not in data:
            raise ValueError("Giriş öncesi yeterli mum yok")
        self.side, self.price = side, number(price)
        self.base = self.prev = data[anchor]
        self.worst = side * self.base["rsi"]
        self.steps = 0
        self.exit = None
        self.done = False

    def update(self, bar):
        if self.done or bar["end"] != self.prev["end"] + STEP:
            raise ValueError("Sırasız veya kapanmış izleme")
        s, prev = self.side, self.prev
        self.prev = bar
        signed = s * bar["rsi"]
        self.worst = min(self.worst, signed)
        rebound = signed - self.worst
        progress = s * (bar["c"] - self.price) / self.base["atr"]
        change = signed - s * prev["rsi"]
        move = s * (bar["c"] - prev["c"])
        aligned = 0 < change <= MAX_STEP and move > 0
        self.steps = self.steps + 1 if aligned else 0
        flow = s * (bar["buy"] - .5)
        supported = (self.steps >= 2 and flow > 0 and bar["relative"] >= MIN_REL_VOLUME
                     and bar["v"] * (.5 + flow) > prev["v"] * (.5 + s * (prev["buy"] - .5)))
        measures = dict(time=stamp(bar["end"]), close=bar["c"], rsi=bar["rsi"],
                        points_from_entry=signed-s*self.base["rsi"], rebound=rebound,
                        price_atr=progress, price_return=s*(bar["c"]/self.price-1),
                        relative_volume=bar["relative"], volume_change=bar["v"]/prev["v"]-1,
                        buy_share=bar["buy"], aligned_steps=self.steps,
                        volume=bar["v"], preceding_low=prev["l"], preceding_high=prev["h"],
                        supported=supported, opposite_bias=None)

        # Normalise RSI so a lower value always means the trade moved against us.
        worst_rsi = self.worst if s == 1 else 100 + self.worst
        current_rsi = bar["rsi"] if s == 1 else 100 - bar["rsi"]
        if self.exit is not None:
            # Only AFTER an exit observation. Never open or size an opposite trade.
            invalid = bar["c"] > self.exit["h"] if s == 1 else bar["c"] < self.exit["l"]
            broken = bar["c"] < prev["l"] if s == 1 else bar["c"] > prev["h"]
            opposing = bar["v"] * (.5 - flow)
            prior = prev["v"] * (.5 - s * (prev["buy"] - .5))
            if invalid:
                event = "cancel"
            elif (broken and change < 0 and bar["v"] > prev["v"]
                  and opposing > prior and flow < 0):
                event = "counter_bias"
                measures["opposite_bias"] = SIDE[-s]
            elif bar["end"] >= self.exit["end"] + WATCH_BARS * STEP:
                event = "expired"
            else:
                event = "wait_counter"
            self.done = event != "wait_counter"
        elif supported:
            event = "supported"
        elif (worst_rsi <= 30 and rebound >= RECOVERY and current_rsi >= 25
              and abs(progress) <= ENTRY_BAND):
            self.exit = bar
            event = "exit_review"
        else:
            event = "observe"
        return dict(measures, event=event)


def timeline(bars, side, price, at):
    """Counterfactual assuming the position was still open. No account access."""
    data = frames(bars)
    if not data or at >= max(data):
        raise ValueError("Girişten sonra kapanmış 4 saatlik mum yok")
    manager = Response(side, price, at, data)
    events = []
    for t, x in data.items():
        if t > at:
            events.append(manager.update(x))
            if manager.done:
                break
    return dict(side=SIDE[side], entry=price, time=stamp(at), reference_only=True,
                thresholds=dict(recovery_points=RECOVERY, near_atr=ENTRY_BAND,
                                gradual_step=MAX_STEP, relative_volume=MIN_REL_VOLUME,
                                follow_up_bars=WATCH_BARS),
                base_rsi=manager.base["rsi"], base_atr=manager.base["atr"],
                last_close=stamp(max(data)), timeline=events)


if __name__ == "__main__":
    import json
    from archive import history, utc

    data, _ = history("BTCUSDT", utc("2023-12-22"), utc("2026-12-22"), ".history")
    example = timeline(data, 1, 67274, parse_time("2026-06-02T19:00:00+03:00"))
    print(json.dumps(example, ensure_ascii=False, indent=2))
