import unittest
from market import H
from profile_study import manage
from watch import volume_context,volume,confirmed_path,wick_order,setup4,retest
from test_swing import sample


class WatchTests(unittest.TestCase):
    def test_high_but_falling(self):
        a=[dict(v=10,c=100)]*120+[dict(v=100-i,c=100-i) for i in range(4)]
        v=volume_context(a)
        self.assertGreater(v["relative20"],1)
        self.assertTrue(v["falling3"])
        self.assertLess(v["price_change3"],0)

    def test_thresholds(self):
        b=sample()["bars"]["4h"]
        self.assertEqual(setup4(b,[31,30,34])["side"],1)
        self.assertTrue(setup4(b,[80,71,70])["deep"])
        self.assertFalse(setup4(b,[40,60,50])["side"])

    def test_early(self):
        h=[dict(o=101,c=100,v=100 if i<17 else 50,end=i*H,h=102,l=99) for i in range(20)]
        s=dict(side=1,deep=True,atr=4,low=[dict(low=94,high=96,anchor=95)],
               high=[dict(low=109,high=111,anchor=110)])
        c=wick_order(s,h)
        self.assertEqual(c["stop"],93)
        self.assertTrue(confirmed_path(c,dict(l=93.8,c=96)))
        self.assertFalse(confirmed_path(c,dict(l=93.8,c=95)))

    def test_exit(self):
        h=[dict(o=100,c=101,h=102,l=99,end=H),dict(o=101,c=100,h=102,l=99,end=2*H)]
        c=dict(side=1,stop=95,target=120,deep=False)
        v=manage(h,0,100,c,{H:65},[],limit=2)
        self.assertEqual(v["why"],"protected")
        self.assertAlmostEqual(v["net"],0)
        h[0]["c"]=99
        self.assertEqual(manage(h,0,100,c,{H:65},[],limit=2)["why"],"stalled")

    def test_retest(self):
        h=[dict(h=101,l=99,o=100,c=100)]*2+[dict(h=105,l=103,o=103,c=104)]
        self.assertEqual(retest(h,1),("FVG",102))
