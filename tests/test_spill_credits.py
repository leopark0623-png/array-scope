"""Admission, credit ownership and schedule sensitivity on the real coupled binary."""
from copy import deepcopy
import subprocess
import unittest

from examples.spill_credits import PROGRAM, MATRIX, PATTERNS, workload, Capture
from examples.payload import experiment
from verify.posted import LogicalDelays, JobDelays
from verify.spill_arrivals import audit_credits, simulate
from verify.split_k import run


class SpillCredits(unittest.TestCase):
    def test_original_overflow(self):
        args,opts = workload()
        cfg = Capture(1,0,64)
        with self.assertRaises(subprocess.CalledProcessError) as exc:
            run(*args,**opts,observe='data',binary=PROGRAM,capture=cfg.prefix(),
                return_buffer=3,capture_errors=True)
        self.assertEqual(exc.exception.returncode,3)
        self.assertIn('overflow at clock 64',exc.exception.stderr)
        for policy,elapsed in [('strict',179),('recycle',178)]:
            job = simulate(args,opts,cfg,3,PROGRAM,policy)
            self.assertEqual((job['publication_clocks'],job['peak'],job['c']),(elapsed,3,MATRIX))
            self.assertEqual(job['events'][21][0:7:5],['H',4])
            self.assertEqual(job['stale'],3)
        full = simulate(args,opts,cfg,4,PROGRAM)
        self.assertEqual(full,simulate(args,opts,cfg,4,PROGRAM,'recycle'))

    def test_handoff(self):
        args,opts = workload(26,(2,))
        cfg = Capture(1,0,64)
        s,r = [simulate(args,opts,cfg,1,PROGRAM,p) for p in ('strict','recycle')]
        self.assertEqual(s['events'][17][0],'H')
        self.assertEqual(r['events'][17][0],'W')
        self.assertEqual(r['returns'][0][0],17)
        with self.assertRaisesRegex(ValueError,'unreserved offer'):
            audit_credits(r,1,'strict')
        with self.assertRaisesRegex(ValueError,'spurious credit wait'):
            audit_credits(s,1,'recycle')
        bad = deepcopy(r)
        bad['returns'][0][1] = 1
        with self.assertRaisesRegex(ValueError,'unowned return'):
            audit_credits(bad,1,'recycle')

    def test_stalled_offer_and_reset(self):
        args,opts = workload(20,(2,))
        opts['masks'] = ('1','1100','1')
        job = simulate(args,opts,Capture(1,0,64),1,PROGRAM,'recycle')
        self.assertEqual(job['events'][18],job['events'][19])
        self.assertEqual(job['events'][18][:5],['W',0,2,8,0])
        self.assertEqual(job['events'][20][0],'X')
        self.assertEqual(job['stale'],0)

    def test_reset_overrides_recycle(self):
        job = simulate(*workload(17,(2,)),Capture(1,0,64),1,PROGRAM,'recycle')
        self.assertEqual(job['events'][17][0],'X')
        self.assertEqual(job['arrivals'][0],[17,0])
        self.assertEqual(job['returns'][0][:5],[18,0,'W',0,1])

    def test_cancelled_read_owns_credit(self):
        args,opts = workload(36,JobDelays(((1,48),(2,3))))
        job = simulate(args,opts,Capture(1,0,96),1,PROGRAM,'recycle')
        self.assertEqual(job['arrivals'][4],[81,4])
        self.assertEqual(job['backlog'][81:103],[1]*21+[0])
        self.assertEqual(job['c'],MATRIX)

    def test_delay_binding_reverses_ranking(self):
        for delays,times in [(PATTERNS[4],[250,282]),(LogicalDelays(PATTERNS[4]),[253,252])]:
            args,opts = workload(30,delays,'101')
            jobs = [simulate(args,opts,Capture(1,1,80),1,PROGRAM,p)
                    for p in ('strict','recycle')]
            self.assertEqual([j['publication_clocks'] for j in jobs],times)
            self.assertEqual([j['events'][29][0] for j in jobs],['H','W'])
            self.assertEqual([j['stale'] for j in jobs],[0,1])

    def test_two_resets_leave_both_credits_owned(self):
        args,opts = experiment([(2,4,4,2)]*3,(23,44),tags=(2,4,1))
        opts['posted'] = ('guarded',4,(64,),'1001')
        for policy in ('strict','recycle'):
            job = simulate((*args[:3],44),opts,Capture(1,0,55),2,PROGRAM,policy)
            self.assertEqual(job['stale'],2)
            self.assertEqual(job['peak'],2)
            self.assertEqual(job['events'][39][5:],[4,2])
            self.assertEqual(job['arrivals'][:2],[[79,0],[81,1]])
            self.assertEqual(job['c'],[-v for v in MATRIX])

    def test_bad_options(self):
        args,opts = workload()
        for policy,n in [('recycle',0),('strict',None),('bad',1),('',1)]:
            with self.assertRaises(subprocess.CalledProcessError) as exc:
                run(*args,**opts,observe='data',binary=PROGRAM,capture=Capture(1,0,64).prefix(),
                    reserve=policy,return_buffer=n,capture_errors=True)
            self.assertEqual(exc.exception.returncode,2)
