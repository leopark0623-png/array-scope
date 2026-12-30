import subprocess
import unittest

from examples.retry_swaps import (EXE, NAMES, SPARSE, minimum, reference, replay,
                                  solve, target)
from retry_capture import capture


class RetrySwaps(unittest.TestCase):
    def test_original_failure(self):
        case = replay('1',25,0,'D',11,14)
        self.assertEqual((case['truth'],case['unguarded']),(0,8))
        self.assertEqual(list(case['decisions'].values()),[8]+['reject']*4)

    def test_backpressure_failure(self):
        case = replay('10',27,60,'D',3,5)
        self.assertEqual((case['truth'],case['unguarded']),(4,0))
        self.assertEqual(list(case['decisions'].values()),[0,0]+['reject']*3)

    def test_unknown_is_not_none(self):
        case = replay('1',25,0,'D',1,3)
        self.assertEqual(case['decisions']['joint'],'unknown')
        self.assertEqual(case['decisions']['samples'],'reject')

    def test_unrecorded_pair(self):
        case = replay('10',64,63,'R',3,6)
        self.assertEqual(case['decisions']['samples'],case['truth'])
        self.assertEqual(case['decisions']['identity'],'reject')

    def test_edges(self):
        for mask in ('1','10'):
            for side in ('D','R'):
                case = replay(mask,64,63,side,1,15)
                self.assertEqual(set(case['decisions']),set(NAMES))
                self.assertEqual(case['decisions']['samples'],'reject')

    def test_clean_alias_outside_catalog(self):
        pair = [reference('1110',26,p) for p in (34,36)]
        self.assertEqual([target(x) for x in pair],[0,3])
        self.assertEqual(len({capture(x,SPARSE,6) for x in pair}),1)

    def test_search(self):
        self.assertIsNone(solve(set(),2))
        self.assertEqual(len(set(minimum(set()))),3)
        code = minimum({(0,2),(1,3)})
        self.assertNotEqual(code[0],code[2])
        self.assertNotEqual(code[1],code[3])

    def test_bad_arguments(self):
        for args in [('1110',25,0,'D',1,2), ('10',25,64,'R',1,2),
                     ('1',25,0,'D',3,3), ('1',25,0,'D',0,15),
                     ('1',25,0,'R',2,16), ('1',25,0,'Z',5,7)]:
            with self.assertRaises(ValueError):
                replay(*args)
        for line in ('','0 25 0','1110 25 0','10 25 -1','10 24 0','1 65 0','1 25 64','1 25 0 x'):
            result = subprocess.run([EXE],input=line+'\n',text=True,capture_output=True)
            self.assertEqual((result.returncode,result.stdout),(2,''))
