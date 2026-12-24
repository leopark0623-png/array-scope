"""Exercise the issue-credit channel independently of tag reuse and publication."""
from dataclasses import replace
import subprocess
import unittest

from examples.elastic import WATCH, capture, example, ledger
from verify.return_credits import check_returns
from verify.witness import parse


def crossing(delay):
    return replace(example(6),mask='10',stalls=3,second=8,sharing='lend_buf',feedback=delay)


def late(delay):
    return replace(example(),depth=4,delay=60,oldest=True,first=6,second=11,
                   feedback=delay,sharing='lend')


class ReturnTests(unittest.TestCase):
    def test_reset_arrival_and_stalled_cancellation(self):
        for delay in (0,1):
            c = crossing(delay)
            events,_ = capture(c,True,1)
            i = events.index('tick 7')
            self.assertEqual(events[i-2:i],(['issue 0 1 0','balance 1 0 0 1'],
                                           ['wait queue','balance 0 0 1 0'])[delay])
            self.assertEqual(ledger(c,events)[0]['retained'],1)
            self.assertEqual(check_returns(c,events)['reset_arrival'],delay)
            # The original is dropped later. Its handoff already paid back memory.
            self.assertEqual(events[events.index('tick 10')-1].split()[-1],'0')

    def test_tail_credit_survives_commit(self):
        for delay in (0,1):
            c = late(delay)
            events,_ = capture(c,False,None)
            self.assertEqual(events[-1],'end 19 -25184')
            self.assertEqual(ledger(c,events)[0]['tail'],52+delay)
            self.assertEqual(check_returns(c,events)['tail_arrival'],2)
        self.assertEqual(events[-5:-1],['balance 0 3 1 1','tail 70',
                                        'balance 0 4 0 1','tail 71'])
        with self.assertRaisesRegex(ValueError,'outstanding debt'):
            check_returns(c,events[:-3]+events[-1:])

    def test_faults_even_when_totals_balance(self):
        c = crossing(1)
        events,_ = capture(c,True,1)
        for edge,change,reason in [
                ('tick 7',['balance 0 1 0 1'],'timing'),
                ('reset 8',['balance 0 0 1 0'],'timing'),
                ('reset 8',['balance 0 1 0 0'],'timing'),
                ('reset 8',['balance 0 2 0 1'],'conservation'),
                ('reset 8',['balance 0 1 0 1']*2,'misplaced'),
                ('tick 10',['balance 0 1 0 1'],'timing'),
                ('tick 7',[],'missing')]:
            i = events.index(edge)
            with self.assertRaisesRegex(ValueError,reason):
                check_returns(c,events[:i-1]+change+events[i:])
        i = events.index('wait queue',events.index('tick 6'))
        bad = events[:i]+['issue 0 1 0']+events[i+1:]
        with self.assertRaisesRegex(ValueError,'reservation'):
            check_returns(c,bad)
        i = next(i for i,x in enumerate(events) if x.startswith('admit '))
        with self.assertRaisesRegex(ValueError,'duplicate release'):
            check_returns(c,events[:i+1]+events[i:])

    def test_immediate_compatibility(self):
        for policy in ('rolling','lend','rolling_buf','lend_buf'):
            for combined in ([False,True] if policy.endswith('_buf') else [False]):
                c = replace(crossing(0),sharing=policy,combined=combined,alternate_tags=True)
                immediate,pins = capture(c,True,1)
                old,raw = capture(replace(c,feedback=-1),True,1)
                self.assertEqual(raw,pins)
                self.assertEqual([e for e in immediate if not e.startswith('balance ')],old)
                for delay in (0,1):
                    case = replace(c,feedback=delay)
                    self.assertEqual(parse(case.line()),case)
                    events,_ = capture(case,True,1)
                    ledger(case,events)
                    check_returns(case,events)

    def test_reject_bad_modes(self):
        c = crossing(1)
        for delay in (-2,2,True,0.0):
            with self.assertRaises(ValueError):
                replace(c,feedback=delay)
        for mode in ('lend_buf_fb1_rr','greedy_fb0','lend_fb2','lend_fb0_fb1','lend_fb1_cap'):
            line = c.line().replace('lend_buf_fb1',mode)
            with self.assertRaises(ValueError):
                parse(line)
            proc = subprocess.run([WATCH],input=line,text=True,capture_output=True,timeout=10)
            self.assertEqual(proc.returncode,2)
