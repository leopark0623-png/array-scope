"""Compare the online monitor with a separate calendar and the bus oracle."""
from copy import deepcopy
import random
import subprocess
import unittest

from examples.cadence import EXE, SHAPES, run
from test_model import encode, operands
from test_stream import oracle
from verify.cadence import audit

JOB = ([[1,2,3]],[[4],[5],[6]])
POLICY = (8,'1','1',-1,True)


class CadenceTests(unittest.TestCase):
    def test_reset_edges(self):
        rng = random.Random(213)
        for shape in (SHAPES[0],*SHAPES[2:]):
            job = operands(*shape,rng)
            for width in (1,3,8):
                for reset in range(60):
                    args = (width,'001','01',reset,True)
                    actual = run(EXE,job,args)
                    expected = oracle(*job,4,'row',2,width,0,True,'001','01',reset)
                    self.assertEqual((actual['trace'],actual['stats']),expected[2:])
                    self.assertIsNone(audit(actual,*job,*args,13)['first'])
                    # A lost last record and an inverted last enable must
                    # both contradict the clean C++ verdict.
                    samples = actual['flight']['samples']
                    samples[-1][3] ^= 1
                    with self.assertRaisesRegex(ValueError,'disagrees'):
                        audit(actual,*job,*args,13)
                    samples.pop()
                    with self.assertRaisesRegex(ValueError,'disagrees'):
                        audit(actual,*job,*args,13)

    def test_extremes_and_opt_in(self):
        for m,k,n in [(1,1,1),(2,6,4),(4,128,4)]:
            job = ([[-128]*k for _ in range(m)],[[127]*n for _ in range(k)])
            for stalls in (False,True):
                for guard in (None,13,263):
                    args = (5,'010','001',-1,stalls)
                    actual = run(EXE,job,args,guard=guard)
                    self.assertIsNone(audit(actual,*job,*args,guard)['first'])
                    actual.pop('advance_watch')
                    self.assertEqual(actual,run(EXE,job,args,guard=guard,watch=False))

    def test_untrusted_annotations(self):
        got = run(EXE,JOB,POLICY)
        for event in got['trace']:
            event.update(phase='reset',step=82,tile=42)
        got['reset_at'] = 1
        self.assertIsNone(audit(got,*JOB,*POLICY,13)['first'])
        with self.assertRaises(ValueError):
            audit(got,*JOB,8,'1','1',1,True,13)

    def test_invalid_sample_order(self):
        clean = run(EXE,JOB,POLICY)
        for change in ('duplicate','order','negative','late','bool','generation','bad_word'):
            got = deepcopy(clean)
            rows = got['flight']['samples']
            if change=='duplicate':
                rows.insert(1,rows[0])
            elif change=='order':
                rows.reverse()
            elif change=='negative':
                rows[0][0] = -1
            elif change=='late':
                rows[-1][0] = len(got['trace'])
            elif change=='bool':
                rows[0][3] = True
            elif change=='generation':
                rows[0][1] = 1
            else:
                rows[0][4] = 13*257**4
            with self.assertRaises(ValueError):
                audit(got,*JOB,*POLICY,13)

    def test_held_and_truncated(self):
        args = (2,'01','001',-1,True)
        clean = run(EXE,JOB,args)
        for field,value in [('data','0000'),('offset',1),('ready',True),('valid',False),
                            ('cycle',1),('target',1),('early',True),('panel','B')]:
            got = deepcopy(clean)
            got['trace'][0][field] = value
            with self.assertRaises(ValueError):
                audit(got,*JOB,*args,13)
        clean['trace'].pop()
        with self.assertRaisesRegex(ValueError,'truncated'):
            audit(clean,*JOB,*args,13)

    def test_reject_unsupported(self):
        for extra in ('--stage 1','--size 1','--deny-read-at 0','--check-advance 5'):
            job = ([[1],[2]],[[1]])
            proc = subprocess.run([EXE,*'--resume 1 --trace 1 --check-advance 1'.split(),
                                   *extra.split()],input=encode(*job),capture_output=True,text=True)
            self.assertNotEqual(proc.returncode,0)
            self.assertIn('deny-read-at' if 'deny-read-at' in extra else 'advance',proc.stderr)
            self.assertFalse(proc.stdout)
