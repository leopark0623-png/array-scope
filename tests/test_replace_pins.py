"""Replacement may change every dimension or miss the commit deadline."""
import random
import subprocess
import unittest

from pin_reference import check
from test_model import operands
from test_stream_pins import demo
from replace_pins import job


class ReplaceTests(unittest.TestCase):
    def run_job(self,j):
        got = demo.capture(**j)
        check(j,got)
        return got

    def test_every_cut(self):
        for bus in ('parallel','priority'):
            for cut in range(129):
                with self.subTest(bus=bus,cut=cut):
                    got = self.run_job(job(bus,cut))
                    self.assertEqual(got['sink']['visible'],int(cut<=127))
                    if 125<=cut<=127:
                        self.assertEqual(got['sink']['discarded'],36)

    def test_shapes(self):
        rng = random.Random(281)
        def pair():
            return operands(rng.randint(1,7),rng.randint(1,9),rng.randint(1,7),rng)
        def bits():
            return ''.join(rng.choices('01',k=rng.randrange(7)))+'1'
        for i in range(96):
            a,b = pair()
            with self.subTest(i=i):
                self.run_job(dict(a=a,b=b,replacement=pair(),mode=rng.choice(['clear','carry']),
                    bus=rng.choice(['priority','parallel']),size=rng.randint(1,4),
                    cache=rng.randint(2,5),order=rng.choice(['row','col','snake']),
                    width=rng.choice([1,2,3,7,64]),space=rng.choice([0,3,8,64]),
                    read=bits(),write=bits(),commit=bits(),reset=rng.randint(0,80),holds=i%2))

    def test_limits(self):
        self.run_job(job(first=0))
        for x in (-128,127):
            j = dict(job(reset=0),replacement=([[-128]*128],[[x]]*128),commit='0'*63+'1')
            self.assertEqual(self.run_job(j)['c'],[[-128*x*128]])

    def test_equal_value_sources(self):
        j = job(reset=51,first=0)
        got = self.run_job(j)
        self.assertEqual(got['stores'][:3],[[49,0,4],[49,1,0],[100,0,4]])
        tags = got['store_sources']
        self.assertEqual(tags[2],[1,100,0,0])
        for field in range(4):
            tags[2][field] ^= 1
            check(j,got,sources=False)
            with self.assertRaisesRegex(AssertionError,'clock 100 address 0 source'):
                check(j,got)
            tags[2][field] ^= 1
        tags[2] = tags[0]
        with self.assertRaisesRegex(AssertionError,'clock 100 address 0 source'):
            check(j,got)

    def test_source_length(self):
        j = job(reset=127)
        got = self.run_job(j)
        for tags in (None,got['store_sources'][:-1],got['store_sources']+[[0]*4]):
            if tags is None:
                del got['store_sources']
            else:
                got['store_sources'] = tags
            with self.assertRaisesRegex(AssertionError,'source count'):
                check(j,got)

    def test_invalid(self):
        for j in (dict(job(),bus=None),dict(job(),commit='000'),dict(job(),reset=-1)):
            with self.assertRaises(subprocess.CalledProcessError):
                demo.capture(**j)
        p = subprocess.run([demo.EXE,'--resume','1','--trace','1','--stream-pins','clear',
                            '--pin-bus','parallel','--reset-at','1','--replace','1'],
                           input='1 1 1 2 3',capture_output=True,text=True,timeout=5)
        self.assertNotEqual(p.returncode,0)
        self.assertFalse(p.stdout)

    def test_address_and_lane(self):
        j = job()
        got = self.run_job(j)
        for field in range(3):
            got['stores'][2][field] ^= 1
            with self.assertRaisesRegex(AssertionError,'clock .* address 0 expected 132'):
                check(j,got)
            got['stores'][2][field] ^= 1
        got['stores'].pop()
        with self.assertRaisesRegex(AssertionError,'store count'):
            check(j,got)
