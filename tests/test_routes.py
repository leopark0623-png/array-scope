"""Check the join between PE history, word packing and held transfers."""
import unittest

from pin_reference import check
from test_stream_pins import demo
from packed_bytes import case


class RouteTests(unittest.TestCase):
    def capture(self,j):
        r = demo.capture(**j)
        check(j,r)
        return r

    def test_three_words_one_beat(self):
        r = self.capture(case())
        self.assertEqual(r['routes'][7:14],
            [[15,7,1,0,1,8,3]]+[[15,8+k,1,0,2,8,k] for k in range(4)]+
            [[15,12+k,1,0,3,9,k] for k in range(2)])
        self.assertEqual(r['trace'][15]['data'],'ff0a000000faff')
        self.assertEqual(r['trace'][19]['data'],r['trace'][15]['data'])
        self.assertTrue(r['trace'][19]['ready'])
        self.assertEqual(len(r['routes']),36)
        self.assertEqual(r['routes'][20],[30,4,1,1,2,29,0])

    def test_zero_still_completes(self):
        r = self.capture(case('zeros'))
        for _,_,_,_,cell,clock,_ in r['routes']:
            pin = r['pins'][clock][2+cell]
            self.assertEqual(pin[2:6],[0,0,3,2])

    def test_cancel_during_hold(self):
        j = dict(case(reset=999),write='10000')
        full = self.capture(j)
        t = full['routes'][0][0]
        self.assertFalse(full['trace'][t]['ready'])
        for cut in (t,t+1):
            r = self.capture(dict(j,reset=cut))
            self.assertEqual(len(r['routes']),36+7*(cut-t))
            self.assertEqual(r['sink']['discarded'],0)
            self.assertTrue(all((clock<cut if g==0 else clock>cut)
                                for clock,_,g,*_ in r['routes']))

    def test_route_corruption(self):
        j = case('equal')
        r = self.capture(j)
        for k in range(7):
            r['routes'][7][k] ^= 1
            check(j,r,routes=False)
            with self.assertRaisesRegex(AssertionError,'clock 15 byte 7 route'):
                check(j,r)
            r['routes'][7][k] ^= 1

    def test_route_count(self):
        j = case()
        r = self.capture(j)
        tags = r.pop('routes')
        with self.assertRaisesRegex(AssertionError,'clock 10 byte 0 route'):
            check(j,r)
        for changed in (tags[:-1],tags+[None],tags[:3]+tags):
            with self.assertRaisesRegex(AssertionError,'route|extra packed byte'):
                check(j,dict(r,routes=changed))

    def test_non_replacement_schema(self):
        for bus in (None,'parallel','priority'):
            self.assertNotIn('routes',demo.capture(**demo.CASE,bus=bus))
