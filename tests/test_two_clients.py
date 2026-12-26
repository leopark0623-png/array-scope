"""Fairness, ownership, end-of-run and fault checks for the coupled reader."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
from random import Random
import subprocess
import unittest
from unittest.mock import patch

from examples.coupled import workload
from examples.trace_budget import PROGRAM
from examples.two_clients import BASE, CASES, compare, transactions
from verify.coupled import measure, verify
from verify.keep_slots import audit
from verify.two_clients import replay


class TwoClients(unittest.TestCase):
    def test_earlier_service_can_be_slower(self):
        fixed, rr = compare(BASE)
        self.assertEqual([fixed['peer'], rr['peer']], [154, 112])
        self.assertEqual([fixed['finish'], rr['finish']], [364, 406])
        self.assertEqual([fixed['matrix'], rr['matrix']], [132, 132])
        self.assertEqual([fixed['reads'], rr['reads']], [9, 10])
        for t, index in [(214,2), (216,3), (268,2), (321,5)]:
            row = next(r for r in rr['events'] if r[0]==t)
            self.assertEqual(row[index], 1)
            if t == 321:
                self.assertEqual(row[6], 1)
        self.assertEqual([s['finish'] for s in compare(CASES['earlier'])], [364, 364])
        # The loss persists when the competing stream spans the reset.
        a, b = compare(BASE,(28,8,5,0))
        self.assertEqual((a['peer'],b['peer'],a['finish'],b['finish']), (346,250,364,406))

    def test_backpressure_reaches_matrix(self):
        a, b = compare(CASES['pressure'])
        self.assertEqual([a['matrix'], b['matrix']], [159,156])
        self.assertEqual([a['finish'], b['finish']], [246,156])
        self.assertTrue(all(min(s['collisions'])>0 for s in (a,b)))

    def test_late_peer_defines_end(self):
        source = workload()
        for mode in ('fixed','rr'):
            cfg = replace(BASE, first=1, retry=1, resets=(), service=('1','1'),
                          peer=(mode,1,512,256,128))
            job = measure(*source, cfg, PROGRAM)
            self.assertEqual(len(job['peer']), 770 if mode=='fixed' else 769)
            self.assertEqual(job['peer'][-1], [-1,0,0,1])
            self.assertTrue(job['publication_clocks'] < 512)
            bad = deepcopy(job)
            for field in ('coupled','service','peer','beats'):
                bad[field].append(bad[field][-1].copy())
            bad['peer'][-1] = [-1,0,-1,0]
            with self.assertRaisesRegex(ValueError, 'joint completion'):
                verify(bad,source[2],cfg)

    def test_mixed_shapes_and_independent_reset(self):
        source = workload()
        rng = Random(156)
        for mode, width, stage, ids, recovery in product(
                ('rr','fixed'), (8,16,32), (0,1), (2,3,4), ('eager','head','spare','cooldown')):
            masks = tuple(''.join(rng.choices('0001', k=rng.randrange(32)))+'1' for _ in range(2))
            cfg = replace(BASE, words=rng.randint(1,2), stage=stage, reader_tags=ids,
                          keep_slots=bool(rng.randrange(2)), sink_bits=width, recovery=recovery,
                          first=rng.choice((1,16,256)), retry=rng.choice((1,37,256)),
                          resets=tuple(sorted(rng.sample(range(8,480), 15))),
                          peer=(mode,rng.randint(1,20),rng.randint(0,40),rng.randint(1,25),rng.randint(0,6)),
                          service=masks)
            j = measure(*source, cfg, PROGRAM)
            self.assertEqual(audit(j,cfg)[-1]['accepted'],32)
            self.assertEqual(sum(p[3] for p in j['peer']), cfg.peer[1])
            self.assertTrue(transactions(j,cfg)['rows'])

    def test_stalled_peer_and_response_hold_through_resets(self):
        cfg = replace(BASE, service=('0'*31+'1','1'+'0'*31), peer=('fixed',2,0,1,0),
                      resets=(12,31,63,64,96,97))
        j = measure(*workload(),cfg,PROGRAM)
        self.assertEqual(j['peer'][:63], [[0,0,-1,0]]*63)
        self.assertEqual(j['peer'][63], [0,1,-1,0])
        self.assertEqual(j['peer'][64:96], [[-1,0,0,0]]*32)
        self.assertEqual(j['peer'][96], [-1,0,0,1])
        self.assertEqual(j['peer'][97][0], 1)

    def test_reject_mutations(self):
        cfg = replace(BASE, peer=('rr',12,8,5,0))
        j = measure(*workload(),cfg,PROGRAM)
        for key, col in [('peer',i) for i in range(4)]+[('service',2),('service',4)]:
            bad = deepcopy(j)
            t = next(i for i,r in enumerate(bad[key]) if r[col]>0)
            bad[key][t][col] = 0
            with self.assertRaisesRegex(ValueError, f'clock {t} '):
                replay(bad,cfg)
        with self.assertRaises(ValueError):
            replay(j,replace(cfg,peer=('fixed',12,8,5,0)))
        with self.assertRaises(ValueError):
            replay(dict(j,peer=j['peer'][:-1]),cfg)

    def test_configuration_errors(self):
        source = workload()
        valid = ('rr',4,0,5,0)
        for i, bad in enumerate(('invalid',0,513,257,-1)):
            with self.assertRaises(ValueError):
                measure(*source,replace(BASE,peer=valid[:i]+(bad,)+valid[i+1:]),PROGRAM)
        with self.assertRaises(ValueError):
            measure(*source,replace(BASE,service=None,peer=valid),PROGRAM)
        invoke = subprocess.check_output

        def corrupt(argv, **kwargs):
            argv[argv.index('--peer')+1] = 'invalid'
            kwargs['stderr'] = subprocess.PIPE
            return invoke(argv, **kwargs)

        with patch('verify.split_k.subprocess.check_output',corrupt):
            with self.assertRaises(subprocess.CalledProcessError) as failure:
                measure(*source,replace(BASE,peer=valid),PROGRAM)
        self.assertIn('invalid peer configuration', failure.exception.stderr)
