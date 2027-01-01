"""Check the allocation calendar, matrix contents, physical transfers and budget."""
import copy
import random
import subprocess
import unittest
from collections import Counter

from pin_reference import calendar
from producer_banks import sequence, capture, metrics
from reader_reference import verify
from test_model import operands


def checked(cfg):
    run = capture(**cfg)
    verify(cfg,run)
    return run


class ProducerBanks(unittest.TestCase):
    def test_all_masks(self):
        counts = Counter()
        for width in (1,2,4):
            for bits in range(1,64):
                a,b = [checked(sequence(n,width,format(bits,'06b'))) for n in (2,3)]
                x,y = metrics(a),metrics(b)
                self.assertEqual((x['capacity'],y['capacity']),(68,80))
                self.assertEqual((y['launch'],y['commit']),(67,82))
                self.assertEqual(x['launch'],max(67,x['release']+1))
                self.assertEqual(x['release'],y['release'])
                self.assertEqual(a['c'],b['c'])
                counts[x['commit']-y['commit']] += 1
        self.assertEqual(counts,{0:108,8:69,16:7,24:5})

    def test_release_and_overlap(self):
        slow,fast = [checked(sequence(n)) for n in (2,3)]
        self.assertEqual(metrics(slow),dict(release=83,launch=84,wait=17,commit=106,
                                           output=40,capacity=68,peak=49))
        self.assertEqual(metrics(fast),dict(release=83,launch=67,wait=0,commit=82,
                                           output=52,capacity=80,peak=54))
        self.assertEqual(slow['trace'][83]['held_bytes'],0)
        self.assertEqual(slow['trace'][83]['reserved_bytes'],0)
        self.assertEqual(slow['trace'][84]['reserved_bytes'],12)
        self.assertEqual(fast['reader']['beats'][-1],[83,0,2,3,True,0,[22]])
        self.assertEqual(fast['trace'][82]['held_bytes'],16)

    def test_boundary(self):
        for n in (2,3):
            for start in (0,25,26,62,63,64,65,66,67,81,82):
                r = checked(sequence(n,1,'1',start))
                self.assertEqual(r['reader']['owner'],int(start>=66)+int(start>=82))
                if start==63:
                    self.assertEqual((metrics(r)['release'],metrics(r)['wait']),(66,0))
                if start==64:
                    self.assertEqual((metrics(r)['wait'],metrics(r)['commit']),(3-n,82))
            late = checked(sequence(n,1,'0'*63+'1',66))
            self.assertEqual(late['trace'][82]['held_bytes'],24)
            self.assertEqual(metrics(late)['wait'],0)

    def test_seeded(self):
        rng = random.Random(297)
        def pair():
            return operands(rng.randint(1,5),rng.randint(1,6),rng.randint(1,5),rng)
        def mask():
            return ''.join(rng.choices('001',k=rng.randrange(8)))+'1'
        for i in range(100):
            cfg = dict(sequence(),size=rng.randint(1,4),width=rng.choice([1,3,7,16]),
                       space=rng.choice([0,12,128]),read=mask(),write=mask(),commit=mask(),
                       update=pair(),replacement=pair(),commit_mode=rng.choice(['observed','immediate']),
                       bus=rng.choice(['parallel','fair','priority']),reader_width=rng.randint(1,4),
                       reader_ready=mask())
            cfg['a'],cfg['b'] = pair()
            if i%2:
                cfg.update(ports='reuse',pack_banks='xor',bank_timing='pipeline',pack_ahead='guarded')
            start = len(calendar(cfg,0)[3])
            swap = calendar(dict(cfg,replacement=cfg['update']),start)[3][-1]['cycle']
            cfg['reader_start'] = max(0,swap+rng.randint(-5,1))
            a,b = [checked(dict(cfg,producer_banks=n)) for n in (2,3)]
            first,last = [4*len(m)*len(m[0]) for m in (a['initial'],a['c'])]
            self.assertEqual(metrics(b)['output']-metrics(a)['output'],min(first,last))
            self.assertEqual(a['c'],b['c'])

    def test_reject(self):
        for update in [dict(producer_banks=1),dict(producer_banks=4),dict(reset=999),
                       dict(reader_start=None),dict(reader_start=83),dict(reader_ready='000'),
                       dict(update=None),dict(replacement=None),dict(producer_banks=None)]:
            with self.assertRaises(subprocess.CalledProcessError) as exc:
                capture(**dict(sequence(),**update),stderr=subprocess.PIPE)
            self.assertEqual(exc.exception.returncode,2)

    def test_malformed_observation(self):
        for n in (2,3):
            cfg = sequence(n)
            run = checked(cfg)
            for path,value in [(('trace',67,'phase'),'idle'),(('trace',68,'held_bytes'),0),
                               (('trace',67,'reserved_bytes'),4),(('footprint','bank_c'),16),
                               (('snapshots',2,2,0,0),0),(('reader','beats',19,6,0),7)]:
                broken = copy.deepcopy(run)
                parent = broken
                for k in path[:-1]:
                    parent = parent[k]
                parent[path[-1]] = value
                with self.assertRaises(AssertionError):
                    verify(cfg,broken)
