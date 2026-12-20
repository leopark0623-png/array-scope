"""Independent phase rotation at the C++ port, including the entire demo."""
from itertools import permutations
import json
from math import lcm
from pathlib import Path
import subprocess
import unittest

from robust import Scheduler, analyze, routes
from test_model import EXE


def example():
    return Scheduler(6,3,12,size=4,cache=4,bandwidth=6,read_ready='1001',write_ready='10000')


class RobustTests(unittest.TestCase):
    def check_cpp(self, shape, size, cache, width, stage, holds, read, write, demo=False):
        model = Scheduler(*shape,size=size,cache=cache,bandwidth=width,stage=stage,
                          stalls=holds,read_ready=read,write_ready=write)
        period = lcm(len(read),len(write))
        def rotated(mask, i):
            return ''.join(mask[(j+i)%len(mask)] for j in range(len(mask)))
        cases = [(*shape,size,cache,width,stage,holds,rotated(read,i),rotated(write,i))
                 for i in range(period)]
        payload = ''.join(' '.join(map(str,c))+'\n' for c in cases)
        out = subprocess.check_output([EXE.parent/'enumerate'], input=payload,
                                      text=True,timeout=150)
        lines = iter(out.splitlines())
        paths = list(permutations(range(model.count)))
        samples = [[tuple(map(int,next(lines).split())) for _ in paths] for _ in cases]
        self.assertIsNone(next(lines,None))
        best = [min((t,b,p) for p,(t,b) in zip(paths,row)) for row in samples]
        result = analyze(model)
        self.assertEqual(result['oracle']['cycles'],[x[0] for x in best])
        self.assertEqual(result['oracle']['paths'],[list(x[2]) for x in best])
        if demo:
            file = Path(__file__).resolve().parents[1]/'examples'/'uncertainty.js'
            lab = json.loads(file.read_text().removeprefix('const lab = ').strip()[:-1])
            study = lab['cases'][str(stage)]
            self.assertEqual(study['opt'],result['oracle']['cycles'])
            self.assertEqual(len(study['ids']),len(paths))
        ranks = []
        count = 0
        for j,(p,traffic,times) in enumerate(routes(model)):
            self.assertEqual(p,paths[j])
            self.assertEqual([(t,traffic) for t in times],[row[j] for row in samples])
            gaps = [row[j][0]-ref[0] for row,ref in zip(samples,best)]
            ranks.append((max(gaps),sum(times),traffic,p))
            if demo:
                self.assertEqual(lab['paths'][j],''.join(map(str,p)))
                self.assertEqual(study['vectors'][study['ids'][j]],[traffic,*times])
            count += period
        self.assertEqual(count,len(paths)*period)
        self.assertEqual(tuple(result['robust']['path']),min(ranks)[3])

    def test_all_demo_pairs(self):
        for stage in (0,6,12,18):
            self.check_cpp((6,3,12),4,4,6,stage,0,'1001','10000',True)

    def test_prefetch_holds_shared_factor(self):
        self.check_cpp((5,6,8),3,2,2,25,1,'100010','1010')

    def test_extra_beat_catches_store_slot(self):
        data = Path(__file__).resolve().parents[1]/'examples'/'6x3x12.txt'
        for stage,read,store,finish in [(12,134,146,302),(18,78,141,297)]:
            args = [EXE,'--resume','1','--cache','4','--bandwidth','6',
                    '--stage',str(stage),'--read-ready','0011','--write-ready','01000',
                    '--path','0,1,5,2,3,4','--trace','1']
            job = json.loads(subprocess.check_output(args,input=data.read_bytes()))
            self.assertEqual(job['stats']['read_bytes'],78)
            self.assertEqual(job['stats']['cycles'],finish)
            self.assertEqual(job['stats']['peak_bytes'],stage)
            accepted = [f for f in job['trace'] if f['ready']]
            self.assertEqual([f['cycle'] for f in accepted if f['panel']=='B' and
                              f['target']==2 and f['offset']==6],[read])
            self.assertEqual(min(f['cycle'] for f in accepted if f['tile']==2 and
                                 f['phase']=='store'),store)

    def test_deadline_frontier(self):
        for bound,count,gap in [(306,0,None),(307,12,10),(308,24,10),(309,102,5),(322,720,5)]:
            result = analyze(example(),bound)
            self.assertEqual(result['feasible'],count)
            self.assertEqual(result['nominal']['max_regret'],15)
            self.assertEqual(result['deadline']['worst'],307)
            self.assertEqual(result['robust']['worst'],309)
            winner = result['constrained']
            if count:
                self.assertEqual(winner['max_regret'],gap)
                self.assertLessEqual(max(winner['cycles']),bound)
            else:
                self.assertIsNone(winner)

    def test_phase_invariance(self):
        base = analyze(example())
        shifted = analyze(Scheduler(6,3,12,size=4,cache=4,bandwidth=6,
                                    read_ready='0011',write_ready='01000'))
        for k in ('average','robust','deadline'):
            self.assertEqual(shifted[k]['path'],base[k]['path'])
            times = base[k]['cycles']
            self.assertEqual(shifted[k]['cycles'],times[9:]+times[:9])
        self.assertNotEqual(shifted['nominal']['path'],base['nominal']['path'])

    def test_singleton_and_budget_errors(self):
        result = analyze(Scheduler(1,1,1,read_ready='01',write_ready='1'))
        self.assertEqual(result['robust']['regret'],[0,0])
        # Two distinct reads at 1 and 3, compute at 4, store at 5. Rotation saves one clock.
        self.check_cpp((1,1,1),4,2,8,0,0,'01','1')
        self.assertEqual(result['robust']['cycles'],[6,5])
        for budget in (0,True,1.2,-1):
            with self.assertRaises(ValueError):
                analyze(example(),budget)
        for model in (Scheduler(12,1,12), Scheduler(8,1,16,read_ready='1'*25)):
            with self.assertRaises(ValueError):
                analyze(model)
