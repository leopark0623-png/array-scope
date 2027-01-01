"""Challenge lookahead at grant, packing, return and cancellation boundaries."""
import random
import subprocess
import unittest

from pin_reference import check
from test_model import operands
from test_stream_pins import demo
from output_banks import LAYOUTS
from pack_ahead import wide, shared
from ahead_sweep import pair, events


class Ahead(unittest.TestCase):
    def run_job(self,j):
        r = demo.capture(**j)
        check(j,r)
        for t,g,i,held,cursor,words,pending,done in r['pack_state']:
            self.assertLessEqual(held,j['width'])
            self.assertLessEqual(pending,2)
            self.assertLessEqual(words+pending,min(j['size']**2,(j['width']+6)//4))
            if done:
                self.assertEqual(pending,0)
            if held:
                self.assertEqual(r['trace'][t]['offset']+held,cursor)
        return r

    def test_arbitration(self):
        for bus,end,read in [('parallel',73,55),('priority',77,62)]:
            a,b = pair(shared,bus=bus)
            self.assertEqual(events(a)[0],73)
            self.assertEqual(events(b)[0],end)
            self.assertEqual(events(a)[2][:2],[54,56])
            self.assertEqual(events(b)[2][:2],[54,55])
            self.assertEqual(events(a)[1][-1],55)
            self.assertEqual(events(b)[1][-1],read)
            self.assertEqual(events(b)[3],[55] if bus=='priority' else [])

    def test_stalled_window(self):
        a,b = pair(wide)
        self.assertEqual([len(x['trace']) for x in (a,b)],[26,20])
        self.assertEqual(b['pack_state'][6:9],[[16,0,0,24,24,4,2,0],
                                             [17,0,0,0,24,6,0,1],
                                             [18,0,0,0,48,0,0,0]])
        self.assertEqual(len({b['trace'][t]['data'] for t in range(13,18)}),1)
        self.assertEqual([x[0] for x in b['routes'] if x[1]==24],[18])
        a,b = pair(wide,cut=17)
        for key,want in [('bank_reads',[6,12]),('bank_returns',[6,10])]:
            self.assertEqual([sum(v[0]<17 for v in x[key]) for x in (a,b)],want)
        self.assertEqual(b['sink']['discarded'],0)
        self.assertEqual(b['c'],[[-16256]])

    def test_all_cuts(self):
        for j in [shared(ahead=1),wide(ahead=1),
                  dict(wide('000000001',1),width=7,ports='reread',pack_banks='xor'),
                  dict(wide('000000001',1),width=7,pack_banks='linear')]:
            base = self.run_job(j)
            n = len(base['trace'])
            for cut in range(n+1):
                with self.subTest(width=j['width'],layout=j['pack_banks'],cut=cut):
                    r = self.run_job(dict(j,reset=cut))
                    for key in ('pack_state','bank_reads','bank_returns','collections','routes','offers'):
                        self.assertEqual([x for x in r[key] if x[0]<=cut],
                                         [x for x in base[key] if x[0]<cut])
                    if cut<n:
                        self.assertEqual(r['c'],[[-16256]])
                        self.assertTrue(all(x[1]==1 for x in r['pack_state'] if x[0]>cut))
                    else:
                        self.assertEqual(r,dict(base,reset_at=cut))

    def test_capacity_and_retention(self):
        a,b = [[1]]*16,[list(range(16))]
        r = self.run_job(dict(wide(ahead=1),a=a,b=b,width=65536,size=16))
        self.assertEqual(len(r['bank_returns']),256)
        self.assertEqual(len(r['collections']),129)
        r = self.run_job(dict(wide('0000001',1),width=1))
        self.assertEqual(len(r['bank_reads']),12)
        self.assertEqual(len(r['routes']),48)
        self.assertTrue(any(held and done for t,g,i,held,x,w,p,done in r['pack_state']))

    def test_random_tiles(self):
        rng = random.Random(288)
        def data():
            return operands(rng.randint(1,8),rng.randint(1,7),rng.randint(1,9),rng)
        def bits():
            return ''.join(rng.choices('001',k=rng.randrange(8)))+'1'
        seen = set()
        for _ in range(160):
            a,b = data()
            j = dict(wide(ahead=1),a=a,b=b,replacement=data(),size=rng.randint(1,6),
                     width=rng.choice([1,2,3,5,7,9,11,15,17,21,24,64]),read=bits(),
                     write=bits(),commit=bits(),mode=rng.choice(['clear','carry']),
                     reset=rng.choice([0,9999,rng.randrange(90)]),space=rng.choice([4,16,128]),
                     bus=rng.choice(['parallel','priority']),order=rng.choice(['row','col','snake']))
            for p in ('reuse','reread'):
                for layout in LAYOUTS[1:]:
                    r = self.run_job(dict(j,ports=p,pack_banks=layout))
                    for t,g,i,held,x,w,count,done in r['pack_state']:
                        if held and count and 'input' in r['trace'][t]:
                            seen.add((j['bus'],r['trace'][t]['input']['ready']))
        self.assertEqual(seen,{(b,x) for b in ('parallel','priority') for x in (True,False)})

    def test_bad_state(self):
        j = wide(ahead=1)
        r = self.run_job(j)
        rows = r.pop('pack_state')
        with self.assertRaisesRegex(AssertionError,'pack state schema'):
            check(j,r)
        for seq in (rows[1:],rows[:-1],rows+[rows[-1]]):
            with self.assertRaisesRegex(AssertionError,'pack state'):
                check(j,dict(r,pack_state=seq))
        for k in range(8):
            rows[6][k] ^= 1
            with self.assertRaisesRegex(AssertionError,'clock 16 pack state'):
                check(j,dict(r,pack_state=rows))
            rows[6][k] ^= 1

    def test_invalid(self):
        for kw in (dict(pack_ahead=2),dict(bank_timing=None),dict(bank_timing='serial'),
                   dict(pack_banks=None),dict(ports=None)):
            with self.assertRaises(subprocess.CalledProcessError):
                demo.capture(**dict(wide(ahead=1),**kw))
