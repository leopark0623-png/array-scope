"""Cross-check the loss monitor against the independent event calendar."""
import copy
import random
import unittest
from itertools import product

from pin_reference import calendar
from test_model import operands
from test_output_port import check_port
from store_bound import audit, deadline, spacing, trial, witness


class Bound(unittest.TestCase):
    def test_tight(self):
        for gap in range(1,33):
            cfg = witness(gap)
            run = check_port(cfg)
            t = cfg['reader_start']
            stores,history = audit(cfg,run)
            self.assertIn((t+1,t+3*gap,2),stores)
            self.assertEqual([history[t+i*gap][1] for i in range(4)],['C','R','IR','C'])
            self.assertEqual([history[t+i*gap][2] for i in range(4)],['','R','I',''])
            self.assertEqual(max(b-a for a,b,_ in stores),3*gap-1)

    def test_mask_cap(self):
        cfg = witness(64)
        r = check_port(cfg)
        stores,history = audit(cfg,r)
        self.assertEqual(cfg['reader_start'],2112)
        self.assertIn((2113,2240,1),stores)
        self.assertEqual(history[2176],('IRC','IR','IR'))
        self.assertEqual(deadline(cfg['read'],cfg['reader_ready'],cfg['write']),127)
        self.assertEqual(deadline('1','1','10010'),3)
        self.assertEqual(deadline('010','10001','1'),2)
        self.assertEqual(spacing('001100'),5)

    def test_original_witness(self):
        cfg = dict(trial('fair',3,387,'110'),read='101',write='1',width=1,space=128,
                   a=[[1]]*8,b=[[1]*8],update=([[1]*10]*4,[[2]*4]*10))
        stores,_ = audit(cfg,check_port(cfg))
        self.assertIn((388,390,2),stores)

    def test_all_short_masks(self):
        masks = [format(i,'03b') for i in range(1,8)]
        peaks = set()
        drain = False
        for read,reader,write in product(masks,repeat=3):
            cfg = dict(trial('fair',3,0,reader),read=read,write=write,width=1,
                       a=[[1]*2]*3,b=[[1]*4]*2,update=([[2]*4]*2,[[1]*4]*4))
            first = len(calendar(cfg,0)[3])
            middle = calendar(dict(cfg,replacement=cfg['update']),first)
            cfg['reader_start'] = next(e['cycle'] for e in middle[3] if e['panel']=='C')
            r = check_port(cfg)
            stores,_ = audit(cfg,r)
            peaks.update(lost for _,_,lost in stores)
            drain |= any(e['phase']=='drain' for e in r['trace'])
        self.assertTrue(drain)
        self.assertEqual(peaks,{0,1,2})

    def test_seeded(self):
        rng = random.Random(299)
        def pair():
            return operands(rng.randint(1,5),rng.randint(1,7),rng.randint(1,5),rng)
        def mask():
            return ''.join(rng.choices('001',k=rng.randrange(8)))+'1'
        for i in range(100):
            cfg = dict(trial('fair',rng.choice([2,3]),0,mask(),rng.choice([1,2,4])),
                       width=rng.choice([1,3,7,16]),size=rng.randint(1,4),space=rng.choice([0,8,128]),
                       read=mask(),write=mask(),commit=mask(),update=pair(),replacement=pair())
            cfg['a'],cfg['b'] = pair()
            if i%2:
                cfg.update(ports='reuse',pack_banks='xor',bank_timing='pipeline',pack_ahead='guarded')
            start = len(calendar(cfg,0)[3])
            end = calendar(dict(cfg,replacement=cfg['update']),start)[3][-1]['cycle']
            cfg['reader_start'] = rng.randint(0,end+1)
            audit(cfg,check_port(cfg))

    def test_invalid(self):
        for mask in ('','000','1x'):
            with self.assertRaises(ValueError):
                spacing(mask)
        for g in (0,33):
            with self.assertRaises(ValueError):
                witness(g)
        cfg = witness(4)
        for delta in [dict(bus='parallel'),dict(output_port='write'),dict(reset=2)]:
            with self.assertRaises(ValueError):
                audit(dict(cfg,**delta),{})

    def test_corrupt(self):
        cfg = witness(4)
        run = check_port(cfg)
        t = cfg['reader_start']
        for path,value in [(('trace',t+2,'data'),'ff'),(('trace',t+2,'input','offset'),99),
                           (('reader','beats',1,6,0),-7),(('trace',t+4,'ready'),True),
                           (('trace',t+12,'ready'),False),(('reader','beats',2,0),0)]:
            bad = copy.deepcopy(run)
            node = bad
            for k in path[:-1]:
                node = node[k]
            node[path[-1]] = value
            with self.assertRaises(AssertionError):
                audit(cfg,bad)
