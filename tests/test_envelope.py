"""Cross-check reduced timing witnesses against the full mesh and byte oracle."""
import csv
from itertools import combinations
import json
import subprocess
import unittest

from examples.holes import ROOT, SOURCE
from test_model import EXE
from test_stream import oracle

BINARY = ROOT/'build/envelope'
CSV = ROOT/'examples/envelope.csv'


def mask(pair):
    return ''.join('0' if i in pair else '1' for i in range(64))


class EnvelopeTests(unittest.TestCase):
    def test_summary(self):
        result = subprocess.check_output([BINARY],timeout=120)
        self.assertEqual(result,CSV.read_bytes())
        with CSV.open() as f:
            rows = [tuple(map(int,row.values())) for row in csv.DictReader(f)]
        counts = [1,64,2016]
        self.assertEqual([r[:3] for r in rows],
                         [(s,r,w) for s in (16,18,20) for r in range(3) for w in range(3)])
        for stage,r,w,wins,ties,losses,low,high,*rest in rows:
            self.assertEqual(wins+ties+losses,counts[r]*counts[w])
            self.assertEqual(low,rest[-2]-rest[-1])
            self.assertLessEqual(low,high)
        self.assertEqual(sum(r[5] for r in rows[9:18]),3)
        self.assertEqual(sum(r[4] for r in rows[9:18]),30)
        self.assertEqual(min(r[6] for r in rows[18:]),7)
        wrong = subprocess.run([BINARY,'--time'],capture_output=True,timeout=10)
        self.assertEqual((wrong.returncode,wrong.stdout),(2,b''))

    def trace(self,r,w,p,s):
        data = SOURCE.read_bytes()
        lines = [list(map(int,row.split())) for row in data.splitlines()]
        cmd = [EXE,'--trace','1','--resume','1','--cache','2','--order','snake',
               '--bandwidth','2','--size',str(p),'--stage',str(s),
               '--read-ready',mask(r),'--write-ready',mask(w)]
        run = json.loads(subprocess.check_output(cmd,input=data,timeout=20))
        ref = oracle(lines[1:25],lines[25:],p,'snake',2,2,s,0,mask(r),mask(w),-1)
        self.assertEqual((run['c'],run['origins'],run['trace'],run['stats']),ref)
        return run['stats']['cycles']

    def test_every_minimum(self):
        with CSV.open() as f:
            for row in csv.DictReader(f):
                stage,_,_,_,_,_,_,_,a,b,c,d,six,eight = map(int,row.values())
                self.assertEqual(self.trace((a,b),(c,d),6,52),six)
                self.assertEqual(self.trace((a,b),(c,d),8,stage),eight)

    def test_odd_capacity_and_all_losses(self):
        for last,restored in [(30,2020),(31,2020),(32,2021)]:
            w = (17,last)
            self.assertEqual(self.trace((),w,6,52),2029)
            self.assertEqual(self.trace((),w,8,18),2030)
            self.assertEqual(self.trace((),w,8,19),2030)
            self.assertEqual(self.trace((),w,8,20),restored)

    def test_write_only_pairs(self):
        # With reads always ready, only the absolute placement of stores varies.
        # Advance a single edge per accepted or held write, with no table lookups.
        def serial(w,p,cap):
            t = 0
            for i in range((24//p)**2):
                t += (16*p if i==0 else 8*p-cap)+14+2*p
                beats = 2*p*p
                while beats:
                    beats -= t%64 not in w
                    t += 1
            return t
        losses = []
        ties = 0
        for w in combinations(range(64),2):
            small = serial(w,6,26)
            large = serial(w,8,9)
            if small<large:
                losses.append(w)
            ties += small==large
            self.assertGreaterEqual(small-serial(w,8,10),7)
        self.assertEqual(losses,[(17,30),(17,31),(17,32)])
        self.assertEqual(ties,30)
