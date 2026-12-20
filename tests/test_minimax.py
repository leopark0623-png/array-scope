"""Independent exhaustive comparisons and adversarial witness replay."""
from itertools import permutations, product
import json
import random
import subprocess
import unittest

from bounds import Scheduler, bound, suffix
from minimax import solve
from test_model import EXE, encode, invoke, matmul, operands


def rank(result):
    return result['maximum'],result['baseline'],result['read_bytes'],tuple(result['path'])


def brute(model,r,w,budget):
    for path in permutations(range(model.count)):
        fixed = bound(model,path,r,w,budget)
        yield fixed['maximum'],*model.score(path)


class MinimaxTests(unittest.TestCase):
    def test_reversal(self):
        model = Scheduler(3,2,3,size=2,cache=4,bandwidth=3,stage=5,stalls=1)
        result = solve(model,2,0,8)
        self.assertEqual(rank(result['nominal']),(39,31,12,(3,1,0,2)))
        self.assertEqual(rank(result['selected']),(38,32,12,(1,0,2,3)))
        self.assertEqual(result['nominal']['read_waits'],[2,2,2,2,0,0])
        self.assertEqual(result['selected']['read_waits'],result['nominal']['read_waits'])
        self.assertEqual(result['selected']['hidden'],2)
        self.assertEqual(rank(solve(model,2,0,7)['selected']),(38,31,12,(3,1,0,2)))

    def test_cross_product_with_evictions_and_writes(self):
        # Cache capacity two makes the number of reads route dependent.
        model = Scheduler(2,2,2,size=1,cache=2,bandwidth=4,stage=2)
        optimum = [None]*13
        count = 0
        for path in permutations(range(4)):
            data = '2 2 2 1 2 4 2 0 1 1 '+ ' '.join(map(str,path))+'\n'
            raw = subprocess.check_output([EXE.parent/'waits','--path'],input=data,text=True)
            cycles = list(map(int,raw.split()))
            count += len(cycles)
            reads = 2+sum((i^j).bit_count() for i,j in zip(path,path[1:]))
            samples = list(zip(product(range(2),repeat=reads+4),cycles,strict=True))
            for budget in range(13):
                worst = max(t for s,t in samples if sum(s)<=budget)
                fixed = bound(model,path,1,1,budget)
                self.assertEqual(worst,fixed['maximum'])
                vector = fixed['read_waits']+fixed['write_waits']
                self.assertEqual(cycles[int(''.join(map(str,vector)),2)],worst)
                key = worst,cycles[0],2*reads,path
                if optimum[budget] is None or key < optimum[budget]:
                    optimum[budget] = key
        self.assertEqual(count,28672)
        for b,expected in enumerate(optimum):
            self.assertEqual(rank(solve(model,1,1,b)['selected']),expected)

    def test_random_and_boundaries(self):
        rng = random.Random(517)
        for i in range(60):
            d = rng.randint(1,4)
            m,k,n = rng.randint(1,2*d),rng.randint(1,10),rng.randint(1,3*d)
            flags = dict(size=d,cache=rng.randint(2,5),bandwidth=rng.randint(1,10),
                         stage=rng.randint(0,2*k*d),stalls=rng.randrange(2))
            model = Scheduler(m,k,n,**flags)
            r,w = rng.choice([0,1,2,7,63]),rng.randrange(4)
            b = [0,1,4096,rng.randint(2,90),rng.randint(2,90)][i%5]
            winner = solve(model,r,w,b)['selected']
            self.assertEqual(rank(winner),min(brute(model,r,w,b)))
            a,y = operands(m,k,n,rng)
            args = [s for name,x in flags.items() for s in ('--'+name,str(x))]
            proc = invoke(encode(a,y)+suffix(winner),*args,'--path',
                          ','.join(map(str,winner['path'])),'--resume','1','--delays','1')
            self.assertEqual(proc.returncode,0,proc.stderr)
            run = json.loads(proc.stdout)
            self.assertEqual(run['c'],matmul(a,y))
            for key,field in [('cycles','maximum'),('read_bytes','read_bytes'),('blocked','blocked')]:
                self.assertEqual(run['stats'][key],winner[field])

    def test_eight_tiles(self):
        model = Scheduler(7,7,14,size=4,bandwidth=4,stage=24,cache=3)
        result = solve(model,2,0,64)
        self.assertEqual(rank(result['selected']),min(brute(model,2,0,64)))
        self.assertEqual(result['nominal']['maximum'],255)
        self.assertEqual(result['selected']['maximum'],254)
        self.assertGreater(result['search']['merged'],0)
        self.assertGreater(result['search']['pruned'],0)

    def test_invalid(self):
        model = Scheduler(1,1,1)
        for r,w,b in [(64,0,1),(0,-1,2),(0,0,4097),(0,0,-1),(1,1,True)]:
            with self.assertRaises(ValueError):
                solve(model,r,w,b)
        for bad in (Scheduler(3,1,3,size=1),Scheduler(1,1,1,read_ready='01')):
            with self.assertRaises(ValueError):
                solve(bad,0,0,0)
        for path in ['0 1 2','0 1 2 1','0 1 2 4','0 1 2 -1','0 1 2 3 4']:
            proc = subprocess.run([EXE.parent/'waits','--path'],text=True,
                                  input='2 2 2 1 2 4 2 0 1 1 '+path)
            self.assertEqual(proc.returncode,2)
