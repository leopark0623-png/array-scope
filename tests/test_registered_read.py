"""Verify the priced read observation without relying on the mask walker."""
from itertools import product
import json
import unittest

from examples.launch_risk_check import JOBS
from examples.read_phase_check import counterexample
from read_phase import compare, study, registered_scores, combine, frontier
from test_fixed_launch import trees, run


class RegisteredTest(unittest.TestCase):
    def test_separate_pin_edge_and_waits(self):
        for read in ('10','01'):
            result = run(127,'10001','--lookup-gaps','1,1','--read-ready',read,
                         '--read-bypass','1','--register-read','1')
            self.assertEqual(result.returncode,0,result.stderr)
            trace = json.loads(result.stdout)['trace']
            prefix = trace[:next(i for i,e in enumerate(trace) if e['phase']=='load')]
            self.assertEqual([e['phase'] for e in prefix],['reset','read_sample']+
                             (['sample','lookup','sample','lookup','sample'] if read=='10' else [])+
                             ['decide'])
            self.assertEqual([(e['cycle'],e['sample_read']) for e in trace if 'sample_read' in e],
                             [(1,read=='01')])
            self.assertEqual([(e['cycle'],e['sample_ready']) for e in trace if 'sample_ready' in e],
                             [(2,False),(4,True),(6,False)] if read=='10' else [])
            self.assertFalse(any(e['valid'] or e['ready'] for e in prefix[1:]))

    def test_all_histories(self):
        # Index precomputed bounds by the complete three-bit response
        # history. The high read pin always chooses load clock three.
        for job in JOBS:
            tables,_ = study(*job,registered=True)
            scores = registered_scores(tables)
            for (mask,depths),delay in product(trees(),(1,2,3)):
                for read,rows in tables.items():
                    costs = []
                    for i,a,b in product(range(5),range(2),range(2)):
                        times = (1,2,3+a,4+a+b)
                        bits = ''.join('10001'[(i+t)%5] for t in times[1:])
                        depth = depths[int(bits,2)]
                        costs.append(rows[i][times[depth]+delay-1])
                    self.assertEqual(scores[read][mask,delay][:2],
                                     (max(x.value for x,y in costs),max(0,max(y.value for x,y in costs))))
            points = frontier(combine(scores,True))
            # Compare against allowing *any* rule on each read phase.
            pairs = {(max(a.finish,b.finish),max(a.loss,b.loss))
                     for a,b in product(scores['10'].values(),scores['01'].values())}
            for cap in {loss for finish,loss in pairs}:
                self.assertEqual(min((f,l) for f,l in pairs if l<=cap),
                                 min(r[:2] for r in points if r.loss<=cap))

    def test_infeasible_threshold_and_fallback(self):
        for job,limit,finish in zip(JOBS,(52,74,60),(172,290,520)):
            below = compare(*job,limit-1,check=True)
            self.assertIsNone(below['registered']['selected'])
            self.assertEqual(below['registered']['minimum_cap'],limit)
            self.assertNotIn('cases',below['registered'])
            self.assertEqual(below['without_parallel_sampling'],'shared')
            result = compare(*job,limit,check=True)
            self.assertEqual(result['registered']['selected']['finish'],finish)
            self.assertEqual(result['without_parallel_sampling'],'shared' if finish==520 else 'registered')

    def test_same_changes(self):
        runs = counterexample()
        self.assertEqual([r['end']-runs[0]['end'] for r in runs],[0,46,82,46])
        self.assertEqual([r['packets'][0][0] for r in runs],[25,27,31,29])

    def test_reject_invalid_modes(self):
        for val in ('1','-1','2','yes'):
            r = run(3,'10001','--read-ready','10','--register-read',val)
            self.assertEqual((r.returncode,r.stdout),(2,''))
            self.assertIn('--register-read',r.stderr)
