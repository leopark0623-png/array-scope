from copy import deepcopy
import os
from pathlib import Path
import subprocess
import unittest

from examples.coupled import MASKS,workload,metrics
from examples.payload import experiment,control
from verify.coupled import BINARY,Capture,measure,verify
from verify.split_k import run

PROGRAM = Path(os.environ.get('COUPLED_BINARY',BINARY))


class LiveCapture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = workload()

    def test_hold_replace_and_release(self):
        direct,stage,ring = [measure(*self.source,Capture(w,s,12),PROGRAM)
                             for w,s in ((1,0),(1,1),(2,0))]
        self.assertEqual([metrics(x) for x in (direct,stage,ring)],
                         [[134,110,134],[121,110,121],[92,68,92]])
        self.assertEqual([r[18:] for r in direct['coupled'][12:18]],[[12,0,8912994,0]]*6)
        self.assertEqual(stage['coupled'][31][12],2)
        self.assertEqual(stage['coupled'][31][18:],[26,1,8650882,8650882])
        self.assertEqual(stage['coupled'][30][21],25690339)
        self.assertEqual(stage['coupled'][96][12],7)
        self.assertEqual(stage['coupled'][96][21],0)

    def test_more_buffering_delays_publication(self):
        a,b = [measure(*self.source,Capture(1,s,4,24,MASKS[2],(35,)),PROGRAM) for s in (0,1)]
        self.assertEqual((metrics(a),metrics(b)),([108,85,108],[113,90,113]))
        self.assertEqual(a['coupled'][35][12],3)
        self.assertEqual(b['coupled'][33][1],3)
        self.assertEqual(b['coupled'][37][3:6],[3,0,1])
        self.assertEqual(b['coupled'][60][3],3)
        self.assertEqual(a['coupled'][40][3],3)

    def test_tail_and_consecutive_resets(self):
        cfg = Capture(1,1,23,resets=(52,53))
        j = measure(*self.source,cfg,PROGRAM)
        self.assertEqual(metrics(j),[190,201,201])
        self.assertTrue(all(r[18:20]==[92,0] for r in j['coupled'][190:]))
        self.assertTrue(all(r[0] for r in j['coupled'][52:54]))
        self.assertEqual(j['coupled'][51][21],j['coupled'][53][21])

    def test_same_words_and_signed_extremes(self):
        args,opts = experiment([(1,2,1,1)]*5,(6,13,20,27),tags=(2,4,1))
        opts['replace'][2][-1] = ([[-128,127]],[[-128],[-128]])
        base = control(args,opts)[0]
        j = measure(args,opts,base,Capture(1,1,24,6,'0001',(6,12,18)),PROGRAM)
        self.assertEqual(j['c'],[128])
        self.assertEqual(sum(r[6]>=0 and r[8]>r[6] for r in j['coupled']),5)

    def test_boundary(self):
        source = workload([(1,1,1,1)])
        j = measure(*source,Capture(256,1,256,256,'0'*31+'1',(0,)),PROGRAM)
        self.assertEqual(metrics(j),[12,288,288])

    def test_corrupt_and_incomplete_samples(self):
        cfg = Capture(1,1,12)
        j = measure(*self.source,cfg,PROGRAM)
        for i in range(22):
            bad = deepcopy(j)
            bad['coupled'][31][i] ^= 1
            with self.assertRaises(ValueError):
                verify(bad,self.source[2],cfg)
        for key in ('c','events','coupled'):
            bad = deepcopy(j)
            bad[key].pop()
            with self.assertRaises(ValueError):
                verify(bad,self.source[2],cfg)
        bad = deepcopy(j)
        bad['publication_clocks'] -= 1
        with self.assertRaises(ValueError):
            verify(bad,self.source[2],cfg)

    def test_invalid_capture(self):
        args,opts,_ = self.source
        for prefix in [(0,0,1,1,'1',-1),(1,2,1,1,'1',-1),(1,0,257,1,'1',-1),
                       (1,0,1,0,'1',-1),(1,0,1,1,'0',-1),(1,0,1,1,'1','3,3')]:
            with self.assertRaises(subprocess.CalledProcessError):
                run(*args,**opts,binary=PROGRAM,observe='data',capture=prefix)
        for reset in (1,50):
            args,opts = experiment([(1,1,1,1)]*2,(reset,))
            with self.assertRaises(subprocess.CalledProcessError):
                run(*args,**opts,binary=PROGRAM,observe='data',capture=Capture(1,0,1).prefix())
