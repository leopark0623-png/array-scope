"""Compare event dates, ordered words, cancellation and completion under stalls."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
from random import Random
import subprocess
import unittest
from unittest.mock import patch

from examples.coupled import workload
from examples.peer_window import lifetimes, run
from examples.trace_budget import PROGRAM
from examples.two_clients import BASE, audit, transactions
from verify.coupled import measure, verify
from verify.two_clients import replay, validate


def capture(cfg):
    return measure(*workload(), cfg, PROGRAM)


class PeerWindow(unittest.TestCase):
    def test_one_slot_replays_every_sample(self):
        for mode,gap in product(('fixed','rr'),(0,3,128)):
            cfg = replace(BASE, peer=(mode,7,8,5,gap))
            old = capture(cfg)
            new = capture(replace(cfg,peer=(*cfg.peer,1,'1')))
            new.pop('peer_sink')
            self.assertEqual(new,old)
            with self.assertRaises(ValueError):
                replay(dict(old,peer_sink=None),cfg)

    def test_resets_while_full(self):
        cfg = replace(BASE,service=('1','1'),peer=('rr',18,0,1,0,8,'0'*31+'1'),
                      resets=(10,11,12,30,31,32))
        j = capture(cfg)
        rows = lifetimes(j)
        self.assertEqual(j['peer_sink'][10:31], [[0,0xa50000ff,0,8,8]]*21)
        self.assertEqual(j['peer_sink'][31], [0,0xa50000ff,1,7,7])
        self.assertEqual(j['peer'][31][0],-1)
        self.assertEqual(j['peer'][32][0],8)
        self.assertEqual([a for g,r,a in rows],list(range(31,576,32)))
        self.assertEqual(len(j['peer_sink']),576)

    def test_bypass_and_simultaneous_transfer(self):
        cfg = replace(BASE,service=('1','1'),peer=('rr',8,0,1,0,4,'101'))
        j = capture(cfg)
        self.assertEqual(j['peer_sink'][1], [0,0xa50000ff,0,2,1])
        self.assertEqual(j['peer'][2], [2,1,1,1])
        self.assertEqual(j['peer_sink'][2], [0,0xa50000ff,1,2,1])
        self.assertEqual(lifetimes(capture(replace(cfg,peer=('rr',1,0,1,0,8,'1')))),[(0,1,1)])

    def test_maximum_count_and_sparse_service(self):
        mask = '0'*31+'1'
        cfg = replace(BASE,service=(mask,mask),peer=('fixed',128,512,256,128,8,mask))
        j = capture(cfg)
        self.assertEqual(lifetimes(j)[-1][2]+1,len(j['peer']))
        self.assertEqual(j['peer_sink'][-1],[127,0xa5007f80,1,0,0])

    def test_faster_peer_slower_matrix(self):
        a,b = (run('contest',d) for d in (1,4))
        self.assertEqual((a['peer'],b['peer'],a['joint'],b['joint']),(315,203,315,336))
        self.assertEqual([s['reads'][4][2:6] for s in (a,b)],[[150,150,229,229],[150,160,239,239]])
        self.assertEqual([s['rows'][10][0] for s in (a,b)], [280,150])
        self.assertEqual([run('overlap',d)['joint'] for d in (1,2,4,8)], [646,382,342,342])

    def test_ring_capacity_and_reset_controls(self):
        a,b = (run('contest',d) for d in (1,4))
        self.assertEqual(a['holds'],[[46,50],[70,239],[259,269]])
        self.assertEqual(b['holds'],[[46,50],[70,251],[271,290]])
        for kwargs,expected in [({'words':2},[(306,315),(306,306)]),
                                ({'resets':()},[(156,315),(156,203)])]:
            runs = [run('contest',d,**kwargs) for d in (1,4)]
            self.assertEqual([(r['matrix'],r['joint']) for r in runs],expected)
            self.assertEqual(runs[0]['reads'],runs[1]['reads'])

    def test_mixed_timing(self):
        rng = Random(157)
        def mask():
            return ''.join(rng.choices('0001',k=rng.randrange(32)))+'1'

        source = workload()
        for mode,d,width,recovery in product(('fixed','rr'),range(1,9),(8,16,32),
                                              ('head','spare','eager','cooldown')):
            peer = (mode,rng.randint(9,36),rng.randint(0,40),rng.randint(1,64),
                    rng.randint(0,8),d,mask())
            cfg = replace(BASE,peer=peer,service=(mask(),mask()),sink_bits=width,
                          reader_tags=rng.randint(2,4),stage=rng.randrange(2),recovery=recovery,
                          words=rng.randint(1,2),keep_slots=bool(rng.randrange(2)),
                          resets=tuple(sorted(rng.sample(range(8,480),15))))
            j = measure(*source,cfg,PROGRAM)
            self.assertEqual(len(lifetimes(j)),peer[1])
            self.assertEqual(audit(j,cfg)[-1]['accepted'],32)
            self.assertTrue(transactions(j,cfg)['rows'])

    def test_history_corruption(self):
        cfg = replace(BASE,peer=('rr',9,0,3,1,4,'0001'))
        source = workload()
        j = measure(*source,cfg,PROGRAM)
        for col in range(5):
            bad = deepcopy(j)
            t = next(t for t,r in enumerate(j['peer_sink']) if r[0]>=0 and not r[2])
            bad['peer_sink'][t][col] ^= 1
            with self.assertRaisesRegex(ValueError,f'clock {t} peer sink'):
                verify(bad,source[2],cfg)
        for partial in (None,j['peer_sink'][:-1],j['peer_sink']+[[0]*5]):
            with self.assertRaises(ValueError):
                replay(dict(j,peer_sink=partial),cfg)

    def test_bad_arguments(self):
        peer = ('rr',4,0,1,0)
        source = workload()
        invoke = subprocess.check_output
        for d,mask in ((0,'1'),(9,'1'),(True,'1'),(1,''),(2,'0'),(3,'1x'),(4,'1'*33)):
            with self.assertRaises(ValueError):
                validate((*peer,d,mask))

            def corrupt(args, **kwargs):
                i = args.index('--peer-window')
                args[i+1:i+3] = [str(d),mask]
                kwargs['stderr'] = subprocess.PIPE
                return invoke(args,**kwargs)

            with patch('verify.split_k.subprocess.check_output',corrupt):
                with self.assertRaises(subprocess.CalledProcessError) as exc:
                    measure(*source,replace(BASE,peer=(*peer,2,'1')),PROGRAM)
            self.assertGreater(exc.exception.returncode,0)
