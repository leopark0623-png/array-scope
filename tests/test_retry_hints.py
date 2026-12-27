"""Probe timing, fault containment, and bounded retry after real resets."""
from dataclasses import replace
from itertools import product
import unittest

from examples.retry_hints import (IDLE, PROFILES, TAPPED, corrupt, inspect, interrupted,
                                  measure, reconstruct, reference, workload)
from verify.retry_hints import HintWatch, encode
from verify.visibility import Watch


class Hints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = workload()

    def test_distance_and_fallback(self):
        for width,distance in ((3,2),(5,3)):
            for flags in range(4):
                sent = encode(flags,width)
                for mask in range(1<<width):
                    cfg = PROFILES['short']
                    w = HintWatch(cfg,width)
                    for t in range(2):
                        w.step(t,False,[0,17,0,1] if not t else IDLE)
                    w.step(2,True,IDLE,sent^mask)
                    if not mask:
                        self.assertEqual(w.flags,flags)
                    elif mask.bit_count()<distance:
                        self.assertEqual((w.flags,w.fallbacks),(0,1))
                        self.assertEqual(w.deadline,Watch(cfg).limit(2))
                    elif not w.fallbacks:
                        self.assertNotEqual(w.flags,flags)

    def test_unusable_hints(self):
        cfg = PROFILES['short']
        for bad in (None,True,-1,32,'01111',0.0,[]):
            w = HintWatch(cfg)
            w.step(0,False,[0,13,0,1])
            w.step(1,True,IDLE,encode(3))
            w.step(2,True,IDLE,bad)
            self.assertEqual((w.flags,w.fallbacks),(0,1))
            self.assertEqual(w.deadline,w.limit(2))
        w = HintWatch(cfg)
        w.step(0,True,IDLE,encode(1))
        w.step(1,True,IDLE,encode(2))
        self.assertEqual((w.flags,w.fallbacks),(0,1))
        with self.assertRaises(ValueError):
            w.step(2,False,IDLE,encode(1))
        for bad in (-1,4,True,'0'):
            with self.assertRaises(ValueError):
                encode(bad)
        with self.assertRaises(ValueError):
            HintWatch(cfg,4)

    def test_false_timeout(self):
        cfg = replace(PROFILES['short'],resets=(11,12))
        early = corrupt(self.source,cfg,3,3)
        safe = corrupt(self.source,cfg,5,3)
        self.assertEqual((early['alarm'],early['symbols']),(33,[5,6]))
        self.assertEqual((safe['status'],safe['fallbacks'],safe['deadline']),('clear',1,73))
        self.assertEqual(corrupt(self.source,cfg,5,19)['alarm'],33)

    def test_post_edge_return_and_silence(self):
        cfg = replace(PROFILES['short'],resets=(75,88))
        job = measure(*self.source,cfg,TAPPED)
        self.assertEqual(job['coupled'][88][5],1)
        self.assertEqual(reconstruct(job,cfg),[3,3])
        job['retry_hints'][-1] = 1
        with self.assertRaises(ValueError):
            reconstruct(job,cfg)
        row = inspect(self.source,cfg,compare_binary=True)
        self.assertEqual(row['alarms'],[153,121,129,105])
        self.assertEqual(row['offer'],105)

    def test_queued_predecessor(self):
        cfg = replace(PROFILES['queued'],resets=(24,26))
        row = inspect(self.source,cfg)
        self.assertEqual(row['flags'],[3,1])
        self.assertEqual((row['offer'],row['alarms'][3]),(41,56))
        self.assertEqual(corrupt(self.source,cfg,3,5)['alarm'],36)

    def test_irregular_and_consecutive(self):
        for policy,req,ret,latency,ready in product(
                ('fixed','rr'),('1010001','1'),('1001010','01'),
                ((2,3),(17,1),(1,32)),('01001','1')):
            base = replace(PROFILES['busy'],service=(req,ret),ready=ready,
                           first=latency[0],retry=latency[1],
                           peer=(policy,4,1,3,0,3,'01','tagged',(3,7,1)))
            start = next(interrupted(reference(*self.source[:2],base)))
            for edges in [(start,), (start,start+1,start+2)]:
                row = inspect(self.source,replace(base,resets=edges),compare_binary=True)
                if policy=='fixed':
                    self.assertEqual(row['alarms'][0:4:2],row['alarms'][1:4:2])
