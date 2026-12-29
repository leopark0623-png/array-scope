"""Check exact issue matching on real bus traces, including interrupted partial lanes."""
from random import Random
import subprocess
import unittest

from examples.input_watch import EXE, SMALL, DIFFERENT, audit, execute, matmul
from test_model import operands


class LaneTests(unittest.TestCase):
    def clean(self, old, new, reset, watch=2, **opts):
        r = execute(old,new,reset,watch=watch,**opts)
        self.assertEqual(audit(r,old,new,reset,exact=True,labels=watch==3),[])
        self.assertIsNone(r['input_watch']['first'])
        self.assertEqual(r['input_watch']['issue_slots'],2*r['size'])
        self.assertEqual(r['c'],matmul(*(new if new and reset<len(r['trace']) else old)))
        return r

    def test_every_edge(self):
        rng = Random(219)
        a,b = [operands(3,3,3,rng) for _ in range(2)]
        for mode in ('serial','elastic'):
            for policy in ('drain','tagged'):
                opts = dict(size=3,mode=mode,policy=policy,pattern='1',mask='0001')
                base = self.clean(a,b,9999,**opts)
                self.assertGreater(base['responses']['blocked'],2)
                self.assertGreater(base['banking']['waits'],0)
                self.assertEqual(base['responses']['overlap']>0,mode=='elastic')
                for t in range(len(base['trace'])+2):
                    r = self.clean(a,b,t,**opts)
                    self.assertEqual(r['transaction']['generation'],int(t<len(base['trace'])))

    def test_clipped_and_held(self):
        rng = Random(220)
        for i in range(96):
            shape = rng.randint(1,7),rng.randint(1,8),rng.randint(1,7)
            a,b = [operands(*shape,rng) for _ in range(2)]
            self.clean(a,b if i%3 else None,rng.randrange(140),size=rng.choice((1,2,3,4,5)),
                       mode=rng.choice(('serial','elastic')),mask=rng.choice(('1','001','10')),
                       policy=rng.choice(('drain','tagged')),pattern='1,4,8,3',
                       extra=('--skew-b','1','--stalls','1','--read-ready','101','--write-ready','01'))
        self.clean(SMALL,([[-128,127]],[[127],[-128]]),3,size=16)

    def test_tap_optional(self):
        for policy in ('tagged','drain'):
            r = self.clean(SMALL,DIFFERENT,3,policy=policy)
            for k in ('inspection','boundary'):
                del r[k]
            self.assertEqual(r,execute(watch=2,tap=False,policy=policy))
            r['input_watch'].pop('issue_slots')
            self.assertEqual(r,execute(watch=1,tap=False,policy=policy))

    def test_tampered_origin(self):
        r = self.clean(SMALL,DIFFERENT,3)
        r['boundary'][5]['issued'][0] = 7
        with self.assertRaisesRegex(ValueError,'monitor disagreement'):
            audit(r,SMALL,DIFFERENT,3,exact=True)
        with self.assertRaises(subprocess.CalledProcessError):
            execute(watch=4)

    def test_origin_tags(self):
        rng = Random(320)
        for mode in ('serial','elastic'):
            for policy in ('drain','tagged'):
                opts = dict(size=3,mode=mode,policy=policy,pattern='1,4,2',mask='0001',watch=3)
                a,b = [operands(3,3,3,rng) for _ in range(2)]
                base = self.clean(a,b,9999,**opts)
                for t in range(len(base['trace'])+2):
                    self.clean(a,b,t,**opts)
                r = self.clean(SMALL,DIFFERENT,3,**opts)
                del r['inspection'],r['boundary']
                self.assertEqual(r,execute(tap=False,**opts))
        self.clean(operands(16,1,16,rng),None,33,size=16,watch=3)
        for d in (1,2,3,5):
            a = operands(2*d+1,3,d+1,rng)
            self.clean(a,None,33,size=d,watch=3,extra=('--stalls','1','--skew-b','1'))
        self.clean(SMALL,([[-128,127]],[[127],[-128]]),3,size=16,watch=3)

    def test_tampered_tag(self):
        r = self.clean(SMALL,DIFFERENT,3,watch=3)
        def sample(phase):
            return next(tap for tap in r['boundary'] if r['trace'][tap['cycle']]['phase']==phase)
        def reject(message):
            with self.assertRaisesRegex(ValueError,message):
                audit(r,SMALL,DIFFERENT,3,labels=True)
        hold = sample('stall')
        hold['source_lanes'][0] = 0
        reject('hold retained')
        hold['source_lanes'][0] = -1
        live = sample('mac')
        live['source_lanes'][0] = 1
        reject('monitor disagreement')
        live['source_lanes'][0] = False
        reject('invalid source lanes')
        live['source_lanes'].pop()
        reject('invalid source lanes')
        del live['source_lanes']
        reject('invalid source lanes')
