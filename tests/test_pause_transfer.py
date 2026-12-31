"""Test generalization, the stationary constraint and the first missed deadline."""
from itertools import combinations, product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from examples.pause_transfer import (FIXED, PERIOD, ROOT, compile_policy, controller,
                                     deadline, direct, scenarios, stationary, sweep, table)
from test_finite_schedule import reverse


class Transfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.moving = table()
        cls.still = stationary()

    def test_compiler_and_runtime(self):
        base,compact = compile_policy(self.moving)
        cap,guarded = compile_policy(self.moving,self.still)
        self.assertEqual((base,cap), (1234,1248))
        keys = set(product(range(13,16),range(55,61)))-{(15,58)}
        self.assertEqual(set(compact),keys)
        self.assertEqual(set(guarded),keys)
        # Check every in-range residue, the hole and the surrounding perimeter.
        calls = list(product(range(831,1025),range(879,977)))+[(1,65535),(65535,1)]
        for (t,u),(_,a,b) in zip(calls,controller(calls,compare=True)):
            xy = t//64,u//16
            self.assertEqual((a,b),(compact.get(xy,FIXED),guarded.get(xy,FIXED)))

    def test_sweep(self):
        for rows,totals,noisy,peaks in [
            (self.moving,[3106170,3302844,3300646,3454022],
             [78755318,82943776,82928200,86350550],[1234,1234,1248,1248]),
            (self.still,[933768,957580,920678,953738],
             [23419944,24038058,23191212,23843450],[546,546,454,454])]:
            cases = list(sweep(rows))
            self.assertEqual(len(cases),105600)
            clean = [v for _,_,e,f,v in cases if e==f==0]
            all_costs = [v for *_,v in cases]
            self.assertGreaterEqual(min(map(min,all_costs)),0)
            self.assertEqual(list(map(sum,zip(*clean))),totals)
            self.assertEqual(list(map(sum,zip(*all_costs))),noisy)
            self.assertEqual(list(map(max,zip(*all_costs))),peaks)

    def test_guard_lower_bound(self):
        # Bins 13 and 57. Expand both intervals by two clocks on each side.
        states = set()
        calendars = (self.still,self.moving)
        for i,rows in enumerate(calendars):
            refs = [r[0] for r in reverse(rows,64,3,2)]
            self.assertEqual(refs,[r[3] for r in scenarios(rows)])
            for (p,d,t,_),ref in zip(scenarios(rows),refs):
                q = (p+t)%PERIOD
                if 830 <= t <= 897 and 910 <= rows[q][1] <= 929:
                    states.add((i,q,ref-t))
        self.assertEqual(len(states),217)
        group = sorted(states)
        # A candidate must meet 454 when stationary AND beat 1248 when moving.
        for plan in combinations(range(3,64),3):
            for k,(i,q,lower) in enumerate(group):
                rows = calendars[i]
                now = q
                for j in range(1,64):
                    if j in plan:
                        now += 2
                    now += rows[now%PERIOD][1]
                if now-q-lower > (454,1247)[i]:
                    # Try the most recent rejecting state first on the next plan.
                    group[0],group[k] = group[k],group[0]
                    break
            else:
                self.fail(f'better common plan {plan}')

    def test_deadline(self):
        self.assertEqual(deadline(self.moving,19),(3408414,1234))
        self.assertEqual(deadline(self.moving,20),(3416608,1294))
        self.assertEqual(set(compile_policy(self.moving,earliest=61)[1].values()),
                         {(61,62,63)})

    def test_replay(self):
        for moving,p,d,e,f,expected in [
                (False,1772,False,0,0,[396,546,396,396]),
                (False,256,True,-2,-2,[246,106,396,190]),
                (True,28,True,0,0,[818,1116,324,324]),
                (True,32,False,0,0,[798,90,798,798])]:
            rows = self.moving if moving else self.still
            self.assertEqual([v for _,v in direct(rows,moving,p,d,e,f)],expected)

    def test_reject(self):
        for value in (2,62,True,3.5):
            with self.assertRaises(ValueError):
                compile_policy(self.moving,earliest=value)
        with self.assertRaises(ValueError):
            compile_policy(self.moving,self.still,4)
        raw = '2\n'+''.join(f'{r[1]} {r[3]}\n' for r in self.moving)
        for args,source in [(['guarded'],raw), (['guarded'],raw+raw),
                            (['compact','3x'],raw), (['compact','62'],raw),
                            (['guarded','3'],raw), (['pair','3'],raw)]:
            self.assertEqual(subprocess.run([ROOT/'build/compile-feedback',*args],
                             input=source,text=True,capture_output=True).returncode,2)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'sample.csv'
            for body in ('','0,2,5','1,984,950','0,956,902','0,4,8\n0,4,8'):
                path.write_text('phase,warm,delayed\n'+body)
                with self.assertRaises(ValueError):
                    stationary(path)
