"""Retention decisions, partial resets, independently sampled storage and timing."""
from copy import deepcopy
from random import Random
import unittest

from examples.spare import (FIRST, SHAPES, MASKS, JobDelays, audit, execute, experiment,
                            inputs, trial)


class Spare(unittest.TestCase):
    def test_indistinguishable_reset(self):
        prefixes = []
        for delay,times in ((1,(72,76,64)),(4,(76,66,64))):
            for policy,time in zip(('overlap','drain','spare'),times,strict=True):
                job,path = execute(*inputs(6,delay,policy))
                self.assertEqual(job['cycles'],time)
                prefixes.append((job['events'][:18],[r for r in job['returns'] if r[0]<=17]))
                self.assertEqual(job['events'][17][0],'X')
                if policy=='spare':
                    self.assertEqual(path,'KKKK')
                    self.assertIn([44,0,2,3,3],job['occupancy_log'])
                    self.assertEqual(audit(job,3),(2,0))
        self.assertTrue(all(p==prefixes[0] for p in prefixes))

    def test_less_traffic_can_take_longer(self):
        self.assertEqual(trial(4,4,MASKS[0],SHAPES[2])[:3],[[172,12],[172,12],[178,10]])
        for mode,wait in (('overlap',59),('spare',65)):
            job,_ = execute(*inputs(4,4,mode,MASKS[0],SHAPES[2]))
            self.assertEqual(sum(e[0]=='J' for e in job['events']),wait)

    def test_overwrite_pressure_and_flush(self):
        for slots in (1,2,3,4):
            args,opts = experiment([FIRST,SHAPES[0],(1,5,3,2)],(17,45),tags=(2,4,1))
            opts['posted'] = ('spare',slots,JobDelays(((6,1),(4,3),(3,2))),'101000')
            job,_ = execute((*args[:3],slots*8+8),opts)
            self.assertIn([45,0,-1,-1,slots],job['occupancy_log'])
            if slots>1:
                self.assertIn([44,0,2,3,slots],job['occupancy_log'])
            else:
                self.assertEqual(audit(job,1),(1,5))
        job,_ = execute(*inputs(6,4,'spare',MASKS[0],SHAPES[2]))
        self.assertEqual(audit(job,3),(3,7))

    def test_mutated_samples(self):
        job,_ = execute(*inputs(6,4,'spare'))
        for row in ([44,2,2,3,3],[44,0,3,2,3],[44,0,2,2,3],[44,False,2,3,3],[]):
            bad = deepcopy(job)
            bad['occupancy_log'][8] = row
            with self.assertRaises(ValueError):
                audit(bad,3)
        job['occupancy_log'].pop()
        with self.assertRaises(ValueError):
            audit(job,3)
        with self.assertRaises(ValueError):
            inputs(6,4,'invalid')

    def test_seeded_restarts(self):
        rng = Random(169)
        for _ in range(96):
            slots = rng.randint(1,5)
            shapes = [rng.choice(SHAPES) for _ in range(3)]
            budget = slots*8+max((m+n)*d for m,k,n,d in shapes)
            args,opts = experiment(shapes,(rng.randrange(6,21),rng.randrange(22,51)),tags=(2,4,1))
            opts['posted'] = ('spare',slots,tuple(rng.randint(1,24) for _ in range(5)),
                              rng.choice(MASKS))
            opts['masks'] = ('101','011','110')
            execute((*args[:3],budget),opts)
