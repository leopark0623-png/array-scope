"""Per-address wrap, offline ceilings, causal gating and a losing placement."""
from dataclasses import replace
from itertools import product
import subprocess
import unittest

from examples.reuse_study import Case, capture, designs, intervene, jobs, prefix, sources
from test_model import EXE
from verify.watch import check

BASE = Case(2,8,'10111',7,16,'pool','double',20,1,11,1,1,2,True,'greedy')


class ReuseTests(unittest.TestCase):
    def test_intervention(self):
        reserve = replace(BASE,sharing='')
        group = list(capture(EXE,[reserve,BASE,replace(BASE,caps=(3,2)),
                                  replace(BASE,extra=9),replace(BASE,sharing='credit')]))
        self.assertEqual([t for _,t,_,_ in group],[27,37,27,28,27])
        self.assertEqual([prefix(g) for _,_,_,g in group[:4]],[(3,2),(3,4),(3,2),(3,4)])
        self.assertEqual([g.count('wait reuse') for _,_,_,g in group[:4]],[1,11,1,2])
        result = intervene(EXE,[(BASE,sources(group[0][3]),(3,2),27,37,2,10)])
        self.assertEqual(result[2,1]['cap_equal'],1)

    def test_losing_placement(self):
        c = replace(BASE,delay=16,mask='11000',stalls=6)
        a,b = capture(EXE,[c,replace(c,extra=9)])
        self.assertEqual((a[1],b[1]),(38,39))
        self.assertEqual((prefix(a[3]),prefix(b[3])),((3,3),(3,4)))
        self.assertEqual(b[3][b[3].index('tick 15')-1],'issue 1 0 1')

    def test_masks(self):
        cases = (replace(BASE,extra=k,sharing=policy,pattern=pattern)
                 for k,policy,pattern in product(range(16),('','fill','greedy','credit'),
                                                 ('single','double')))
        for c,t,q,g in capture(EXE,cases):
            self.assertGreaterEqual(q,t)
            for line in g:
                if line.startswith('issue '):
                    tag,slot,seq = map(int,line.split()[1:])
                    self.assertLess(seq,2+bool(c.extra & (1<<(2*tag+slot))))
        ext = replace(BASE,extra=9)
        _,_,_,lines = next(capture(EXE,[ext]))
        self.assertIn('issue 0 0 2',lines)
        with self.assertRaisesRegex(ValueError,'expected issue'):
            check(ext,[l if l!='issue 0 0 2' else 'issue 0 0 0' for l in lines])

    def test_caps(self):
        for c,t,q,g in capture(EXE,(replace(BASE,caps=x) for x in product(range(5),repeat=2))):
            self.assertTrue(all(i<=j for i,j in zip(prefix(g),c.caps)))
            self.assertEqual(g[-1],f'end {t} -30728')

    def test_panel(self):
        self.assertEqual(sum(1 for _ in jobs('transfer')),3420)
        for _,c in designs(next(jobs('transfer')),'transfer'):
            self.assertIn(c.extra,(0,9))
        with self.assertRaises(ValueError):
            list(jobs('other'))

    def test_invalid(self):
        for args in (dict(extra=True),dict(extra=16),dict(extra=-1),dict(extra=1,bits=2),
                     dict(caps=(2,5)),dict(caps=(0,)),dict(caps=(True,1)),
                     dict(caps=(1,2),extra=1)):
            with self.assertRaises(ValueError):
                replace(BASE,**args)
        for suffix in ('cap -1 2','cap 4','cap 5 0','extra 16','extra 0','extra -1',
                       'extra 9 cap 1 2','unknown','cap 2 2 extra 9'):
            result = subprocess.run([EXE.with_name('watch')],text=True,capture_output=True,
                                    input=BASE.line().strip()+' '+suffix+'\n')
            self.assertEqual(result.returncode,2)
