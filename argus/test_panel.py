import unittest
from test_swing import sample
from market import H
from panel import evaluate, packets, patterns
from replay import settle, replay
from sources import parse


def agree(role,packet):
    return dict(view="LONG",evidence=role,invalid_if="break fails")


class PanelTests(unittest.TestCase):
    def test_blind(self):
        d = sample()
        sent = packets(d)
        self.assertNotIn("oi24",sent["flow"])
        self.assertNotIn("volume",sent["structure"])
        self.assertNotIn("ohlc",sent["derivatives"])
        self.assertNotIn("capital",str(sent))
        self.assertTrue(evaluate(d,100,15,agree)["plan"])

    def test_counter(self):
        def conflict(role,packet):
            r = agree(role,packet)
            if role=="flow":
                r["view"]="SHORT"
            return r
        r = evaluate(sample(),100,15,conflict)
        self.assertIsNone(r["plan"])
        self.assertIn("flow",r["views"]["SHORT"])
        self.assertIn("Çelişki",r["roles"]["13 Karşı tez"][1])

    def test_no_override(self):
        d = sample()
        d["oi24"]=-.02
        self.assertIsNone(evaluate(d,100,15,agree)["plan"])

    def test_errors(self):
        def timeout(*a):
            raise TimeoutError()
        for ask in (timeout,lambda *_:dict(view="LONG"),lambda *_:None):
            r = evaluate(sample(),100,15,ask)
            self.assertIsNone(r["plan"])
            self.assertIn("error",r["panel"]["flow"])

    def test_patterns(self):
        a = sample()["bars"]["4h"]
        a[-1].update(l=270,h=299,c=295,v=125)
        self.assertEqual(patterns(a)["wyckoff"],"NÖTR")
        a[-1]["h"]=296
        self.assertEqual(patterns(a)["wyckoff"],"LONG")

    def test_stop_first_and_cost(self):
        bars=[dict(o=100,h=111,l=94,c=100,end=4*H)]
        plan=dict(direction="LONG",stop=95,target2R=110)
        x=settle(plan,bars,[],15)
        self.assertEqual(x["reason"],"stop")
        self.assertAlmostEqual(x["net"],-.0515)
        bars[0].update(h=101,l=99)
        x=settle(plan,bars,[dict(fundingTime=H,markPrice=100,fundingRate=".001")],15)
        self.assertAlmostEqual(x["net"],-.0025)

    def test_future_hidden(self):
        d=sample()
        oi=[dict(timestamp=i*4*H,sumOpenInterest=i+1,longShortRatio=1) for i in range(101)]
        f=[dict(fundingTime=i*8*H,fundingRate=0,markPrice=100) for i in range(51)]
        def inspect(x,*args):
            self.assertLessEqual(x["funded"],x["now"])
            for b in x["bars"].values():
                self.assertLessEqual(b[-1]["end"],x["now"])
            return {"plan":None}
        self.assertGreater(replay(d,oi,oi,f,engine=inspect)["evaluated"],0)

    def test_cli_adapter(self):
        import json
        from pathlib import Path
        from unittest.mock import patch
        from panel import codex
        def fake(cmd,**args):
            self.assertIn("read-only",cmd)
            self.assertNotIn("capital",args["input"].decode())
            Path(cmd[cmd.index("-o")+1]).write_text(json.dumps(agree("a",{})))
        with patch("panel.subprocess.run",side_effect=fake) as runner:
            report=evaluate(sample(),100,15,codex)
            self.assertEqual(runner.call_count,3)
            self.assertTrue(report["plan"])

    def test_stale_context(self):
        raw=b'[{"timestamp":1,"height":1,"tx_count":1}]'
        with self.assertRaises(ValueError):
            parse("BTC",raw,4*H)
