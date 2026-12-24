import random
import subprocess
import unittest

from verify.split_k import BINARY, compare, expected, run


class SplitK(unittest.TestCase):
    def audit(self, *args, **kwargs):
        actual = run(*args, **kwargs)
        compare(actual, expected(*args, **kwargs))
        return actual

    def test_extremes(self):
        for k in (1, 127, 128, 129, 255, 256, 257, 4096):
            job = self.audit([[-128]*k], [[-128, 127]]*k, min(k,128), 384)
            self.assertEqual(job['c'], [k*16384, -k*16256])

    def test_odd_tail_and_capacity_cliffs(self):
        for room, keep in [(0,0),(7,0),(8,2),(31,6),(32,8),(35,8),(36,9)]:
            job = self.audit([[1]*5]*3, [[-1,0,2]]*5, 2, 12+room)
            self.assertEqual(job['kept'], keep)
            self.assertEqual(job['bytes']['R'], 8*(9-keep))
            self.assertEqual(job['bytes']['R'], job['bytes']['W'])
            self.assertEqual(job['cycles'], 6+17+15+5+4*((9-keep+1)//2))

    def test_reset_every_clock(self):
        # Three passes, two local sums and one spilled tail, including a cancelled final beat.
        args = ([[1,2,-3,4,-5]], [[-128,1,127]]*5, 2, 16, ('001','0001','10'))
        clean = self.audit(*args)
        self.assertEqual({row[0] for row in clean['events']}, set('ABTMRWC'))
        for i in range(clean['cycles']+1):
            result = self.audit(*args, reset=i)
            self.assertEqual(result['c'], clean['c'])
            self.assertEqual(result['resets'], int(i < clean['cycles']))
            self.assertEqual(result['events'][:i], clean['events'][:i])

    def test_signed_rectangles(self):
        rng = random.Random(709)
        for m,n in [(1,16),(16,1),(16,16),(3,5),(7,2)]:
            for k,d in [(129,128),(17,1),(33,8),(251,93)]:
                a = [[rng.randint(-128,127) for _ in range(k)] for _ in range(m)]
                b = [[rng.randint(-128,127) for _ in range(n)] for _ in range(k)]
                args = (a,b,d,(m+n)*d+2*m*n,('101','001','01101'))
                result = self.audit(*args)
                self.audit(*args,reset=result['cycles']-2)

    def test_first_bad_payload(self):
        args = ([[-128]*129], [[-128]]*129, 128, 256, ('1','00001','1'))
        got = run(*args)
        tick = next(i for i,e in enumerate(got['events']) if e[0]=='R')
        got['events'][tick][5] *= -1
        with self.assertRaisesRegex(ValueError, f'clock {tick} '):
            compare(got, expected(*args))

    def test_reject(self):
        good = '1 1 1 1 2 1 1 1 -1 0 -128 127'.split()
        for i, value in [(0,17),(1,4097),(2,0),(3,0),(3,129),(4,1),(5,'00'),
                         (6,'1x'),(7,'1'*33),(8,-2),(9,2),(10,-129),(11,128),
                         (11,''),(12,7)]:
            tokens = good.copy()
            tokens[i:i+1] = [str(value)]
            p = subprocess.run([BINARY],input=' '.join(tokens),text=True,capture_output=True)
            self.assertEqual((p.returncode,p.stdout),(2,''))
