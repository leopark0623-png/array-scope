"""Decision visibility, timing split, counterexamples and malformed requests."""
from itertools import product
import subprocess
import unittest

from examples.phase_policy import (BINARY, CAL, STABLE, TEST, ceilings, d, evidence,
                                   probe_key, reference, replay)
from examples.phase_probe import MATRIX
from examples.panel_restart import grant
from verify.phase_learning import Adaptive


class ProbePolicyTest(unittest.TestCase):
    def test_split(self):
        for train,test in zip(CAL,TEST):
            self.assertTrue(set(train).isdisjoint(test))
        for m in TEST[0]:
            self.assertEqual([grant(4,('10',m),d.DEMO,MATRIX,t) for t in (0,14)],[13,27])
            for old in CAL[0]:
                self.assertFalse(any((old*64).startswith((m[i:]+m[:i])*4) for i in range(len(m))))

    def test_same_prefix_opposite_effect(self):
        groups = {}
        for cut in (394,398):
            case = '11101',64,10,False,cut,1,'accept',1
            a,b = (replay(*case,k) for k in (0,'adaptive'))
            self.assertEqual(b.probe,394)
            prefix,key = evidence(a,10,False,'11101',1)
            self.assertEqual(key,(1,3,0,0,False,False))
            groups.setdefault(prefix,[]).append(a.commit-b.commit)
        self.assertEqual(list(groups.values()),[[80,-80]])
        self.assertEqual(ceilings(groups),(1,1,80,0))

    def test_first_decision_only(self):
        case = '011',64,27,False,100,-1,'accept',0
        row = replay(*case,'adaptive')
        self.assertEqual(row,reference(*case,0))
        self.assertEqual(row.waits,[155,475])
        self.assertEqual(replay(*case[:-1],1,'adaptive').waits,[])

    def test_delay_hides_take_not_grant(self):
        pairs = [(0,24),(24,48),(48,72),(72,100)]
        self.assertEqual(probe_key(100,36,False,0,pairs),(0,1,0,0,True,True))
        self.assertEqual(probe_key(100,36,False,1,pairs),(1,1,0,0,False,False))
        self.assertIsNone(probe_key(100,36,False,1,[(72,100)]))
        self.assertFalse(probe_key(97,33,False,0,pairs[:3]+[(72,97)])[4])

    def test_held_out(self):
        for lag in (0,1):
            for motion,commits in (((119,1),(531,489)),(STABLE,(493,531))):
                case = '11100111011',62,52,True,*motion,'accept',lag
                a,b = (replay(*case,k) for k in (0,'adaptive'))
                self.assertEqual((a.commit,b.commit,b.probe),(*commits,436))
            c = replay('001101111',47,61,False,321,1,'accept',lag,'adaptive')
            self.assertEqual((c.commit,c.probe),(481,-1) if lag else (525,317))

    def test_extra_hint_offsets(self):
        lat = [24]*64
        for p,dx in ((0,-1),(63,1)):
            lat[p] = 64
            for lag,reg,h in product((0,1),(False,True),(-1,1)):
                d.replay('011',lat,14,28,'all',MATRIX,registered=reg,avoid=(p+h)%64,
                         sensor='accept',delayed=lag,motion=(29,dx),recovery='restart',probe='adaptive')
            lat[p] = 24

    def test_false_decision_log(self):
        lat = [24]*64
        lat[10] = 64
        run = d.replay('11101',lat,14,28,'all',MATRIX,avoid=10,sensor='accept',
                       delayed=1,motion=(398,1),recovery='restart',probe='adaptive')
        for k,v in [('decision',393),('clock',-1),('policy','always'),('decision',True)]:
            bad = dict(run,probe_wait={**run['probe_wait'],k:v})
            with self.assertRaisesRegex(AssertionError,'wrong probe record'):
                d.check(bad,MATRIX,4,'11101',lat,14,28,'all','elastic',False,10,
                        'accept',1,(398,1),'restart','adaptive')

    def test_reject(self):
        lat = [24]*64
        lat[10] = 64
        for sensor,rule in [('valid','restart'),('accept','disable')]:
            with self.assertRaises(ValueError):
                Adaptive(10,sensor,1,'1',rule,False)
            flags = ['--avoid-phase','10','--learn-phase',sensor,'--latency-step','398,63',
                     '--phase-recovery',rule,'--probe-wait','adaptive']
            r = subprocess.run(d.command(4,'1',lat,14,28,'all')+flags,input=d.encode(*MATRIX)*2,
                               capture_output=True,text=True)
            self.assertNotEqual(r.returncode,0)
            self.assertIn('probe',r.stderr)
            self.assertEqual(subprocess.run([BINARY,sensor,'1',rule,'adaptive'],input=b'').returncode,2)
