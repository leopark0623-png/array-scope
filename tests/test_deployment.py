"""Deployment format, decision thresholds, split hygiene and joint failures."""
import csv
import subprocess
import unittest

from examples.deploy_study import (ROOT,Score,balanced,diagnose,freeze,measure,pack,panels,select,
                                   stimulus,trials,worlds)
from test_model import EXE


class DeploymentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.decisions = freeze()
        cls.image = pack([d.selected for d in cls.decisions])

    def test_format(self):
        self.assertEqual(pack([None,0,1,(1<<30)-1]).hex(),
                         '49570104000000008000000080000001bfffffff')
        for bad in [[],[False],[-1],[1<<30],[None]*256]:
            with self.assertRaises(ValueError):
                pack(bad)

    def test_rejection(self):
        good = pack([None,1])
        for image,i in [(good,-1),(good,2),(good[:-1],0),(good+b'X',0),
                        (b'IW\x02'+good[3:],1),(b'XX'+good[2:],0),
                        (good[:-4]+b'\xc0\x00\x00\x00',0),
                        (good[:-4]+b'\x00\x00\x00\x01',0)]:
            result = subprocess.run([EXE.with_name('preview'),'--deploy'],capture_output=True,
                                    input=stimulus(worlds(0)[0],0,image,i),text=True,timeout=10)
            self.assertEqual((result.returncode,result.stdout),(2,''))

    def test_gate(self):
        passing = Score(10,-1,2)
        self.assertEqual(select(0,passing,passing),'enable')
        self.assertEqual(select(None,passing,passing),'off')
        for s in (Score(10,0,0),Score(10,-2,3)):
            self.assertEqual(select(0,s,passing),'development')
            self.assertEqual(select(1,passing,s),'validation')
        with self.assertRaises(ValueError):
            select(1,passing,Score(0,0,0))

    def test_frozen(self):
        self.assertEqual(len(self.image),484)
        self.assertEqual([(i,d.selected) for i,d in enumerate(self.decisions)
                          if d.selected is not None],[(42,0x20400)]+[(i,0) for i in range(43,48)])

    def test_disjoint_within_family(self):
        for i in range(120):
            training = set(worlds(i))
            dev,valid = panels(i)
            held = {j for *_,j in trials(i)}
            self.assertEqual(len(held),16)
            self.assertTrue(training.isdisjoint(dev|valid|held))
            self.assertTrue(dev.isdisjoint(valid|held) and valid.isdisjoint(held))

    def test_shared_inputs(self):
        with (ROOT/'examples/deployment_test.csv').open() as f:
            rows = [[int(x) if k!=1 else x for k,x in enumerate(r)]
                    for r in list(csv.reader(f))[1:]]
        self.assertEqual(list(balanced(rows)),[
            ['immediate',1280,38753,1,0,0],['raw',1280,38778,1,23,62],
            ['gated',1280,193638,5,1,9],['delay',1280,38730,1,0,9]])
        with self.assertRaises(ValueError):
            list(balanced(rows[::-1]))

    def test_live_table(self):
        for i in [0,11,42,44,119]:
            rows = list(measure(EXE,self.decisions,self.image,i))
            self.assertEqual(len(rows),16)
            for _,_,_,_,base,raw,chosen,delay in rows:
                self.assertEqual(chosen,raw if i in (42,44) else base)
                if i!=42:
                    self.assertEqual(delay,chosen)

    def test_joint_failure(self):
        outcomes = diagnose(EXE,self.image,self.decisions)
        deltas = [x['cycles'][1]-x['cycles'][0] for x in outcomes]
        self.assertEqual([deltas[i] for i in (0,1,2,4,8)],[-4,1,0,-4,-1])
        self.assertEqual([i for i,d in enumerate(deltas) if d==5],[9,11,13,15])
        self.assertEqual(outcomes[15]['events'][1][0],[8,12,18,18])
