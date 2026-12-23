"""End-to-end checks for conflicting duplicate deadlines."""
from dataclasses import replace
import random
import subprocess
import unittest

from examples.pair_study import Case, capture, classify, schedules, sources
from verify.watch import check
from test_model import EXE

BASE = Case(2,2,'00001',5,14,'pool','double',12,1,11,1)


class PairTests(unittest.TestCase):
    def test_occupied_port(self):
        _,t,q,g = next(capture(EXE,[BASE]))
        self.assertEqual(t,62)
        self.assertGreaterEqual(q,t)
        self.assertEqual(sources(g),(4,9))
        self.assertEqual(list(schedules(BASE,4,9)),[(15,20),(15,21),(16,20),(16,21)])
        self.assertEqual(g[g.index('reset 14')+1], 'hold-copy 0 0 0 0 -128 1 127')
        self.assertEqual(g[g.index('tick 19')-2], 'discard 0 0 0 0 -128 1 127')
        self.assertEqual(g[g.index('tick 20')-2], 'hold-copy 0 1 0 0 -91 1 108')
        i = g.index('tick 16')-1
        for bad in ('hold-copy 0 1 0 0 -91 1 108','take 0 0 0 0 -128 1 127','reset 16'):
            with self.assertRaisesRegex(ValueError,'clock 16:'):
                check(BASE,g[:i]+[bad]+g[i+1:])

    def test_only_b_and_either(self):
        earlier = replace(BASE,second=13)
        reverse = Case(2,2,'00101',3,12,'pool','double',6,1,6,1)
        runs = list(capture(EXE,[earlier,reverse]))
        for (c,t,_,g),want in zip(runs,[(57,'either'),(32,'only_B')],strict=True):
            self.assertEqual((t,classify(c,g)),want)
        self.assertIn('discard 0 1 0 0 -91 1 108',runs[0][-1])
        self.assertEqual(list(schedules(reverse,4,7)),[(10,8),(10,9)])

    def test_impossible_and_batch_recovery(self):
        for c in (replace(BASE,lifetime=6,echo_delay=1,second=10),
                  replace(BASE,lifetime=1,echo_delay=1)):
            bad,good = capture(EXE,[c,BASE])
            self.assertIsNone(bad[1])
            self.assertEqual(bad[3][-1],'impossible')
            self.assertEqual(good[1],62)
            with self.assertRaises(ValueError):
                check(c,bad[3][:-1]+['end 62 -30728'])
            with self.assertRaises(ValueError):
                check(BASE,bad[3])

    def test_current_ready_is_necessary_for_universal_success(self):
        # Same history through 9. Only one trace has a handshake at 10.
        cases = [replace(BASE,second=13,mask=''.join(
            '1' if t in (4,9,r,24) else '0' for t in range(25))) for r in (10,19)]
        a,b = capture(EXE,cases)
        ga,gb = a[3],b[3]
        self.assertEqual(ga[:ga.index('tick 9')+1],gb[:gb.index('tick 9')+1])
        self.assertEqual(sources(ga),sources(gb))
        self.assertEqual(sources(ga),(4,9))
        self.assertEqual(list(schedules(cases[0],4,9)),[(15,10),(16,10)])
        self.assertEqual(list(schedules(cases[1],4,9)),[(15,20),(15,21),(16,20),(16,21)])
        self.assertTrue(ga[ga.index('tick 9')+1].startswith('discard '))
        self.assertEqual(gb[gb.index('tick 9')+1],'wait credit')
        self.assertEqual((a[1],b[1]),(63,72))

    def test_tail_and_width(self):
        cases = [Case(2,2,'1',0,1,'pool','single',64,b,64,64) for b in range(4)]
        for _,t,q,g in capture(EXE,cases):
            self.assertGreater(q,t)
            self.assertEqual(sum(l.startswith('discard ') for l in g[g.index(f'tail {t}'):]),2)

    def test_long_stalls(self):
        rng = random.Random(7301)
        cases = []
        for _ in range(900):
            n = rng.randint(1,64)
            m = ''.join(rng.choices('01',k=n-1))+'1'
            k = rng.randint(1,64)
            a = rng.randrange(8)
            cases.append(Case(2,rng.randint(2,64),m,a,a+rng.randint(1,9),'pool',
                              rng.choice(['single','double']),k,rng.randrange(4),
                              rng.randint(1,k),rng.randint(1,k)))
        outcomes = [t is None for c,t,q,g in capture(EXE,cases)]
        self.assertEqual(len(outcomes),900)
        self.assertTrue(any(outcomes) and not all(outcomes))

    def test_invalid_modes(self):
        for opts in [dict(second_delay=-1),dict(second_delay=True),dict(second_delay=13),
                     dict(echo_delay=0),dict(policy='cyclic')]:
            with self.assertRaises(ValueError):
                replace(BASE,**opts)
        for tail in ['pool single 2 1 1 0','pool double 2 0 0 1','cyclic single 2 0 1 2',
                     'pool double 4 0 1 5','pool double 2 1 2 1 x']:
            p = subprocess.run([EXE.with_name('watch')],input='2 3 1 0 1 '+tail+'\n',
                               capture_output=True,text=True)
            self.assertEqual(p.returncode,2)
