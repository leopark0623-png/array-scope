"""Finite impossibility certificates using raw job durations and exact reports."""
from itertools import combinations
import subprocess
import unittest

from examples.pause_frontier import (PAGE, PERIOD, ROOT, batch, compile_curves,
                                     embedded, replay, schedule, stationary, table, timeline)


def optimum(rows,phase):
    # Keep distinct elapsed times without merging on phase or using the C++ DP.
    states = {(0,0)}
    for j,row in enumerate(rows):
        states = {(t+gap+row[(phase+t+gap)%PERIOD][1 if j else 3],spent+gap//2)
                  for t,spent in states
                  for gap in ((0,2) if j>=3 and spent<3 else (0,))}
    return min(t for t,k in states if k==3)


class Frontier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()
        cls.data = embedded(PAGE)
        cls.paths = list(combinations(range(19,64),3))

    def filter_paths(self,paths,phase,cut,report,limit):
        rows = batch(self.c,1,cut)
        baseline = optimum(rows,phase)
        t = timeline(rows,phase,True,paths[0])[17][1]
        self.assertLessEqual(abs(t-report),2)
        return [path for path in paths
                if timeline(rows,phase,True,path)[-1][2]+1-phase-baseline<=limit]

    def test_962_forces_old_peak(self):
        # Even perfect bin resolution cannot separate these noisy reports.
        paths = self.paths
        self.assertEqual(len(paths),14190)
        for p,c,size in [(2016,2,27),(2016,3,8),(2016,17,7),(2017,2,1)]:
            paths = self.filter_paths(paths,p,c,962,587)
            self.assertEqual(len(paths),size)
        self.assertEqual(paths,[(26,30,63)])
        self.assertFalse(self.filter_paths(paths,300,2,962,1703))

    def test_922_limits_improvement(self):
        paths = self.paths
        for c in (22,26,10,24,28,25,19,39,20,31,32):
            paths = self.filter_paths(paths,2015,c,922,588)
        self.assertEqual(len(paths),12)
        for phase,size in [(70,2),(762,1),(1133,0)]:
            paths = self.filter_paths(paths,phase,2,922,1349)
            self.assertEqual(len(paths),size)

    def test_direct_flight(self):
        for limit,phase,elapsed,excess in [
                (572,300,59108,1704),(588,300,58510,1106),
                (588,762,58622,1350),(588,2016,58088,588)]:
            policy = schedule(self.data,18,16,limit)
            actual,_,_ = replay(self.c,policy,2,-2,True,phase=phase)
            self.assertEqual(actual,elapsed)
            self.assertEqual(actual-optimum(batch(self.c,1,2),phase),excess)

    def test_frontier_and_budget(self):
        for curves in self.data['curves'].values():
            for points in curves.values():
                for a,b in zip(points,points[1:]):
                    self.assertLess(a['window'],b['window'])
                    self.assertGreater(a['full'],b['full'])
                for p in points:
                    for path in [p['fallback'],*p['branches'].values()]:
                        self.assertTrue(p['sample']<path[0]<path[1]<path[2]<=63)
        for width in (1,8,16):
            self.assertEqual(schedule(self.data,18,width,587)['full'],1704)
            self.assertEqual(schedule(self.data,18,width,588)['full'],1350)
        with self.assertRaises(ValueError):
            schedule(self.data,18,16,571)
        self.assertEqual(schedule(self.data,23,16,588)['full'],1422)

    def test_last_legal_sample(self):
        p, = compile_curves(self.c,60,(65535,))['65535']
        self.assertEqual(p['fallback'],[61,62,63])
        self.assertEqual(p['branches'],{'0':[61,62,63]})
        self.assertEqual(p['absent'],[p['window'],p['full']])

    def test_invalid(self):
        for m,widths in [(2,(16,)),(61,(16,)),(18,()),(18,(0,)),(18,(65536,)),(18,(8,8))]:
            with self.assertRaises(subprocess.CalledProcessError):
                compile_curves(self.c,m,widths)
        for raw in ('','2 3 4','4 65534 3','100 300 0','3 4 5'):
            self.assertEqual(subprocess.run([ROOT/'build/pause-frontier'],input=raw,text=True).returncode,2)
