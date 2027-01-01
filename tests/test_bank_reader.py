"""Check bank lifetime and the exact response at each blocked and accepted edge."""
import copy
import random
import subprocess
import unittest

from reader_reference import verify
from bank_reader import request, capture, job, summarize
from test_model import operands
from pin_reference import calendar


class BankReader(unittest.TestCase):
    def checked(self,cfg):
        r = capture(**cfg)
        verify(cfg,r)
        return r

    def test_every_start(self):
        for cut,last in [(66,82),(67,66)]:
            control = capture(**job(cut))
            for start in range(last+1):
                for width in (1,2,4):
                    r = self.checked(request(cut,start,width))
                    del r['reader']
                    self.assertEqual(r,control)

    def test_last_beat_on_publication(self):
        r = self.checked(request(start=63))
        self.assertEqual(r['reader']['beats'][-1],[66,0,1,3,True,0,[22]])
        self.assertEqual(summarize(r)['held_byte_clocks'],0)

    def test_first_beat_blocked_until_swap(self):
        r = self.checked(request(width=2,ready='0010'))
        self.assertEqual(r['reader']['beats'][2],[66,0,1,0,True,16,[-11,-22]])
        self.assertEqual(summarize(r),dict(first=64,last=70,publication=66,
                         tail=4,held_byte_clocks=64,words=[-11,-22,33,22]))
        # Producer reset does not cancel a consumer already holding the old result.
        r = self.checked(request(66,65,1,'0'*63+'1'))
        self.assertEqual(summarize(r)['last'],319)
        self.assertEqual(summarize(r)['held_byte_clocks'],16*(319-82))

    def test_same_value_new_owner(self):
        cfg = request(67,27,3,'0'*63+'1')
        cfg['update'] = (cfg['a'],cfg['b'])
        r = self.checked(cfg)
        self.assertEqual(r['initial'],r['c'])
        self.assertEqual(r['reader']['beats'][-1],[127,0,1,3,True,0,[22]])

    def test_seeded(self):
        rng = random.Random(296)
        def pair():
            return operands(rng.randint(1,5),rng.randint(1,6),rng.randint(1,5),rng)
        def mask():
            return ''.join(rng.choices('001',k=rng.randrange(8)))+'1'
        for i in range(120):
            cfg = dict(request(),size=rng.randint(1,4),width=rng.choice([1,3,7,16]),
                       space=rng.choice([0,12,128]),read=mask(),write=mask(),commit=mask(),
                       update=pair(),replacement=pair(),commit_mode=rng.choice(['observed','immediate']),
                       bus=rng.choice(['parallel','fair','priority']),reader_width=rng.randint(1,16),
                       reader_ready=mask())
            cfg['a'],cfg['b'] = pair()
            if i%2:
                cfg.update(ports='reuse',pack_banks='xor',bank_timing='pipeline',pack_ahead='guarded')
            start = len(calendar(cfg,0)[3])
            end = calendar(dict(cfg,replacement=cfg['update']),start)[3][-1]['cycle']
            cfg['reset'] = rng.randint(start,end+1)
            cfg['reader_start'] = rng.randint(start-1,min(end,cfg['reset']))
            self.checked(cfg)

    def test_reject(self):
        for changes in [dict(reader_start=-1),dict(reader_start=67),dict(reader_width=0),
                        dict(reader_width=17),dict(reader_ready='00'),dict(reader_ready='1x'),
                        dict(reader_ready='1'*65),dict(reader_start=None),dict(update=None)]:
            with self.assertRaises(subprocess.CalledProcessError) as exc:
                capture(**dict(request(),**changes))
            self.assertEqual(exc.exception.returncode,2)

    def test_trace_limit(self):
        # 1600 words with one grant per 64 clocks exceed the trace budget.
        cfg = dict(request(99000,0,1,'0'*63+'1'),a=[[1]]*40,b=[[2]*40],
                   size=4,width=16,read='1',write='1',commit='1')
        with self.assertRaises(subprocess.CalledProcessError) as exc:
            capture(**cfg,stderr=subprocess.PIPE)
        self.assertEqual(exc.exception.returncode,2)
        self.assertIn('reader trace exceeds 100000 offers',exc.exception.stderr)

    def test_corrupt_trace(self):
        cfg = request(width=2,ready='0010')
        good = self.checked(cfg)
        for k in range(7):
            r = copy.deepcopy(good)
            beat = r['reader']['beats'][3]
            if k==6:
                beat[k][0] += 1
            else:
                beat[k] += 1
            with self.assertRaisesRegex(AssertionError,'clock 67 expected'):
                verify(cfg,r)
        good['reader']['beats'].append([])
        with self.assertRaisesRegex(AssertionError,'extra reader'):
            verify(cfg,good)
