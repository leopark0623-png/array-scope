"""Adversarial checks for reset relocation across transaction boundaries."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from test_model import EXE
from verify.restart import Pair, anchors, crops, reduce_pair, shape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'examples'))
from restart_study import inject, seed, sweep


class RestartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.fault = inject(Path(tmp.name))
        cls.original = seed()
        cls.small,cls.report = reduce_pair(cls.original,EXE,cls.fault)

    def test_minimum_in_crop_family(self):
        p = self.small
        self.assertEqual((shape(p.old),shape(p.new)),((5,4,1),(1,3,1)))
        self.assertEqual(p.stdin(),(ROOT/'examples/restart.txt').read_text())
        self.assertEqual(p.old[0],self.original.old[0][2:])
        self.assertEqual(p.new[0],[self.original.new[0][0][:3]])
        self.assertEqual((self.report['seed']['clocks'],self.report['reduced']['clocks']),(348,45))
        self.assertEqual(self.report['candidates'],1500)
        self.assertEqual((p.reset,self.report['reduced']['cycle']),(29,37))
        # Exhaust the short end of the ranking using the compiled clean model.
        # Every new job needs two reads, three MACs, two writes and a commit.
        shortest = 348
        for old in crops(self.original.old,True):
            for t in anchors(old):
                if t+1+8>shortest:
                    continue
                for new in crops(self.original.new,False):
                    candidate = Pair(old,new,t)
                    actual = candidate.run(EXE)
                    self.assertIsNone(candidate.audit(actual))
                    shortest = min(shortest,len(actual['trace']))
        self.assertEqual(shortest,45)

    def test_all_cuts_and_late_reset(self):
        rows = sweep(self.small,self.original,EXE,self.fault)
        self.assertEqual([x['reset'] for x in rows],[*range(49),188])
        self.assertEqual([(x['reset'],x['source'],x['observed'],x['match']) for x in rows
                          if x['cycle'] is not None],[(17,4,-46,False),(29,6,-38,True)])
        self.assertEqual([x['generation'] for x in rows],[1]*48+[0,0])
        self.assertEqual(rows[29]['discarded'],8)
        self.assertEqual(rows[47]['discarded'],20)

    def test_equal_values_do_not_identify_a_row(self):
        # Two valid, blocked, pending, byte-for-byte identical prefetch packets.
        p = deepcopy(self.original)
        p.old[0][4][:3] = p.old[0][6][:3]
        other = replace(p,reset=125)
        clean,bad = other.run(EXE),other.run(self.fault)
        self.assertEqual(other.audit(bad)['sources']['A']['observed'],-38)
        self.assertEqual(clean['trace'][124]['data'],p.run(EXE)['trace'][187]['data'])
        self.assertGreater(clean['transaction']['discarded_bytes'],0)
        self.assertEqual(list(anchors(p.old)),[188])
        with self.assertRaisesRegex(ValueError,'priority or source'):
            other.witness(clean,bad)

    def test_unmask_and_signed_endpoints(self):
        for old,new in [(-38,37),(-128,127),(127,-128)]:
            p = deepcopy(self.small)
            p.old[0][-1][1],p.new[0][0][1] = old,new
            good,bad = p.run(EXE),p.run(self.fault)
            self.assertEqual(p.witness(good,bad)['observed'],old)
            self.assertEqual(good['c'],bad['c'])
            p.new[1][1][0] = 1
            good,bad = p.run(EXE),p.run(self.fault)
            self.assertIsNone(p.audit(good))
            self.assertEqual((good['c'],bad['c']),([[224+new]],[[224+old]]))
            with self.assertRaisesRegex(ValueError,'calendar drift'):
                p.audit(bad)

    def test_reject_trace_drift(self):
        p = self.small
        good,bad = p.run(EXE),p.run(self.fault)
        with self.assertRaisesRegex(ValueError,'missing fault'):
            p.witness(good,good)
        for tick,key,value in [(28,'data','000000'),(29,'ready',True),(32,'generation',0)]:
            altered = deepcopy(bad)
            altered['trace'][tick][key] = value
            with self.assertRaisesRegex(ValueError,'calendar drift'):
                p.witness(good,altered)
        bad['transaction']['discarded_bytes'] = 0
        with self.assertRaisesRegex(ValueError,'commit drift'):
            p.witness(good,bad)
