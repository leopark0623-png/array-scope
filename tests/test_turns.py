import unittest

from examples.turns import CASE, DOT, MODES, checked, compare_turns, config, measure
from verify.posted import Calendar, JobDelays
from verify.return_lane import audit
from verify.split_k import expected


class TurnTests(unittest.TestCase):
    def test_first_tie_after_four_unopposed_panels(self):
        self.assertEqual(compare_turns('11111',2,True),
                         [11,[22,1,1,'KY'],[22,1,0,'KY']])
        for mode,winner in zip(MODES,(1,0)):
            job = checked(DOT,**config('11111',2,True),lane=mode)
            self.assertEqual(job['lane'][4],[11,0,0,winner,1])
            self.assertEqual(job['c'],[-9])

    def test_reversal(self):
        self.assertEqual(compare_turns('00011',8),
                         [29,[80,5,7,'KKKRRK'],[110,9,6,'RRRRRK']])
        self.assertEqual(compare_turns('00011',9),
                         [30,[84,5,6,'KYKRRK'],[70,5,6,'KKKKRK']])

    def test_hold_read_delay_fixed(self):
        for write,read,times in [(8,8,[80,110]),(9,8,[79,69]),
                                 (8,9,[84,119]),(9,9,[84,70]),
                                 (9,1,[64,64])]:
            opts = config('00011',write)
            opts['posted'] = ('retain',10,JobDelays(((write,read),)),'00011')
            jobs = [checked(CASE,**opts,lane=mode) for mode in MODES]
            self.assertEqual([j['cycles'] for j in jobs],times)
            self.assertEqual([j['bytes']['R'] for j in jobs],[16,40 if write==8 else 8])

    def test_stalled_tie_cannot_rotate(self):
        opts = config('00011',9)
        job = checked(CASE,**opts,lane='rr-all')
        rows = [r for r in job['lane'] if 30 <= r[0] <= 33]
        self.assertEqual(rows,[[t,2,0,0,int(t==33)] for t in range(30,34)])
        rows[1][3] = 1
        with self.assertRaisesRegex(ValueError,'clock 31 source changed'):
            audit(job,opts['queue'],opts['posted'],'rr-all')

    def test_spill_between_windows_restores_panel_preference(self):
        cal = Calendar(('retain',2,(1,),'1'),(),True,'rr-all')
        self.assertEqual(cal.reserve(0,0),1)
        cal.grant(1,'W',0,1,2)
        cal.before(3)
        self.assertEqual(cal.receipts[0][0],2)
        cal.grant(3,'W',2,3,4)
        self.assertEqual(cal.reserve(4,1),1)
        self.assertEqual(cal.decisions[-1],[4,1,1,1,1])

    def test_reset_edges_and_trace_suppression(self):
        for edge in (28,29,30,31,32,33,34,(29,30,31)):
            opts = dict(config('00011',9),lane='rr-all',reset=edge)
            full = checked(CASE,**opts)
            self.assertEqual(full['c'],[-55504,3052,-44434,2314,-12372,552])
            self.assertEqual(checked(CASE,**opts,trace=False),
                             dict(full,events=[],lane=[],returns=[]))
            with self.assertRaisesRegex(ValueError,'uninterrupted'):
                measure(full,9)

    def test_bad_policy_and_missing_issue(self):
        opts = config('00011',8)
        with self.assertRaisesRegex(ValueError,'invalid shared lane'):
            expected(*CASE,**opts,lane='rr-any')
        job = checked(CASE,**opts,lane='rr-all')
        with self.assertRaisesRegex(ValueError,'unknown shared-lane policy'):
            audit(job,opts['queue'],opts['posted'],'rr-any')
        job['events'][0][5] = 0
        with self.assertRaisesRegex(ValueError,'panel without issue'):
            measure(job,8)
