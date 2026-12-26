"""Return selection, locked offers and ordered delivery across circular reuse."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
from random import Random
import subprocess
import unittest
from unittest.mock import patch

from examples.coupled import workload
from examples.peer_order import MODES, compare, lifetimes
from examples.trace_budget import PROGRAM
from examples.two_clients import BASE, audit
from verify.coupled import measure, verify
from verify.two_clients import validate


def setup(mode, delays, depth=4, count=8, ready='1', ret='1'):
    return replace(BASE, service=('1',ret), resets=(),
                   peer=('rr',count,0,delays[0],0,depth,ready,mode,delays))


class ReturnOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = workload()

    def run_case(self,cfg):
        return measure(*self.source,cfg,PROGRAM)

    def test_reset_boundary(self):
        runs = compare('reset')
        self.assertEqual([r['joint'] for r in runs], [333,159,159])
        self.assertEqual([r['peer'] for r in runs], [153]*3)
        self.assertEqual([r['trace'][1][4:] for r in runs], [[65,71,1],[65,65,0],[65,65,0]])
        self.assertEqual([r['joint'] for r in compare('reset',resets=())],[162,159,159])

    def test_head_blocking(self):
        runs = compare('blocked')
        self.assertEqual([r['joint'] for r in runs],[357,402,375])
        self.assertEqual([r['matrix'] for r in runs],[339]*3)
        self.assertEqual([r['blocked'] for r in runs],[0,738,516])
        self.assertEqual([r['reads'][0][3] for r in runs],[54,90,66])
        self.assertEqual([r['joint'] for r in compare('blocked',resets=())],[339,384,348])

    def test_reuse_costs_a_trace_slot(self):
        _, tagged, oldest = compare('reuse')
        self.assertEqual([r['peer'] for r in (tagged,oldest)],[182,140])
        self.assertEqual([r['joint'] for r in (tagged,oldest)],[336,351])
        self.assertEqual([r['trace'][2][3] for r in (tagged,oldest)],[70,75])
        self.assertEqual(oldest['reads'][6][0],70)

    def test_lock_then_reselect(self):
        # Response 1 is offered from 2 to 6. Response 0 matures at 5
        # while 2 is already due. Only after the handshake can 0 take priority.
        for mode,second in [('oldest',0),('tagged',2)]:
            cfg = replace(setup(mode,(5,1,1),3,3,ret='0000001'),resets=(3,5,6))
            j = self.run_case(cfg)
            self.assertEqual([p[2:] for p in j['peer'][2:7]],[[1,0]]*4+[[1,1]])
            self.assertEqual(j['peer'][7][2],second)
            self.assertEqual(j['peer_sink'][6],[-1,0,0,3,1])
            self.assertEqual([r[0] for r in j['peer_sink'] if r[2]],[0,1,2])

    def test_ties_and_bypass(self):
        for mode in MODES:
            j = self.run_case(setup(mode,(4,3,2,1),4,4))
            self.assertEqual(lifetimes(j),[(i,i+4,i+4) for i in range(4)])

    def test_legacy_equivalence(self):
        for depth,arb in product((1,3,8),('rr','fixed')):
            base = (arb,17,9,13,2,depth,'0100')
            ref = self.run_case(replace(BASE,peer=base))
            for mode in MODES:
                self.assertEqual(self.run_case(replace(BASE,peer=(*base,mode,(13,)*3))),ref)
        streams = [self.run_case(setup(m,(17,1,2),1)) for m in MODES]
        self.assertEqual(streams[1:],streams[:1]*2)

    def test_wrap_and_progress(self):
        pattern = (256,)+(1,)*31
        for mode in MODES:
            cfg = setup(mode,pattern,8,128,'0'*31+'1','1'+'0'*31)
            j = self.run_case(cfg)
            rows = lifetimes(j)
            self.assertEqual(len(rows),128)
            self.assertEqual(j['peer_sink'][-1],[127,0xa5007f80,1,0,0])
            for i,(g,r,a) in enumerate(rows):
                if i>=8:
                    self.assertGreater(g,rows[i-8][2])
                self.assertLess(a-g,256+8*(64+32))

    def test_mixed_shapes(self):
        rng = Random(158)
        for arb,mode,depth,width in product(('rr','fixed'),MODES,range(1,9),(8,16,32)):
            def mask():
                return ''.join(rng.choices('0001',k=rng.randrange(16)))+'1'

            delays = tuple(rng.choice((1,2,13,53,256)) for _ in range(rng.randint(1,12)))
            peer = (arb,19,3,delays[0],rng.randrange(5),depth,mask(),mode,delays)
            cfg = replace(BASE,peer=peer,service=(mask(),mask()),words=rng.randint(1,2),
                          sink_bits=width,stage=rng.randrange(2),reader_tags=rng.randint(2,4),
                          recovery=rng.choice(('head','eager','cooldown','spare')),
                          resets=tuple(sorted(rng.sample(range(10,390),13))))
            j = self.run_case(cfg)
            self.assertEqual(audit(j,cfg)[-1]['accepted'],32)
            self.assertEqual(len(lifetimes(j)),19)

    def test_reject_swaps(self):
        cfg = setup('tagged',(10,1,1,1))
        j = self.run_case(cfg)
        for key,t,col in [('peer',2,2),('peer_sink',2,0),('peer_sink',10,1),
                          ('peer_sink',3,4),('peer',3,3)]:
            bad = deepcopy(j)
            bad[key][t][col] ^= 1
            with self.assertRaisesRegex(ValueError,f'clock {t} '):
                verify(bad,self.source[2],cfg)

    def test_invalid(self):
        cfg = setup('ordered',(8,1))
        invoke = subprocess.check_output
        for order,delays in [('invalid',(8,)),('tagged',()),('ordered',(9,)),
                             ('oldest',(8,0)),('oldest',(8,257)),('tagged',(8,)*33),
                             ('ordered',(8,True)),('ordered',(8,''))]:
            with self.assertRaises(ValueError):
                validate((*cfg.peer[:7],order,delays))

            def corrupt(args, **kwargs):
                i = args.index('--peer-order')
                args[i+1:i+3] = [order,','.join(map(str,delays))]
                kwargs['stderr'] = subprocess.PIPE
                return invoke(args,**kwargs)

            with patch('verify.split_k.subprocess.check_output',corrupt):
                with self.assertRaises(subprocess.CalledProcessError) as err:
                    self.run_case(cfg)
            self.assertGreater(err.exception.returncode,0)
