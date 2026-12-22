import unittest
from market import H
from response_events import events
from profile_study import manage
from response import Response, STEP, frames, timeline, parse_time


def bar(i, rsi, close, volume=100, buy=.5, relative=1):
    return dict(end=i*STEP, c=close, h=close+1, l=close-1, v=volume,
                buy=buy, rsi=rsi, relative=relative, atr=4)


def start(direction=1):
    return Response(direction,100,0,{0:bar(0,14 if direction==1 else 86,100)})


class ManagementTests(unittest.TestCase):
    def test_exit_then_wait_then_bias(self):
        m=start()
        m.update(bar(1,11,97))
        first=m.update(bar(2,26,99.9,120,.54,1.6))
        self.assertEqual(first["event"],"exit_review")
        self.assertIsNone(first["opposite_bias"])
        self.assertEqual(m.update(bar(3,25,99,80,.47))["event"],"wait_counter")
        self.assertEqual(m.update(bar(4,22,97,110,.46))["opposite_bias"],"SHORT")

    def test_mirror(self):
        m=start(-1)
        self.assertEqual(m.update(bar(1,75,100))["event"],"exit_review")
        self.assertEqual(m.update(bar(2,78,102,130,.55))["opposite_bias"],"LONG")

    def test_separate_volume_and_price_requirements(self):
        for x in [bar(2,23,98,90,.4),bar(2,23,98,130,.55),
                  bar(2,23,100,130,.4),bar(2,27,98,130,.4)]:
            m=start()
            m.update(bar(1,25,100))
            self.assertIsNone(m.update(x)["opposite_bias"])

    def test_steady_supported_move(self):
        m=start()
        m.update(bar(1,20,100.3,100,.51))
        self.assertEqual(m.update(bar(2,25,100.8,135,.56,1.35))["event"],"supported")

    def test_beyond_entry_band(self):
        for price in (96,105):
            self.assertEqual(start().update(bar(1,26,price))["event"],"observe")

    def test_expiry_and_invalidation(self):
        m=start()
        m.update(bar(1,25,100))
        self.assertEqual(m.update(bar(2,30,102))["event"],"cancel")
        m=start()
        m.update(bar(1,25,100))
        for i in (2,3,4):
            result=m.update(bar(i,25,100))
        self.assertEqual(result["event"],"expired")

    def test_stop_first_and_no_same_bar_fill(self):
        context={0:bar(0,14,100),STEP:bar(1,26,100)}
        bars=[dict(end=i*H,o=100,h=101,l=99,c=100) for i in range(1,6)]
        bars[-1]["o"]=99.6
        c=dict(side=1,stop=95,target=120,deep=False)
        fund=[dict(fundingTime=STEP,markPrice=100,fundingRate=.0001)]
        trade=manage(bars,0,100,c,{},fund,limit=5,context=context)
        self.assertEqual(trade["why"],"weak_recovery")
        self.assertAlmostEqual(trade["net"],-.0056)
        bars[3]["l"]=94
        self.assertEqual(manage(bars,0,100,c,{},fund,limit=5,context=context)["why"],"stop")

    def test_events_are_measured_from_distinct_times(self):
        rows = [bar(i,50,100) for i in range(35)]
        rows[1] = bar(1,14,100)
        rows[2] = bar(2,26,100)
        rows[3] = bar(3,22,98,150,.40)
        rows[8] = bar(8,21,95)
        rows[9] = bar(9,20,94)
        data={x["end"]:x for x in rows}
        obs=list(events(data,STEP,1))
        self.assertEqual(len(obs),1)
        self.assertAlmostEqual(obs[0]["change"],-.05)
        self.assertAlmostEqual(obs[0]["counter"],4/98)

    def test_prefix_and_timestamps(self):
        bars=[dict(end=i*STEP,o=90,h=101,l=89,c=90+i%10,v=100,b=51)
              for i in range(1,61)]
        self.assertEqual(frames(bars[:50])[50*STEP],frames(bars)[50*STEP])
        self.assertEqual(timeline(bars,1,95,50*STEP+H)["base_rsi"],frames(bars)[50*STEP]["rsi"])
        with self.assertRaises(ValueError):
            timeline(bars,1,95,60*STEP)
        with self.assertRaises(ValueError):
            parse_time("2026-06-02T19:00:00")
        with self.assertRaises(ValueError):
            start().update(bar(2,50,100))
