"""Cross-check guarded tags at grant, deadline, cancellation and drain."""
from dataclasses import replace
import random
import subprocess
import unittest

from examples.watch_study import Case, capture
from test_model import EXE
from verify.watch import check, predict


WRAP = Case(2,16,'00011',0,9,'pool','double',2,1,2)


class PooledGuardTests(unittest.TestCase):
    def test_same_edge_wrap(self):
        _,t,q,g = next(capture(EXE,[WRAP]))
        self.assertEqual((t,q),(26,29))
        i = g.index('tick 15')
        self.assertEqual(g[i-2:i],['hold-copy 1 0 0 0 -126 1 125','issue 1 0 0'])
        self.assertEqual(g[g.index('tick 18')-1],'discard 1 0 0 0 -126 1 125')
        self.assertEqual(g[g.index('tick 23')-2],'take 1 0 0 0 -15 1 68')
        for t,bad in [(15,'issue 1 0 1'),(16,'hold-copy 1 0 0 0 -15 1 68'),
                      (18,'take 1 0 0 0 -126 1 125'),(23,'take 1 0 0 0 -126 1 125')]:
            fault = g.copy()
            fault[g.index(f'tick {t}')-(2 if t==23 else 1)] = bad
            with self.assertRaisesRegex(ValueError,f'clock {t}:'):
                check(WRAP,fault)

    def test_copy_survives_two_resets(self):
        c = Case(2,2,'00010',5,6,'pool','double',1,0,1)
        _,_,_,g = next(capture(EXE,[c]))
        i = g.index('reset 5')
        self.assertEqual(g[i-3:i+6],['hold-copy 0 0 0 0 -128 1 127','issue 0 0 0',
            'tick 4','reset 5','reset 6','hold-copy 0 0 0 0 -128 1 127','tick 7',
            'discard 0 0 0 0 -128 1 127','tick 8'])

    def test_invalid_first_offer(self):
        c = Case(2,2,'00001',3,4,'pool','double',1,0,1)
        with self.assertRaisesRegex(ValueError,'first offer exceeds lifetime'):
            list(predict(c))
        p = subprocess.run([EXE.with_name('watch')],input=c.line(),text=True,capture_output=True)
        self.assertEqual(p.returncode,2)
        self.assertIn('first offer exceeds lifetime',p.stderr)
        self.assertNotIn('end ',p.stdout)

    def test_causal_waits(self):
        for d,m,a,b,expected in [
            (16,'11000',7,16,[(43,43,4,0,17),(34,34,7,0,2),(38,38,11,0,1),(38,38,12,0,0)]),
            (32,'11110',6,11,[(56,56,1,0,36),(40,41,1,1,17),(33,41,1,0,11),(21,41,1,0,0)]),
            (64,'00001',5,10,[(87,87,0,9,56),(107,107,13,60,5),(107,107,18,60,0),(107,107,18,60,0)])]:
            cases = [Case(2,d,m,a,b,'pool','double',16,bits,1) for bits in range(4)]
            for (c,t,q,g),want in zip(capture(EXE,cases),expected,strict=True):
                self.assertEqual((t,q,g.count('wait credit'),g.count('wait address'),
                                  g.count('wait reuse')),want)
                if 'wait reuse' in g:
                    fault = g.copy()
                    fault[g.index('wait reuse')] = 'wait credit'
                    with self.assertRaisesRegex(ValueError,'expected wait reuse'):
                        check(c,fault)

    def test_copy_after_publication(self):
        c = Case(2,2,'1',0,1,'pool','double',64,3,64)
        _,t,q,g = next(capture(EXE,[c]))
        self.assertLess(t,q)
        self.assertTrue(g[-3].startswith('discard '))
        self.assertEqual(g[-2],f'tail {q-1}')

    def test_random_calendars(self):
        rng = random.Random(72)
        jobs = []
        late = 0
        for _ in range(3000):
            mask = ''.join(rng.choices('01', k=rng.randrange(64)))+'1'
            a = rng.randrange(8)
            bound = rng.randint(1,64)
            c = Case(2,rng.randint(2,64),mask,a,a+rng.randint(1,9),
                     rng.choice(['cyclic','pool']),rng.choice(['single','double']),
                     bound,rng.randrange(4),rng.randint(0,bound))
            try:
                list(predict(c))
            except ValueError as ex:
                self.assertEqual(str(ex),'echo first offer exceeds lifetime')
                late += 1
            else:
                jobs.append(c)
        self.assertGreater(late,0)
        self.assertGreater(len(jobs),2500)
        self.assertEqual(sum(1 for _ in capture(EXE,jobs)),len(jobs))

    def test_reject_inputs(self):
        for c in (dict(lifetime=65),dict(lifetime=0),dict(bits=-1),dict(bits=4),
                  dict(echo_delay=3),dict(echo_delay=-1),dict(policy='whole'),dict(tags=1),
                  dict(bits=True)):
            with self.assertRaises(ValueError):
                replace(WRAP,**c)
        for args in ('0 0 0','1 4 1','65 0 1','2 0 3','2 0 -1','1 0','1 0 1 x'):
            p = subprocess.run([EXE.with_name('watch')],input='2 2 1 0 1 pool double '+args+'\n',
                               text=True,capture_output=True)
            self.assertEqual(p.returncode,2)
