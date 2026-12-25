from itertools import product
from math import comb
import unittest

from verify.trace_depth import capacity
from verify.capture_fifo import batch


class CapacityTest(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(comb(28,16),30421755)
        self.assertEqual(capacity(28,16,7,4),(3,1))
        self.assertEqual(capacity(28,16,7,1),(2,1))
        self.assertEqual(capacity(28,15,7,4),None)
        for bad in [(0,1,1,1),(3,4,1,1),(1,1,-1,1),(1,1,True,4)]:
            with self.assertRaises(ValueError):
                capacity(*bad)

    def test_all_small_masks(self):
        groups = {}
        cases,keys = [],[]
        for period in range(1,8):
            for value in range(1,1<<period):
                mask = f'{value:0{period}b}'
                grants = value.bit_count()
                for spacing,fmt in product(range(1,10),('packed','raw')):
                    words = 1 if fmt=='packed' else 4
                    key = (period,grants,spacing,words)
                    expect = capacity(*key)
                    # At least two whole demand cycles, plus room for the last burst.
                    records = [(i*spacing,(i+1,64,1,1)) for i in range(16)]
                    if expect is None:
                        continue
                    cases.append((16*spacing,records,16,fmt,'hold',mask))
                    keys.append(key)
        for key,(out,_) in zip(keys,batch(cases),strict=True):
            groups[key] = max(groups.get(key,0),out['peak'])
        for key,peak in groups.items():
            self.assertEqual(capacity(*key)[0],peak,key)
        self.assertGreater(len(groups),100)

    def test_long_run(self):
        # The first twelve usable edges after the first arrival are all denied.
        mask = '1'+'0'*12+'1'*15
        rows = [(7*i,(1,64,1,1)) for i in range(1024)]
        for fmt,depth in [('raw',3),('packed',2)]:
            cases = [(7168,rows,d,fmt,'hold',mask) for d in (depth,depth-1)]
            (ok,_),(short,_) = batch(cases)
            self.assertEqual((ok['peak'],ok['producer']),(depth,7168))
            self.assertGreater(short['producer'],7168)
