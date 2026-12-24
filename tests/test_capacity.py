"""Distinguish storage placement, admission credits and rotating tag priority."""
from dataclasses import replace
import json
import subprocess
import unittest

from examples.capacity import HERE, WATCH, compare_cap, example, ledger, parse, run_group
from examples.read_delay import capture


class CapacityTests(unittest.TestCase):
    def test_reset_retains_debt_and_tag_priority(self):
        for policy in ('rolling_buf','lend_buf'):
            c = replace(example(6),mask='10',stalls=3,second=8,sharing=policy,
                        combined=True,alternate_tags=True)
            self.assertEqual(parse(c.line()),c)
            events,_ = capture(c,True,1)
            counts,a,b = ledger(c,events)
            self.assertEqual((a[0],b[0],counts['retained']),(7,10,1))
            self.assertEqual(events[events.index('tick 7')-1],'wait queue')
            i = events.index('tick 13')
            self.assertEqual(events[i-1],'issue 1 0 0')
            # Slot 0 on tag 0 is free with its next sequence, but tag 1 wins.
            bad = events.copy()
            bad[i-1] = 'issue 0 0 1'
            with self.assertRaisesRegex(ValueError,'wrong rotating grant'):
                ledger(c,bad)
            over,_ = capture(replace(c,combined=False),True,1)
            with self.assertRaisesRegex(ValueError,'combined capacity exceeded'):
                ledger(c,over)

    def test_receiver_and_control_comparators(self):
        for i,reason in enumerate(('receiver pins','public events')):
            base = ('frame',['issue 0 0 0','beat 2'])
            changed = list(base)
            changed[i] = ('changed' if not i else ['issue 0 1 0','beat 2'])
            with self.assertRaisesRegex(ValueError,reason):
                compare_cap(base,changed)

    def test_no_implicit_mode_changes(self):
        c = replace(example(),sharing='lend')
        for bad in ('lend_cap','greedy_rr','lend_buf_rr_cap','lend_buf_rr_rr',
                    'lend_cap_rr','rolling_rr_buf','early_rr'):
            line = c.line().replace(' lend ',' '+bad+' ')
            with self.assertRaises(ValueError):
                parse(line)
            p = subprocess.run([WATCH],input=line,text=True,capture_output=True,timeout=10)
            self.assertEqual(p.returncode,2)
        with self.assertRaises(ValueError):
            replace(c,combined=True)
        with self.assertRaises(ValueError):
            replace(c,alternate_tags=1)

    def test_depth_two_reversal(self):
        prior = json.loads((HERE/'elastic.json').read_text())
        r = prior['depth'][1]['lend']['examples']['slower']
        metrics = run_group(parse(r['stimulus']),r['packed'])
        for name,depth,expected in [('queue',2,124),('capped',2,124),
                                    ('stage',2,126),('queue',3,126)]:
            self.assertEqual(metrics[name,depth,False]['clocks'],expected)
            self.assertEqual(metrics[name,depth,True]['clocks'],124)
            self.assertEqual(metrics[name,depth,True]['tail'],0)
        self.assertEqual([metrics['stage',2,r]['reuse'] for r in (False,True)],[11,5])

    def test_rotation_can_lose(self):
        c = replace(example(),shape=(3,8,3),oldest=True,timing='overlap',width=4,
                    mask='1011',first=9,second=13,stalls=3,sharing='lend')
        metrics = run_group(c,False)
        self.assertEqual([metrics['stage',3,r]['clocks'] for r in (False,True)],[116,118])

    def test_one_slot_is_not_a_second_read(self):
        c = replace(example(),shape=(3,8,3),oldest=True,timing='overlap',width=1,
                    mask='1011',first=9,second=13,stalls=3,sharing='lend')
        metrics = run_group(c,True)
        self.assertEqual(metrics['queue',2,False]['clocks'],192)
        self.assertEqual(metrics['stage',1,False]['clocks'],234)
        self.assertGreater(metrics['capped',1,False]['ahead'],0)
