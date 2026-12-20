"""Exercise retained data and cache replacement at the actual mesh boundary."""
from itertools import permutations
from pathlib import Path
import json
import random
import unittest

from bounds import Scheduler, bound, suffix
from storage import footprint
from test_model import encode, invoke, matmul, operands
from test_stream import oracle
from verify.residency import check


class ResidentTests(unittest.TestCase):
    def capture(self,jobs,waits="",**flags):
        args = ['--trace','1','--resume','1','--inspect','1']
        for k,v in flags.items():
            args.extend(['--'+k.replace('_','-'),str(v)])
        proc = invoke(''.join(encode(*pair) for pair in jobs)+waits,*args)
        self.assertEqual(proc.returncode,0,proc.stderr)
        run = json.loads(proc.stdout)
        self.assertEqual(run['c'],matmul(*jobs[-1 if run['stats']['resets'] else 0]))
        return run

    def test_all_four_tile_orders(self):
        a,b = operands(3,3,3,random.Random(143))
        for path in permutations(range(4)):
            for slots in (2,3,4):
                model = Scheduler(3,3,3,size=2,cache=slots)
                run = self.capture([(a,b)],size=2,cache=slots,stage=4,bandwidth=2,
                                   path=','.join(map(str,path)),read_ready='001',stalls=1)
                report = check(run,[(a,b)],path)
                self.assertEqual(report['mismatches'],[])
                self.assertEqual((report['peak'],run['stats']['read_bytes']),footprint(model,path))
                self.assertEqual(report['reused']+run['stats']['read_bytes'],36)

    def test_equal_budget_witnesses(self):
        data = Path(__file__).resolve().parents[1]/'examples'/'5x7x10.txt'
        rows = [list(map(int,line.split())) for line in data.read_text().splitlines()]
        self.assertEqual(rows[0],[5,7,10])
        jobs = [(rows[1:6],rows[6:])]
        for slots,stage,path,peak,reused,cycles in [
            (2,28,[5,3,0,2,1,4],56,119,131),
            (3,0,[0,3,1,2,4,5],84,133,162),
        ]:
            model = Scheduler(5,7,10,size=4,cache=slots,stage=stage,bandwidth=8)
            waits = suffix(bound(model,path,2,1,56))
            run = self.capture(jobs,waits=waits,delays=1,size=4,cache=slots,stage=stage,
                               bandwidth=8,path=','.join(map(str,path)))
            report = check(run,jobs,path)
            self.assertEqual(report,dict(peak=peak,reused=reused,samples=1040,mismatches=[]))
            self.assertEqual((peak,run['stats']['read_bytes']),footprint(model,path))
            self.assertEqual(run['stats']['cycles'],cycles)
            self.assertEqual(run['stats']['read_bytes']+reused,245)

    def test_random_edges(self):
        rng = random.Random(611)
        for _ in range(64):
            a,b = operands(rng.randint(1,8),rng.randint(1,10),rng.randint(1,8),rng)
            d,c,w,s = rng.randint(1,5),rng.randint(2,6),rng.randint(1,7),rng.randrange(25)
            order = rng.choice(['row','col','snake'])
            run = self.capture([(a,b)],size=d,cache=c,stage=s,bandwidth=w,order=order,
                               stalls=1,read_ready='1001',write_ready='011')
            self.assertEqual(run['trace'],oracle(a,b,d,order,c,w,s,1,'1001','011',-1)[2])
            self.assertFalse(check(run,[(a,b)])['mismatches'])

    def test_replacement_at_every_clock(self):
        rng = random.Random(713)
        jobs = [operands(3,3,3,rng),operands(3,3,3,rng)]
        opts = dict(size=2,cache=4,stage=5,bandwidth=3,order='snake',stalls=1,
                    read_ready='0101',write_ready='110',replace=1,commit_ready='01')
        cold = self.capture(jobs,reset_at=9999,**opts)
        for reset in range(len(cold['trace'])+1):
            run = self.capture(jobs,reset_at=reset,**opts)
            self.assertFalse(check(run,jobs)['mismatches'])
            if reset<len(cold['trace']):
                first = next(x for x in run['inspection'] if x['generation']==1)
                self.assertEqual(first['hits'],[False,False])

    def test_masked_corruption_and_invalid_trace(self):
        jobs = [([[-128,127]],[[0],[0]])]
        run = self.capture(jobs,size=1)
        run['inspection'][0]['cells'][0][1] = 127
        self.assertEqual(check(run,jobs)['mismatches'][0]['fields'],['east'])
        run['inspection'].pop()
        with self.assertRaises(ValueError):
            check(run,jobs)

    def test_limits(self):
        for args in [[],['--trace','1'],['--resume','1']]:
            self.assertEqual(invoke('1 1 1 1 1','--inspect','1',*args).returncode,2)
        job = operands(16,128,96,random.Random(4))
        proc = invoke(encode(*job),'--inspect','1','--resume','1','--trace','1','--size','16')
        self.assertEqual(proc.returncode,2)
        self.assertIn('200000 PE samples',proc.stderr)
