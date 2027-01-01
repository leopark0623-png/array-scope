"""Two reads per clock, bounded working set, cancellation and held inputs."""
import random
import subprocess
import unittest

from pin_reference import check
from test_model import operands
from test_stream_pins import demo
from packed_bytes import case

MODES = ('reread','reuse')


class PortTests(unittest.TestCase):
    def run_job(self,j):
        r = demo.capture(**j)
        check(j,r)
        for t,g,tile,off,before,a,b in r['collections']:
            live = before+int(a>=0)+int(b>=0)
            self.assertLessEqual(live,min(j['size']**2,(j['width']+6)//4))
            self.assertIn(r['trace'][t]['phase'],('gather','store'))
        return r

    def test_missed_window(self):
        for bus in ('parallel','priority'):
            j = dict(case(bus=bus),write='0000111',commit='1')
            a,b = [self.run_job(dict(j,ports=m)) for m in MODES]
            self.assertEqual([len(a['trace']),len(b['trace'])],[42,35])
            self.assertEqual(a['collections'][1:3],[[12,1,0,7,0,1,2],[13,1,0,7,2,3,-1]])
            self.assertEqual(b['collections'][1:3],[[12,1,0,7,1,2,3],[13,1,0,14,1,-1,-1]])
            self.assertEqual([t for t,*_ in a['offers'] if a['trace'][t]['ready']][:3],[11,13,18])
            self.assertEqual([t for t,*_ in b['offers'] if b['trace'][t]['ready']][:3],[11,12,13])

    def test_all_cuts(self):
        for width in (7,16):
            for mode in MODES:
                j = dict(case(width=width,reset=999),ports=mode,write='0000111',
                         replacement=([[-128]],[[127]]))
                end = len(self.run_job(j)['trace'])
                for cut in range(end+1):
                    with self.subTest(width=width,ports=mode,cut=cut):
                        r = self.run_job(dict(j,reset=cut))
                        self.assertFalse(any(v[0]==cut for v in r['collections']))
                        if cut<end:
                            self.assertEqual(r['c'],[[-16256]])
                            self.assertEqual(r['collections'][-1][1:],[1,0,0,0,0,-1])
                        else:
                            self.assertEqual(r['sink']['visible'],0)

    def test_large_gather_interrupted(self):
        a,b = [[1]]*16,[list(range(16))]
        for mode in MODES:
            j = dict(case(width=65536,reset=999),size=16,a=a,b=b,ports=mode,
                     replacement=([[2]],[[3]]))
            full = self.run_job(j)
            self.assertEqual(len(full['collections']),128)
            self.assertEqual(full['collections'][-1][4:],[254,254,255])
            for index in (0,1,63,127):
                r = self.run_job(dict(j,reset=full['collections'][index][0]))
                self.assertEqual(r['collections'][:-1],full['collections'][:index])
                self.assertEqual(len(r['routes']),4)
                self.assertEqual(r['sink']['discarded'],0)
                self.assertEqual(r['c'],[[6]])

    def test_no_rereads_under_backpressure(self):
        for width in (1,2,3,4,5,6,7,8,9,16,64):
            for mode in MODES:
                j = dict(case(width=width),write='0000001',ports=mode)
                r = self.run_job(j)
                reads = [(tile,z) for t,g,tile,x,n,a,b in r['collections'] for z in (a,b) if z>=0]
                if mode=='reuse':
                    self.assertEqual(len(reads),9)
                    self.assertEqual(len(set(reads)),9)
                self.assertFalse({t for t,*_ in r['collections']} &
                                 {t for t,g,first,*_ in r['offers'] if t>first})

    def test_bad_samples(self):
        j = dict(case(width=7),ports='reread')
        r = self.run_job(j)
        rows = r.pop('collections')
        with self.assertRaisesRegex(AssertionError,'collection schema'):
            check(j,r)
        for seq in (rows[:-1],rows+[None],rows[1:]):
            with self.assertRaisesRegex(AssertionError,'collection'):
                check(j,dict(r,collections=seq))
        for k in range(7):
            rows[1][k] ^= 1
            with self.assertRaisesRegex(AssertionError,'collection expected'):
                check(j,dict(r,collections=rows))
            rows[1][k] ^= 1

    def test_invalid(self):
        for j in (dict(case(),ports='three'),dict(case(),ports='reuse',replacement=None),
                  dict(case(),ports='reread',bus=None)):
            with self.assertRaises(subprocess.CalledProcessError):
                demo.capture(**j)

    def test_prefetch_during_collection(self):
        rng = random.Random(285)
        seen = set()
        def pair():
            return operands(rng.randint(1,8),rng.randint(1,9),rng.randint(1,8),rng)
        def mask():
            return ''.join(rng.choices('001',k=rng.randrange(7)))+'1'
        for _ in range(160):
            a,b = pair()
            j = dict(case(),a=a,b=b,replacement=pair(),size=rng.randint(2,5),
                     width=rng.choice([3,6,7,9,10,11,12,15,17,31,64]),read=mask(),
                     write=mask(),commit=mask(),order=rng.choice(['row','col','snake']),
                     space=128,bus=rng.choice(['parallel','priority']))
            for mode in MODES:
                r = self.run_job(dict(j,ports=mode))
                for e in r['trace']:
                    if e['phase']=='gather' and 'input' in e:
                        seen.add((j['bus'],e['input']['ready']))
        self.assertEqual(seen,{(bus,ready) for bus in ('parallel','priority') for ready in (True,False)})
