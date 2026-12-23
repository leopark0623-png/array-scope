"""Check minimum lease lengths, impossible schedules and the reuse penalty."""
from collections import Counter
from dataclasses import replace
from itertools import product
import json
import subprocess
import unittest

from examples.replay_size import ROOT, SIZE, baseline, costs, example, witness
from verify.replay_size import certify, size


class ReplaySize(unittest.TestCase):
    def test_orders_and_adaptation(self):
        rows = list(product(range(1,9),range(1,7),range(1,7),range(4),range(3)))
        # Check each forced order and adaptive play at H and H-1.
        self.assertEqual(len(size(SIZE,rows)),3456)
        self.assertEqual(size(SIZE,[(18,11,1,1,2),(18,11,1,1,0),
                                    (61,11,1,1,2),(62,11,1,1,2)]),[21,19,64,65])
        # A delayed A release can favor B first.
        self.assertEqual(size(SIZE,[(1,8,1,1,0)]),[8])

    def test_invalid_and_overflow(self):
        for bad in ('', '0 1 1 1 2', '4 0 1 0 0','4 1 65 0 0','4 1 1 -1 0','4+1 1 0 0',
                    '4 1 1 0 65','4 1 1 0 0 x','4 1 1 0','2147483648 1 1 0 0'):
            r = subprocess.run([SIZE],input=bad+'\n',capture_output=True,text=True,timeout=5)
            self.assertEqual((r.returncode,r.stdout),(2,''),bad)
        line = subprocess.check_output([SIZE],input='2147483647 64 64 64 64\n',
                                       text=True,timeout=5)
        self.assertEqual(line.strip(),'2147483712 2147483840 2147483712')
        for values in ((20,23,20),(22,23,22),(21,23,22),(21,22,21)):
            with self.assertRaises(ValueError):
                certify((18,11,1,1,2),values)
        with self.assertRaises(ValueError):
            size(SIZE,[(1,1,1,True,1)])

    def test_deadline(self):
        r = witness()
        self.assertEqual(r,json.loads((ROOT/'examples/replay_boundary.json').read_text()))
        self.assertEqual(r['declined']['transfers'],[6,24])
        self.assertEqual(r['declined']['events'][-1],'unproven')
        self.assertEqual(r['sized']['events'][-1],'end 27 -25184')
        self.assertEqual(r['no_future_reset']['minimum'],19)
        self.assertEqual(r['too_late']['events'][-1],'unproven')
        self.assertEqual(r['limit']['minimum'],64)
        self.assertEqual(r['over_limit']['minimum'],65)
        trace = r['interrupt']['events']
        i = trace.index('reset 23')
        self.assertEqual(trace[i:i+4],['reset 23','reset 24','discard 0 0 0 0 -128 2 127','tick 25'])
        self.assertEqual(25-r['interrupt']['transfers'][0],21)
        self.assertEqual(trace[-1],'end 50 -25184')

    def test_fifo_threshold(self):
        # A one-byte increase across a two-byte beat boundary adds one clock.
        batch = [replace(example(),delay=d) for d in range(2,65)]
        for packed in (False,True):
            for c, (stamps,refused) in zip(batch,baseline(batch,1,packed),strict=True):
                self.assertEqual(stamps[1]-stamps[0],c.delay+packed)
                self.assertEqual(refused,c.delay+packed>17)

    def test_cost(self):
        rows = {(k,h):v for k,h,*v in costs()}
        self.assertEqual(len(rows),88)
        self.assertEqual(rows[32,21],[105,35,110,9])
        self.assertEqual(rows[32,64],[234,165,239,138])
        self.assertEqual(rows[10,21],[38,0,47,0])
        self.assertEqual(rows[10,32],[37,0,47,0])

    def test_partition(self):
        data = json.loads((ROOT/'examples/replay_panel.json').read_text())
        self.assertEqual(set(data),{'0/1','0/1011','1/1','1/1011'})
        total = Counter()
        for row in data.values():
            r = Counter(row)
            self.assertEqual(r['original']+r['late_arm']+r['reset_margin'],5580)
            self.assertEqual(r['replayed']+r['over_cap'],r['late_arm']+r['reset_margin'])
            self.assertEqual(r['replayed'],r['slower']+r['equal']+r['faster'])
            self.assertEqual(r['quiet_verified'],r['reset_margin'])
            total.update(r)
        self.assertEqual([total[k] for k in ('one_sided','reset_margin','over_cap','replayed')],
                         [102,328,412,7807])
