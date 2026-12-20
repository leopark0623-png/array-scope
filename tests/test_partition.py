"""Compute the optimum again using only full C++ runs and observed store edges."""
from itertools import product
import json
from pathlib import Path
import random
import sys
import unittest

from test_model import EXE, invoke, operands, matmul
from verify.retention import check
from partition import solve, Plan

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'examples'))
from partition_study import JOBS, OPTS, CUT, replay, command, inputs


def stream(jobs,opts,splits,cost,reset,budget):
    local,args = command(opts,splits,cost,reset,budget)
    result = invoke(inputs(jobs),*args)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return local,json.loads(result.stdout)


class PartitionTests(unittest.TestCase):
    def exhaustive(self,jobs,opts,cut,cost,budget):
        # Derive physical slot size from explicit row and column panel lengths.
        lengths = [4*len(a)*len(b[0]) for a,b in jobs]
        pool = budget-lengths[0]-max(lengths[1:])
        slot = max(len(b)*min(opts[0],n-i) for a,b in jobs
                   for n in (len(a),len(b[0])) for i in range(0,n,opts[0]))
        layouts = [(l,s) for l in range(2,129) for s in range(pool+1) if slot*l+s<=pool]
        cuts = {}
        plans = []
        final = matmul(*jobs[2])
        for a,b,c in product(layouts,repeat=3):
            if (a,b) not in cuts:
                _,probe = stream(jobs,opts,(a,b,b),cost,10**9,budget)
                commit = next(e['cycle'] for e in probe['trace'] if e['visible']==0)
                writes = [clk for clk,_,_ in probe['stores'] if clk>commit]
                cuts[a,b] = writes[cut-1]+1
            reset = cuts[a,b]
            _,r = stream(jobs,opts,(a,b,c),cost,reset,budget)
            self.assertEqual(r['transaction']['discarded_bytes'],cut)
            self.assertEqual(r['c'],final)
            self.assertEqual(r['trace'][reset]['phase'],'reset')
            self.assertEqual(len(r['trace']),r['stats']['cycles'])
            plans.append(Plan(len(r['trace']),int(a!=b)+int(b!=c),(a,b,c),reset))
        self.assertEqual(min(plans),solve(jobs,opts,budget,cut,cost))
        self.assertEqual(min(p for p in plans if not p.switches),
                         solve(jobs,opts,budget,cut,cost,True))
        return len(plans)

    def test_all_triples(self):
        self.assertEqual(self.exhaustive(JOBS,OPTS,CUT,3,264),1000)
        rng = random.Random(551)
        jobs = [operands(*shape,rng) for shape in [(2,1,3),(3,1,3),(3,1,1)]]
        opts = (2,'col',2,3,0,1,'011','1001','01010')
        self.assertEqual(self.exhaustive(jobs,opts,15,2,66),64)

    def test_deadline_and_control(self):
        self.assertEqual((ROOT/'examples/partition.txt').read_text(),inputs(JOBS))
        for fixed,bound in [(False,264),(True,268)]:
            for budget in range(256,bound+1):
                plan = solve(JOBS,OPTS,budget,CUT,3,fixed)
                self.assertEqual(plan.cycles<=450,budget==bound)
                replay(EXE,JOBS,OPTS,budget,CUT,3,plan)
        best = solve(JOBS,OPTS,264,CUT,3)
        base = solve(JOBS,OPTS,264,CUT,3,True)
        self.assertEqual(best,Plan(448,1,((3,0),(2,4),(2,4)),302))
        self.assertEqual(base,Plan(466,0,((2,4),)*3,320))
        _,wrong = stream(JOBS,OPTS,best.splits,3,base.reset,264)
        self.assertEqual((len(wrong['trace']),wrong['stats']['resets'],wrong['c']),
                         (310,0,matmul(*JOBS[1])))
        self.assertEqual(solve(JOBS,OPTS,264,CUT,20).cycles,464)
        self.assertEqual(solve(JOBS,OPTS,264,CUT,21),base)

    def test_nominal_deadline_can_fail(self):
        for cost,expected in [(3,[448,447,446,445,450,449]),(5,[448,451,450,449,450,449])]:
            for phase,elapsed in enumerate(expected):
                masks = tuple(s[phase%len(s):]+s[:phase%len(s)] for s in OPTS[6:])
                opts = OPTS[:6]+masks
                best = solve(JOBS,opts,264,CUT,cost)
                self.assertEqual(best.splits,((3,0),(2,4),(2,4)))
                self.assertEqual(best.cycles,elapsed)
                replay(EXE,JOBS,opts,264,CUT,cost,best)

    def test_reset_during_switch_and_capacity(self):
        splits = ((2,0),(3,0),(2,7))
        opts,probe = stream(JOBS,OPTS,splits,4,10**9,264)
        start = next(e['cycle'] for e in probe['trace'] if e['phase']=='switch')
        for t in range(start,start+5):
            _,r = stream(JOBS,OPTS,splits,4,t,264)
            check(r,JOBS,opts,t,splits,4)
            self.assertEqual(sum(e['phase']=='switch' for e in r['trace']),t-start+4)
            self.assertEqual(r['trace'][t]['live'],128)
        for seq in [splits,((2,0),(2,0),(2,8))]:
            _,args = command(OPTS,seq,4,10**9,263)
            p = invoke(inputs(JOBS),*args)
            self.assertEqual((p.returncode,p.stdout),(2,''))
            self.assertIn('264 bytes',p.stderr)

    def test_phase_and_shape_changes(self):
        rng = random.Random(871)
        for i in range(32):
            jobs = [operands(rng.randrange(1,5),rng.randrange(1,4),rng.randrange(1,6),rng)
                    for _ in range(3)]
            opts = (2,['row','col','snake'][i%3],2,3,0,i%2,'101','1001','010')
            splits = tuple((rng.randint(2,4),rng.randint(0,8)) for _ in jobs)
            cost = i%6
            local,probe = stream(jobs,opts,splits,cost,10**9,512)
            start = next(e['cycle'] for e in probe['trace'] if e['generation']==1)
            t = rng.randint(start,len(probe['trace']))
            _,r = stream(jobs,opts,splits,cost,t,512)
            check(r,jobs,local,t,splits,cost)
            for key in ('read_bytes','prefetched','blocked'):
                r['stats'][key] += 1
                with self.assertRaises(ValueError):
                    check(r,jobs,local,t,splits,cost)
                r['stats'][key] -= 1
            r['splits'][2][1] += 1
            with self.assertRaises(ValueError):
                check(r,jobs,local,t,splits,cost)

    def test_invalid(self):
        for cut,cost,budget in [(1,0,264),(0,0,264),(98,0,264),(82,-1,264),(82,3,255)]:
            with self.assertRaises(ValueError):
                solve(JOBS,OPTS,budget,cut,cost)
        _,args = command(OPTS,((2,0),)*3,1,300,264)
        for field in ('2:0','1:0,2:0','2:0,2:4097','2:0,2:0,','2:0,','2,2:0','2:0,2:0:0'):
            p = invoke(inputs(JOBS),*args[:-3],field)
            self.assertEqual((p.returncode,p.stdout),(2,''))
        for flags in [('--switch-cost','0'),('--later-splits','2:0,2:0')]:
            self.assertEqual(invoke(inputs(JOBS[:1]),*flags).returncode,2)
