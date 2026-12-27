from copy import deepcopy
from dataclasses import replace
import random
import subprocess
import unittest

from examples.trace_budget import Capture, PROGRAM, chain, measure, replay
from verify.split_k import run
from verify.trace_budget import account, calendar


class TraceBudget(unittest.TestCase):
    def test_calendar_and_mask(self):
        stage = Capture(1,1,64)
        self.assertEqual(calendar([11,46,61],stage),
                         [(11,11,76),(46,76,141),(76,141,206)])
        self.assertEqual(calendar([11,46,61],Capture(2,0,64)),
                         [(11,11,76),(46,46,111),(76,76,141)])
        self.assertEqual(calendar([0,1,2],Capture(2,0,1,ready='0001')),
                         [(0,0,3),(1,1,7),(3,3,11)])
        for cfg in (replace(stage,resets=(1,)),replace(stage,words=257),
                    replace(stage,first=0),replace(stage,ready='00')):
            with self.assertRaises(ValueError):
                calendar([1],cfg)
        for seq in ([1,1],[-1],[True]):
            with self.assertRaises(ValueError):
                calendar(seq,stage)

    def test_reset_edge_and_recovery(self):
        self.assertEqual([j['joint'] for j in replay((61,))],[178,173,173,173])
        stage,pair,three,four = replay()
        self.assertEqual([j['joint'] for j in (stage,pair,three,four)],[179,182,174,174])
        self.assertEqual(pair['stale'],[70,85])
        self.assertEqual(pair['issues'][3],[71,1,0])
        self.assertEqual(three['issues'][3],[63,1,2])
        self.assertEqual(four['issues'][4],[64,2,3])
        self.assertEqual([j['ids'] for j in (stage,pair,three,four)],[2,2,3,4])

    def test_two_resets(self):
        jobs = replay((62,90))
        self.assertEqual([j['joint'] for j in jobs],[207,247,202,202])
        self.assertEqual([j['holds'] for j in jobs],[70,115,70,70])
        self.assertTrue(all(j['peak']==2 for j in jobs))
        self.assertEqual(jobs[1]['accepted'][-1],201)
        self.assertEqual(jobs[2]['accepted'][-1],156)

    def test_earlier_retries_can_lose(self):
        jobs = replay((43,61,101),48,128)
        self.assertEqual([j['joint'] for j in jobs],[450,352,377,352])
        self.assertEqual(jobs[2]['stale'],[59,94,172,190,223])
        self.assertEqual([min(t for t,_,_ in j['issues'] if t>101)
                          for j in jobs[1:]],[109,173,102])

    def test_corrupted_ownership(self):
        cfg = Capture(2,0,24,64,resets=(62,),reader_tags=3)
        job,_ = measure(chain(),cfg)
        for edge,column,value,reason in ((63,2,0,'ID reuse'),(70,5,0,'wrong reply owner'),
                                         (61,10,3,'reservation'),(11,21,1,'staging')):
            bad = deepcopy(job)
            bad['coupled'][edge][column] = value
            with self.assertRaisesRegex(ValueError,reason):
                account(bad,cfg)

    def test_invalid_ids(self):
        args,opts = chain()
        for n in (0,1,5,-1):
            with self.assertRaises(subprocess.CalledProcessError) as exc:
                run(*args,**opts,binary=PROGRAM,observe='data',capture=Capture(2,0,1).prefix(),
                    reader_tags=n,capture_errors=True)
            self.assertEqual(exc.exception.returncode,2)
        with self.assertRaises(ValueError):
            run(*args,**opts,reader_tags=True)

    def test_masked_calendar_and_cancelled_reads(self):
        rng = random.Random(147)
        src = chain()
        for i in range(240):
            resets = ((),(62,63),tuple(sorted(rng.sample(range(1,150),4))))[i%3]
            words = rng.choice((1,2))
            cfg = Capture(words,2-words,rng.randint(1,96),rng.randint(1,128),
                          rng.choice(('101','1','00001','10000001')),resets,rng.randint(2,4))
            with self.subTest(i=i,cfg=cfg):
                _,summary = measure(src,cfg)
                self.assertLessEqual(summary['peak'],2)
                self.assertLessEqual(summary['ids'],cfg.reader_tags)
