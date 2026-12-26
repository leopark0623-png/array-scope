from copy import deepcopy
import os
from pathlib import Path
import subprocess
import unittest

from examples.spill_arrivals import workload,DEFAULT,PATTERNS,boundary,experiment
from verify.coupled import BINARY,Capture
from verify.spill_arrivals import check,simulate
from verify.posted import JobDelays
from verify.split_k import run

PROGRAM = Path(os.environ.get('COUPLED_BINARY',BINARY))


class IndependentReturns(unittest.TestCase):
    def test_reordered_writes_during_hold(self):
        args,opts = workload()
        job = simulate(args,opts,DEFAULT,4,PROGRAM)
        self.assertEqual(job['arrivals'][:4],[[57,1],[59,3],[63,0],[64,2]])
        self.assertEqual(job['backlog'][63:74],[3,4,4,4,4,4,4,3,2,1,0])
        self.assertTrue(all(row[18:20]==[32,0] for row in job['coupled'][32:70]))
        self.assertEqual(job['publication_clocks'],131)
        self.assertEqual(job['stale'],4)
        self.assertEqual(job['c'],[-96,39,-54,-14,-54,39,-96,35])
        boundary(args,opts,DEFAULT,job,PROGRAM)

    def test_equal_deadlines_serialize(self):
        job = simulate(*workload(delays=PATTERNS[1]),DEFAULT,4,PROGRAM)
        self.assertEqual(job['arrivals'][:4],[[63+i,i] for i in range(4)])
        self.assertEqual(job['publication_clocks'],133)

    def test_cancelled_read(self):
        args,opts = workload(36,JobDelays(((1,48),(2,3))))
        cfg = Capture(1,0,96)
        job = simulate(args,opts,cfg,1,PROGRAM)
        self.assertEqual(job['arrivals'][4],[81,4])
        self.assertEqual(job['returns'][4],[42,4,'R',2,1,53,5])
        self.assertEqual(job['backlog'][81:103],[1]*21+[0])
        self.assertEqual(job['c'][2:4],[-54,-14])
        boundary(args,opts,cfg,job,PROGRAM)

    def test_arrival_on_producer_reset(self):
        job = simulate(*workload(delays=(11,)),DEFAULT,1,PROGRAM)
        self.assertEqual(job['arrivals'][0],[26,0])
        self.assertEqual(job['events'][26][0],'X')
        self.assertEqual(job['backlog'][26:29],[1,0,0])
        self.assertEqual(job['returns'][0][:5],[27,0,'W',0,1])

    def test_bypass_and_deep_queue(self):
        direct = simulate(*workload(),Capture(1,0,12),0,PROGRAM)
        self.assertEqual(max(direct['backlog']),0)
        args,opts = experiment([(7,2,8,1)]*2,(78,),tags=(2,4,1))
        args = (*args[:3],271)
        opts['posted'] = ('guarded',32,(64,),'1')
        cfg = Capture(1,0,180)
        job = simulate(args,opts,cfg,32,PROGRAM)
        self.assertEqual(max(job['backlog']),28)
        boundary(args,opts,cfg,job,PROGRAM)

    def test_invalid_buffer(self):
        args,opts = workload()
        for limit in ('-1','33','x','1.0'):
            with self.assertRaises(subprocess.CalledProcessError) as error:
                run(*args,**opts,binary=PROGRAM,observe='data',capture=DEFAULT.prefix(),
                    return_buffer=limit,capture_errors=True)
            self.assertEqual(error.exception.returncode,2)

    def test_tamper(self):
        args,opts = workload()
        job = simulate(args,opts,DEFAULT,4,PROGRAM)
        for field,row,col in [('arrivals',0,0),('arrivals',1,1),('returns',1,4),
                              ('coupled',55,19),('returns',0,5)]:
            bad = deepcopy(job)
            bad[field][row][col] ^= 1
            with self.assertRaises(ValueError):
                check(bad,args,opts,DEFAULT,4)
        for field in ('arrivals','backlog','coupled'):
            bad = deepcopy(job)
            bad[field].pop()
            with self.assertRaises(ValueError):
                check(bad,args,opts,DEFAULT,4)
        job['backlog'][64] = 3
        with self.assertRaisesRegex(ValueError,'clock 64'):
            check(job,args,opts,DEFAULT,4)
