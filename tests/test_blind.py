"""Validate compressed minimax search against unpruned model runs."""
from collections import defaultdict
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

from blind import choose, rotate, _profile
from partition import solve, _problem
from test_model import EXE, invoke, operands
from verify.retention import allocation, check

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'examples'))
from partition_study import command, inputs, replay
from blind_study import JOBS, OPTS, CAPACITY, CUT, COST


def key(result):
    return result.worst,result.switches,result.wait,result.splits


class BlindTests(unittest.TestCase):
    def test_cpp_grid(self):
        raw = subprocess.check_output([ROOT/'build/blind'],input=inputs(JOBS),text=True,timeout=90)
        grid = defaultdict(dict)
        for line in raw.splitlines():
            phase,a,b,c,d,e,f,delay,reset,t = map(int,line.split())
            splits = ((a,b),(c,d),(e,f))
            self.assertNotIn(phase,grid[splits,delay])
            grid[splits,delay][phase] = (t,reset)
        self.assertEqual(len(grid),216*6)
        self.assertTrue(all(set(row)==set(range(6)) for row in grid.values()))
        _,period,duration = _problem(JOBS,OPTS,CAPACITY,CUT,COST)
        for (splits,delay),row in grid.items():
            for i,p in enumerate(_profile(splits,COST,period,duration,delay)):
                self.assertEqual(row[i],(p.cycles,p.reset))
        for fixed in [True,False]:
            for limit in range(6):
                result = choose(JOBS,OPTS,CAPACITY,CUT,COST,fixed,limit)
                exact = min((max(v[0] for v in row.values()),int(a!=b)+int(b!=c),w,(a,b,c))
                            for ((a,b,c),w),row in grid.items()
                            if w<=limit and (not fixed or a==b==c))
                self.assertEqual(key(result),exact)
        informed = [min(row[i][0] for (_,w),row in grid.items() if w==0) for i in range(6)]
        self.assertEqual(informed,[465,464,463,462,467,466])
        self.assertEqual(informed,[solve(JOBS,rotate(OPTS,i),CAPACITY,CUT,COST).cycles
                                   for i in range(6)])

    def test_deadline(self):
        r = choose(JOBS,OPTS,CAPACITY,CUT,COST)
        self.assertEqual((r.worst,r.states),(471,(6,23)))
        p = choose(JOBS,OPTS,CAPACITY,CUT,COST,max_wait=4096)
        self.assertEqual(key(p),(467,0,1,((2,3),)*3))
        self.assertEqual([t.cycles for t in p.profile],[465,464,463,462,467,466])
        repeated = OPTS[:6]+tuple(s*3 for s in OPTS[6:])
        self.assertEqual(choose(JOBS,repeated,CAPACITY,CUT,COST,max_wait=5),p)
        for i,plan in enumerate(p.profile):
            run = replay(EXE,JOBS,rotate(OPTS,i),CAPACITY,CUT,COST,plan,p.wait)
            edge = run['trace'][plan.reset+1]
            self.assertEqual((edge['phase'],edge['valid'],edge['live'],edge['visible']),
                             ('wait',False,96,0))
            self.assertEqual(run['stats']['write_bytes'],181)

    def test_wait_order_and_late_reset(self):
        seq = ((2,3),(2,3),(3,0))
        for reset in (276,9999):
            opts,args = command(OPTS,seq,COST,reset,CAPACITY)
            proc = invoke(inputs(JOBS),*args,'--retry-wait','2')
            self.assertEqual(proc.returncode,0,proc.stderr)
            r = json.loads(proc.stdout)
            check(r,JOBS,opts,reset,seq,COST,2)
            phases = [e['phase'] for e in r['trace'][reset+1:reset+6]]
            self.assertEqual(phases,[] if reset==9999 else ['switch','switch','wait','wait','load'])
            r['retry_wait'] = 1
            with self.assertRaises(ValueError):
                check(r,JOBS,opts,reset,seq,COST,2)

    def test_seeded_uncompressed_search(self):
        rng = random.Random(601)
        for i in range(16):
            jobs = [operands(rng.randint(1,4),1,rng.randint(1,4),rng) for _ in range(3)]
            opts = (2,'snake',2,1,0,i%2,rng.choice(['10','110','1']),rng.choice(['101','01']),'01')
            capacity = allocation(jobs,2,2,2)['capacity']
            cost = i%4
            layouts,period,duration = _problem(jobs,opts,capacity,3,cost)
            scores = []
            for splits in product(layouts,repeat=3):
                for delay in range(3):
                    runs = list(_profile(splits,cost,period,duration,delay))
                    scores.append((max(t.cycles for t in runs),runs[0].switches,delay,splits))
            best = choose(jobs,opts,capacity,3,cost,max_wait=2)
            self.assertEqual(key(best),min(scores))
            for offset,plan in enumerate(best.profile):
                replay(EXE,jobs,rotate(opts,offset),capacity,3,cost,plan,best.wait)

    def test_relative_write_phase_can_reverse_the_gain(self):
        # Shift the write mask alone before applying each of the six common shifts.
        # Freeze both the layout and wait rather than re-optimizing them.
        for write,expected in [('010101',[473,467]),('101010',[472,476])]:
            opts = OPTS[:7]+(write,'1')
            _,period,duration = _problem(JOBS,opts,CAPACITY,CUT,COST)
            for wait,peak in enumerate(expected):
                plans = tuple(_profile(((2,3),)*3,COST,period,duration,wait))
                self.assertEqual(max(p.cycles for p in plans),peak)
                for i,p in enumerate(plans):
                    r = replay(EXE,JOBS,rotate(opts,i),CAPACITY,CUT,COST,p,wait)
                    self.assertEqual((r['stats']['read_bytes'],r['stats']['write_bytes']),(53,181))
                    if i==4 and write=='010101':
                        retry = r['trace'][p.reset+1:]
                        for phase,counts in [('load',[16,10]),('drain',[3,0]),('store',[156,158])]:
                            self.assertEqual(sum(e['phase']==phase for e in retry),counts[wait])

    def test_invalid(self):
        for wait in (-1,1.5,4097):
            with self.assertRaises(ValueError):
                choose(JOBS,OPTS,CAPACITY,CUT,COST,max_wait=wait)
        for masks in [('0','1','1'),('11x','1','1'),('1'*65,'1','1'),('0'*12+'1','0'*10+'1','1')]:
            with self.assertRaises(ValueError):
                choose(JOBS,OPTS[:6]+masks,CAPACITY,CUT,COST)
        for value in ('-1','4097','0'):
            self.assertEqual(invoke(inputs(JOBS[:1]),'--retry-wait',value).returncode,2)
