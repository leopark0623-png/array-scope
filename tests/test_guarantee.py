"""Bounded service with no current READY input to the selector."""
from dataclasses import replace
from itertools import product
import subprocess
import unittest

from examples.guarantee_study import Case, capture, game, stall_cap, sweep
from test_model import EXE
from verify.watch import predict, check

BASE = Case(2,2,'00001',5,14,'pool','double',12,1,11,1,4,1)


class GuaranteeTests(unittest.TestCase):
    def test_minimax(self):
        panel = sweep(EXE)
        self.assertEqual([sum(r[i] for r in panel.values()) for i in range(4)],
                         [37012,15294,302,2832])

    def test_order_gap(self):
        # Increasing the gap gives A less time but can move its release
        # earlier relative to B. The safe regions need not be connected.
        self.assertEqual([game(g,20,11,1,12,2) for g in range(1,20)],
            [(False,True,True)]*4+[(False,False,False)]+
            [(True,False,True)]*12+[(False,False,False)]*2)

    def test_outcomes_are_distinct(self):
        no = replace(BASE,stalls=5)
        conflict = replace(BASE,second=10,lifetime=6,echo_delay=1,stalls=-1,resets=0)
        a,b,c = capture(EXE,[no,conflict,BASE])
        self.assertEqual(a[-1][-1],'unproven')
        self.assertEqual(b[-1][-1],'impossible')
        self.assertEqual(c[1],62)
        self.assertIn('discard 0 1 0 0 -91 1 108',c[-1])
        with self.assertRaises(ValueError):
            check(no,a[-1][:-1]+['impossible'])

    def test_broken_promises(self):
        for c,reason in [(replace(BASE,resets=0),'reset'),(replace(BASE,stalls=3),'stall'),
                         (replace(BASE,earliest=True),'stall')]:
            # With B first, reset 14 removes the next handshake and the
            # stalled packet survives reset. Its low count must survive too.
            with self.assertRaisesRegex(ValueError,reason+' limit exceeded'):
                list(predict(c))
            run = subprocess.run([EXE.with_name('watch')],input=c.line(),
                                 capture_output=True,text=True)
            self.assertEqual(run.returncode,2)
            self.assertIn(reason+' limit exceeded',run.stderr)
            self.assertNotIn('end ',run.stdout)

    def test_same_offer_before_ready(self):
        # Two masks agree through clock 9. Clock 10 is low in only one.
        for early in [True,False]:
            cases = [replace(BASE,second=13,lifetime=20,stalls=6,earliest=early,
                             mask='0000100001'+bit+'1111') for bit in '01']
            x,y = [g for _,_,_,g in capture(EXE,cases)]
            i=x.index('tick 9')+1
            self.assertEqual(x[:i],y[:i])
            if early:
                self.assertEqual(x[i],'hold-copy 0 1 0 0 -91 1 108')
                self.assertEqual(y[i],'discard 0 1 0 0 -91 1 108')
            else:
                self.assertEqual(x[i],y[i])
                self.assertEqual(x[i],'wait credit')

    def test_pair_costs(self):
        for m,a,b,s,times in [('00011',4,9,6,[36,31]),('10111',7,16,1,[36,40])]:
            self.assertEqual(stall_cap(m),s)
            jobs = [Case(2,16,m,a,b,'pool','double',20,1,11,1,s,2,e) for e in [False,True]]
            self.assertEqual([t for _,t,_,_ in capture(EXE,jobs)],times)

    def test_edges(self):
        self.assertEqual(game(1,2,1,1,0,0),(True,False,True))
        self.assertFalse(game(1,64,1,1,64,64)[2])
        cases = [Case(2,3,'1',0,1,'pool','single',64,b,64,64,0,0,e)
                 for b,e in product(range(4),(False,True))]
        for _,t,q,g in capture(EXE,cases):
            self.assertLessEqual(t,q)
            edges = [int(g[i+1].split()[1]) for i,l in enumerate(g) if l.startswith("discard ")]
            self.assertEqual(edges,[70,71])
            self.assertEqual(sum(l.startswith('discard ') for l in g),2)

    def test_invalid(self):
        for m in ('','00000','01x','1'*65,None):
            with self.assertRaises(ValueError):
                stall_cap(m)
        for fields in [dict(stalls=-2),dict(resets=-1),dict(stalls=65),dict(resets=65),
                       dict(second_delay=0),dict(earliest=1),dict(stalls=True)]:
            with self.assertRaises(ValueError):
                replace(BASE,**fields)
        for args in ('bound 1','early 1 -1','bound -1 0','bound 65 2','later 0 0','early 1 2 x'):
            p = subprocess.run([EXE.with_name('watch')],text=True,capture_output=True,
                               input=BASE.line().split('bound')[0]+args+'\n')
            self.assertEqual(p.returncode,2)
        for line in ('1 2 1 1 1','1 2 1 1 1 1 x','0 2 1 1 1 1','1 65 1 1 1 1',
                     '1 2 3 1 1 1','1 2 1 1 1 -1'):
            p = subprocess.run([EXE.with_name('guarantee')],text=True,capture_output=True,
                               input=line+'\n')
            self.assertEqual(p.returncode,2)
