"""Constrain sink admission, service phase and end-of-run recovery."""
from dataclasses import replace
from itertools import product
import subprocess
import unittest

from examples.capacity import WATCH, example, ledger, parse
from examples.read_delay import capture
from verify.return_credits import check_returns


def case(width=1):
    return replace(example(6),sharing='lend',first=8,second=9,depth=3,
                   feedback=1,sink=(2,width,'00000001'))


def checked(c):
    events,_ = capture(c,False,None)
    counts,_,_ = ledger(c,events)
    stats = check_returns(c,events)
    return events,counts['tail'],stats


class SinkTests(unittest.TestCase):
    def test_full_refill_and_two_resets(self):
        for w in (1,2):
            events,tail,stats = checked(case(w))
            end = events.index('tick 7')
            self.assertEqual(events[end-1],f'balance 1 {w-1} {3-w} {w}')
            self.assertEqual(events[events.index('reset 8')-1],f'balance 1 {w-1} {3-w} 0')
            self.assertEqual(events[events.index('reset 9')-1],f'balance 1 {w-1} {3-w} 0')
            self.assertEqual(stats['refill'],8//w)
            self.assertEqual(stats['max_age'],16//w)
            self.assertEqual(events[-1],['','end 66 -27880','end 35 -27880'][w])
            self.assertEqual(tail,14 if w==1 else 5)
            self.assertEqual(stats['arrivals'],10)

    def test_only_unpaid_replies_must_stop(self):
        for cap in (False,True):
            c = replace(case(),sharing='lend_buf',combined=cap,mask='10',stalls=3,
                        sink=(1,1,'0'*11+'1'))
            events,_,_ = checked(c)
            i = events.index('tick 6')
            self.assertTrue(any(x.startswith('take ') for x in events[i-5:i]))
            self.assertEqual(events[i-1],'balance 2 0 1 0')
            self.assertEqual(events[events.index('tick 7')-1],'balance 2 0 1 0')
            self.assertEqual(ledger(c,events)[0]['retained'],2 if cap else 0)
            i = events.index('tick 11')
            self.assertTrue(any(x.startswith('old ') for x in events[i-3:i]))
            self.assertEqual(events[events.index('tick 12')-1].split()[-1],'0')

    def test_long_silence(self):
        for width,age,idle in [(1,255,640),(4,63,192)]:
            c = replace(case(),depth=4,sink=(4,width,'0'*63+'1'))
            events,tail,stats = checked(c)
            self.assertEqual(stats['max_age'],age)
            self.assertEqual(stats['peak'],4)
            self.assertEqual(int(events[-1].split()[1])+tail,idle)
            self.assertEqual(events[-1].split()[2],'-27880')

    def test_early_return_wrong_width_overflow_and_tail_loss(self):
        c = case()
        events,_,_ = checked(c)
        for t,line in [(6,'balance 1 1 1 1'),(7,'balance 1 1 1 2')]:
            i = events.index(f'tick {t}')-1
            with self.assertRaisesRegex(ValueError,'credit timing'):
                check_returns(c,events[:i]+[line]+events[i+1:])
        with self.assertRaisesRegex(ValueError,'storage overflow'):
            check_returns(replace(c,sink=(1,1,c.sink[2])),events)
        with self.assertRaisesRegex(ValueError,'outstanding debt'):
            check_returns(c,events[:-3]+events[-1:])

    def test_always_enabled_and_signed_data(self):
        data = tuple((127,-128)*6 for _ in range(3))
        for policy in ('rolling','lend','rolling_buf','lend_buf'):
            c = replace(case(),sharing=policy,data=data,alternate_tags=True,sink=())
            legacy = capture(c,True,0)
            for sink in ((1,1,'1'),(2,2,'11'),(3,1,'1')):
                job = replace(c,sink=sink)
                self.assertEqual(parse(job.line()),job)
                self.assertEqual(capture(job,True,0),legacy)

    def test_all_short_enable_patterns(self):
        for n in range(1,5):
            for bits in product('01',repeat=n):
                mask = ''.join(bits)
                if '1' not in mask:
                    continue
                for size,width in ((1,1),(2,1),(2,2),(3,2)):
                    c = replace(case(),sink=(size,width,mask))
                    events,_,stats = checked(c)
                    self.assertLessEqual(stats['max_age'],n*((size+width-1)//width))
                    self.assertEqual(events[-1].split()[2],'-27880')

    def test_invalid_sink(self):
        c = case()
        for spec in ('1 1 0','2 3 1','0 1 1','4 1 1','2 0 1','1 1 x','1 1 '+'1'*65,
                     '2 1','1 1 1 sink 1 1 1'):
            line = c.line().split(' sink')[0]+' sink '+spec+'\n'
            with self.assertRaises(ValueError):
                parse(line)
            p = subprocess.run([WATCH],input=line,text=True,capture_output=True,timeout=10)
            self.assertEqual(p.returncode,2)
        for delay in (0,-1):
            with self.assertRaises(ValueError):
                replace(c,feedback=delay)
