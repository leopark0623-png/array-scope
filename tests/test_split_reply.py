"""Read FIFO, stale ownership and global return ordering."""
from copy import deepcopy
import subprocess
import unittest

from examples.payload import experiment
from examples.split_reply import replay, collisions, PROGRAM, workload, Capture, JobDelays
from verify.spill_arrivals import check, simulate
from verify.split_k import run


class SplitReply(unittest.TestCase):
    def test_two_reads_wait(self):
        j = replay()[2]
        self.assertEqual(j['reply_state'][97:101],
                         [[0,1,4],[0,2,4],[0,1,10],[0,0,-1]])
        self.assertEqual(j['returns'][-3:-1],
                         [[99,4,'R',2,1,53,5],[100,10,'R',4,0,-1,-12]])

    def test_ack_before_read(self):
        j = replay(35,'10000000001',1)[2]
        self.assertEqual(j['reply_state'][85],[2,1,8])
        self.assertEqual(collisions(j),[87,88])
        self.assertEqual(j['returns'][-2][:3],[98,8,'R'])

    def test_four_acks_no_read(self):
        j = replay(None)[1]
        self.assertEqual(j['reply_state'][64],[4,0,-1])
        self.assertEqual(j['publication_clocks'],131)
        self.assertTrue(all(r[2]=='W' for r in j['returns']))

    def test_new_read_overtakes_cancelled(self):
        j = replay(35,'101',1)[2]
        self.assertEqual([r[1] for r in j['returns'] if r[2]=='R'],[9,10,11,4])
        self.assertEqual(j['returns'][-1][4],1)

    def test_two_resets_break_two_credit_equivalence(self):
        small = (1,4,3,2)
        a,o = experiment([(2,4,4,2),small,small],(35,62),tags=(2,4,1))
        o['posted'] = ('guarded',4,JobDelays(((1,64),(1,64),(1,40))),'1')
        for n,t,op in [(2,142,'H'),(3,132,'R')]:
            j = simulate((*a[:3],44),o,Capture(1,0,12),n,PROGRAM,'split')
            self.assertEqual(j['c'],[96,-39,54])
            self.assertEqual(j['events'][88][0],op)
            self.assertEqual(j['publication_clocks'],t)
            self.assertEqual([r[4] for r in j['returns'][-3:]],[1,1,0])

    def test_mutations(self):
        a,o = workload(35,JobDelays(((1,64),(1,12))),'1001')
        cfg = Capture(1,0,12)
        j = simulate(a,o,cfg,2,PROGRAM,'split')
        for k in range(3):
            bad = deepcopy(j)
            bad['reply_state'][98][k] ^= 1
            with self.assertRaisesRegex(ValueError,'clock 98'):
                check(bad,a,o,cfg,2,'split')
        j['reply_state'].pop()
        with self.assertRaisesRegex(ValueError,'missing reply state'):
            check(j,a,o,cfg,2,'split')

    def test_invalid_depth(self):
        a,o = workload()
        for n in (0,33):
            with self.assertRaises(subprocess.CalledProcessError) as err:
                run(*a,**o,observe='data',capture=Capture(1,0,12).prefix(),reserve='split',
                    return_buffer=n,capture_errors=True,binary=PROGRAM)
            self.assertEqual(err.exception.returncode,2)
