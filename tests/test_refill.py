import random
import subprocess
import unittest
from itertools import product

from verify.split_k import BINARY, run, expected, compare
from examples.refill_study import MODES, FAULT


class Refill(unittest.TestCase):
    def audit(self, mode, *args, **kwargs):
        result = run(*args,refill=mode,**kwargs)
        compare(result,expected(*args,refill=mode,**kwargs))
        return result

    def test_held_sum(self):
        result = self.audit('dual',*FAULT)
        self.assertEqual(result['c'],[31])
        self.assertEqual([row[-1] for row in result['events'][2:6]],['live','live','live','take'])
        result['events'][3][-1]='take'
        with self.assertRaisesRegex(ValueError,'clock 3 '):
            compare(result,expected(*FAULT,refill='dual'))

    def test_reset_sweep(self):
        # A short final panel changes A's stride. A pair spills on every boundary.
        args = ([[2,-1,5,-128,127],[2,4,-7,3,1]],
                [[t,-t,1] for t in range(5)],2,('101','001','10'))
        a,b,d,masks = args
        seen = set()
        for mode in MODES[1:]:
            budget = (20 if mode=='ping' else 10)+16
            job = a,b,d,budget,masks
            clean = self.audit(mode,*job)
            for tick,event in enumerate(clean['events']):
                if event[0]=='P':
                    seen.add(event[-1])
                retry = self.audit(mode,*job,reset=tick)
                self.assertEqual(retry['events'][:tick],clean['events'][:tick])
                self.assertEqual(retry['events'][tick][0],'X')
                self.assertEqual(retry['c'],clean['c'])
        self.assertTrue({'take','live','wait','done'} <= seen)

    def test_port_and_tail(self):
        # First B beat dies after step 7. A shared port must also await a read gap.
        a,b = [[-128]*33]*3, [[-128]*8]*33
        for mode,first in [('dual',8),('shared',23),('ping',0)]:
            job = self.audit(mode,a,b,16,512)
            events = [e for e in job['events'] if e[0]=='P']
            self.assertEqual(next(e[2] for e in events if e[-1]=='take'),first)
            self.assertEqual(events[8][-1], 'port' if mode=='shared' else 'take')
            self.assertEqual(job['c'],[33*16384]*24)

    def test_short_masks(self):
        masks=['1','01','10','001','101']
        for mode in MODES[1:]:
            for read,enable in product(masks,repeat=2):
                self.audit(mode,[[1,-1,3,-7,4]]*2,[[3,2]]*5,3,24,(read,'01',enable))

    def test_signed_and_odd_panels(self):
        rng=random.Random(401)
        for m,n,k,d in [(1,1,4096,128),(1,16,255,128),(16,1,129,128),
                        (5,7,29,11),(16,16,193,96),(3,3,11,11)]:
            a=[[rng.randint(-128,127) for _ in range(k)] for _ in range(m)]
            b=[[rng.randint(-128,127) for _ in range(n)] for _ in range(k)]
            for mode in MODES[1:]:
                args=a,b,d,2*d*(m+n),('101','0011','11010')
                job=self.audit(mode,*args)
                brief=self.audit(mode,*args,trace=False)
                self.assertEqual(brief,dict(job,events=[]))

    def test_budget(self):
        args=([[1,2]],[[1],[2]],1)
        self.assertEqual(self.audit('ping',*args,4)['kept'],0)
        self.assertEqual(self.audit('dual',*args,6)['kept'],1)
        self.assertEqual(self.audit('ping',[[1]],[[1]],1,2)['scratch'],2)
        for options in [['--refill','ping'],['--refill','unknown'],['--refill'],['--other','dual']]:
            p=subprocess.run([BINARY,*options],input='1 2 1 1 3 1 1 1 -1 1 1 2 1 2',
                             capture_output=True,text=True)
            self.assertEqual((p.returncode,p.stdout),(2,''))
