"""Check descriptor/spill co-service and pre-edge address ownership."""
from copy import deepcopy
import subprocess
import unittest

from examples.descriptor_lane import (
    PROGRAM, Capture, JobDelays, audit_fences, fence, grants, install, milestone,
    replay, simulate, workload,
)
from verify.descriptor import audit_setup
from verify.shadow import decode, setup_plan
from verify.split_k import compare, expected, run


class DescriptorLane(unittest.TestCase):
    def setUp(self):
        self.args,self.opts = workload(45,JobDelays(((1,1),(18,2))),'10000')

    def test_factorial(self):
        jobs = replay()
        self.assertEqual(list(map(install,jobs)),[61,66,56,56])
        self.assertEqual(list(map(grants,jobs)),[[],[],[50],[50,55]])
        self.assertEqual([j['publication_clocks'] for j in jobs],[107,112,102,102])
        self.assertEqual(jobs[3]['returns'][4:6],[[50,3,'W',6,1,4,-23],[55,5,'R',4,1,1,12]])
        self.assertEqual([jobs[3]['events'][t][5:8] for t in (50,55)],[[1,1,1],[0,1,1]])

    def test_reset_before_next_grant(self):
        jobs = replay((44,'10000',1,18,2,12))
        self.assertEqual(list(map(grants,jobs)),[[],[],[],[50]])
        self.assertEqual(list(map(install,jobs)),[56,61,56,56])
        self.assertEqual(jobs[3]['events'][44][0],'X')

    def test_fence_steps(self):
        for d,issue,stall,saving in [(49,71,0,20),(50,76,5,15),(55,81,10,5),(60,86,15,0)]:
            a,b = fence(d)
            self.assertEqual(milestone(b)[2:4],[issue,stall])
            self.assertEqual(a['publication_clocks']-b['publication_clocks'],saving)

    def test_same_edge_reuse_is_forbidden(self):
        a,b = fence(64)
        self.assertEqual(milestone(a),[76,85,86,0,122])
        self.assertEqual(milestone(b),[61,85,86,15,122])
        b['events'][85] = b['events'][86]
        with self.assertRaisesRegex(ValueError,'clock 85 early reuse'):
            audit_fences(b)

    def test_handshake_mutation(self):
        args = (*self.args[:4],('1','1','1'))
        dual = replay()[3]
        opts = dict(self.opts,dedicated=True)
        audit_setup(dual,args,opts)
        with self.assertRaisesRegex(ValueError,'clock 50 tag response'):
            audit_setup(dual,args,self.opts)
        bad = deepcopy(dual)
        bad['events'][55][6] = 0
        with self.assertRaisesRegex(ValueError,'clock 55 tag response'):
            audit_setup(bad,args,opts)

    def test_issue_controls(self):
        for policy in [dict(tags=(1,4,1)),dict(defer=True),dict(feedback=3),dict(forecast='101')]:
            opts = dict(self.opts,dedicated=True,**policy)
            job = simulate(self.args,opts,Capture(1,0,12),2,PROGRAM,'bounded')
            self.assertEqual(grants(job),[50,55])
            compare(run(*self.args,**opts),expected(*self.args,**opts))

    def test_incompatible_options(self):
        for extra in [dict(tags=None),dict(setup_port=('rr','1'))]:
            opts = dict(self.opts,dedicated=True,**extra)
            with self.assertRaisesRegex(ValueError,'dedicated'):
                expected(*self.args,**opts)
            with self.assertRaises(subprocess.CalledProcessError) as raised:
                run(*self.args,**opts,capture_errors=True)
            self.assertIn('--dedicated-replies requires',raised.exception.stderr)

    def test_legacy_plan_and_invalid_flag(self):
        plan = setup_plan(self.args,self.opts)
        self.assertNotIn('dedicated',plan)
        for value in [1,'true',False,None]:
            with self.assertRaisesRegex(ValueError,'dedicated'):
                decode(dict(plan,dedicated=value),self.opts['replace'])
