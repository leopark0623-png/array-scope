"""Check both capacity transitions and pointwise monotonicity."""
from itertools import permutations, product
import random
import subprocess
import unittest

from sizing import Scheduler, size_for, thresholds
from test_minimax import brute, rank
from test_model import EXE


class SizingTests(unittest.TestCase):
    def test_compiled_sweep(self):
        allowed = [i for i,v in enumerate(product(range(3),repeat=6)) if sum(v)<=8]
        best = [None]*9
        for path in permutations(range(4)):
            previous = None
            for stage in range(9):
                data = f'3 2 3 2 4 3 {stage} 1 2 0 '+ ' '.join(map(str,path))+'\n'
                raw = subprocess.check_output([EXE.parent/'waits','--path'],input=data,text=True)
                cycles = list(map(int,raw.split()))
                self.assertEqual(len(cycles),729)
                if previous:
                    self.assertTrue(all(x<=y for x,y in zip(cycles,previous)))
                previous = cycles
                key = max(cycles[i] for i in allowed),cycles[0],12,path
                if best[stage] is None or key<best[stage]:
                    best[stage] = key
        self.assertEqual([x[0] for x in best],[43,43,41,41,38,38,38,38,38])
        model = Scheduler(3,2,3,size=2,cache=4,bandwidth=3,stage=8,stalls=1)
        for deadline in range(37,45):
            result = size_for(model,2,0,8,deadline)
            idx = next((i for i,x in enumerate(best) if x[0]<=deadline),9)
            for key,pos in [('first',idx),('last_miss',idx-1)]:
                if 0<=pos<=8:
                    self.assertEqual(result[key]['stage'],pos)
                    self.assertEqual(rank(result[key]),best[pos])
                else:
                    self.assertIsNone(result[key])
        self.assertEqual(model.space,8)

    def test_random_short_beats(self):
        rng = random.Random(876)
        for _ in range(32):
            d = rng.randint(1,4)
            m,k,n = rng.randint(1,2*d),rng.randint(1,6),rng.randint(1,2*d)
            config = dict(size=d,cache=rng.randint(2,4),bandwidth=rng.randint(1,8),
                          stalls=rng.randint(0,1))
            cap = rng.randint(0,2*d*k)
            args = rng.randint(0,3),rng.randint(0,2),rng.randint(0,25)
            models = [Scheduler(m,k,n,**config,stage=i) for i in range(cap+1)]
            points = thresholds(models[-1])
            best = [min(brute(model,*args)) for model in models]
            for i in range(1,cap+1):
                self.assertLessEqual(best[i][0],best[i-1][0])
                if best[i]!=best[i-1]:
                    self.assertIn(i,points)
            for deadline in {x[0] for x in best}:
                result = size_for(models[-1],*args,deadline)
                expected = next(i for i,x in enumerate(best) if x[0]<=deadline)
                self.assertEqual(result['first']['stage'],expected)
                self.assertEqual(rank(result['first']),best[expected])

    def test_invalid(self):
        for d in [-1,False,3.5]:
            with self.assertRaises(ValueError):
                size_for(Scheduler(1,1,1),1,1,1,d)
