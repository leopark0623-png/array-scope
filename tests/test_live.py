"""Differential checks for the compact return listener."""
from collections import Counter
import csv
import subprocess
import unittest

from examples.live_study import ROOT, PHASES, JOBS, audit, safe_mask, useful_mask
from examples.filter_study import apply, brute, observe_job, words
from test_model import EXE
from verify.epoch import decision
from verify.live import compact, traces


def direct(i, word):
    job = apply(JOBS[i], word)
    events, clocks = observe_job(job)
    issues = ''.join(str(issue+1) for issue, _ in events)
    raw = ''.join(str(0 if slot < 0 else slot+1+2*int(job.ready[t]))
                  for t, (_, slot) in enumerate(events, 7))
    return issues, raw, clocks


class LiveTests(unittest.TestCase):
    def test_idle_weights(self):
        for i, job in enumerate(JOBS):
            expected = Counter(direct(i, w)[:2] for w in words(8))
            observed = Counter()
            for issue, raw, word, weight in traces(job, 8):
                self.assertEqual(direct(i, word)[:2], (issue, raw))
                observed[issue, raw] += weight
            self.assertEqual(observed, expected)

    def test_listener(self):
        masks, _, rows, count = audit(EXE, 8)
        self.assertEqual(len(masks), count)
        self.assertTrue(all(row[1] == 256 for row in rows))
        self.assertGreater(sum(row[4] for row in rows), 0)
        self.assertGreater(sum(row[5] for row in rows), 0)

    def test_encoders(self):
        with (ROOT/'examples/live_width.csv').open() as f:
            pairs = list(csv.DictReader(f))
        self.assertEqual({p['encoder'] for p in pairs},
                         {'0'+format(i, '04b') for i in range(16)})
        safe, useful = safe_mask(), useful_mask()
        for pair in pairs:
            cycles = []
            for side in ('a', 'b'):
                phase = pair['phase_'+side]
                i = PHASES.index(phase)
                word = pair['ready_'+side]
                _, raw, t = direct(i, word)
                cycles.append(t)
                self.assertEqual(raw, pair['raw_'+side])
                self.assertEqual(''.join(pair['encoder'][int(x)] for x in raw), pair['shared'])
                mask = brute(word)[i][1]
                self.assertEqual(decision(mask, useful, safe) == 'P', pair['pause_'+side] == '1')
                output = subprocess.check_output([EXE.with_name('live')],
                    input=f'{phase} {word}\n', text=True).split()
                self.assertEqual(output, [str(t), str(mask), '0000010'+compact(raw)+'00'])
            self.assertEqual(cycles[0], cycles[1])
            self.assertNotEqual(pair['pause_a'], pair['pause_b'])

    def test_bit_errors(self):
        raw = ''.join(f'{phase} {w}\n' for phase in PHASES for w in ('1','0'*24,'0011101'))
        p = subprocess.check_output([EXE.with_name('live'), '--faults'], input=raw, text=True)
        self.assertEqual(len(p.splitlines()), 81)
        for row in p.splitlines():
            self.assertEqual(sum(x in '12' for x in row.split()[2]), 5)  # includes stale drop

    def test_two_bit_limit(self):
        # Hold vs idle on clock 20. Consecutive code assignments would
        # change the decision with one bit. The chosen code requires two.
        raw = '412 111101111001011111111111\n442 111101111001111111111111\n'
        a, b = [r.split() for r in subprocess.check_output(
            [EXE.with_name('live')], input=raw, text=True).splitlines()]
        self.assertEqual(a[0], b[0])
        self.assertEqual([i for i, pair in enumerate(zip(a[2], b[2])) if pair[0] != pair[1]], [20])
        self.assertEqual((a[2][20], b[2][20]), ('3', '0'))
        self.assertEqual([decision(int(r[1]), useful_mask(), safe_mask()) for r in (a,b)],
                         ['P', 'B'])

    def test_bounds(self):
        for bad in (-1, 25, False):
            with self.assertRaises(ValueError):
                list(traces(JOBS[0], bad))
        for raw in ('', '411', '414 0 extra', '434 1', '411 x', '414 '+'0'*25):
            p = subprocess.run([EXE.with_name('live')], input=raw+'\n',
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 2)
        out = subprocess.check_output([EXE.with_name('live')],
            input='414 1\n111 '+'0'*24+'\n', text=True)
        self.assertEqual(out.splitlines()[0], '23 1048576 00000100000201000012000')
        self.assertEqual(out.splitlines()[1].split()[:2], ['41','73'])
