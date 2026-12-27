"""Check request ordering, same-edge forwarding, cancellation and malformed tags."""
from copy import deepcopy
import unittest

from examples.spill_source import inputs, observed, measure
from examples.payload import experiment
from verify.posted import JobDelays
from verify.spill_source import check


class SpillSource(unittest.TestCase):
    def test_reversal(self):
        self.assertEqual(measure(6,4,'overlap'),[76,22,31,'KRKR'])
        self.assertEqual(measure(6,4,'drain'),[66,14,33,'KKKK'])
        self.assertEqual(measure(60,12,'overlap'),[110,58,25,'YYYY'])
        self.assertEqual(measure(60,12,'drain'),[128,76,87,'YYYY'])

    def test_read_cancelled_after_sampling(self):
        args,opts = experiment([(1,3,3,1),(2,3,2,1),(3,5,1,2)],(17,50),tags=(2,4,1))
        opts['posted'] = ('guarded',3,JobDelays(((6,1),(4,3),(1,3))),'101000')
        job,paths = observed((*args[:3],32),opts)
        self.assertEqual(paths[1],(49,'R',2,2))
        self.assertIn([56,5,'R',2,1,9,-2],job['returns'])
        self.assertEqual(job['sources'][-1],[97,2,10,0])
        job['sources'][2][2] = 1
        with self.assertRaisesRegex(ValueError,'edge 49 word 2 expected store 3'):
            check(job,[1,1,2])

    def test_pre_edge_forward(self):
        args,opts = experiment([(1,5,3,2)],(),tags=(2,4,1))
        opts['posted'] = ('guarded',3,JobDelays(((6,1),)),'101000')
        job,paths = observed((*args[:3],32),opts)
        self.assertEqual(paths[0],(24,'Y',0,2))
        self.assertEqual(job['returns'][0][:3],[24,0,'W'])
        self.assertEqual(job['sources'][:3],[[24,0,0,0],[24,1,0,1],[27,2,1,0]])

    def test_bad_sources(self):
        job,_ = observed(*inputs(6,4,'overlap',True))
        for row in ([49,2,1,0],[49,2,3,1],[49,2,3,False],[48,2,3,0],[49,3,3,0],[]):
            bad = deepcopy(job)
            bad['sources'][2] = row
            with self.assertRaises(ValueError):
                check(bad,[1,1])
        for rows in (job['sources'][:-1],job['sources']+[[67,3,6,1]]):
            with self.assertRaises(ValueError):
                check(dict(job,sources=rows),[1,1])
        for depths in ([1],[1,0],[1,2]):
            with self.assertRaises(ValueError):
                check(job,depths)
