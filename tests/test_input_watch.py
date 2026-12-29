"""Cross-check consumed inputs through reset, bank conflicts and partial tiles."""
from copy import deepcopy
from random import Random
from subprocess import DEVNULL, run
import unittest

from examples.input_watch import DIFFERENT, EXE, SMALL, audit, execute, matmul
from test_model import operands


class InputTests(unittest.TestCase):
    def clean(self, old, new, reset, **opts):
        r = execute(old,new,reset,**opts)
        self.assertEqual(audit(r,old,new,reset),[])
        self.assertIsNone(r['input_watch']['first'])
        self.assertEqual(r['input_watch']['bad_lanes'],0)
        final = new if new and reset<len(r['trace']) else old
        self.assertEqual(r['c'],matmul(*final))
        return r

    def test_passive(self):
        for new in (None,SMALL,DIFFERENT):
            for policy in ('tagged','drain'):
                r = self.clean(SMALL,new,3,policy=policy)
                summary = r.pop('input_watch')
                self.assertEqual(summary['tokens'],4)
                for item in r['boundary']:
                    item.pop('issued')
                self.assertEqual(r,execute(new=new,policy=policy,watch=False))
                brief = execute(new=new,policy=policy,tap=False)
                self.assertEqual(brief.pop('input_watch'),summary)
                self.assertEqual(brief,execute(new=new,policy=policy,watch=False,tap=False))

    def test_reset_edges(self):
        rng = Random(218)
        old,new = [operands(3,3,3,rng) for _ in range(2)]
        for mode in ('serial','elastic'):
            opts = dict(mode=mode,pattern='3,1,6',mask='001',
                        extra=('--stalls','1','--commit-ready','010','--write-ready','01'))
            n = len(self.clean(old,new,99999,**opts)['trace'])
            for t in range(n+2):
                r = self.clean(old,new,t,**opts)
                self.assertEqual(r['transaction']['generation'],int(t<n))

    def test_signed_and_clipped(self):
        rng = Random(218)
        self.clean(SMALL,([[-128,127]],[[127],[-128]]),0,size=1)
        for i in range(100):
            shape = rng.randint(1,7),rng.randint(1,8),rng.randint(1,7)
            old,new = [operands(*shape,rng) for _ in range(2)]
            self.clean(old,new if i%3 else None,rng.randrange(130),size=rng.randint(1,5),
                       mode=rng.choice(('serial','elastic')),mask=rng.choice(('1','001','10')),
                       policy=rng.choice(('drain','tagged')),pattern='1,4,8,3',
                       extra=('--skew-a','1','--stalls','1','--read-ready','101'))

    def test_reject_tampering(self):
        base = execute()
        for action in (lambda r:r['boundary'].pop(),
                       lambda r:r['boundary'][0]['issued'].pop(),
                       lambda r:r['boundary'][0]['lanes'][0].__setitem__(1,1),
                       lambda r:r['boundary'][5]['issued'].__setitem__(0,2),
                       lambda r:r['boundary'][5]['lanes'][2].__setitem__(1,-1),
                       lambda r:r['trace'][10].__setitem__('step',1),
                       lambda r:r['input_watch'].__setitem__('tokens',3)):
            r = deepcopy(base)
            action(r)
            with self.assertRaises(ValueError):
                audit(r,SMALL,DIFFERENT,3)

    def test_same_epoch(self):
        r = execute()
        r['boundary'][5]['issued'][0] = 7
        self.assertEqual(audit(r,SMALL,DIFFERENT,3),[(10,0,6,7)])

    def test_invalid(self):
        base = '--resume 1 --trace 1 --order snake --size 2 --banks 2 --copy-width 2 --bandwidth 2 --response elastic --check-inputs 1'
        for args in ('--reset-at 3','--return-path tagged --latency 1',
                     '--reset-at 3 --return-path drain --latency 1 --stage 1',
                     '--reset-at 3 --return-path tagged --latency 1 --credits 2'):
            proc = run([EXE,*base.split(),*args.split()],text=True,input='1 1 1 2 3\n',
                       stdout=DEVNULL,stderr=-1)
            self.assertNotEqual(proc.returncode,0)
            self.assertIn('--check-inputs',proc.stderr)
