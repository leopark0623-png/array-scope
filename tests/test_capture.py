from copy import deepcopy
from itertools import product
import os
import subprocess
import unittest
from pathlib import Path

from examples.capture_fifo import MASKS, source
from verify.capture_fifo import BINARY, batch, calendar, check, unpack

PROGRAM = Path(os.environ.get('CAPTURE_BINARY',BINARY))
ROW = (16,4096,16,128)


def replay(case):
    return list(batch([case],PROGRAM))[0]


class CaptureTest(unittest.TestCase):
    def test_registered_and_replace(self):
        result,rows = replay((2,[(0,ROW),(1,(1,1,1,1))],1,'packed','hold','1'))
        self.assertEqual(result['decisions'],[[0,1],[1,1]])
        self.assertEqual(result['words'],[[1,1078067216],[2,8650785]])
        self.assertEqual(rows,[list(ROW),[1]*4])
        self.assertEqual((result['producer'],result['total']),(2,3))

    def test_partial_word(self):
        records = [(0,ROW),(3,ROW),(4,ROW)]
        drop,_ = replay((5,records,1,'raw','drop','1'))
        self.assertEqual(drop['decisions'],[[0,1],[3,0],[4,1]])
        hold,_ = replay((5,records,1,'raw','hold','1'))
        self.assertEqual(hold['decisions'],[[0,1],[4,1],[8,1]])
        self.assertEqual((hold['producer'],hold['total']),(9,13))

    def test_extreme_service(self):
        out,_ = replay((1,[(0,ROW)],1,'raw','hold','1'+'0'*255))
        self.assertEqual((out['producer'],out['total']),(1,1025))
        self.assertEqual(out['words'][-1],[1024,128])

    def test_reject(self):
        for line in ['','1 1 raw hold 0 0','1 1 raw hold 1x 0','1 0 raw hold 1 0',
                     '1 1 raw block 1 0','1 1 short hold 1 0','1 1 raw drop 1 0 extra',
                     '1 1 raw drop 1 1 1 1 1 1 1','1 1 raw drop 1 1 0 17 1 1 1',
                     '1 1 raw drop 1 1 0 1 1 1 2','1 1 packed hold 1 1 0 1 1 1',
                     '2 1 packed hold 1 2 0 1 1 1 1 0 1 1 1 1']:
            p = subprocess.run([PROGRAM],input=line+'\n',capture_output=True,text=True)
            self.assertEqual((p.returncode,p.stdout),(2,''),line)
        with self.assertRaises(ValueError):
            unpack(2**31)

    def test_corruptions(self):
        case = (5,[(0,ROW),(4,(1,1,1,1))],1,'raw','hold','1')
        original,_ = replay(case)
        for name,i,j in [('words',0,0),('words',4,1),('decisions',1,0),('decisions',1,1)]:
            broken = deepcopy(original)
            broken[name][i][j] += 1
            with self.assertRaises(ValueError):
                check(case,broken)
        for key in ['total','peak','producer']:
            with self.assertRaises(ValueError):
                check(case,dict(original,**{key:0}))

    def test_scan(self):
        n,records = source()
        for fmt,slots in [('raw',3),('packed',2)]:
            no_limit = calendar(n,records,len(records),fmt,'hold',MASKS[1])
            self.assertEqual(no_limit['peak'],slots)
            out,_ = replay((n,records,slots,fmt,'hold',MASKS[1]))
            self.assertEqual(out['producer'],61)
        out,_ = replay((n,records,2,'raw','hold',MASKS[1]))
        self.assertEqual((out['producer'],out['total']),(65,67))
        out,_ = replay((n,records,2,'raw','drop',MASKS[1]))
        self.assertEqual([i+1 for i,(_,ok) in enumerate(out['decisions']) if not ok],[4,8])

    def test_exhaustive_short_traces(self):
        # All subsets of five source edges and every live six-edge grant mask.
        count = 0
        for bits in range(32):
            records = [(t,(1+t,4096-t,16-t,128-t)) for t in range(5) if bits>>t&1]
            cases = [(5,records,d,fmt,policy,f'{mask:06b}')
                     for d,fmt,policy,mask in product((1,2,3),('raw','packed'),
                                                      ('drop','hold'),range(1,64))]
            for case,(out,rows) in zip(cases,batch(cases,PROGRAM),strict=True):
                _,_,depth,fmt,policy,mask = case
                need = calendar(5,records,5,fmt,'hold',mask)['peak']
                self.assertEqual(depth>=need, len(rows)==len(records) and out['producer']==5)
                count += 1
        self.assertEqual(count,24192)
