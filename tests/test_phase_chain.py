"""Exercise job boundaries, recurrence and absolute-clock corruption."""
import unittest
from copy import deepcopy

from examples.phase_chain import (CASES, PERIOD, absolute, doubling, duration, flight,
                                  measure, orbit, validate)


class ChainTest(unittest.TestCase):
    def test_period_and_odd_start(self):
        # Odd start is allowed for an individual flight. Commit always
        # returns the next job to the even subspace with no idle gap.
        for start in (0,1,PERIOD-2,PERIOD-1):
            r = flight(start,8,'progress',True)
            self.assertEqual(r,flight(start+PERIOD,8,'progress',True))
            self.assertEqual((start+len(r['trace']))%2,0)

    def test_reject_bad_boundaries(self):
        r = flight(0,8,'progress',True)
        with self.assertRaises(AssertionError):
            absolute(r,2,True)
        for edit in ('write','read','retirement','commit','return','gap'):
            bad = deepcopy(r)
            rows = bad['trace']
            if edit=='write':
                row = next(e for e in rows if e['panel']=='C')
                row['ready'] = not row['ready']
            if edit=='read':
                row = next(e for e in rows if 'sample_read' in e)
                row['sample_read'] = not row['sample_read']
            if edit=='retirement':
                bad['retirement']['quiet_cycle'] += 1
            if edit=='commit':
                bad['transaction']['commit_cycle'] -= 1
            if edit=='return':
                row = next(e for e in rows if 'response' in e)
                row['response']['ready'] = not row['response']['ready']
            if edit=='gap':
                rows[2]['cycle'] += 1
            with self.subTest(edit=edit),self.assertRaises(AssertionError):
                absolute(bad,0,True)

    def test_cold_state_and_large_counts(self):
        # First job takes exactly one full period. Returning to this
        # phase must not charge cold setup again.
        rows = [[2,4,PERIOD,PERIOD,6] for _ in range(PERIOD//2)]
        validate(rows)
        path = orbit(rows,0,3)
        self.assertEqual(path[1],1)
        for n in (0,1,2,529,530,1000000):
            want = PERIOD+4*(n-1) if n else 0
            self.assertEqual(duration(path,n),want)
            if n:
                self.assertEqual(doubling(rows,3,n)[0],want)
        for n in (-1,True,1.25):
            with self.assertRaises(ValueError):
                duration(path,n)
        for start,col in [(1,0),(PERIOD,0),(0,len(CASES)),(-2,0)]:
            with self.assertRaises(ValueError):
                orbit(rows,start,col)
        with self.assertRaises(ValueError):
            validate(rows[:-1])
        rows[7][1] = 3
        with self.assertRaises(ValueError):
            validate(rows)

    def test_five_launch_modes(self):
        self.assertEqual(measure((True,0)),[958,926,886,886,944])
        self.assertEqual(measure((False,0)),[926,952,926,926,944])

    def test_unrolled_chains(self):
        # No memoized phase table or cycle skip. Use full absolute times.
        for start,expected in [(0,[40,-18,-346,-832]),(6,[-10,None,46,930]),
                               (28,[34,None,-106,-990])]:
            times = [start,start]
            for i in range(1,65):
                for j in (0,1):
                    r = flight(times[j],8 if i==1 and j else 0,'progress',True)
                    times[j] += r['transaction']['commit_cycle']+1
                if i in (1,7,16,64):
                    target = expected[(1,7,16,64).index(i)]
                    if target is not None:
                        self.assertEqual(times[0]-times[1],target)


if __name__=='__main__':
    unittest.main()
