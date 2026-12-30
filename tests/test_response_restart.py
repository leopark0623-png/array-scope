"""Directed boundary cases and negative tests for a single cancelled response."""
from copy import deepcopy
from random import Random
import subprocess
import unittest

from examples import response_restart as r
from test_model import operands


class ResponseRestart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['make','build/flight'],check=True,stdout=subprocess.PIPE)

    def test_alignment_reversal(self):
        for lag,period,commits in [(24,64,[175,199]),(48,64,[247,159]),
                                   (24,62,[175,175]),(48,62,[199,159])]:
            pair = r.compare(lag,period)
            self.assertEqual([p['commit'] for p in pair.values()],commits)
            self.assertEqual([p['payload'] for p in pair.values()],[4,8])
        pair = r.compare(24)
        self.assertEqual(pair['tagged']['stale'],list(range(41,49)))
        self.assertIn(79,pair['tagged']['grants'])
        self.assertNotIn(79,pair['drain']['grants'])

    def test_dominates_ready_and_held_response(self):
        issue,latency = r.pattern(4,r.DEFAULT,3)
        self.assertEqual(issue,15)
        for cut in (16,18,21,24):
            out = r.run(4,r.DEFAULT,latency,'tagged',cut)
            self.assertEqual(out['trace'][cut]['phase'],'reset')
            self.assertEqual(out['return_path']['drop'],32 if cut==24 else 24)
            self.assertEqual(out['cancelled']['issued'],issue)

    def test_equal_due_clocks(self):
        # New grant at 31, both due at 32. The older issue owns the tie.
        _,latency = r.pattern(4,r.DEFAULT,17)
        out = r.run(4,r.DEFAULT,latency,'tagged',16)
        self.assertEqual(out['trace'][32]['stale']['issued'],15)
        self.assertEqual(out['trace'][33]['response']['issued'],31)
        self.assertEqual(out['trace'][40]['phase'],'mac')

    def test_outstanding_at_commit(self):
        job = ([[0]],[[0]])
        issue,latency = r.pattern(4,'1',64,job)
        out = r.run(4,'1',latency,'tagged',issue+1,job)
        self.assertEqual(out['return_path']['drop'],-1)
        self.assertEqual(out['return_path']['outstanding'],issue)
        self.assertLess(out['transaction']['commit_cycle'],issue+64)

    def test_invalid_windows(self):
        args = r.arguments(4,r.DEFAULT,r.pattern(4,r.DEFAULT,3)[1],'tagged',16)
        def reject(options):
            proc = subprocess.run(options,input=r.encode(*r.SIGNED)*2,text=True,
                                  capture_output=True,timeout=10)
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
            return proc.stderr
        for cut in ('1','15'):
            self.assertIn('outstanding grant',reject(args[:-1]+[cut]))
        for cut in ('25','99999'):
            self.assertIn('after first acceptance',reject(args[:-1]+[cut]))
        for cut in ('0','16,17','16x','-1'):
            self.assertIn('Input error',reject(args[:-1]+[cut]))
        for flag in ('--panel-resets','--launch-resets'):
            for opts in (args+[flag,'1'],args[:-2]+[flag,'1']+args[-2:]):
                self.assertIn('only one',reject(opts))
        self.assertIn('after first bank grant',reject(args[:-2]+['--panel-resets','16']))
        args[args.index('--check-inputs')+1] = '2'
        self.assertIn('check-inputs 3',reject(args))

    def test_invalid_provenance(self):
        latency = r.pattern(4,r.DEFAULT,24)[1]
        original = r.run(4,r.DEFAULT,latency,'tagged',16)
        for key in ('stale','live','issue','drop','payload','cut','first'):
            out = deepcopy(original)
            if key=='stale':
                out['trace'][42]['stale']['lanes'][0][1] += 1
            elif key=='live':
                # The first two grants have identical operands but different ages.
                out['trace'][32]['response']['issued'] = 15
            elif key=='issue':
                out['aborted_issue'] = 31
            elif key=='drop':
                out['return_path']['drop'] = 40
            elif key=='payload':
                out['return_path']['payload_bytes'] = 4
            elif key=='cut':
                out['response_reset'] = 17
            else:
                out['trace'][16]['phase'] = 'stall'
            with self.assertRaises(ValueError,msg=key):
                r.audit(out,out['responses'])
        out = deepcopy(original)
        out['trace'][31]['grants'][0][2] += 1
        with self.assertRaises(AssertionError):
            r.check(out,r.SIGNED,4,r.DEFAULT,latency,'tagged',16)

    def test_signed_and_short_tiles(self):
        rng = Random(239)
        for i in range(48):
            job = operands(*(rng.randint(1,4) for _ in range(3)),rng)
            width = rng.choice((1,2,4))
            reply = rng.choice(('1','01','10000000','00101','00001','1000101'))
            issue = r.grant(width,('10',reply),r.DEMO,job,0)
            latency = [rng.randint(1,8) for _ in range(rng.randint(2,64))]
            latency[issue%len(latency)] = rng.randint(1,64)
            due = issue+latency[issue%len(latency)]
            take = next(t for t in range(due,due+len(reply)) if reply[t%len(reply)]=='1')
            cut = rng.randint(issue+1,take)
            mode = rng.choice(('serial','elastic'))
            for policy in ('tagged','drain'):
                with self.subTest(case=i,policy=policy):
                    r.run(width,reply,latency,policy,cut,job,mode=mode)
