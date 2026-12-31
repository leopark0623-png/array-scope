"""Check both channel offers, pre-publication sink state and mesh registers."""
import random
import subprocess
import unittest

from test_stream import oracle
from test_model import operands
from test_stream_pins import check_pins, demo


def verify(cfg, bus, got, mode='carry'):
    c, origins, events, stats = oracle(**cfg, dual=True, priority=bus=='priority')
    pending = generation = discarded = 0
    if len(events)!=len(got['trace']):
        raise AssertionError("bus sample count")
    for e, actual in zip(events, got['trace']):
        if e['phase']=='reset':
            discarded += pending
            pending = 0
        elif e['phase']=='store' and e['ready']:
            pending += len(bytes.fromhex(e['data']))
        expected = dict(e, generation=generation, pending=pending, visible=-1)
        for key in sorted(actual.keys() | expected.keys()):
            if key not in actual or key not in expected or actual[key]!=expected[key]:
                raise AssertionError(f"clock {e['cycle']} {key} expected {expected.get(key)} got {actual.get(key)}")
        generation += int(e['phase']=='reset')
    size = 4*len(c)*len(c[0])
    sink = dict(boundary=len(events), visible=generation, pending=0, discarded=discarded, bytes=size)
    if pending!=size or stats['write_bytes']!=size+discarded or got['sink']!=sink:
        raise AssertionError(f"publication expected {sink} got {got['sink']}")
    if got['c']!=c or got['origins']!=origins or got['stats']!=stats:
        raise AssertionError(f"job mismatch, expected {stats} got {got['stats']}")
    check_pins(cfg, mode, got['pins'], origins, events)


class PinBusTests(unittest.TestCase):
    def run_case(self, cfg, bus, mode='carry'):
        result = demo.capture(**cfg, bus=bus, mode=mode)
        verify(cfg, bus, result, mode)
        return result

    def test_every_boundary(self):
        for width in (1,2,3):
            for bus in ('parallel','priority'):
                cfg = dict(demo.CASE, width=width)
                base = self.run_case(cfg,bus)
                for clock in range(len(base['trace'])+1):
                    with self.subTest(width=width,bus=bus,reset=clock):
                        self.run_case(dict(cfg, reset=clock),bus)

    def test_random(self):
        rng = random.Random(280)
        def mask():
            return ''.join(rng.choices('01',k=rng.randrange(8)))+'1'
        for i in range(96):
            a,b = operands(rng.randint(1,6),rng.randint(1,8),rng.randint(1,6),rng)
            cfg = dict(a=a,b=b,size=rng.randint(1,4),order=rng.choice(['row','col','snake']),
                       cache=rng.randint(2,5),width=rng.choice([1,2,3,5,64]),
                       space=rng.choice([0,1,4,12,64]),holds=rng.randrange(2),
                       read=mask(),write=mask(),reset=rng.randrange(-1,150))
            with self.subTest(i=i):
                self.run_case(cfg,rng.choice(['parallel','priority']),rng.choice(['carry','clear']))

    def test_two_held_offers(self):
        cfg = dict(demo.CASE,reset=51)
        job = self.run_case(cfg,'parallel')
        e = job['trace'][50]
        self.assertEqual((e['ready'],e['input']['ready'],e['pending']),(False,False,2))
        self.assertEqual(job['sink'],dict(boundary=179,discarded=2,visible=1,bytes=36,pending=0))
        for t,key,value in [(50,'input',None),(51,'pending',2),(51,'visible',0),(52,'generation',0)]:
            old = job['trace'][t][key]
            job['trace'][t][key] = value
            with self.assertRaisesRegex(AssertionError,f'clock {t} {key}'):
                verify(cfg,'parallel',job)
            job['trace'][t][key] = old
        job['sink']['discarded'] = 0
        with self.assertRaisesRegex(AssertionError,'publication'):
            verify(cfg,'parallel',job)

    def test_comparison(self):
        from pin_bus import study
        for width, expected in enumerate([
                [(233,3,14),(239,0,18)], [(125,1,2),(125,0,4)], [(98,1,2),(104,0,2)]],1):
            for bus, want in zip(('parallel','priority'),expected):
                clocks, both, cuts = study(bus,width)
                self.assertEqual((clocks,both,len(cuts)),want)
        retry = self.run_case(dict(demo.CASE,reset=51),'priority')
        self.assertEqual(retry['sink']['boundary'],182)

    def test_invalid(self):
        for args in [['--pin-bus','invalid'],['--pin-bus','priority','--pin-bus','parallel'],
                     ['--pin-bus','parallel','--retry-ports','2']]:
            r = subprocess.run([demo.EXE,'--stream-pins','carry','--resume','1','--trace','1',*args],
                               input='1 1 1 1 1',text=True,capture_output=True,timeout=5)
            self.assertNotEqual(r.returncode,0)
            self.assertFalse(r.stdout)
