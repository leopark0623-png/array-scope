"""Same bandwidth, different serializer order. Verify identities and latency limits."""
from dataclasses import replace
from itertools import product
import subprocess
import unittest

from examples.oldest_study import ages, replay
from examples.queue_study import account, capture, sources
from test_model import EXE
from test_queue import CASE, clocks
from verify.watch import check


class OldestTests(unittest.TestCase):
    def test_bypass_and_penalty(self):
        (fifo,ready),(early,late) = replay(EXE)
        self.assertEqual([r['collected'][0] for r in (fifo,ready,early,late)],[60,33,37,36])
        self.assertEqual(ready['age'],dict(take=4,drop=37,wait=0))
        self.assertEqual(ready['clocks'][58][1][:2],['select 1 0 0','beat 4 1'])
        self.assertEqual([b-a for a,b in zip(early['costs'],late['costs'])],[-7,0,-1,13,0])
        held = [next(e for e in late['clocks'][i][1] if e.startswith('hold '))
                for i in (33,34,35)]
        self.assertEqual(len(set(held)),1)
        self.assertIn(held[0].replace('hold','take'),late['clocks'][36][1])

    def test_no_preemption_across_reset(self):
        # Issue 18 becomes ready at 21. Issue 19 already owns beats 20 through 23.
        c = replace(CASE,delay=4,mask='1',stalls=0,shift=-3,oldest=True,depth=4,width=1)
        _,_,_,lines = next(capture(EXE,[c]))
        rows = list(clocks(lines))
        self.assertIn('issue 0 0 1',rows[18])
        self.assertIn('issue 0 1 0',rows[19])
        self.assertEqual(rows[20][0],'select 0 1 0')
        self.assertEqual([rows[t][0] for t in (21,22,23)],['beat 1 2']*3)
        self.assertEqual(rows[24][0],'select 0 0 1')
        self.assertEqual(ages(c,lines)['drop'],7)

    def test_admission_moves(self):
        c = replace(CASE,delay=13,mask='0001111',shift=-3)
        a,b = capture(EXE,[c,replace(c,oldest=True)])
        self.assertEqual((a[1],b[1]),(None,115))
        self.assertEqual((sources(a[3]),sources(b[3])),((10,31),(10,20)))

    def test_damage(self):
        c = replace(CASE,oldest=True)
        _,_,_,lines = next(capture(EXE,[c]))
        index = lines.index('tick 32')+1
        self.assertEqual(lines[index],'select 0 0 0')
        for wrong in ('select 1 0 0','select 0 0 1','beat 2 2'):
            damaged = lines.copy()
            damaged[index] = wrong
            with self.assertRaisesRegex(ValueError,'clock 33'):
                check(c,damaged)
            with self.assertRaises(ValueError):
                ages(c,damaged)
        damaged = lines.copy()
        damaged.insert(index,lines[index])
        with self.assertRaisesRegex(ValueError,'bad selection'):
            ages(c,damaged)

    def test_limits_and_one_entry(self):
        cases = (replace(CASE,depth=d,width=w,delay=delay,sharing=p,oldest=flag)
                 for d,w,delay,p,flag in product(range(1,5),range(1,5),(2,64),
                                                 ('','greedy','fill','credit'),(False,True)))
        runs = iter(capture(EXE,cases))
        for c,_,_,x in runs:
            other,t,_,y = next(runs)
            if c.depth==1:
                self.assertEqual(x,[l for l in y if not l.startswith('select ')])
            if t is not None:
                self.assertLessEqual(account(other,y),c.depth)
                ages(other,y)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            replace(CASE,oldest=1)
        with self.assertRaises(ValueError):
            replace(CASE,oldest=True,depth=0,width=0)
        for tail in ('oldest 0 2','oldest 2 5','oldest 2','oldest 1 1 x','newest 2 4'):
            line = CASE.line().split('fifo')[0]+tail+'\n'
            p = subprocess.run([EXE.with_name('watch')],input=line,text=True,capture_output=True)
            self.assertEqual(p.returncode,2)
