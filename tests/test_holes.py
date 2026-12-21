"""Verify the service calendar against actual CLI traces and independently packed beats."""
import csv
import itertools
import json
from pathlib import Path
import subprocess
import unittest

from examples.holes import SOURCE, calendar, predict, witness
from test_model import EXE
from test_stream import oracle

ROOT = Path(__file__).resolve().parents[1]


class HolesTests(unittest.TestCase):
    def test_placement_boundaries(self):
        for bad in ([False],[-1],[64],[1,1],[2,3,4],['0']):
            with self.assertRaises(ValueError):
                calendar(bad)
        for p,s in [(4,0),(6,-1),(8,19),(6,83),(6,True)]:
            with self.assertRaises(ValueError):
                predict(calendar([]),p,s)
        for cap in (255,275,273.0):
            with self.assertRaises(ValueError):
                witness(EXE,[],cap)
        wrong = subprocess.run([ROOT/'build/holes'],input=SOURCE.read_bytes()+b'0',
                               capture_output=True,timeout=10)
        self.assertEqual((wrong.returncode,wrong.stdout),(2,b''))

    def test_all_pairs(self):
        ties = []
        strongest = []
        for holes in itertools.combinations(range(64),2):
            port = calendar(holes)
            small = predict(port,6,52)
            self.assertEqual(predict(port,6,81),small)
            large = predict(port,8,16)
            self.assertEqual(predict(port,8,17),large)
            self.assertLessEqual(large[0],small[0])
            if large[0]==small[0]:
                ties.append(holes)
            strongest.append(predict(port,8,18)[0]-small[0])
        self.assertEqual(ties,[(2,42),(2,54),(3,43),(3,51),(3,59)])
        self.assertEqual((min(strongest),max(strongest)),(-18,-8))

    def test_tile_witness_and_decomposition(self):
        self.assertEqual(witness(EXE,[2,42],273),SOURCE.with_name('tie.csv').read_text())
        for holes in ([],[0],[10],[2,42],[2,43],[0,63]):
            for p,stage in [(6,52),(8,16),(8,18)]:
                rows = []
                cycles,blocked,drain,prefetched = predict(calendar(holes),p,stage,rows)
                self.assertEqual(blocked,sum(r[4]+r[7] for r in rows))
                self.assertEqual(prefetched,2*sum(r[6] for r in rows))
                base,_,_,early = predict(calendar([]),p,stage)
                self.assertEqual(cycles-base,sum(r[4] for r in rows)+drain+(early-prefetched)//2)

    def test_dirty_and_clean_streams(self):
        data = SOURCE.read_bytes()
        values = [list(map(int,row.split())) for row in data.splitlines()]
        a,b = values[1:25],values[25:]
        cases = [[],[0],[10],[63],[0,63],[2,42],[2,43],[2,54],[3,43],[3,51],[3,59]]
        for holes in cases:
            mask = ''.join('0' if i in holes else '1' for i in range(64))
            for p,stage in [(6,0),(6,52),(6,82),(8,17),(8,18)]:
                cmd = [EXE,'--size',str(p),'--resume','1','--trace','1','--cache','2',
                       '--order','snake','--stage',str(stage),'--bandwidth','2','--read-ready',mask]
                run = json.loads(subprocess.check_output(cmd,input=data,timeout=20))
                expected = oracle(a,b,p,'snake',2,2,stage,0,mask,'1',-1)
                self.assertEqual((run['c'],run['origins'],run['trace'],run['stats']),expected)
                stats = run['stats']
                self.assertEqual(predict(calendar(holes),p,stage),
                                 tuple(stats[k] for k in ('cycles','blocked','drain','prefetched')))

    def test_minimum_allocation(self):
        with SOURCE.with_name('holes.csv').open() as f:
            rows = [tuple(map(int,r.values())) for r in csv.DictReader(f)]
        self.assertEqual((len(rows),sum(r[4] for r in rows),sum(r[-1] for r in rows)),
                         (111,76997,166658737))
        for loss,thresholds in enumerate([(274,274),(274,274),(272,274)]):
            small = [r for r in rows if r[:2]==(loss,6)]
            large = [r for r in rows if r[:2]==(loss,8)]
            worst,used = min((r[6],r[3]) for r in small)
            self.assertEqual(used,244)
            self.assertEqual((min(r[3] for r in large if r[6]<worst),
                              min(r[3] for r in large if r[7]==r[4])),thresholds)
