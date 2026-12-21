"""Cross independent service offsets without relying on the planner's orbits."""
from collections import defaultdict
from itertools import product
from math import lcm
from pathlib import Path
import random
import subprocess
import sys
import unittest

import alignment
import blind
from partition import _problem
from test_model import EXE, operands
from verify.retention import allocation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'examples'))
from blind_study import JOBS, OPTS, CAPACITY, CUT, COST
from partition_study import inputs, replay


class AlignmentTests(unittest.TestCase):
    def grid(self, commit, expected, informed):
        opts = OPTS[:8]+(commit,)
        raw = subprocess.check_output([ROOT/'build/blind',commit],input=inputs(JOBS),
                                      text=True,timeout=240)
        grid = defaultdict(dict)
        for line in raw.splitlines():
            r,w,k,a,b,c,d,e,f,delay,reset,t = map(int,line.split())
            row = grid[((a,b),(c,d),(e,f)),delay]
            self.assertNotIn((r,w,k),row)
            row[r,w,k] = t,reset
        layouts,period,orbits,ds = alignment.tables(JOBS,opts,CAPACITY,CUT,COST)
        triples = set(product(range(6),range(2),range(len(commit))))
        self.assertEqual(period,lcm(6,len(commit)))
        self.assertEqual(len(orbits)*period,len(triples))
        self.assertEqual(set().union(*orbits),triples)
        self.assertEqual(len(grid),216*period)
        for splits in product(layouts,repeat=3):
            for delay in range(period):
                plans = alignment.expand(orbits,ds,splits,COST,delay)
                row = grid[splits,delay]
                self.assertEqual(set(row),triples)
                self.assertEqual(row,{key:(p.cycles,p.reset) for key,p in plans.items()})
        from test_feedback import oracle
        oracle(grid,commit,period)
        for fixed in (False,True):
            for cap in (0,1,period-1):
                answer = alignment.choose(JOBS,opts,CAPACITY,CUT,COST,fixed,cap)
                best = min((max(row.values())[0],int(a!=b)+int(b!=c),w,(a,b,c))
                           for ((a,b,c),w),row in grid.items()
                           if w<=cap and (not fixed or a==b==c))
                self.assertEqual(answer[:4],best)
                self.assertEqual(answer.worst,expected[int(fixed)])
        # Knowing the relative alignment permits separate choices by orbit.
        optima = [min(max(row[key][0] for key in group) for row in grid.values())
                  for group in orbits]
        self.assertEqual(optima,informed)
        self.assertEqual(optima,[blind.choose(JOBS,alignment.shift(opts,group[0]),CAPACITY,
                                              CUT,COST,max_wait=period-1).worst
                                 for group in orbits])

    def test_always_ready(self):
        self.grid('1',(473,473),[467,472])

    def test_three_commits(self):
        self.grid('001',(478,478),[471,469,468,476,473,475])

    def test_five_commits(self):
        self.grid('00001',(482,483),[473,479])

    def test_independent_direct_calendar(self):
        rng = random.Random(753)
        for i in range(12):
            jobs = [operands(rng.randint(1,3),1,rng.randint(1,3),rng) for _ in range(3)]
            masks = (rng.choice(['01','001','1001']),rng.choice(['01','101']),'10')
            opts = (2,['row','col','snake'][i%3],2,1,0,i%2,*masks)
            budget = allocation(jobs,2,2,1)['capacity']
            cost = i%4
            scores = defaultdict(list)
            best = alignment.choose(jobs,opts,budget,3,cost,max_wait=2)
            for key in product(*(range(len(s)) for s in masks)):
                # Rebuild all three masks directly for each start, without grouping.
                local = opts[:6]+tuple(s[n:]+s[:n] for n,s in zip(key,masks))
                layouts,period,service = _problem(jobs,local,budget,3,cost)
                for path in product(layouts,repeat=3):
                    for delay in range(3):
                        t = 0
                        for gen,layout in enumerate(path):
                            if gen and path[gen-1]!=layout:
                                t += cost
                            if gen==2:
                                t += delay
                            t += service(gen,t%period,layout)
                        scores[path,delay].append(t)
                replay(EXE,jobs,local,budget,3,cost,best.profile[key],best.wait)
            self.assertEqual(best[:4],min((max(ts),int(a!=b)+int(b!=c),w,(a,b,c))
                                          for ((a,b,c),w),ts in scores.items()))

    def test_missed_commit_window(self):
        opts = OPTS[:8]+('00001',)
        for fixed,offer,finish in [(True,477,479),(False,477,479)]:
            result = alignment.choose(JOBS,opts,CAPACITY,CUT,COST,fixed,29)
            key = (0,1,1)
            run = replay(EXE,JOBS,alignment.shift(opts,key),CAPACITY,CUT,COST,
                         result.profile[key],result.wait)
            self.assertEqual(run['stats']['cycles'],finish)
            self.assertEqual(run['trace'][offer]['panel'],'K')
            self.assertFalse(run['trace'][offer]['ready'])
            self.assertTrue(run['trace'][offer+1]['ready'])
        common = blind.choose(JOBS,opts,CAPACITY,CUT,COST,max_wait=29)
        _,_,groups,ds = alignment.tables(JOBS,opts,CAPACITY,CUT,COST)
        plan = alignment.expand(groups,ds,common.splits,COST,common.wait)[key]
        run = replay(EXE,JOBS,alignment.shift(opts,key),CAPACITY,CUT,COST,plan,common.wait)
        self.assertEqual((plan.reset,plan.cycles),(283,484))
        self.assertEqual([e['cycle'] for e in run['trace'] if e['generation']==2
                          and e['panel']=='K'],[481,482,483])

    def test_limits_and_symmetry(self):
        def run(masks,wait=0):
            return alignment.choose(JOBS,OPTS[:6]+masks,CAPACITY,CUT,COST,max_wait=wait)
        for masks in [('0','1','1'),('1','','1'),('01','1','x'),('1'*65,'1','1'),
                      ('00000001','00000001','001'),('1','1')]:
            with self.assertRaises(ValueError):
                run(masks)
        for wait in (-1,False,4097):
            with self.assertRaises(ValueError):
                run(OPTS[6:],wait)
        self.assertEqual(run(('001101'*2,'01','11'),4096),run(OPTS[6:],5))
        self.assertEqual(run(('1','1','1'),4096).orbits,(((0,0,0),),))
        opts = OPTS[:6]+('01','001','1')
        self.assertEqual(run(opts[6:],7)[:4],blind.choose(JOBS,opts,CAPACITY,CUT,COST,max_wait=7)[:4])
        self.assertEqual(run(('001101','10','1'),5)[:4],run(OPTS[6:],5)[:4])
