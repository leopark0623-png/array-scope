"""Exercise the slot scheduler in C++ and enumerate legal short schedules."""
from collections import Counter
import csv
import json
from itertools import product
import unittest

import test_model
from examples.rotation_study import (HERE, MASKS, DELAYS, CUTS, WINDOWS, capture,
                                     compare, workload, args)
from verify import wire, stores, recycle, residency
from verify.slot_bound import earliest, rotated

EXE = test_model.EXE


def enumerate_slots(count, latency, mask, lifetime, bits, history):
    """Step a concrete FIFO with every possible slot assignment.

    For a fixed assignment delaying a grant cannot make a later transfer
    earlier. Service and expiration are both monotone in arrival time.
    """
    for word in product((0,1),repeat=count):
        used = [0,0]
        deadline = {}
        for j,t in enumerate(history):
            slot = j%2
            deadline[slot,used[slot]%(1<<bits)] = t+lifetime
            used[slot] += 1
        pending = []
        grants = []
        transfers = []
        for t in range(10,200):
            if pending and pending[0][0]<=t and mask[t%len(mask)]=='1':
                _,key = pending.pop(0)
                deadline[key] = t+lifetime
                transfers.append(t)
            if len(grants)<count:
                slot = word[len(grants)]
                key = slot,used[slot]%(1<<bits)
                if all(k[0]!=slot for _,k in pending) and t>=deadline.get(key,0):
                    used[slot] += 1
                    grants.append(t)
                    pending.append((t+latency,key))
            if len(transfers)==count:
                yield list(zip(grants,transfers))
                break
        else:
            raise AssertionError('enumeration timed out')


class RotationTests(unittest.TestCase):
    def test_exhaustive_short(self):
        for params in product((1,3),('1','10','11000'),(1,5,9),range(3),
                              ((),(4,6,9))):
            bound = earliest(10,6,*params)
            achieved = False
            for schedule in enumerate_slots(6,*params):
                self.assertTrue(all(i>=x and t>=y for (i,t),(x,y) in zip(schedule,bound)))
                achieved |= schedule==bound
            self.assertTrue(achieved,params)

    def test_reset_win(self):
        cfg = ('11000',2,26,29,2)
        (old,f,lb),_ = capture(EXE,*cfg,False)
        (past,r,rb),_ = capture(EXE,*cfg,True)
        self.assertEqual(old,past)
        self.assertEqual(old[-2:],[(21,30),(25,31)])
        self.assertEqual((lb,rb),(164,164))
        self.assertEqual((f[2],r[2]),((46,50),(45,50)))
        self.assertEqual((f[10],r[10]),((80,85),(79,81)))
        self.assertEqual((f[-1][1],r[-1][1]),(165,161))

    def test_reset_loss(self):
        row = compare(EXE,'11100000',1,25,26,1)
        self.assertEqual(row[6:],[132,284,291,284,291,3,4,1])
        old,final = rotated(25,1,'11100000',26,1)
        self.assertEqual(old[-1],(24,32))
        self.assertEqual(final[0],(44,48))

    def test_capacity_boundary(self):
        for b in (15,16):
            self.assertEqual(compare(EXE,'1',1,0,b,3)[6:9],[52,b+37,b+37])

    def test_inputs(self):
        for extra in [('--rotate-slots','2'),('--rotate-slots','1')]:
            proc = test_model.invoke(workload(0),*args(0,0,(1,),'1'),*extra)
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
        for mask in ['','0','12']:
            with self.assertRaises(ValueError):
                earliest(20,1,1,mask,1,2)
        for prior in [(8,8),(9,8),(-1,)]:
            with self.assertRaises(ValueError):
                earliest(10,1,1,'1',2,1,prior)

    def test_refill_on_last_drop(self):
        for flight in (20,21,22,32,64):
            (old,final,lb),run = capture(EXE,'1',flight,22,8,1,True)
            self.assertEqual(old[-1][1],18+flight)
            self.assertEqual(final[0][0],max(39,18+flight))
            self.assertEqual(sum(r[-1]=='tag' for r in run['issue_audit']),max(0,flight-21))
            self.assertEqual(lb,run['stats']['cycles'])
        self.assertEqual(lb,1110)

    def test_corrupted_priority(self):
        _,run = capture(EXE,'1',1,0,15,3,True)
        for bad in (False,1,None):
            with self.assertRaises(ValueError):
                wire.check(dict(run,rotate_slots=bad))
        del run['rotate_slots']
        with self.assertRaises(ValueError):
            wire.check(run)

    def test_grid(self):
        with (HERE/'rotation.csv').open() as f:
            rows = list(csv.reader(f))[1:]
        grid = list(product(MASKS,DELAYS,CUTS,WINDOWS,range(4)))
        self.assertEqual(len(rows),len(grid))
        deltas = Counter()
        widths = Counter()
        for case,row in zip(grid,rows):
            self.assertEqual(list(map(str,case)),row[:5])
            _,_,_,_,bits,entries,floor,f,r,fb,rb,n,m,_ = map(int,row)
            self.assertEqual(entries,2<<bits)
            self.assertTrue(f>=fb>=floor and r==rb>=floor)
            if n==m:
                self.assertEqual(fb,rb)
            if f<r:
                self.assertGreater(m,n)
            deltas[f-r] += 1
        for i in range(0,len(rows),4):
            group = rows[i:i+4]
            widths[next((int(x[4]) for x in group if x[8]==x[6]),None)] += 1
        self.assertEqual(deltas,Counter({0:2617,1:11,2:2,4:1,-1:1,-2:5,-7:3}))
        self.assertEqual(widths,Counter({0:49,1:81,2:155,3:270,None:105}))

    def test_fifo_assumption_fails_under_reordering(self):
        # Issue order and transfer order disagree. A buffered reply owns its
        # slot until collection, but its reuse timer starts at transfer.
        raw = workload(0)
        result = test_model.invoke(raw,*args(2,0,(1,4),'1'),
                                   '--rotate-slots','1','--audit-issue','1')
        self.assertEqual(result.returncode,0,result.stderr)
        run = json.loads(result.stdout)
        jobs = stores.jobs_from(raw,2)
        wire.check(run)
        recycle.check(run)
        self.assertFalse(residency.check(run,jobs)['mismatches'])
        self.assertEqual(run['c'],[[-77441]])
        self.assertEqual([(t,a,s) for t,a,tag,s,q,data in run['wire'] if t<=22],[
            (17,'issue',0),(18,'issue',1),(19,'take',1),(21,'take',0),
            (21,'collect',0),(22,'collect',1),(22,'issue',1)])
        first_three = [t for t,a,*_ in run['wire'] if a=='issue'][:3]
        end = {e['response']['issued']:e['cycle'] for e in run['trace']
               if 'response' in e and e['response']['ready']}
        self.assertLess(first_three[2],end[first_three[0]]+2)
        self.assertGreaterEqual(first_three[2],end[first_three[1]]+2)
