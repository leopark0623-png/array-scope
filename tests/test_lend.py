"""Policy isolation, reset races, and hard deadline boundaries."""
from collections import Counter
from dataclasses import replace
import json
import unittest

from examples.lend import HERE, differences, sweep, totals
from examples.read_delay import capture
from examples.replay_size import example
from examples.rolling_panel import times
from verify.witness import parse


class LendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = sweep()

    def traces(self,key,t):
        return [self.data['traces'][i] for i in self.data['cells'][key][t-1]]

    def test_phase(self):
        self.assertEqual(len(self.data['cells']),9)
        for key in ('20/1/10','20/1/01'):
            self.assertEqual(Counter(differences(self.data,key)),{-2:13,0:4,2:1,None:2})
        self.assertEqual(Counter(differences(self.data,'20/2/10')),{-2:14,0:4,2:2})
        self.assertEqual(Counter(differences(self.data,'15/2/10')),{-2:10,0:10})

    def test_reset_reversal(self):
        a,b = self.traces('20/1/10',19)
        self.assertEqual((a['end'],b['end'],a['queue'],b['queue']),(41,43,26,27))
        self.assertEqual(a['rows'][:17],b['rows'][:17])
        rows = self.data['rows']
        self.assertIn('issue 0 0 2',rows[b['rows'][18]])
        self.assertIn('drop 0 0 2',rows[b['rows'][20]])
        self.assertIn('discard 0 0 1',rows[b['rows'][24]])
        self.assertIn('take 0 1 0',rows[b['rows'][26]])
        self.assertEqual([x['end'] for x in self.traces('20/1/10',1)],[27,25])

    def test_rejections(self):
        a,b = self.traces('20/1/10',18)
        self.assertEqual(a['error'],'copy stall limit exceeded')
        self.assertEqual(b['error'],'original stall limit exceeded')
        a,b = self.traces('20/1/10',20)
        self.assertEqual((a['end'],b['end']),(43,None))
        self.assertEqual(b['error'],'copy stall limit exceeded')
        self.assertTrue(all(v['end'] for v in self.traces('20/2/10',20)))

    def test_one_clock_margin(self):
        c = replace(example(),delay=10,mask='1011',sharing='lend')
        for h,second,end in [(14,19,22),(15,18,21)]:
            job = replace(c,lifetime=h)
            self.assertEqual(parse(job.line()),job)
            ev,_ = capture(job,True,1)
            self.assertEqual(times(ev)[0],[6,second])
            self.assertEqual(ev[-1],f'end {end} -25184')
        with self.assertRaisesRegex(ValueError,'insufficient rolling'):
            replace(c,lifetime=13)

    def test_outliers(self):
        panel = json.loads((HERE/'lend_panel.json').read_text())
        stats = totals(panel)
        self.assertEqual((stats['runs'],stats['late_before'],stats['late_after'],
                          stats['recovered']),(44640,442,89,353))
        self.assertEqual(stats['rolling_clocks']-stats['lend_clocks'],10165)
        for row in panel.values():
            for name,case in row['extremes'].items():
                c = parse(case['stimulus'])
                p = case['args'][0]=='--packed'
                n = int(case['args'][2])
                a,b = [capture(replace(c,sharing=mode),p,n)[0] for mode in ('rolling','lend')]
                self.assertEqual([int(x[-1].split()[1]) for x in (a,b)],
                                 [case['rolling'],case['lend']])
                delta = case['lend']-case['rolling']
                self.assertEqual(case['value'],dict(gain=-delta,slowdown=delta,
                    queue_increase=b.count('wait queue')-a.count('wait queue'))[name])
        panel['0/1']['stats']['late_before'] += 1
        with self.assertRaisesRegex(ValueError,'inconsistent cohort'):
            totals(panel)
