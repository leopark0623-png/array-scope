"""Tight bounds, scripted service and periodic replay on the compiled mesh."""
from itertools import product
import json
import random
import subprocess
import unittest

from bounds import Scheduler, allocate, bound, groups, suffix
from test_model import EXE, encode, invoke, matmul, operands


class WaitTests(unittest.TestCase):
    def test_exhaustive(self):
        for m,k,n,d,width,stage,holds,r,w,count in [
            (1,3,4,1,4,3,0,3,1,16384),
            (1,3,3,2,2,2,1,1,1,8192),
            (1,3,3,1,2,4,0,2,0,6561)
        ]:
            model = Scheduler(m,k,n,size=d,bandwidth=width,stage=stage,stalls=holds)
            path = range(model.count)
            _,_,nr,nw = groups(model,path)
            payload = f'{m} {k} {n} {d} 2 {width} {stage} {holds} {r} {w}\n'
            raw = subprocess.check_output([EXE.parent/'waits'],input=payload,text=True)
            cycles = list(map(int,raw.split()))
            self.assertEqual(len(cycles),count)
            best = {}
            for vector,t in zip(product(*([range(r+1)]*nr+[range(w+1)]*nw)),cycles,strict=True):
                b = sum(vector)
                best[b] = max(best.get(b,0),t)
            for b,expected in best.items():
                result = bound(model,path,r,w,b)
                self.assertEqual(result['maximum'],expected)
                index = 0
                for key,limit in [('read_waits',r),('write_waits',w)]:
                    for x in result[key]:
                        self.assertTrue(0 <= x <= limit)
                        index = index*(limit+1)+x
                self.assertEqual(cycles[index],expected)
                self.assertEqual(sum(result['read_waits']+result['write_waits']),b)
            self.assertEqual(bound(model,path,r,w)['maximum'],max(cycles))

    def test_group_allocation_against_brute_force(self):
        rng = random.Random(801)
        for _ in range(100):
            caps = [rng.randrange(6) for _ in range(rng.randint(1,5))]
            slack = [rng.randrange(7) for _ in caps]
            def gain(xs):
                return sum(max(0,x-s) for x,s in zip(xs,slack))
            best = {}
            for xs in product(*(range(c+1) for c in caps)):
                best[sum(xs)] = max(best.get(sum(xs),0),gain(xs))
            for b in best:
                score,allocation = allocate(caps,slack,b)
                self.assertEqual((score,sum(allocation),gain(allocation)),(best[b],b,best[b]))
                self.assertTrue(all(0<=x<=c for x,c in zip(allocation,caps)))

    def test_random_replay(self):
        for seed in range(64):
            rng = random.Random(8300+seed)
            m,k,n = (rng.randint(1,9) for _ in range(3))
            opts = dict(size=rng.randint(1,5),cache=rng.randint(2,6),
                        bandwidth=rng.randint(1,12),stage=rng.randrange(41),stalls=seed%2)
            model = Scheduler(m,k,n,**opts)
            path = list(range(model.count))
            rng.shuffle(path)
            r,w = rng.randint(0,5),rng.randint(0,4)
            budget = rng.randrange(121) if seed%3 else None
            result = bound(model,path,r,w,budget)
            self.assertEqual(result['baseline'],model.score(path)[0])
            a,b = operands(m,k,n,rng)
            args = ['--resume','1','--delays','1','--path',','.join(map(str,path))]
            for key,value in opts.items():
                args.extend(['--'+key,str(value)])
            proc = invoke(encode(a,b)+suffix(result),*args)
            self.assertEqual(proc.returncode,0,proc.stderr)
            run = json.loads(proc.stdout)
            self.assertEqual(run['c'],matmul(a,b))
            for key in ('read_waits','write_waits'):
                self.assertEqual(run[key],result[key])
            self.assertEqual(run['stats']['cycles'],result['maximum'],seed)
            self.assertEqual(run['stats']['blocked'],result['blocked'])

    def test_hold_through_drain_and_mask_equivalence(self):
        job = (EXE.parents[1]/'examples'/'wait-13.txt').read_text()
        args = '--resume 1 --size 1 --bandwidth 4 --stage 3 --trace 1'.split()
        run = json.loads(invoke(job,*args,'--delays','1').stdout)
        frames = run['trace']
        self.assertEqual(len(frames),29)
        self.assertEqual([f['phase'] for f in frames[8:12]],['mac']*3+['drain'])
        self.assertEqual([f['ready'] for f in frames[8:12]],[False]*3+[True])
        for key in ('target','panel','offset','data','early'):
            self.assertEqual(len(set(f[key] for f in frames[8:12])),1)
        mask = ''.join('0' if f['valid'] and not f['ready'] else '1' for f in frames)
        raw = (EXE.parents[1]/'examples'/'1x3x4.txt').read_text()
        other = json.loads(invoke(raw,*args,'--read-ready',mask,'--write-ready',mask).stdout)
        for field in ('trace','stats','c'):
            self.assertEqual(run[field],other[field])

    def test_invalid_and_boundary(self):
        model = Scheduler(1,1,1)
        self.assertEqual(bound(model,[0],63,63,999)['maximum'],193)
        for r,w,b in [(64,1,None),(0,-1,1),(True,0,0),(0,0,-1)]:
            with self.assertRaises(ValueError):
                bound(model,[0],r,w,b)
        with self.assertRaises(ValueError):
            bound(model,[],0,0)
        with self.assertRaises(ValueError):
            bound(Scheduler(1,1,1,read_ready='01'),[0],1,1)
        with self.assertRaises(ValueError):
            bound(Scheduler(8,8,8,bandwidth=1),range(4),63,63,4097)
        job = '1 1 1 -128 127 '
        for extra,opts in [('0 1',''),('1 1 1 1',''),('-1 0 0',''),('64 0 0',''),
                           ('0 a 0',''),('0 0 0','--reset-at 1'),('0 0 0','--read-ready 1'),
                           ('0 0 0','--write-ready 1')]:
            proc = invoke(job+extra,'--resume','1','--delays','1',*opts.split())
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
        self.assertEqual(invoke(job+'0 0 0','--delays','1').returncode,2)
