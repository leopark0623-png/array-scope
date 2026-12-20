"""Exhaustive black-box timing and traffic checks against compiled ArrayScope."""
from itertools import permutations, product
import json
import random
import subprocess
import unittest

from phase import Calendar, Scheduler
from test_model import EXE, encode, invoke, matmul, operands

# M, K, N, size, cache, bandwidth, stage, holds, read mask, write mask
CASES = [
    (3,2,5,2,2,1,4,0,'101','1'),
    (5,7,10,4,2,5,24,0,'10110','101'),
    (5,7,10,4,5,3,28,1,'10000','001'),
    (8,8,12,4,2,2,32,0,'1','1'),
    (3,5,5,2,3,7,0,1,'110','10'),
    (3,2,7,2,3,3,5,1,'0110','101'),
]


class PhaseTests(unittest.TestCase):
    def test_rank_and_select(self):
        for length in range(1,7):
            for mask in product('01', repeat=length):
                if '1' not in mask:
                    continue
                cal = Calendar(''.join(mask))
                ready = [t for t in range(length*22) if mask[t%length]=='1']
                for t in range(length*2):
                    next_edges = [x for x in ready if x>=t]
                    for n in (0,1,2,7,19):
                        self.assertEqual(cal.finish(t,n), next_edges[n-1]+1 if n else t)

    def test_every_route(self):
        payload = ''.join(' '.join(map(str,row))+'\n' for row in CASES)
        proc = subprocess.run([EXE.parent/'enumerate'],input=payload,capture_output=True,
                              text=True,check=True,timeout=150)
        lines = iter(proc.stdout.splitlines())
        tested = 0
        for m,k,n,d,l,w,s,h,r,v in CASES:
            model = Scheduler(m,k,n,size=d,cache=l,bandwidth=w,stage=s,stalls=h,
                              read_ready=r,write_ready=v)
            optimum = None
            for path in permutations(range(model.count)):
                cycles, traffic = map(int,next(lines).split())
                score = cycles,traffic,path
                self.assertEqual(model.score(path),score,(m,k,n,path))
                optimum = score if optimum is None else min(score,optimum)
                tested += 1
            exact = model.solve()
            self.assertTrue(exact['exact'])
            self.assertEqual(exact['selected'],dict(cycles=optimum[0],
                             read_bytes=optimum[1],path=list(optimum[2])))
            for beam in (1,4,16):
                run = model.solve(beam)
                self.assertFalse(run['exact'])
                self.assertGreaterEqual(run['selected']['cycles'],optimum[0])
                self.assertLessEqual(run['selected']['cycles'],
                                     min(run[key]['cycles'] for key in ['row','snake','col']))
        self.assertIsNone(next(lines,None))
        self.assertEqual(tested,43920)

    def test_phase_inversion(self):
        model = Scheduler(3,2,5,size=2,bandwidth=1,stage=4,read_ready='101')
        for path,t,pair in [((3,4,5,0),49,[103,102]),((3,5,4,0),48,[100,101])]:
            self.assertEqual(model.prefix(path),(t,(0,-1),20))
            self.assertEqual([model.score(path+end)[0] for end in [(1,2),(2,1)]],pair)
        self.assertEqual(model.solve()['selected']['cycles'],92)

    def test_random_cli_replay(self):
        for seed in range(48):
            rng = random.Random(seed+600)
            d = rng.randint(1,5)
            m,k,n = rng.randint(1,2*d),rng.randint(1,12),rng.randint(1,3*d)
            def mask():
                return ''.join(rng.choices('01',k=rng.randint(0,63)))+'1'
            options = dict(size=d,cache=rng.randint(2,6),bandwidth=rng.choice([1,3,5,65536]),
                           stage=rng.choice([0,1,7,25,4096]),stalls=seed%2,
                           read_ready=mask(),write_ready=mask())
            model = Scheduler(m,k,n,**options)
            result = model.solve()['selected']
            a,b = operands(m,k,n,rng)
            args = [t for key,value in options.items()
                    for t in ('--'+key.replace('_','-'),str(value))]
            x = invoke(encode(a,b),'--resume','1','--path',','.join(map(str,result['path'])),*args)
            self.assertEqual(x.returncode,0,x.stderr)
            raw = json.loads(x.stdout)
            self.assertEqual(raw['c'],matmul(a,b))
            for field in ('cycles','read_bytes'):
                self.assertEqual(raw['stats'][field],result[field],seed)

    def test_validation_and_limits(self):
        for v in ('','0','1x','1'*65,None):
            with self.assertRaises(ValueError):
                Calendar(v)
        for args in [dict(size=True),dict(cache=1),dict(stage=-1),dict(bandwidth=0)]:
            with self.assertRaises(ValueError):
                Scheduler(1,1,1,**args)
        with self.assertRaises(ValueError):
            Scheduler(128,1,128,size=1)
        with self.assertRaises(ValueError):
            Scheduler(12,1,12).solve()
        s = Scheduler(1,1,2,size=1)
        for beam in (-1,65,True):
            with self.assertRaises(ValueError):
                s.solve(beam)
        for path in [(0,0),(1,),(0,2),(0,True)]:
            with self.assertRaises(ValueError):
                s.score(path)
