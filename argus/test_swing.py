import unittest
from unittest.mock import patch
from market import H, candles
from swing import analyze, history, run, sizes


def sample(side=1):
    bars=[]
    for i in range(100):
        c=200+side*i
        bars.append(dict(end=(i+1)*4*H,o=c,h=c+.5,l=c-.5,c=c,v=100,b=50+side*10))
    return dict(symbol="BTCUSDT",now=400*H,mark=c,oi24=.03,ratio=1,funding=0,
                funded=400*H,lot=dict(stepSize=".001",minQty=".001",maxQty="1000"),
                minimum="20",bars={k:list(bars) for k in ("1h","4h","1d","1w")})


class Tests(unittest.TestCase):
    def test_score(self):
        from review import score
        from swing import stamp
        bars=[dict(end=i*H,o=100,c=101) for i in range(1,51)]
        r=dict(time=stamp(1),roles={"a":["LONG",""],"b":["SHORT",""],"c":["NÖTR",""]})
        self.assertEqual(score([r],bars[:48]),{})
        result=score([r,r],bars)
        self.assertEqual(result["a"][:2],(1,1))
        self.assertEqual(result["b"][:2],(1,0))
        self.assertNotIn("c",result)

    def test_closed_only(self):
        rows=[[i*H,2,3,1,2,100,(i+1)*H-1,0,0,50] for i in range(82)]
        self.assertEqual(len(candles(rows,"1h",81*H+1)),81)
        with self.assertRaises(ValueError):
            candles(rows[:-2],"1h",81*H)
        with self.assertRaises(ValueError):
            candles(rows[:2]+rows[3:],"1h",82*H)
        rows[0][2]="NaN"
        with self.assertRaises(ValueError):
            candles(rows,"1h",82*H)

    def test_directions(self):
        for side,name in [(1,"LONG"),(-1,"SHORT")]:
            report=analyze(sample(side))
            self.assertEqual(len(report["roles"]),14)
            plan=report["plan"]
            self.assertEqual(plan["direction"],name)
            risk=side*(plan["reference"]-plan["stop"])
            self.assertGreater(risk,0)
            self.assertAlmostEqual(side*(plan["target2R"]-plan["reference"]),2*risk)
            for row in plan["scenarios"]:
                self.assertLessEqual(row["loss"],row["budget"])

    def test_conflict(self):
        for field,value in [("oi24",-.1),("funding",.001),("mark",305),("minimum","999999")]:
            d=sample()
            d[field]=value
            self.assertIsNone(analyze(d)["plan"])
        d=sample()
        d["bars"]["1d"]=sample(-1)["bars"]["1d"]
        self.assertIsNone(analyze(d)["plan"])

    def test_size_never_rounded_up(self):
        d=sample()
        d.update(mark=45000,minimum="50")
        a,b,c=sizes(d,100,44000,0)
        self.assertIsNone(a["qty"])
        self.assertEqual(b["qty"],.002)
        self.assertEqual(c["qty"],.003)
        self.assertIsNone(sizes(d,100,44000,15)[1]["qty"])

    def test_no_lookahead(self):
        bars=sample()["bars"]["4h"]
        self.assertEqual(history(bars[:32])["LONG"]["n"],0)
        self.assertEqual(history(bars[:33])["LONG"]["n"],1)

    @patch("swing.load",side_effect=TimeoutError("test"))
    def test_no_fallback_signal(self,_):
        result=run("ETHUSDT",100,15)
        self.assertIsNone(result["plan"])
        self.assertIn("BEKLE",result["decision"])


if __name__=="__main__":
    unittest.main()
