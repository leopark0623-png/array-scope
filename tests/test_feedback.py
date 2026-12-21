"""Independent bounds from raw C++ runs, plus closed-loop and error replays."""
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import json
import random
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'examples'))
from feedback import study
from feedback_study import JOBS, OPTS, CAPACITY, CUT, COST, command, replay
from retain_study import inputs
from test_model import EXE, invoke, operands
from verify.retention import allocation, check


def oracle(grid, mask, period):
    """Use the independent C++ enumeration already collected by test_alignment.

    On this workload the first three clocks always offer input reads. A single
    read cannot empty the four-byte A panel. Compute the observed word directly.
    """
    args = JOBS,OPTS[:8]+(mask,),CAPACITY,CUT,COST
    budgets = [(0,1),(0,period),(1,2),(2,2),(3,1),(3,2)]
    policies,lower = study(*args,budgets)
    groups = defaultdict(list)
    for (path,wait),row in grid.items():
        groups[path[:2]].append((wait,row))
    # First choose a fixed prefix. Each address needs one action good for
    # every start at that address. Compare worst time only, independent of ties.
    checks = [(key,p,False) for key,p in policies.items()]
    if mask=='00001':
        paid,_ = study(*args,[(3,2)],min_wait=1)
        checks.append(((3,2),paid[3,2],True))
    for (bits,mod),policy,paid_wait in checks:
        answer = []
        for options in groups.values():
            best = {}
            for wait,row in options:
                # Waiting a whole period adds exactly P clocks to delay zero.
                penalty = period if paid_wait and wait==0 else 0
                worst = {}
                for (r,_,_),(finish,reset) in row.items():
                    bucket = (('001101'*2)[r:r+bits],reset%mod)
                    worst[bucket] = max(worst.get(bucket,0),finish+penalty)
                for bucket,finish in worst.items():
                    best[bucket] = min(best.get(bucket,finish),finish)
            answer.append(max(best.values()))
        if min(answer)!=policy.worst:
            raise AssertionError((bits,mod,min(answer),policy.worst))
        for key,plan in policy.profile.items():
            addr = policy.addresses[key]
            delay = policy.actions[addr][2]
            if grid[plan.splits,delay%period][key]!=(plan.cycles-delay//period*period,plan.reset):
                raise AssertionError('selected policy differs from open-loop run')
    if lower!=max(min(row[key][0] for row in grid.values()) for key in policies[3,2].profile):
        raise AssertionError('incorrect fully informed bound')


class FeedbackTests(unittest.TestCase):
    def test_deadline_and_cost(self):
        args = JOBS,OPTS[:8]+('00001',),CAPACITY,CUT,COST
        policies,lower = study(*args,[(0,1),(0,30),(2,2),(3,1),(3,2)])
        self.assertEqual([p.worst for p in policies.values()],[482,482,482,482,479])
        self.assertEqual(lower,479)
        self.assertEqual(len(set(policies[3,2].addresses.values())),12)
        self.assertEqual({a for a in policies[3,2].actions},{(2,3,0),(2,3,1)})
        paid,_ = study(*args,[(3,2)],min_wait=1)
        self.assertEqual(paid[3,2].worst,482)
        for p in [policies[0,30],policies[3,2],paid[3,2]]:
            for key in p.profile:
                run = replay(EXE,*args,p,key)
                if p is paid[3,2]:
                    self.assertGreaterEqual(run['retry_wait'],1)

    def test_seeded_histories(self):
        rng = random.Random(140)
        for i in range(8):
            jobs = [operands(rng.randint(1,4),rng.randint(1,3),rng.randint(1,3),rng)
                    for _ in range(3)]
            opts = (2,['col','row','snake'][i%3],2,2,0,i%2,'01','101','10')
            budget = allocation(jobs,2,2,2)['capacity']
            args = jobs,opts,budget,2,i%3
            plans,_ = study(*args,[(0,1),(6,2)],max_wait=2)
            self.assertLessEqual(plans[6,2].worst,plans[0,1].worst)
            for key in plans[6,2].profile:
                replay(EXE,*args,plans[6,2],key)

    def test_final_beat_and_unused_capacity(self):
        # History 001 selects row 1. The unused larger row still needs storage.
        table = [(3,0,0),(2,3,1)]+[(2,3,0)]*6
        local,args = command(OPTS,((2,3),(2,3)),188,20,2,3,table)
        proc = invoke(inputs(JOBS),*args)
        self.assertEqual(proc.returncode,0,proc.stderr)
        run = json.loads(proc.stdout)
        self.assertEqual(run['observation']['index'],1)
        self.assertEqual(run['transaction']['discarded_bytes'],20)
        self.assertEqual(run['footprint']['capacity'],188)
        def verify(data):
            check(data,JOBS,local,run['reset_at'],((2,3),)*3,2,1,(3,1,table,20))
        verify(run)
        for field in ('history','index','modulus','bits'):
            bad = deepcopy(run)
            bad['observation'][field] += 1
            with self.assertRaises(ValueError):
                verify(bad)
        args[args.index('--capacity')+1] = '187'
        self.assertEqual(invoke(inputs(JOBS),*args).returncode,2)

    def test_event_without_lookup(self):
        from retain_study import flags
        args = flags(OPTS,0)[:-2]+['--reset-after','5']
        run = json.loads(invoke(inputs(JOBS),*args).stdout)
        self.assertNotIn('observation',run)
        self.assertEqual(run['transaction']['discarded_bytes'],5)
        check(run,JOBS,OPTS,run['reset_at'])
        reference = json.loads(invoke(inputs(JOBS),*flags(OPTS,run['reset_at'])).stdout)
        del run['reset_after']
        self.assertEqual(run,reference)

    def test_rejections(self):
        _,args = command(OPTS,((2,3),(2,3)),188,5,2,0,[(2,3,0)])
        for key,value in [('--read-bits','1'),('--reset-after','21'),('--reset-after','0'),
                          ('--bandwidth','2'),('--retry-table','2:3:1,'),
                          ('--retry-table','2:3:4097'),('--retry-table','2:3'),
                          ('--retry-table',','.join(['2:3:0']*129))]:
            bad = args.copy()
            bad[bad.index(key)+1] = value
            self.assertEqual(invoke(inputs(JOBS),*bad).returncode,2,key)
        for extra in [('--reset-at','270'),('--later-splits','2:3,2:3'),('--retry-wait','0')]:
            self.assertEqual(invoke(inputs(JOBS),*args,*extra).returncode,2)
        for budgets in [[],[(7,1)],[(1,0)],[(6,5)],[(True,1)]]:
            with self.assertRaises(ValueError):
                study(JOBS,OPTS,CAPACITY,CUT,COST,budgets)
        with self.assertRaises(ValueError):
            study(JOBS,OPTS,CAPACITY,CUT,COST,[(1,2)],max_wait=0,min_wait=1)
