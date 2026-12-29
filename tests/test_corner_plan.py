"""Exercise periodic jumps, bank conflict counts and the two phase objectives."""
from itertools import product
from random import Random
import unittest

from corner_plan import Service, Profile, occupancy, estimate, minimax, rotations, worst_time
from examples.plan_check import check
from verify.banking import rounds


class TestCornerPlan(unittest.TestCase):
    def test_period_wrap(self):
        for width in range(1,7):
            for bits in product('01',repeat=width):
                if '1' not in bits:
                    continue
                service = Service(''.join(bits))
                for start in range(2*width):
                    t = start
                    for n in range(14):
                        self.assertEqual(service.finish(start,n),t)
                        while bits[t%width]=='0':
                            t += 1
                        t += 1
        self.assertEqual(Service('0'*63+'1').finish(64,10000),640064)

    def test_diagonals(self):
        for h,k,w in product(range(1,8),repeat=3):
            top = [[1]*w]*k
            left = [[1]*k]*h
            actual = [sum(bool(group) for group in batches)
                      for batches in rounds(left,top,max(h,w),2,0,0)]
            predicted = [max(occupancy(s,h,k,k-1),occupancy(s,w,k,1-w))
                         for s in range(k+h+w-2)]
            self.assertEqual(predicted,actual)

    def test_ranking(self):
        phases = list(rotations(2,2,Profile()))
        pairs = [(r.cycles,c.cycles) for _,r,c in phases]
        self.assertEqual(pairs,[(100,104),(81,73),(69,70)])
        self.assertEqual(minimax(pairs),('column',8,4))
        self.assertEqual(minimax([(9,8),(7,8)]),('tie',1,1))
        self.assertEqual(minimax([(6,6),(8,9)]),('row',0,1))
        self.assertEqual(minimax([(10,10)]),('tie',0,0))

    def test_conflicting_objectives(self):
        pairs = [(99,101),(97,91),(93,95),(91,85)]
        self.assertEqual(worst_time(pairs),('row',99,101))
        self.assertEqual(minimax(pairs),('column',6,2))
        self.assertEqual(worst_time([(2,3),(3,1)]),('tie',3,3))
        with self.assertRaises(ValueError):
            worst_time([])

    def test_cpp_bounds(self):
        for d,k in ((2,1),(2,64),(16,1),(16,64)):
            check(d,k,Profile('1',(1,)))
        check(2,2,Profile('1',(64,),read='0'*63+'1',commit='10'))

    def test_unseen_profiles(self):
        rng = Random(222)
        def mask():
            return ''.join(rng.choice('01') for _ in range(rng.randrange(6)))+'1'
        for _ in range(12):
            p = Profile(mask(),tuple(rng.randint(1,11) for _ in range(7)),
                        rng.choice(('serial','elastic')),bool(rng.randrange(2)),mask(),mask(),mask())
            check(rng.randint(7,10),rng.randint(7,13),p)

    def test_reject(self):
        for args in (dict(response='0'),dict(read='11X'),dict(write='1'*65),dict(commit=''),
                     dict(latency=()),dict(latency=(True,)),dict(latency=(65,)),
                     dict(latency=(0,)),dict(mode='other'),dict(stalls=1)):
            with self.assertRaises(ValueError):
                Profile(**args)
        for args in ((1,2,'row'),(17,2,'row'),(2,0,'column'),(2,65,'column'),
                     (2,True,'row'),(3,2,'other')):
            with self.assertRaises(ValueError):
                estimate(*args)
        for pairs in ([],[(1,-1)],[(False,1)]):
            with self.assertRaises(ValueError):
                minimax(pairs)
        with self.assertRaises(ValueError):
            Service('1').finish(0,-1)
