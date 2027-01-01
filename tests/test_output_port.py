"""Check output service decisions and the resulting producer feedback."""
from collections import Counter
import copy
import random
import subprocess
import unittest

from pin_reference import calendar
from test_model import operands
from output_port import trial, timing, capture
from test_producer_banks import checked
from reader_reference import verify


def check_port(cfg):
    r = checked(cfg)
    writes = {t for t,_,_ in r['stores']}
    conflicts = dict(r['reader']['conflicts'])
    beats = r['reader']['beats']
    denied = False
    for t,_,_,_,grant,_,_ in beats:
        eligible = cfg['reader_ready'][t%len(cfg['reader_ready'])]=='1'
        if bool(grant)!=(eligible and t not in writes):
            raise AssertionError(f'grant at {t}')
        if eligible:
            if denied and not grant and cfg['output_port']=='fair':
                raise AssertionError(f'second eligible loss at {t}')
            denied = not grant
            if denied and not conflicts.get(t):
                raise AssertionError(f'missing collision at {t}')
    return r


class SharedPort(unittest.TestCase):
    def test_seeded(self):
        rng = random.Random(298)
        def pair():
            return operands(rng.randint(1,5),rng.randint(1,6),rng.randint(1,5),rng)
        def mask():
            return ''.join(rng.choices('001',k=rng.randrange(8)))+'1'
        for i in range(180):
            cfg = dict(trial('fair'),size=rng.randint(1,4),width=rng.choice([1,3,7,16]),
                       space=rng.choice([0,12,128]),read=mask(),write=mask(),commit=mask(),
                       update=pair(),replacement=pair(),commit_mode=rng.choice(['observed','immediate']),
                       bus=rng.choice(['parallel','fair','priority']),reader_width=rng.randint(1,4),
                       reader_ready=mask())
            cfg['a'],cfg['b'] = pair()
            if i%2:
                cfg.update(ports='reuse',pack_banks='xor',bank_timing='pipeline',pack_ahead='guarded')
            start = len(calendar(cfg,0)[3])
            swap = calendar(dict(cfg,replacement=cfg['update']),start)[3][-1]['cycle']
            cfg['reader_start'] = rng.randint(start-1,swap+1)
            cfg['producer_banks'] = rng.choice([2,3])
            a,b = [check_port(dict(cfg,output_port=p)) for p in ('write','fair')]
            self.assertEqual(a['c'],b['c'])
            self.assertEqual(a['reader']['owner'],b['reader']['owner'])

    def test_late_reader(self):
        # With a late request and a third bank, contested writes can
        # postpone the reader beyond the last producer clock.
        delay = Counter()
        for width in (1,2,4):
            for bits in range(1,64):
                mask = format(bits,'06b')
                a = checked(trial(None,3,64,mask,width))
                b = check_port(trial('write',3,64,mask,width))
                delay[timing(b)[0]-timing(a)[0]] += 1
                self.assertEqual(a['stores'],b['stores'])
        self.assertEqual(delay,{0:170,1:2,2:2,4:1,5:2,6:12})
        r = check_port(trial('write',3,64,'000010'))
        self.assertEqual(timing(r),[88,66,67,82,88])
        self.assertEqual(r['reader']['conflicts'],[[76,1]])
        self.assertEqual(r['reader']['beats'][-1],[88,0,2,3,True,0,[22]])

    def test_producer_feedback(self):
        for n,expected in [(2,{-8:2,0:250}),(3,{8:5,0:247})]:
            counts = Counter()
            for start in (39,48,55,64):
                for bits in range(1,64):
                    mask = format(bits,'06b')
                    a,b = [check_port(trial(p,n,start,mask)) for p in ('write','fair')]
                    counts[timing(b)[-1]-timing(a)[-1]] += 1
                    self.assertEqual(a['c'],b['c'])
            self.assertEqual(counts,expected)

    def test_opposite_effects(self):
        cases = [
            ((2,55,'010001'), [71,66,72,90,90], [67,66,68,82,82],55,59),
            ((3,64,'000110'), [81,66,67,82,82], [76,66,67,90,90],75,76)]
        for args,x,y,first,last in cases:
            a,b = [check_port(trial(p,*args)) for p in ('write','fair')]
            self.assertEqual((timing(a),timing(b)),(x,y))
            self.assertEqual(b['reader']['conflicts'],[[first,1],[last,0]])
            offers = [v for t,_,_,_,_,_,v in b['reader']['beats'] if first<=t<=last]
            self.assertEqual(offers,[offers[0]]*(last-first+1))
            self.assertEqual(b['trace'][last]['panel'],'C')
            self.assertFalse(b['trace'][last]['ready'])

    def test_boundaries(self):
        for start in (0,26,66,82):
            for port in ('write','fair'):
                r = check_port(trial(port,3,start,'0'*63+'1'))
                self.assertEqual(r['reader']['owner'],int(start>=66)+int(start>=82))
        for change in [dict(output_port='random'),dict(output_port=''),dict(reset=0),
                       dict(producer_banks=None,reset=67),dict(reader_ready='0')]:
            with self.assertRaises(subprocess.CalledProcessError) as err:
                capture(**dict(trial('write'),**change),stderr=subprocess.PIPE)
            self.assertEqual(err.exception.returncode,2)

    def test_saturation(self):
        # Hold both clients eligible for the entire 64-byte second write.
        cfg = dict(trial('write',2,0,'1'),width=1,size=4,read='1',write='1',
                   a=[[1]]*8,b=[[1]*8],update=([[1]]*4,[[2]*4]))
        cfg['reader_start'] = next(e['cycle'] for e in checked(cfg)['trace']
                                   if e['generation']==1 and e['panel']=='C')
        a,b = [check_port(dict(cfg,output_port=p)) for p in ('write','fair')]
        self.assertEqual([win for _,win in a['reader']['conflicts']],[1]*64)
        self.assertEqual([win for _,win in b['reader']['conflicts']],[1,0]*63+[1])
        self.assertTrue(b['reader']['beats'][-1][4])

    def test_corruption(self):
        cfg = trial('fair',2,55,'010001')
        a = check_port(cfg)
        for path,value in [(('conflicts',0,0),56),(('conflicts',1,1),1),
                           (('mask',),'1'),(('port',),'write'),(('beats',0,4),1),
                           (('beats',1,6,0),42),(('beats',4,4),0)]:
            bad = copy.deepcopy(a)
            parent = bad['reader']
            for k in path[:-1]:
                parent = parent[k]
            parent[path[-1]] = value
            with self.assertRaises(AssertionError):
                verify(cfg,bad)
