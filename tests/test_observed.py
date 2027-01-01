"""Check the registered commit permission against absolute-time calendars."""
import random
import subprocess
import unittest

from observed_fault import A, B, K, checked, example
from commit_risk import project, solve, replay_job
from fair_bus import capture
from fair_sweep import check
from test_model import operands


class ObservedTests(unittest.TestCase):
    def test_calendar(self):
        base = solve(A,B,complete=True)
        changes, baseline = [], []
        for mode in ('immediate','observed'):
            report = project(base,K,101,commit_mode=mode)
            for shift,summary in enumerate(report.shifts):
                durations = []
                for launch in range(24):
                    cfg = dict(replay_job(A,B,K,shift,launch),commit_mode=mode)
                    trace = checked(cfg)['trace']
                    durations.append(len(trace))
                    first = next(e['cycle'] for e in trace if e['panel']=='K')
                    self.assertEqual(first,base.grid[shift][launch%12]-1)
                    if mode=='observed':
                        changes.append(len(trace)-baseline[shift][launch])
                peak = max(durations)
                self.assertEqual((summary.worst,summary.launch,summary.misses),
                                 (peak,durations.index(peak),sum(x>101 for x in durations)))
                if mode=='immediate':
                    baseline.append(durations)
            self.assertEqual(report.best,[11] if mode=='immediate' else [8,10])
        self.assertEqual(sorted(changes),[0]*247+[8]*41)
        print('288 policy pairs matched, 41 missed a slot by one clock')

    def test_reset_sweep(self):
        for cut in range(107):
            cfg = example(cut)
            run = checked(cfg)
            rows = run['trace']
            if cut <= 105:
                self.assertEqual(rows[cut]['phase'],'reset')
                self.assertEqual(rows[cut]['commit_armed'],98<=cut<=105)
                self.assertFalse(rows[cut]['commit_fire'])
                self.assertEqual(run['c'],[[-16256]])
                first = next(e for e in rows[cut+1:] if e['panel']=='K')
                self.assertFalse(first['commit_armed'] or first['commit_fire'])
                if cut>=97:
                    self.assertEqual(run['sink']['discarded'],56)
                if cut==105:
                    self.assertTrue(rows[cut]['commit_slot'])
                    self.assertEqual((first['cycle'],rows[-1]['cycle']),(121,129))
            else:
                self.assertEqual(run['sink']['visible'],0)
            self.assertEqual(sum(e['commit_fire'] for e in rows),1)
            self.assertTrue(all(e['visible']==-1 for e in rows[:-1]))

    def test_max_gap(self):
        offer = next(e['cycle'] for e in capture(**example())['trace'] if e['panel']=='K')
        mask = ''.join('1' if i==offer%64 else '0' for i in range(64))
        run = checked(dict(example(),commit=mask))
        self.assertEqual(run['transaction']['commit_cycle'],offer+64)
        self.assertEqual(checked(dict(example(),commit='1'))['transaction']['commit_cycle'],offer+1)

    def test_compatibility(self):
        for cut in (0,96,97,98,9999):
            probe = checked(example(cut,'immediate'))
            for e in probe['trace']:
                for key in ('commit_slot','commit_armed','commit_fire'):
                    del e[key]
            self.assertEqual(probe,checked(example(cut,None)))

    def test_mixed_jobs(self):
        rng = random.Random(294)
        def pair():
            return operands(rng.randint(1,6),rng.randint(1,8),rng.randint(1,7),rng)
        def bits():
            return ''.join(rng.choices('001',k=rng.randrange(10)))+'1'
        for i in range(180):
            cfg = replay_job(bits(),bits(),bits(),0,i,guarded=i%2)
            cfg.update(bus=rng.choice(['parallel','fair','priority']),
                       commit_mode='observed',replacement=pair(),mode=rng.choice(['clear','carry']),
                       width=rng.choice([1,2,3,7,16]),size=rng.randint(1,4),
                       order=rng.choice(['snake','row','col']),space=rng.choice([0,4,128]),
                       reset=rng.choice([0,9999,rng.randint(1,100)]))
            cfg['a'],cfg['b'] = pair()
            checked(cfg)

    def test_rejections(self):
        for changes in (dict(commit_mode='armed'),dict(replacement=None,bus='priority')):
            with self.assertRaises(subprocess.CalledProcessError):
                capture(**dict(example(),**changes))
        with self.assertRaisesRegex(ValueError,'immediate'):
            project(solve('1','1',complete=True),'1',101,commit_mode='typo')
        for t,field in [(97,'commit_slot'),(98,'commit_armed'),(105,'commit_fire')]:
            cfg = example()
            run = capture(**cfg)
            run['trace'][t][field] = False
            with self.assertRaisesRegex(AssertionError,f'clock {t} expected'):
                check(cfg,run)
