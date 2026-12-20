"""Compare all points, including slower low-traffic schedules."""
from itertools import permutations
import json
import random
import subprocess
import unittest

from bounds import Scheduler, bound, suffix
from storage import footprint, frontier
from test_model import EXE, encode, invoke, matmul, operands


def nondominated(points):
    return {p for p in points if not any(
        q!=p and all(a<=b for a,b in zip(q,p)) for q in points)}


def triples(result):
    return [(p['allocated'],p['read_bytes'],p['maximum']) for p in result['frontier']]


class StorageTests(unittest.TestCase):
    def test_compiled_frontier(self):
        # Every byte split, route and delay vector. Writes and reads may both stall.
        model = Scheduler(2,1,2,size=1,cache=4,stage=2,bandwidth=4)
        points = [set() for _ in range(13)]
        for slots in range(2,5):
            for stage in range(3):
                for path in permutations(range(4)):
                    args = f'2 1 2 1 {slots} 4 {stage} 0 1 1 '+' '.join(map(str,path))
                    raw = subprocess.check_output([EXE.parent/'waits','--envelope'],
                                                  text=True,input=args)
                    header,*rows = raw.splitlines()
                    traffic,runs = map(int,header.split())
                    hist = [tuple(map(int,line.split())) for line in rows]
                    self.assertEqual(runs,2**(traffic+4))
                    self.assertEqual(sum(n for _,_,n in hist),runs)
                    for b,cloud in enumerate(points):
                        cloud.add((slots+stage,traffic,max(t for used,t,_ in hist if used<=b)))
        for b,cloud in enumerate(points):
            result = frontier(model,6,1,1,b)
            self.assertEqual(sorted(triples(result)),sorted(nondominated(cloud)))

    def test_partial_panels(self):
        model = Scheduler(3,1,3,size=2,cache=4,stage=4,bandwidth=1)
        before = frontier(model,7,2,0,0)
        after = frontier(model,7,2,0,12)
        self.assertIn((6,7,47),triples(before))
        self.assertIn((7,6,48),triples(before))
        self.assertIn((5,7,58),triples(after))
        self.assertIn((7,6,57),triples(after))
        self.assertEqual(after['frontier'][-1]['peak_cache'],5)
        self.assertEqual((model.capacity,model.space),(4,4))
        self.assertEqual(triples(frontier(model,3,0,0,0)),[])

    def test_independent_residency(self):
        rng = random.Random(109)
        for _ in range(24):
            d,k = rng.randint(1,4),rng.randint(1,6)
            m,n = rng.randint(1,2*d),rng.randint(1,2*d)
            slots,width = rng.randint(2,5),rng.randint(1,8)
            model = Scheduler(m,k,n,size=d,cache=slots,stage=7,bandwidth=width)
            for path in permutations(range(model.count)):
                last = {}
                peak = traffic = 0
                for step,t in enumerate(path):
                    for pos,tag in enumerate(model.pairs[t]):
                        if tag not in last:
                            traffic += model.volumes[tag]
                        last[tag] = 2*step+pos
                    while len(last)>slots:
                        del last[min(last,key=last.get)]
                    peak = max(peak,sum(model.volumes[x] for x in last))
                self.assertEqual(footprint(model,path),(peak,traffic))
            a,y = operands(m,k,n,rng)
            r,w,b = rng.randint(0,3),rng.randint(0,2),rng.randint(0,18)
            result = frontier(model,100,r,w,b)
            self.assertEqual(result['slot_bytes'],min(d,max(m,n))*k)
            for point in result['frontier']:
                run = invoke(encode(a,y)+suffix(point),'--resume','1','--delays','1',
                             '--size',str(d),'--cache',str(point['slots']),
                             '--stage',str(point['stage']),'--bandwidth',str(width),
                             '--path',','.join(map(str,point['path'])))
                self.assertEqual(run.returncode,0,run.stderr)
                data = json.loads(run.stdout)
                self.assertEqual(data['c'],matmul(a,y))
                self.assertEqual(data['stats']['cycles'],point['maximum'])
                self.assertEqual(data['stats']['read_bytes'],point['read_bytes'])

    def test_all_byte_capacities(self):
        # An exhaustive byte grid includes short panel tails and nonthreshold sizes.
        model = Scheduler(3,2,4,size=2,cache=4,stage=8,bandwidth=3,stalls=1)
        cloud = set()
        for c in range(2,5):
            for stage in range(9):
                s = Scheduler(3,2,4,size=2,cache=c,stage=stage,bandwidth=3,stalls=1)
                for p in permutations(range(4)):
                    cloud.add((4*c+stage,s.score(p)[1],bound(s,p,2,1,19)['maximum']))
        for cap in range(7,25):
            actual = triples(frontier(model,cap,2,1,19))
            expected = nondominated({p for p in cloud if p[0]<=cap})
            self.assertEqual(sorted(actual),sorted(expected))

    def test_rejections(self):
        for args in [(-1,1,1,0),(False,0,0,0),(0,64,0,0),(7,0,-1,1),(7,0,0,4097)]:
            with self.assertRaises(ValueError):
                frontier(Scheduler(1,1,1),*args)
        for bad in [Scheduler(7,1,1,size=1),Scheduler(1,1,1,write_ready='01'),
                    Scheduler(32,128,48,size=16,bandwidth=1,cache=5,stage=4096)]:
            with self.assertRaises(ValueError):
                frontier(bad,20000,1,1,1)
