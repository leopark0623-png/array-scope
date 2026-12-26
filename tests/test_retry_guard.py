"""Recovery issue timing, stale request ownership and independent negative controls."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
import subprocess
import unittest

from examples.retry_guard import Capture, POLICIES, chain, extra, measure, original, progress, replay
from examples.trace_budget import PROGRAM
from verify.spill_arrivals import check
from verify.split_k import run


class Recovery(unittest.TestCase):
    def test_frontier(self):
        jobs = replay((48,128,'1',(43,61,63)),4)
        self.assertEqual([j['joint'] for j in jobs],[274,369,352])
        self.assertEqual([j['useful'][1] for j in jobs],[95,190,173])
        self.assertEqual([j['wasted'] for j in jobs],[4]*3)
        self.assertEqual([j['waits'] for j in jobs],[0,95,78])
        self.assertEqual([j['delivered'][1] for j in jobs],[224,319,302])

    def test_masked_gain_and_cost(self):
        jobs = replay((31,111,'10111',(30,31,40,41,59,86)),4)
        self.assertEqual([j['joint'] for j in jobs],[328,270,313])
        self.assertEqual([j['wasted'] for j in jobs],[6,4,5])
        jobs = replay((31,111,'0000001',(83,86)),4)
        self.assertEqual([j['publish'] for j in jobs],[248]*3)
        self.assertEqual([j['joint'] for j in jobs],[248,315,322])
        self.assertEqual([j['wasted']-j['stale'] for j in jobs],[1]*3)

    def test_return_edge_and_negative_controls(self):
        args,opts = chain()
        cfg = Capture(2,0,48,128,'1',(43,61,63),4,'head')
        job,_ = measure((args,opts),cfg)
        # Idle ID 1 may issue on the last stale return. ID 0 is still owned.
        self.assertEqual(job['coupled'][190][1:6],[1,1,0,0,1])
        def audit(j,c=cfg):
            check(j,args,opts,c,2,'bounded')
        for policy in ('eager','spare'):
            with self.assertRaisesRegex(ValueError,'clock 46 issue'):
                audit(job,replace(cfg,recovery=policy))
        for value in (True,94,96):
            with self.assertRaisesRegex(ValueError,'recovery wait count'):
                audit(dict(job,recovery_waits=value))
        bad = deepcopy(job)
        bad['coupled'][190][2] = 0
        with self.assertRaisesRegex(ValueError,'clock 190 issue_tag'):
            audit(bad)

    def test_no_cancelled_requests(self):
        for ids in (2,3,4):
            jobs = replay((17,3,'0001',()),ids)
            self.assertEqual(jobs,[jobs[0]]*3)

    def test_progress_under_backpressure(self):
        for ids,policy,delay in product((2,3,4),POLICIES,(1,256)):
            cfg = Capture(2,0,delay,257-delay,'0'*31+'1',(12,13,61,62,63,64),ids,policy)
            job,summary = measure(chain(),cfg)
            progress(job,cfg)
            self.assertEqual(len(summary['delivered']),4)
        rows = [[-1]*22 for _ in range(20)]
        rows[0][12] = 0
        rows[-1][6:9] = [0,1,1]
        with self.assertRaisesRegex(ValueError,'failed to progress'):
            progress(dict(coupled=rows),Capture(2,0,1))

    def test_invalid_policy(self):
        a,o = chain()
        with self.assertRaises(subprocess.CalledProcessError) as exc:
            run(*a,**o,binary=PROGRAM,capture=Capture(2,0,24).prefix(),
                observe='data',recovery='unknown',capture_errors=True)
        self.assertEqual(exc.exception.returncode,2)

    def test_disjoint_inputs(self):
        base,more = set(original()),set(extra())
        self.assertEqual((len(base),len(more)),(192,128))
        self.assertTrue(base.isdisjoint(more))
