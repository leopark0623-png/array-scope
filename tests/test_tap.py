"""Cross-check token tags, validity, payload and independence of the input tap."""
from copy import deepcopy
import json
import random
import unittest

from test_model import encode, invoke, operands, matmul
from verify import pins, tap


class TapTests(unittest.TestCase):
    def run_job(self, job, d, *flags):
        args = ['--size',str(d),'--resume','1','--trace','1','--inspect','1',*flags]
        data = encode(*job)
        baseline = invoke(data,*args)
        proc = invoke(data,*args,'--tap','1')
        self.assertEqual(proc.returncode,0,proc.stderr)
        run = json.loads(proc.stdout)
        self.assertEqual({k:v for k,v in run.items() if k!='boundary'},json.loads(baseline.stdout))
        self.assertEqual(run['c'],matmul(*job))
        report,expected,_ = pins.replay(run,[job])
        summary,actual = tap.audit(run,report)
        self.assertEqual(actual,expected)
        self.assertEqual(summary['input_errors']+summary['latch_errors'],0)
        self.assertEqual(summary['lanes'],2*d*len(run['inspection']))
        self.assertEqual(summary['valid'],sum(f['cells'][i*d][0]+f['cells'][i][2]
                         for f in run['inspection'] if run['trace'][f['cycle']]['phase']=='mac'
                         for i in range(d)))
        return run

    def test_option_contract(self):
        for args in [[],['--resume','1','--trace','1'],['--inspect','1'],['--tap','1']]:
            proc = invoke('1 1 1 1 1','--tap','1',*args)
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
        self.assertEqual(invoke('1 1 1 1 1','--tap','2').returncode,2)
        self.assertEqual(invoke('1 1 1 1 1','--tap','0').returncode,0)

    def test_noninterference(self):
        rng = random.Random(2873)
        for i in range(48):
            d = 1+i%6
            job = operands(rng.randint(1,9),rng.randint(1,8),rng.randint(1,9),rng)
            with self.subTest(i=i):
                self.run_job(job,d,'--order',('col','row','snake')[i%3],'--stalls',str(i%2),
                             '--cache',str(2+i%5),'--stage',str(i%13),'--bandwidth',str(i%7+1),
                             '--read-ready','01011','--write-ready','001')

    def test_idle_clipped_and_signed_extremes(self):
        job = ([[-128,127,0]],[[0],[-128],[127]])
        run = self.run_job(job,16,'--stalls','1')
        rows = run['boundary']
        self.assertEqual(rows[0]['lanes'][0],[0,-128])
        self.assertEqual(rows[0]['lanes'][16],[0,0])
        self.assertEqual(rows[2]['lanes'],[[-1,0]]*32)
        self.assertEqual(run['inspection'][2]['cells'][0],[1,127,1,-128,-16256])
        self.assertEqual(rows[3]['lanes'][0],[2,0])
        self.run_job(([[-128]*128]*16,[[-128]*16]*128),16,'--stalls','1')

    def test_tag_and_payload_are_separate(self):
        job = ([[4,4]],[[3],[3]])
        run = self.run_job(job,2)
        for i,value,counts in [(0,[1,4],(1,0)),(2,[0,-1],(1,1)),(1,[0,0],(1,1))]:
            bad = deepcopy(run)
            bad['boundary'][0]['lanes'][i] = value
            report,expected,_ = pins.replay(bad,[job])
            self.assertIsNone(report['first'])
            summary,actual = tap.audit(bad,report)
            self.assertEqual((summary['input_errors'],summary['latch_errors']),counts)
            self.assertEqual(summary['first_input']['lane'],i%2)
            self.assertEqual(summary['first_input']['side'],'west' if i<2 else 'north')
            self.assertEqual(expected==actual,i==0)

    def test_reject_malformed_trace(self):
        job = ([[1,2]],[[3],[4]])
        run = self.run_job(job,1)
        report = pins.replay(run,[job])[0]
        for value in (None,True,[],[0],[0,True],[-1,2],[2,1],[0,128],[-2,0]):
            bad = deepcopy(run)
            bad['boundary'][0]['lanes'][0] = value
            with self.assertRaises(ValueError):
                tap.audit(bad,report)
        for rows in ([],run['boundary']*2,run['boundary'][::-1],[{},{}]):
            with self.assertRaises(ValueError):
                tap.audit(dict(run,boundary=rows),report)

    def test_hold_has_no_transfer(self):
        job = ([[1,2,3]],[[4],[5],[6]])
        run = self.run_job(job,1,'--stalls','1')
        run['boundary'][2]['lanes'][1] = [1,5]
        report = pins.replay(run,[job])[0]['tap']
        self.assertEqual((report['holds'],report['input_errors'],report['latch_errors']),(1,1,0))
        self.assertEqual(report['first_input']['expected'],[-1,0])
