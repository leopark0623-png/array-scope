import json
from pathlib import Path
import subprocess
import sys
import unittest

from examples.shared_deadline import (ARRIVALS, BINARY, DATA, MASKS, admission, baseline,
                                      finish, query, replay, summarize)


class SharedDeadline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = baseline()
        cls.data = json.loads(DATA.read_text().split(' = ')[1][:-2])
        cls.rows = cls.data['rows']

    def test_admission(self):
        self.assertEqual(len(self.rows),55)
        starts = [admission(self.rows,t) for t in ARRIVALS]
        self.assertEqual((starts[0],starts[30],starts[36],starts[54]),(10,31,39,54))
        for t,s in enumerate(starts):
            self.assertTrue(t<=s<=54)
            self.assertTrue(all(v['late']>0 for v in self.rows[t:s]))
            self.assertEqual(self.rows[s]['late'],0)
        self.assertEqual(sum(t!=s for t,s in enumerate(starts)),35)
        self.assertEqual(max(self.rows[s]['peer']-t for t,s in enumerate(starts)),71)
        self.assertIsNone(admission(self.rows,54,146))
        self.assertIsNone(admission(self.rows,0,144))
        self.assertEqual(min(self.data['at30'].values()),149)
        self.assertEqual(len(self.data['at30']),18)

    def test_collision(self):
        old,new = [replay(self.src,s,3,(24,40)) for s in (30,31)]
        self.assertEqual(old['collisions'],[[],[[36,'peer']]])
        self.assertEqual(new['collisions'],[[],[]])
        self.assertEqual([old['joint'],new['joint']],[149,144])
        self.assertEqual([old['matrix'],new['matrix']],[131,131])
        self.assertEqual([old['peer'],new['peer']],[81,81])
        self.assertEqual([old['stale'][1],new['stale'][1]],[38,36])
        self.assertEqual(replay(self.src,31,0,(21,96))['collisions'],[[[75,'peer']],[]])

    def test_independent_calendar(self):
        for s in (0,10,30,31,36,54):
            row = self.rows[s]
            for p,edges in [(0,()), (4,(0,1)), (1,(63,98)), (2,(30,)),
                            (row['phase'],tuple(row['edges'])),
                            (row['peerPhase'],tuple(row['peerEdges']))]:
                run = replay(self.src,s,p,edges)
                self.assertEqual(finish(s,p,edges,MASKS),(run['joint'],run['peer']))
        self.assertEqual(summarize(self.src,30),self.rows[30])

    def test_bad_inputs(self):
        for t in (-1,True,55):
            with self.assertRaises(ValueError):
                admission(self.rows,t)
            with self.assertRaises(ValueError):
                query(t)
        for start in ('', '-1','513','2 junk'):
            r = subprocess.run([BINARY,'--shared'],text=True,capture_output=True,
                               input='1 2 3 4 5 6 7 8 2 1 101 1010 1 '+start)
            self.assertEqual(r.returncode,2)

    def test_cli(self):
        args = [sys.executable,'-B',str(Path('examples/shared_deadline.py')),'--replay']
        for case in ('30','55 1','30 5','0 0 -1','30 1 4 4','30 1 900','30 1 0 1 2'):
            self.assertEqual(subprocess.run(args+case.split(),capture_output=True).returncode,2)
        r = subprocess.run(args+'30 3 24 40'.split(),capture_output=True,check=True)
        self.assertEqual(json.loads(r.stdout)['joint'],149)
