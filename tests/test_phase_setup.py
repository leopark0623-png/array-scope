"""Absolute reset times, setup overlap, selection bias and failure detection."""
from copy import deepcopy
import subprocess
import unittest

from examples.phase_setup import NEW, READY, STABLE, Trial, compare, d, scan_cost


class PhaseSetupTest(unittest.TestCase):
    def test_progress_at_the_first_exposed_edge(self):
        t = Trial(NEW[1],READY[1],False,0,59,(133,1))
        self.assertEqual(t.measure(0,'progress'),(925,59,571))
        self.assertEqual(t.measure(7,'progress'),(925,59,571))
        self.assertEqual(t.measure(8,'progress'),(885,61,-1))
        self.assertEqual(t.measure(8,0),(885,61,-1))
        self.assertEqual(t.measure(25,'progress'),(969,75,-1))
        self.assertEqual(t.measure(26,'progress'),(943,79,-1))

    def test_setup_holds_and_registered_release(self):
        # Returns at 43 and 63 stall until READY at 48 and 64.
        for reg in (False,True):
            t = Trial(NEW[1],'10000000',reg,1,59,(44,1))
            for cost in (0,1,7,8,9,23,24,25,256):
                r = t.run(cost,'progress')
                self.assertEqual(t.b,40)
                self.assertEqual(r['return_path']['drops'],[[19,48],[39,64]])
                rows = r['trace']
                self.assertEqual([e['cycle'] for e in rows if e['phase']=='phase_setup'],
                                 list(range(41,41+cost)))
                self.assertTrue(all(not e.get('grants') and not e['valid']
                                    for e in rows[41:41+cost]))
                self.assertEqual([e['cycle'] for e in rows if e.get('stale')],
                                 [43,44,45,46,47,48,63,64])
                self.assertGreaterEqual(next(e['cycle'] for e in rows if e['generation']==3
                                             and e.get('grants')),64+int(reg))

    def test_corrupt_setup(self):
        t = Trial(NEW[1],'10000000',True,1,59,(44,1))
        good = t.run(24,'progress')
        for mutation in ('length','stale','phase','gate'):
            r = deepcopy(good)
            if mutation=='length':
                r['phase_setup'] = 23
            elif mutation=='stale':
                del r['trace'][43]['stale']
            elif mutation=='phase':
                r['trace'][41]['phase'] = 'lookup'
            else:
                r['trace'][42]['sample_ready'] = False
            with self.subTest(mutation=mutation), self.assertRaises((ValueError,AssertionError)):
                d.check(r,t.job,4,t.mask,t.lat,t.a,t.b,'all','elastic',True,t.hint,
                        'accept',1,t.move,'restart','progress',24)

    def test_invalid_cli(self):
        t = Trial(NEW[0],READY[0],False,0,59,STABLE)
        args = d.command(4,t.mask,t.lat,t.a,t.b,'all')+[
            '--phase-setup','3','--avoid-phase',str(t.hint),'--learn-phase','accept',
            '--latency-step','133,63','--phase-recovery','restart']
        for key,bad in [('--phase-setup','0'),('--phase-setup','-1'),('--phase-setup','257'),
                        ('--phase-setup','3x'),('--learn-phase','valid'),
                        ('--phase-recovery','disable'),('--refill-after','first')]:
            cmd = args.copy()
            cmd[cmd.index(key)+1] = bad
            fail = subprocess.run(cmd,input=d.encode(*t.job)*2,text=True,capture_output=True,timeout=10)
            self.assertGreater(fail.returncode,0)
            self.assertFalse(fail.stdout)

    def test_costs_and_controls(self):
        self.assertEqual([scan_cost(s) for s in NEW],[15,27,33,45])
        for move in (STABLE,(133,1)):
            c = compare(NEW[1],READY[1],False,0,59,move,None)
            self.assertEqual(c['load_hidden'],1)
            self.assertEqual(c['load_saved'],c['warm'])
            self.assertEqual(c['scan_probes'],0)
            for k in ('load','scan'):
                self.assertEqual(c[k+'_saved'],c[k+'_alignment']+c[k+'_policy'])


if __name__=='__main__':
    unittest.main()
