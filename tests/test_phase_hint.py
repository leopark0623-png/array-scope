"""Acceptance-only evidence and failure cases for imperfect bank hints."""
import subprocess
import unittest
from itertools import product

from examples.phase_hint import (BINARY, MASKS, MATRIX, MODES, SLOW, STEPS,
                                 compare, confirmed, d, replay)
from examples.phase_policy import CAL, TEST
from examples.phase_shapes import check, grant, operands, packets


class PhaseHintTest(unittest.TestCase):
    def test_timing_split(self):
        for masks,delays,cuts in (CAL,TEST):
            self.assertTrue(set(delays).isdisjoint(SLOW))
            self.assertTrue(set(cuts).isdisjoint(STEPS))
            for mask,old in product(MASKS,masks):
                self.assertNotIn(mask*3,old*64)
        for m in MASKS:
            self.assertEqual([grant(4,('10',m),d.DEMO,MATRIX,t) for t in (0,14)],[13,27])

    def test_ready_boundary(self):
        def feed(g,u,bits):
            return confirmed((0,False,100,(g,),((g,u),),'0'*(g+24)+bits))
        self.assertFalse(feed(0,24,'1'))
        self.assertFalse(feed(0,26,'001'))
        self.assertTrue(feed(0,26,'011'))
        self.assertTrue(feed(64,89,'11'))
        self.assertFalse(feed(1,26,'11'))
        self.assertFalse(confirmed((0,True,30,(0,),(),'1'*30)))

    def test_same_evidence_even_after_confirmation(self):
        prefixes = []
        for p,cut,commits in [(51,97,[529,489,489]),(50,35,[489,525,525])]:
            case = MASKS[6],61,p,51,False,cut,1,0
            rows,prefix,_ = compare(case)
            self.assertTrue(confirmed(prefix))
            self.assertEqual(rows[2].probe,435)
            self.assertEqual([r.commit for r in rows],commits)
            self.assertEqual(tuple(replay(*case,k) for k in MODES),rows)
            prefixes.append(prefix)
        self.assertEqual(prefixes[0],prefixes[1])

    def test_veto_cost_and_benefit(self):
        for p,cut,commits in [(11,97,[529,489,529]),(10,35,[489,529,489])]:
            case = MASKS[1],61,p,11,False,cut,1,0
            rows,prefix,_ = compare(case)
            self.assertFalse(confirmed(prefix))
            self.assertEqual([r.commit for r in rows],commits)
            self.assertEqual(rows[1].probe,331)
            self.assertEqual(rows[0],rows[2])
            self.assertEqual(tuple(replay(*case,k) for k in MODES),rows)

    def test_wrap_and_early_change(self):
        for p,dx in [(0,-1),(63,1)]:
            for reg,lag in product((False,True),(0,1)):
                case = MASKS[0],25,p,(p+dx)%64,reg,29,dx,lag
                self.assertEqual(replay(*case,'guarded'),compare(case)[0][2])

    def test_elastic_grant_target(self):
        job = operands(4,3,4)
        m = MASKS[0]
        self.assertEqual(check(job,m,True,0,61,(9999,1)),(16,True,-36))
        lat = [24]*64
        lat[52] = 61
        def run(k):
            return d.replay(m,lat,14,28,'all',job,registered=True,avoid=52,sensor='accept',
                            motion=(9999,1),recovery='restart',probe=k)
        base,probe = run(0),run('guarded')
        self.assertEqual([base['trace'][501]['step'],probe['trace'][500]['step']],[3,2])
        self.assertEqual(packets(base),packets(probe))

    def test_reject(self):
        for sensor,rule in [('valid','restart'),('accept','disable')]:
            self.assertEqual(subprocess.run([BINARY,sensor,'0',rule,'guarded'],input=b'').returncode,2)
            flags = ['--avoid-phase','51','--learn-phase',sensor,'--latency-step','97,63',
                     '--phase-recovery',rule,'--probe-wait','guarded']
            lat = [24]*64
            lat[51] = 61
            r = subprocess.run(d.command(4,MASKS[0],lat,14,28,'all')+flags,
                               input=d.encode(*MATRIX)*2,text=True,capture_output=True)
            self.assertNotEqual(r.returncode,0)
            self.assertIn('probe',r.stderr)

    def test_policy_tag(self):
        lat = [24]*64
        lat[51] = 61
        run = d.replay(MASKS[6],lat,14,28,'all',MATRIX,avoid=51,sensor='accept',
                       motion=(97,1),recovery='restart',probe='guarded')
        run['probe_wait']['policy'] = 'adaptive'
        with self.assertRaisesRegex(AssertionError,'wrong probe record'):
            d.check(run,MATRIX,4,MASKS[6],lat,14,28,'all','elastic',False,51,
                    'accept',0,(97,1),'restart','guarded')
