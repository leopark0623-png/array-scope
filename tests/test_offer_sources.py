"""C ownership from the first issue through authorization or cancellation."""
import unittest

from pin_reference import check
from test_stream_pins import demo
from replace_pins import job


class OfferTests(unittest.TestCase):
    def run_job(self,j):
        got = demo.capture(**j)
        check(j,got)
        return got

    def test_reset_wins_over_ready(self):
        for bus in ('parallel','priority'):
            for cut,accepted in ((48,0),(49,0),(50,2)):
                got = self.run_job(job(bus,cut,0))
                self.assertEqual(got['sink']['discarded'],accepted)
                self.assertFalse(any(a[0]==cut for a in got['offers']))
                if cut==49:
                    self.assertEqual(got['offers'][:3],
                                     [[48,0,48,0,0],[96,1,96,0,0],[97,1,96,0,0]])
                    self.assertEqual(got['store_sources'][0],[1,97,0,0])

    def test_corrupt_held_or_accepted(self):
        j = job(reset=49,first=0)
        got = self.run_job(j)
        for index in (0,1,2):
            tag = got['offers'][index]
            for field in range(5):
                t = tag[0]
                tag[field] ^= 1
                check(j,got,offers=False)
                with self.assertRaisesRegex(AssertionError,f'clock {t} offer'):
                    check(j,got)
                tag[field] ^= 1

    def test_drop_append_reorder(self):
        j = job(reset=49)
        got = self.run_job(j)
        tags = got.pop('offers')
        with self.assertRaisesRegex(AssertionError,'clock 48 offer'):
            check(j,got)
        for seq in (tags[1:],tags[:-1],tags+[None],[tags[1],tags[0]]+tags[2:]):
            with self.assertRaisesRegex(AssertionError,'offer'):
                check(j,dict(got,offers=seq))

    def test_tail_cancel(self):
        for bus in ('parallel','priority'):
            j = dict(job(bus,64,0),width=7,read='101',write='00001',commit='001')
            got = self.run_job(j)
            held = [s for s in got['offers'] if 60<=s[0]<=64]
            self.assertEqual(held,[[t,0,60,3,7] for t in range(60,64)])
            self.assertEqual(len(got['trace'][60]['data']),2)
            self.assertEqual(got['sink']['discarded'],35)

    def test_consecutive_and_changes(self):
        for mode in ('clear','carry'):
            j = dict(job(reset=49),write='1',mode=mode,replacement=([[127]],[[-128]]))
            got = self.run_job(j)
            self.assertTrue(all(now==first for now,_,first,_,_ in got['offers']))
            self.assertEqual(got['c'],[[-16256]])
            self.assertEqual([s[3:] for s in got['offers'] if s[1]],[[0,0],[0,2]])

    def test_old_format(self):
        for bus in (None,'parallel','priority'):
            self.assertNotIn('offers',demo.capture(**demo.CASE,bus=bus))
