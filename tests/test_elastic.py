"""Probe both sides of a buffered port, including invalid captures."""
from dataclasses import replace
import json
import subprocess
import unittest

from examples.elastic import HERE, WATCH, capture, example, ledger, measure
from examples.rolling_panel import times
from verify.witness import parse


def case(**changes):
    c = replace(example(6),sharing='lend_buf',mask='10',stalls=3)
    return replace(c,**changes)


def replace_first(events, prefix, text):
    result = list(events)
    i = next(i for i,e in enumerate(events) if e.startswith(prefix))
    result[i] = text
    return result


class ElasticTests(unittest.TestCase):
    def test_reset_and_deadline(self):
        c = case(shape=(1,2,1),second=6,delay=8,depth=3,lifetime=15,stalls=1)
        ev,_ = capture(c,True,1)
        counts,a,b = ledger(c,ev)
        self.assertEqual((a[0],b[0],counts['retained'],counts['tail']),(5,8,1,2))
        first_offer = times(ev)[1][0]
        self.assertEqual(first_offer,21)
        # Starting H at ingress would make a legal copy look late.
        self.assertGreater(first_offer,a[0]+c.lifetime)
        self.assertLessEqual(first_offer,b[0]+c.lifetime)
        self.assertEqual(ev[-1],'end 23 -25184')
        for op in ('old','drop'):
            with self.assertRaisesRegex(ValueError,'unstable receiver'):
                ledger(c,replace_first(ev,op+' ',op+' 0 0 0 0 -126 2 126'))
        with self.assertRaisesRegex(ValueError,'stage payload'):
            ledger(c,replace_first(ev,'admit ','admit 0 0 0 0 -126 2 126'))
        with self.assertRaisesRegex(ValueError,'reset handshake'):
            i = ev.index('reset 6')
            ledger(c,ev[:i]+['admit 0 0 0 0 -127 2 126']+ev[i:])

    def test_id_window(self):
        c = case(second=11,depth=2,delay=2,stalls=1)
        ev,_ = capture(c,True,1)
        _,a,b = ledger(c,ev)
        self.assertEqual((a[0],b[0]),(7,8))
        i = ev.index('tick 27')
        self.assertEqual(ev[i-1],'wait reuse')
        # 27 is exactly admission + H. The ID remains illegal until 28.
        bad = ev.copy()
        bad[i-1] = 'issue 0 0 0'
        with self.assertRaisesRegex(ValueError,'early ID reuse'):
            ledger(c,bad)
        self.assertIn('issue 0 0 0',ev[i+1:ev.index('tick 28')])

    def test_no_overwrite(self):
        c = case(second=8)
        ev,_ = capture(c,True,1)
        ledger(c,ev)
        bad = replace_first(ev,'issue 0 1 0','issue 0 0 1')
        with self.assertRaisesRegex(ValueError,'slot still owned'):
            ledger(c,bad)
        i = ev.index('tick 9')
        with self.assertRaisesRegex(ValueError,'overwrite while full'):
            ledger(c,ev[:i]+['admit 0 1 0 0 -90 2 107']+ev[i:])
        with self.assertRaisesRegex(ValueError,'stage payload'):
            ledger(c,[e for e in ev if not e.startswith('admit ')])

    def test_replacement_and_signed_extremes(self):
        for mode in ('rolling_buf','lend_buf'):
            c = case(sharing=mode,data=((-128,127)*6,)*3)
            self.assertEqual(parse(c.line()),c)
            counts,_,_,out = measure(c,True,1)
            self.assertGreater(counts['replace'],0)
            self.assertEqual(out,[str(3*(128**2+127**2))])
            fast = replace(c,mask='1',delay=2)
            counts,_,_,out2 = measure(fast,False,1)
            self.assertGreater(counts['bypass'],0)
            self.assertEqual(out,out2)

    def test_requires_link(self):
        c = case()
        with self.assertRaises(ValueError):
            replace(c,shape=())
        for s in (c.line().split(' shape')[0],c.line().replace('lend_buf','greedy_buf')):
            result = subprocess.run([WATCH],input=s.strip()+'\n',capture_output=True,text=True)
            self.assertEqual(result.returncode,2)

    def test_measured_extremes(self):
        results = json.loads((HERE/'elastic.json').read_text())
        for depth in results['depth']:
            for policy,x in depth.items():
                for sample in x['examples'].values():
                    c = parse(sample['stimulus'])
                    for suffix,field in (('','before'),('_buf','after')):
                        counts,*_ = measure(replace(c,sharing=policy+suffix),sample['packed'],0)
                        self.assertEqual(counts['clocks'],sample[field])
