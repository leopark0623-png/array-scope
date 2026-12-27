from dataclasses import replace
from random import Random
import unittest

from examples.recovery_grid import (EARLY, MODES, PAIRS, SCHEDULES, baseline,
                                    config, replay, stream)
from verify.reset_depth import predict, required_words
from examples.reset_depth import check
from verify.coupled import measure


class RecoveryGrid(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = baseline()

    def test_domain(self):
        self.assertEqual((len(EARLY),len(PAIRS),len(set(SCHEDULES))), (4186,7406,7499))
        self.assertEqual(PAIRS[-1], (91,126))
        self.assertEqual(PAIRS[4186], (0,92))
        self.assertEqual(set(PAIRS), {(a,b) for a in range(92) for b in range(a+1,127)})

    def test_retention(self):
        runs = [replay(self.src,config(2,m,(51,90))) for m in MODES]
        self.assertEqual([r.joint for r,_ in runs], [162,147,92])
        self.assertEqual(runs[0][1], [(51,2,0),(90,2,0)])
        self.assertEqual(runs[1][0].deliveries[3],51)

    def test_third_id(self):
        runs = [replay(self.src,config(i,'Head',(57,72))) for i in (2,3)]
        self.assertEqual(runs[0][1], [(57,0,2),(72,0,2)])
        self.assertEqual([r.joint for r,_ in runs], [152,137])
        self.assertEqual([r.issues[9] for r,_ in runs], [(99,5,0),(73,5,1)])

    def test_late_reset(self):
        head,state = replay(self.src,config(3,'Head',(51,111)))
        both,done = replay(self.src,config(3,'Both',(51,111)))
        self.assertEqual(state[-1], (111,2,0))
        self.assertEqual(done[-1][1], 'finished')
        self.assertEqual((head.joint,both.joint), (152,92))
        self.assertEqual(head.deliveries[-2:], (111,151))
        self.assertEqual(head.issues[-1], (112,7,0))

    def test_collision(self):
        r,_ = replay(self.src,config(3,'Both',(63,98)))
        self.assertEqual(r.joint,152)
        self.assertIn((98,5,0,1),r.replies)
        self.assertIn('R 98 5 0 1',stream(r))
        self.assertEqual(r.deliveries[-1],151)

    def test_sparse_reply(self):
        # A younger word has already returned when a retry of its older
        # neighbor is cancelled. Only the missing sequence should reissue.
        cfg = replace(config(2,'Both',(57,80)), words=2, service=None)
        r,_ = replay(self.src,cfg)
        self.assertIn((76,7,0,0),r.replies)
        self.assertEqual([seq for t,seq,_ in r.issues if t>=80], [6])
        self.assertEqual(len(r.deliveries),8)

    def test_generated(self):
        rng = Random(214)
        local = tuple(range(5,55,7))
        for _ in range(120):
            cfg = config(rng.randint(2,4),rng.choice(MODES),
                         tuple(sorted(rng.sample(range(92),rng.randint(2,8)))))
            cfg = replace(cfg, words=rng.randint(1,8), first=rng.randint(1,42),
                          retry=rng.randint(1,48),ready=rng.choice(('1','00001','0110')),
                          service=rng.choice((None,('01','001'),('101','01010'))))
            with self.subTest(cfg=cfg):
                result = predict(local,92,cfg)
                check(measure(*self.src,cfg),cfg,result)
                self.assertEqual(result.holds==0, cfg.words>=required_words(local,92,cfg))

    def test_validation(self):
        for ids,mode in [(1,'Both'),(5,'Head'),(2,'Bad')]:
            with self.assertRaises(ValueError):
                config(ids,mode,())
        cfg = config(3,'Head',())
        for changes in [dict(sink_bits=None), dict(keep_slots=1), dict(resets=(8,7))]:
            with self.assertRaises(ValueError):
                predict([0],1,replace(cfg,**changes))
