from copy import deepcopy
from itertools import product
import os
from pathlib import Path
import subprocess
import unittest

from examples.trace_reader import examples, source, MODES
from verify.trace_reader import Case, BINARY, check, batch, delivery

PROGRAM = Path(os.environ.get('READER_BINARY',BINARY))
FIELD = (16,4096,16,128)


def run(case):
    return next(batch([case],PROGRAM))


class ReaderTest(unittest.TestCase):
    def test_grid_examples(self):
        cases = list(examples(source()[1]))
        traces = list(batch(cases,PROGRAM))
        self.assertEqual([delivery(t) for t in traces],
                         [None,66,81,70,70,70,66,66,114,None,7,7])
        self.assertEqual(traces[0][19][9:],[1,3,0])
        self.assertEqual(traces[0][22][3:6],[1,1,0])
        self.assertEqual(traces[0][22][-1],1)
        self.assertEqual(traces[7][79][3:6],[6,0,1])
        self.assertEqual(len(traces[7]),80)
        with self.assertRaisesRegex(ValueError,'unfinished'):
            check(cases[7],traces[7][:66])

    def test_reset_wins_over_response(self):
        trace = run(Case(((0,FIELD,2,1),),resets=(1,2)))
        self.assertEqual(trace[2][3:6],[0,0,1])
        self.assertEqual(trace[3][1:3],[0,0])
        self.assertEqual(trace[5][7],3225550864)
        self.assertEqual(delivery(trace),6)

    def test_held_marker_and_replay(self):
        trace = run(Case(((0,FIELD,1,1),),ready='00001',resets=(4,)))
        self.assertEqual(trace[2][6:8],trace[3][6:8])
        self.assertEqual(trace[4][6:9],[-1,0,0])
        self.assertEqual(delivery(trace),10)

    def test_tie_and_no_same_edge_tag_reuse(self):
        t = run(Case(((0,FIELD,2,1),(1,FIELD,1,1),(2,FIELD,2,1)),depth=3))
        self.assertEqual(t[2][1:5],[-1,-1,0,0])
        self.assertEqual(t[3][1:5],[2,0,1,1])
        self.assertEqual(t[3][6:9],[0,1078067216,1])

    def test_trace_errors(self):
        case = Case(((0,FIELD,2,1),),resets=(1,))
        trace = run(case)
        for col in range(12):
            wrong = deepcopy(trace)
            wrong[2][col] += 1
            with self.assertRaisesRegex(ValueError,'clock 2'):
                check(case,wrong)
        for broken in [[], trace[:-1], trace+trace, [[False]*12], None]:
            with self.assertRaises(ValueError):
                check(case,broken)

    def test_bad_lines(self):
        good = '1 reserve 1 0 1 0 1 1 1 1 2 1'
        for line in ['',good+' extra',good[:-2],'0'+good[1:].replace('reserve','x'),
                     good.replace('1 reserve','0 reserve'),good.replace('reserve 1','reserve 0'),
                     good.replace('reserve 1','reserve 10x'),good.replace(' 0 1 0 ',' 2 1 1 1 0 '),
                     good.replace(' 2 1',' 257 1'),good.replace(' 1 2 1',' 2 2 1')]:
            p = subprocess.run([PROGRAM],input=line+'\n',text=True,capture_output=True)
            self.assertEqual((p.returncode,p.stdout),(2,''),line)

    def test_small_streams(self):
        total = 0
        for delays in product((1,2,4),repeat=3):
            rows = tuple((i,FIELD,d,1) for i,d in enumerate(delays))
            cases = [Case(rows,depth,mode,f'{mask:03b}',reset)
                     for depth,mode,mask,reset in product((1,2,3),MODES,range(1,8),
                         [(),(0,),(1,),(2,),(3,),(4,),(5,),(2,3)])]
            for case,trace in zip(cases,batch(cases,PROGRAM),strict=True):
                if trace[-1][-1]:
                    self.assertEqual(case.mode,'blind')
                    self.assertGreaterEqual(len(trace),4)
                else:
                    self.assertIsNotNone(delivery(trace))
                    self.assertEqual(trace[-1][8],3)
                total += 1
        self.assertEqual(total,13608)
