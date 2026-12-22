import unittest
from sweep import inspect, wilder, zones
from panel import evaluate
from test_swing import sample
from compare import study


def example(short=False):
    d=sample()
    a=d["bars"]["4h"]
    for i,x in enumerate(a):
        c=200-i*.25
        x.update(c=c,o=c,l=c-.5,h=c+.5,v=100,b=50)
    a[-9]["l"]=171
    a[-1].update(l=170,h=179,c=178,v=130)
    if short:
        for x in a:
            x.update(o=400-x["o"],c=400-x["c"],h=400-x["l"],l=400-x["h"])
    d["mark"]=a[-1]["c"]
    return d


class Sweeps(unittest.TestCase):
    def test_rsi(self):
        for seq,expected in [(range(20),100),(range(20,0,-1),0),([2]*20,50)]:
            self.assertEqual(wilder([{"c":x} for x in seq])[-1],expected)
        values=wilder([{"c":x} for x in [1,2,1,2,1]],2)
        self.assertEqual(values,[None,None,50,75,37.5])

    def test_both_directions(self):
        for short in [True,False]:
            r=evaluate(example(short),100,15)
            self.assertEqual(r["strategy"],"sweep")
            self.assertEqual(r["plan"]["direction"],"SHORT" if short else "LONG")
            self.assertAlmostEqual(r["sweep"]["volume_ratio"],1.3)

    def test_no_reclaim(self):
        a=example()["bars"]["4h"]
        a[-1]["c"]=170.5
        self.assertEqual(inspect(a)["side"],0)

    def test_two_sides(self):
        a=example()["bars"]["4h"]
        a[-10]["h"]=190
        a[-1]["h"]=191
        self.assertEqual(inspect(a)["side"],0)
        self.assertIn("İki taraf",inspect(a)["wait"][0])

    def test_volume_and_rsi(self):
        a=example()["bars"]["4h"]
        self.assertFalse(inspect(a,[50,51,52,53])["rsi_ok"])
        a[-1]["v"]=119
        self.assertFalse(inspect(a)["volume_ok"])

    def test_no_future_pivot(self):
        a=example()["bars"]["4h"]
        self.assertFalse(zones(a[:-8],"l",.1))
        self.assertTrue(zones(a[:-6],"l",.1))
        self.assertFalse(zones(a,"l",.1))

    def test_not_retroactive(self):
        d=example()
        a=d["bars"]["4h"]
        t=a[-1]["end"]
        for i in range(12):
            a.append(dict(a[-1],end=t+(i+1)*14400000,o=178,h=179,l=176))
        first=study(a,[],t,15)
        self.assertEqual(len(first["all"]),1)
        a.append(dict(a[-1],end=t+13*14400000,h=500))
        self.assertEqual(first["all"][0],study(a,[],t,15)["all"][0])

    def test_guard(self):
        d=example()
        d["mark"]+=1
        self.assertIsNone(evaluate(d,100,15)["plan"])
        d=example()
        d["funding"]=.01
        self.assertIsNone(evaluate(d,100,15)["plan"])
