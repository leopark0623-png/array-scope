"""Exercise reset priority, out-of-order completion and finite tag reuse."""
from copy import deepcopy
from itertools import product
import random
import subprocess
import unittest

from test_model import operands
from verify import late


class LateTests(unittest.TestCase):
    def test_wrap(self):
        jobs = [(-1,5,[[2]],[[3]]),(1,4,[[-1]],[[7]]),(3,4,[[5]],[[7]])]
        for bits,finish in enumerate((9,9,8)):
            case = 1,bits,'1',jobs
            run = late.simulate(case)
            self.assertEqual(run['finish'],finish)
            self.assertEqual(run['c'],[[35]])
            if bits==1:
                self.assertEqual(run['trace'][4]['guard'],1)
                self.assertEqual(run['trace'][5]['action'],'drop')
                self.assertEqual(run['trace'][5]['issue'],0)
                for t,key,value in [(4,'guard',0),(5,'action','take'),(5,'issue',-1),
                                    (5,'tag',1),(9,'cells',[[1,2,1,3,6]])]:
                    bad = deepcopy(run)
                    bad['trace'][t][key] = value
                    with self.assertRaisesRegex(ValueError,'clock '+str(t)):
                        late.check(bad,case)

    def test_held_across_resets(self):
        jobs = [(-1,1,[[-128]],[[-128]]),(2,1,[[1]],[[1]]),(3,1,[[127]],[[-128]])]
        run = late.simulate((1,2,'000001',jobs))
        self.assertEqual([e['offer'] for e in run['trace'][1:6]],[0]*5)
        self.assertEqual([e['action'] for e in run['trace'][1:6]],['hold','reset','reset','hold','drop'])
        self.assertEqual(run['c'],[[-16256]])

    def test_tail_and_priority(self):
        jobs = [(-1,64,[[1]],[[1]]),(1,1,[[-128]],[[-128]])]
        run = late.simulate((1,1,'1',jobs))
        self.assertEqual((run['finish'],run['quiet'],run['c']),(3,64,[[16384]]))
        self.assertEqual(run['trace'][-1]['action'],'drop')
        jobs[0] = (-1,3,[[1]],[[1]])
        run = late.simulate((1,1,'1',jobs))
        self.assertEqual([e['offer'] for e in run['trace'][3:]],[0,2])
        self.assertEqual(run['finish'],4)

    def test_three_jobs(self):
        for delay,bits,mask in product(range(1,9),range(3),range(1,16)):
            jobs = [(-1,delay,[[2]],[[3]]),(1,delay,[[-1]],[[7]]),(3,2,[[5]],[[7]])]
            run = late.simulate((1,bits,f'{mask:04b}',jobs))
            self.assertLessEqual(run['peak'],1<<bits)

    def test_seeded(self):
        rng = random.Random(4031)
        for i in range(144):
            d = rng.randint(1,8)
            h,k,w = rng.randint(1,d),rng.randint(5,12),rng.randint(1,d)
            cuts = [-1]
            for _ in range(i%9):
                cuts.append(cuts[-1]+rng.randint(1,5))
            jobs = [(cut,rng.randint(1,10),*operands(h,k,w,rng)) for cut in cuts]
            run = late.simulate((d,i%3,rng.choice(['1','010','1011','00001']),jobs))
            self.assertLessEqual(run['peak'],1<<(i%3))

    def test_limits(self):
        job = (-1,1,[[-128]*128],[[-128]]*128)
        run = late.simulate((1,0,'1'+'0'*63,[job]))
        self.assertEqual(run['c'],[[2097152]])
        self.assertEqual(run['finish'],8192)
        for bad in ['1 1 1 1 1 1 0 -1 1 1 1','1 1 1 1 3 1 1 -1 1 1 1',
                    '1 1 1 1 1 2 1 -1 1 1 1 2 1 1 1','1 1 1 1 1 1 1 -1 0 1 1',
                    '1 1 1 1 1 1 1 -1 1 128 1','1 1 1 1 1 1 1 -1 1 1 1 x',
                    late.encode(16,1,'1'+'0'*63,[job])]:
            p = subprocess.run([late.EXE],input=bad,capture_output=True,text=True,timeout=10)
            self.assertEqual((p.returncode,p.stdout),(2,''))
