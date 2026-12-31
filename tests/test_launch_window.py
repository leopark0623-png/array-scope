"""Independent lower bound via sets of cuts that defeat each possible suffix."""
from collections import defaultdict
import subprocess
import unittest

from examples.launch_window import (ATLAS, BIN, CUTS, PERIOD, ROOT, TRAIN,
                                    compile_plans, embedded, launches, lower_bounds,
                                    replay, stationary, table)
from examples.calendar_switch import batch, timeline
from test_pause_revision import oracle


class LaunchWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()
        cls.data = embedded(ATLAS)

    def test_minimax_certificate(self):
        p = self.data['shared']
        self.assertEqual((p['sample'],p['peak'],p['frozen']),(18,572,746))
        ideal,(compiled,) = compile_plans(self.c,[(18,18,BIN,0)],adjacent=True)
        self.assertEqual(compiled,p)
        # Reject a one-clock improvement by exhausting all possible prefixes.
        fail = defaultdict(int)
        worst = defaultdict(int)
        for i,phase in enumerate(TRAIN):
            best,plans,losses = oracle(self.c,phase)
            self.assertEqual(best,ideal[63*i:63*(i+1)])
            for path,row in zip(plans,losses):
                worst[path] = max(worst[path],max(row))
                fail[path] |= sum(1 << (63*i+j) for j,x in enumerate(row) if x>571)
        self.assertEqual(min((v,k) for k,v in worst.items()),(746,(26,45,50)))
        groups = defaultdict(list)
        for path in plans:
            groups[tuple(j for j in path if j<=18)].append(path)
        for prefix,choices in groups.items():
            if len(choices)==1:
                self.assertTrue(fail[choices[0]])
                continue
            masks = defaultdict(int)
            for i,phase in enumerate(TRAIN):
                for cut in CUTS:
                    rows = batch(self.c,1,cut)
                    t = timeline(rows,phase,True,choices[0])[17][1]
                    for e in range(-2,3):
                        masks[(t+e)//BIN] |= 1 << (63*i+cut-2)
            self.assertTrue(any(all(mask & fail[path] for path in choices)
                                for mask in masks.values()),prefix)

    def test_launch_equivalence(self):
        starts = launches(self.c[1])
        self.assertEqual(self.data['starts'],starts)
        q = [(p+t)%PERIOD for p,t in enumerate(starts)]
        self.assertEqual(len(set(q)),228)
        self.assertEqual(sum(v in self.data['trained'] for v in q),58)
        for a,b in [(2014,2017),(2018,2016)]:
            self.assertEqual(q[a],q[b])
            for c in CUTS:
                for key in ('old','shared'):
                    for e in range(-2,3):
                        x,y = (replay(self.c,self.data[key],c,e,phase=p) for p in (a,b))
                        self.assertEqual(x[1:],y[1:])
                        self.assertEqual(x[0]-starts[a],y[0]-starts[b])
        self.assertNotIn(q[2013],self.data['trained'])
        self.assertNotIn(q[2022],self.data['trained'])

    def test_flight(self):
        for phase,cut,e,key,elapsed,loss in [
            (2015,15,0,'old',58953,1452),(2015,15,0,'shared',57971,470),
            (2015,20,-2,'shared',58247,572),(300,2,-2,'shared',59108,1704),
            (2013,16,2,'shared',58783,1280)]:
            t,_,_ = replay(self.c,self.data[key],cut,e,True,phase=phase)
            self.assertEqual(t,elapsed)
            start = self.data['starts'][phase]
            lower = lower_bounds(self.data['warm'],cut)
            self.assertEqual(t-start-lower[(phase+start)%PERIOD],loss)

    def test_unseen_bin(self):
        policy = self.data['shared']
        elapsed,plan,t = replay(self.c,policy,13,-2,True,phase=862)
        self.assertNotIn(str(t//BIN),policy['branches'])
        self.assertEqual((elapsed,plan,t),(58186,[26,45,50],908))

    def test_wrap_and_rejection(self):
        for phase in (0,PERIOD-1):
            ideal,(p,) = compile_plans(self.c,[(3,3,16,0)],True,phase,adjacent=True)
            self.assertEqual(len(ideal),6)
            for i in range(3):
                base = (phase+i-1)%PERIOD
                expected,_ = compile_plans(self.c,[],True,base)
                self.assertEqual(ideal[2*i:2*i+2],expected)
                for j,c in enumerate((2,64)):
                    for e in range(-2,3):
                        t,_,_ = replay(self.c,p,c,e,phase=base)
                        self.assertLessEqual(t-expected[j],p['peak'])
        for args in [('--unknown',),('--adjacent','--adjacent')]:
            self.assertEqual(subprocess.run([ROOT/'build/pause-revision',*args],input=b'').returncode,2)
        for phase in (-1,PERIOD):
            with self.assertRaises(subprocess.CalledProcessError):
                compile_plans(self.c,[],True,phase,adjacent=True)
