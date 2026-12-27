"""Exercise physical alignment, signed values, truncated and corrupt captures."""
from copy import deepcopy
from dataclasses import replace
from tempfile import TemporaryDirectory
import unittest

from examples.cell_trace import (TAP, MODES, inputs, collect, measure, mutant, scenario,
                                 summarize, workload)
from examples.coupled import SHAPES
from examples.payload import control, experiment
from verify.cell_trace import arithmetic, diagnostic, verdict


class TestCellTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = workload()
        cls.cfg = replace(scenario(8,(75,88)),words=2)
        with TemporaryDirectory() as folder:
            binary = mutant(folder)
            cls.runs = [collect(cls.source,replace(cls.cfg,words=n),binary) for n in (2,8)]

    def test_cutoffs(self):
        for (data,expected,gap),slip in zip(self.runs,(16,0),strict=True):
            self.assertEqual(data['publish'],91+slip)
            self.assertEqual(data['install'],54+slip)
            self.assertEqual(data['record'][0],[113,0,227,0,0])
            self.assertEqual(data['record'][-1],[118,3,129,1,1])
            self.assertEqual(data['paths'][1][3][-1][-2:],[-81,687])
            self.assertEqual(data['paths'][1][3][5],[73+slip,'T',4,-6,3,-34,734])
            for mode in MODES:
                for t in range(119):
                    v = summarize(data,expected,gap,mode,t)
                    fault = mode in ('lane','both')
                    missing = mode in ('gap','both') and t>=113
                    self.assertEqual(v['first'],73+slip if fault and t>=73+slip else None)
                    self.assertEqual(v['matrix'],'pending' if t<91+slip else
                                     'wrong' if fault else 'correct')
                    self.assertEqual(v['wrong'],[3] if fault and t>=91+slip else [])
                    self.assertEqual(v['descriptor']['first'],113 if missing else None)
                    self.assertEqual(v['descriptor']['status'],'mismatch' if missing else
                                     'complete' if t==118 else 'pending')

    def test_descriptor_can_finish_before_publication(self):
        data,expected,gap = collect(inputs(True),self.cfg)
        self.assertEqual((data['publish'],data['record'][-1][0]),(154,118))
        self.assertEqual(data['paths'][0][3][5][0],115)
        clean = summarize(data,expected,gap,'clean',118)
        self.assertEqual((clean['matrix'],clean['descriptor']['status']),('pending','complete'))
        self.assertEqual(summarize(data,expected,gap,'gap',113)['descriptor']['first'],113)
        self.assertEqual(summarize(data,expected,gap,'clean',154)['matrix'],'correct')

    def test_gap_and_bad_frame(self):
        data,expected,gap = self.runs[0]
        self.assertEqual(diagnostic(expected,expected[:113])['status'],'pending')
        self.assertEqual(diagnostic(expected,gap[:114])['status'],'mismatch')
        for seq in (expected+[expected[-1]],gap[:-1]+[[0,256,0,1]],[[0,True,1,0]]):
            with self.assertRaises(ValueError):
                diagnostic(expected,seq)
        for t in (-1,119,True):
            with self.assertRaises(ValueError):
                summarize(data,expected,gap,'clean',t)

    def test_disagreeing_probes(self):
        args,opts,gold = self.source
        a,b = opts['replace'][2][-1]
        job = measure(*self.source,self.cfg,TAP)
        def check(j):
            return arithmetic(j,gold,a,b,3)
        for col in range(5):
            bad = deepcopy(job)
            bad['updates'][0][col] += 1
            with self.assertRaises(ValueError):
                check(bad)
        for change in ('drop','duplicate','map','stage','publication'):
            bad = deepcopy(job)
            if change=='drop':
                bad['updates'].pop()
            elif change=='duplicate':
                bad['updates'].append(bad['updates'][0])
            elif change=='map':
                bad['coupled'][70][19] = 0
            elif change=='stage':
                bad['events'][88][4] = 0
            else:
                bad['publication_clocks'] -= 1
            with self.assertRaises(ValueError):
                check(bad)
        # An isolated bad observation must not be propagated into the matrix verdict.
        job['updates'][0][-1] += 1
        v = verdict(check(job),job['beats'],job['beats'])
        self.assertEqual((v['first'],v['matrix']),(74,'correct'))

    def test_extremes_and_tails(self):
        for m,k,n,d in ((1,1,1,1),(2,128,1,128),(3,11,3,4),(1,17,3,1)):
            args,opts = experiment((*SHAPES[:-1],(m,k,n,d)),tuple(range(6,49,7)),tags=(2,4,1))
            a,b = opts['replace'][2][-1]
            for i,row in enumerate(a):
                row[:] = [-128 if i==0 else 127]*k
            for row in b:
                row[:] = [-128]*n
            gold,_ = control(args,opts)
            job = measure(args,opts,gold,self.cfg,TAP)
            paths = arithmetic(job,gold,a,b,d)
            self.assertEqual(len(paths),m*n)
            for cell,path in enumerate(paths):
                self.assertTrue(all(e[-2]==e[-1] for e in path))
                self.assertEqual(path[-1][-1],k*(16384 if cell<n else -16256))
