"""Contrast the four receiver policies at the first mismatching edge."""
from dataclasses import replace
import random
import subprocess
import unittest

from examples.allocation_study import Case, MODES, WITNESSES, capture
from test_model import EXE
from verify.watch import check


def schedules(case):
    return [replace(case,tags=n,policy=p) for p,n in MODES]


class AllocationTests(unittest.TestCase):
    def test_witnesses(self):
        expected = [(102,102,32,32),(107,107,107,32),(78,17,17,17),
                    (78,82,82,82),(33,93,93,93),(29,25,24,24)]
        for row,times in zip(WITNESSES,expected,strict=True):
            _,d,m,a,b,k,_,_ = row
            cases = schedules(Case(2,d,m,a,b,pattern=k))
            self.assertEqual(tuple(t for _,t,_,_ in capture(EXE,cases)),times)

    def test_causal_prefix(self):
        for case in schedules(Case(2,64,'11001',4,5)):
            a,b = [g for _,_,_,g in capture(EXE,[case,replace(case,pattern='double')])]
            # Includes the issue at clock 8. Its response is not known yet.
            self.assertEqual(a[:a.index('tick 8')+1], b[:b.index('tick 8')+1])

    def test_no_alias(self):
        case = Case(2,64,'00001',5,9,'pool','double')
        _,_,_,rows = next(capture(EXE,[case]))
        i = rows.index('tick 12')-1
        self.assertEqual(rows[i],'issue 1 1 0')
        for addr in ('0 0','0 1','1 0'):
            with self.assertRaisesRegex(ValueError,'clock 12:'):
                check(case,rows[:i]+['issue '+addr+' 0']+rows[i+1:])

    def test_policies_cannot_be_substituted(self):
        case = Case(2,16,'11100',4,11,'pool')
        _,t,_,rows = next(capture(EXE,[case]))
        self.assertEqual(t,24)
        # Three tags produce the same result and duration, with different addresses.
        with self.assertRaisesRegex(ValueError,'clock 7:'):
            check(replace(case,tags=3,policy='cyclic'),rows)

    def test_long_stalls(self):
        rng = random.Random(71)
        cases = []
        for _ in range(500):
            width = rng.randint(1,64)
            mask = ''.join(rng.choices('01',k=width-1))+'1'
            a = rng.randint(0,7)
            for pattern in ('single','double'):
                cases.extend(schedules(Case(2,rng.randint(2,64),mask,a,a+rng.randint(1,9),
                                            pattern=pattern)))
        self.assertEqual(sum(1 for _ in capture(EXE,cases)),4000)

    def test_reject_unsupported(self):
        for bad in ('1 5 1 0 1 whole single','3 5 1 0 1 pool double','2 5 1 0 1 whole',
                    '2 5 1 0 1 pool extra','2 5 1 0 1 invalid single','2 5 1 0 1 pool single x'):
            p = subprocess.run([EXE.with_name('watch')],input=bad+'\n',text=True,capture_output=True)
            self.assertEqual(p.returncode,2)
        with self.assertRaises(ValueError):
            Case(3,4,'1',1,2,'pool')
