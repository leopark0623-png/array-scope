"""Backpressure, reset, adversarial service and end-to-end paired checks."""
from dataclasses import replace
from random import Random
import subprocess
import unittest

from examples.share_study import Case, capture, frames, policies, sweep
from test_model import EXE
from verify.share import safe
from verify.watch import check, predict

LOCK = Case(2,2,'00011',3,11,'pool','double',20,1,11,1,6,2,True,'greedy')


class ShareTests(unittest.TestCase):
    def test_grants(self):
        counts = sweep(EXE)
        self.assertEqual([r['allow'] for r in counts],[3093,777,4402,24530])
        self.assertEqual(sum(sum(r.values()) for r in counts),306432)

    def test_tight_suffix(self):
        # Original at 0, two stalls, transfer at 2, reset at 3,
        # first copy at 4. Alternatively reset can move to the second.
        self.assertTrue(safe(((1,4),(1,7)),2,1))
        self.assertFalse(safe(((1,3),(1,7)),2,1))
        self.assertFalse(safe(((1,4),(1,6)),2,1))
        self.assertTrue(safe(((0,1),),0,0))
        self.assertFalse(safe(((0,0),),0,0))

    def test_reset_preserves_offer(self):
        _,_,_,g = next(capture(EXE,[LOCK]))
        rows = frames(g)
        packet = ' 0 1 0 0 -90 1 107'
        self.assertEqual(rows[10][1][0],'hold'+packet)
        self.assertEqual(rows[11],['reset',[]])
        self.assertEqual(rows[12][1][0],'old'+packet)
        self.assertEqual(rows[13][1][0],'drop'+packet)
        with self.assertRaisesRegex(ValueError,'clock 12'):
            check(LOCK,[l+'0' if l=='old'+packet else l for l in g])

    def test_stall_limit_survives_reset(self):
        c = replace(LOCK,stalls=1)
        with self.assertRaisesRegex(ValueError,'original stall limit exceeded'):
            list(predict(c))
        p = subprocess.run([EXE.with_name('watch')],input=c.line(),text=True,capture_output=True)
        self.assertEqual(p.returncode,2)
        self.assertEqual(p.stdout.splitlines()[-1],'reset 11')
        self.assertIn('original stall limit exceeded',p.stderr)

    def test_choice_before_ready(self):
        # Prefix through clock 9 is identical. Only one job can transfer at 10.
        for mode in ('fill','greedy'):
            cases = [replace(LOCK,sharing=mode,mask='0001100011'+bit+'111111') for bit in '01']
            x,y = [frames(g) for _,_,_,g in capture(EXE,cases)]
            self.assertEqual(x[:10],y[:10])
            a,b = x[10][1][0].split(),y[10][1][0].split()
            self.assertEqual((a[0],b[0]),('hold','take'))
            self.assertEqual(a[1:],b[1:])

    def test_witnesses(self):
        for delay,mask,a,b,expected in [(8,'10111',7,16,(27,37)),(2,'01101',4,6,(29,19))]:
            cases = policies(Case(2,delay,mask,a,b))
            times = tuple(t for _,t,_,_ in capture(EXE,[cases[1],cases[3]]))
            self.assertEqual(times,expected)

    def test_long_windows(self):
        rng = Random(471)
        def jobs():
            for _ in range(600):
                h = rng.choice([1,4,12,24,36,64])
                length = rng.randrange(1,13)
                mask = format(rng.randrange(1,2**length),f'0{length}b')
                c = Case(2,rng.randint(2,64),mask,3,rng.randint(4,10))
                for v in policies(c)[2:]:
                    yield replace(v,lifetime=h,bits=rng.randrange(4),
                                  echo_delay=rng.randint(1,h),second_delay=rng.randint(1,h))
        results = [t for _,t,_,_ in capture(EXE,jobs())]
        self.assertTrue(any(results))
        self.assertIn(None,results)

    def test_invalid(self):
        for args in [dict(earliest=False),dict(sharing='always'),dict(stalls=-1)]:
            with self.assertRaises(ValueError):
                replace(LOCK,**args)
        for exe,line in [('watch',LOCK.line().replace('greedy','always')),
                         ('watch',LOCK.line().replace('6 2','6')),
                         ('share','1 2 1 1 0 0 1 4'),('share','1 2 1 1 0 0 1 0 x')]:
            self.assertEqual(subprocess.run([EXE.with_name(exe)],input=line,text=True,
                                            capture_output=True).returncode,2)
