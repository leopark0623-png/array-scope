"""Guarded and legacy words must be distinguishable even when both carry 36 bits."""
from copy import deepcopy
import random
import subprocess
import unittest

from test_flight import EXE, FLIGHT, execute, inputs, DEMO, OPTS, flags, check
from test_model import encode, operands, matmul
from verify import flight


class SumGuardTests(unittest.TestCase):
    def test_cli(self):
        for exe,option in [(EXE,'13'),(FLIGHT,'013'),(FLIGHT,'0'),(FLIGHT,'257'),(FLIGHT,'-1')]:
            p = subprocess.run([exe,'--resume','1','--trace','1','--sum-guard',option],
                               input='1 1 1 -128 127',capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0)
            self.assertIn('sum-guard',p.stderr)
            self.assertFalse(p.stdout)

    def test_codes(self):
        for m,width in [(13,36),(263,41)]:
            limit = 257**4*m
            self.assertEqual((limit-1).bit_length(),width)
            self.assertEqual(flight.unpack(limit-1,m),(256,256,256,256,m-1))
            for x in (-1,True,limit,2**width-1):
                with self.assertRaises(ValueError):
                    flight.unpack(x,m)

    def test_all_sides_and_signed_boundaries(self):
        rng = random.Random(212)
        for side in range(1,17):
            a,b = operands(side+1,7,side+1,rng)
            a[0][:2] = [-128,-128]
            b[0][0],b[1][0] = -128,127
            args = ['--size',str(side),*'--resume 1 --trace 1 --stalls 1 --order snake'.split()]
            data = encode(a,b)
            base = execute(EXE,data,args+['--inspect','1'])
            for m in (13,263):
                got = execute(FLIGHT,data,args+['--sum-guard',str(m)])
                self.assertEqual(got['c'],matmul(a,b))
                self.assertEqual(flight.check(base,got,[(a,b)],m),[])

    def test_retained_resets(self):
        data = inputs(DEMO)
        for reset in range(33,94):
            args = flags(OPTS,reset)
            base = execute(EXE,data,args+['--inspect','1','--tap','1'])
            check(base,DEMO,OPTS,reset)
            for m in (13,263):
                got = execute(FLIGHT,data,args+['--sum-guard',str(m)])
                self.assertEqual(base['c'],got['c'])
                self.assertEqual(flight.check(base,got,DEMO,m),[])

    def test_no_format_guessing(self):
        data = inputs(DEMO)
        args = flags(OPTS,50)+['--inspect','1']
        base = execute(EXE,data,args)
        got = execute(FLIGHT,data,args+['--sum-guard','13'])
        for m in (None,263,13.0):
            with self.assertRaises(ValueError):
                flight.check(base,got,DEMO,m)
        for value in (0,257**4*13):
            bad = deepcopy(got)
            bad['flight']['samples'][0][-1] = value
            with self.assertRaises(ValueError):
                flight.check(base,bad,DEMO,13)

    def test_non_opposite_pair_can_escape(self):
        for m in (None,13,263):
            self.assertEqual(flight.word([[0]*5]*2,m),
                             flight.word([[0]*4+[514],[0]*4+[-257]],m))

    def test_shared_advance_error(self):
        job = ([[1,2,3]],[[4],[5],[6]])
        data = encode(*job)
        args = '--resume 1 --trace 1 --size 1 --stalls 1 --inspect 1'.split()
        base = execute(EXE,data,args)
        got = execute(FLIGHT,data,args+['--sum-guard','13'])
        self.assertFalse(flight.check(base,got,[job],13))
        sample = next(s for s in got['flight']['samples'] if s[3]==0)
        sample[3] = 1
        got['trace'][sample[0]]['phase'] = 'mac'
        with self.assertRaisesRegex(ValueError,'schedule'):
            flight.check(base,got,[job],13)
