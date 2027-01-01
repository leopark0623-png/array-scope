"""Cross-check a compact search against actual C++ runs, including rejected masks."""
from itertools import combinations
import subprocess
import unittest

from commit_sweep import (BASE, PROBE, batch, compile_case, delta, fixtures,
                          holdout, mask, predict, probe, select, shifted)
from test_output_port import check_port

BOUNDED = (3, 11, 18, 27)
FAST = (7, 15, 22, 31)


class Sweep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        samples = list(fixtures())
        cls.jobs = [j for _,j in samples]
        cls.cases = [compile_case(g, j) for g,j in samples]
        cls.base = batch(cls.jobs, BASE)

    def test_publication_locks(self):
        for period in range(8, 65, 8):
            fixed = {t%period for row in self.base for t in row[:2]}
            self.assertEqual(fixed, set(range(2, period, 8)))

    def test_search(self):
        best, counts = select(self.cases)
        self.assertEqual(counts, {0:1, 1:16, None:35960})
        self.assertEqual(best, {0:(120308,0,8,BASE), 1:(120296,1,9,BOUNDED),
                                None:(120258,13,9,FAST)})

    def test_all_masks_in_cpp(self):
        # A single violation suffices to reject a mask. These five probes
        # speed elimination, but every survivor faces the full suite below.
        live = list(combinations(range(32), 4))
        for i in (1, 2, 6, 14, 7):
            rows = probe([(self.jobs[i], s) for s in live])
            live = [s for s,r in zip(live,rows) if r[2] <= self.base[i][2]+1]
        feasible = []
        for s in live:
            rows = batch(self.jobs, s)
            change, worst, *_ = delta(self.base, rows)
            if worst <= 1:
                feasible.append((change, worst, s))
        self.assertEqual(len(feasible), 16)
        self.assertEqual([s for _,d,s in feasible if d<=0], [BASE])
        self.assertEqual(min(feasible), (-12, 1, BOUNDED))
        self.assertEqual(sum(d==-12 for d,_,_ in feasible), 1)

    def test_move_one_slot(self):
        for old in BASE:
            for new in sorted(set(range(32))-set(BASE)):
                slots = tuple(sorted(set(BASE)-{old} | {new}))
                self.assertEqual(batch(self.jobs, slots), list(predict(self.cases, slots)), slots)

    def test_replay(self):
        for jobs, expected in [
            (self.jobs, [(-12,1,8,14,44), (-50,13,41,0,25)]),
            (list(holdout()), [(9,1,1,8,24), (-3,5,18,0,15)]),
            (shifted(self.jobs), [(82,9,0,16,50), (102,13,28,0,38)])
        ]:
            base = batch(jobs, BASE)
            for slots in (BASE, BOUNDED, FAST):
                rows = batch(jobs, slots)
                if jobs is self.jobs:
                    self.assertEqual(rows, list(predict(self.cases, slots)))
                for j,row in zip(jobs, rows):
                    got = check_port(dict(j, commit=mask(slots)))
                    reader = got['reader']
                    self.assertEqual(row, (*[s[0] for s in got['snapshots'][1:]],
                                           reader['beats'][-1][0], reader['owner']))
                if slots != BASE:
                    self.assertEqual(delta(base, rows), expected[int(slots==FAST)])

    def test_missed_slot(self):
        j = shifted(self.jobs)[0]
        self.assertEqual((j['read'], j['reader_start']), ('01', 64))
        for slots, expected in [(BASE, (34,35,103,106,107,126,130)),
                                (BOUNDED, (35,37,106,114,115,134,139))]:
            r = check_port(dict(j, commit=mask(slots)))
            events = [r['snapshots'][1][0]]
            for g in (1,2):
                frames = [e for e in r['trace'] if e['generation']==g and e['ready']]
                events.extend([next(e['cycle'] for e in frames if e['panel'] in ('A','B')),
                               max(e['cycle'] for e in frames if e['panel']=='C'),
                               r['snapshots'][g+1][0]])
            self.assertEqual(tuple(events), expected)

    def test_edges(self):
        for slots in [(0,1,2,32), (0,1,2,2), (), (0,1,2,3.0)]:
            with self.assertRaises(ValueError):
                mask(slots)
        for header in ['0', '50001', '1 0 1 1 0 1', '1 1 1 1 -1 1',
                       '1 1 1 1 0 1 1 1 1 -129 1', '1 1 1 1 0 1 0 1 1']:
            self.assertEqual(subprocess.run([PROBE], input=header, text=True,
                                            capture_output=True).returncode, 1)
        with self.assertRaisesRegex(ValueError, 'first publication'):
            compile_case(1, dict(self.jobs[0], reader_start=0))
        with self.assertRaisesRegex(ValueError, 'second publication'):
            compile_case(1, dict(self.jobs[0], reader_ready='1'+'0'*63))
