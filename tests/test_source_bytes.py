"""Stable corruptions can pass both agreement and final-product checks."""
import json
import subprocess
import sys
import unittest
from copy import deepcopy

from examples.source_study import HERE, ROOT
from verify.ingress import crosscheck
from verify.source_bytes import audit
from verify.witness import parse

FIXTURE = HERE/'source_faults.json'
REPLAYS = json.loads(FIXTURE.read_text())


def replay(d):
    return audit(parse(d['stimulus']), d['raw'], d['events'])


class SourceBytes(unittest.TestCase):
    def test_replay_and_ownership(self):
        for name, d in REPLAYS.items():
            with self.subTest(name=name):
                self.assertEqual(replay(d), d['report'])
                self.assertEqual(d['report']['edges'],
                                 crosscheck(parse(d['stimulus']), d['raw'], d['events']))
        r = replay(REPLAYS['reuse'])
        self.assertEqual(r['first'], dict(edge=41, issued=39, job=2, event='hold',
                         tail=False, lane=0, matrix='A', row=0, col=3, tile=[0,2],
                         expected=-15, observed=-16))
        self.assertEqual(r['changes'], [dict(row=0,col=2,expected=1031,received=1030)])

    def test_compensating_terms(self):
        r = replay(REPLAYS['balance'])
        self.assertEqual([t['delta'] for t in r['terms']], [2,-2])
        self.assertEqual([s['edge'] for s in r['samples']], [9,10,11,12])
        self.assertEqual(r['product'], [14])
        self.assertFalse(r['changes'])

    def test_copy_and_cancel(self):
        tail = replay(REPLAYS['tail'])
        self.assertEqual(tail['publication'], 14)
        self.assertEqual([(s['edge'],s['expected'],s['observed'],s['tail'])
                          for s in tail['samples']], [(17,127,-128,True),(18,127,-128,True)])
        r = replay(REPLAYS['reset'])
        self.assertEqual([(s['edge'],s['event']) for s in r['samples']],
                         [(5,'hold'),(8,'drop'),(20,'discard')])
        self.assertEqual(tail['terms']+r['terms'], [])

    def test_split_and_fanout(self):
        r = replay(REPLAYS['split'])
        self.assertEqual((r['first']['edge'],r['first']['lane']), (13,1))
        self.assertEqual([t['delta'] for t in r['terms']], [16128,-16002])
        self.assertEqual(r['product'], [81920,0,16128,16510])

    def test_wrong_output_and_incomplete_capture(self):
        d = deepcopy(REPLAYS['balance'])
        d['events'][-1] = 'end 14 15'
        with self.assertRaisesRegex(ValueError, 'published matrix'):
            replay(d)
        d['events'].pop()
        with self.assertRaises(ValueError):
            replay(d)

    def test_agreeing_id_damage_and_class_damage(self):
        d = deepcopy(REPLAYS['split'])
        i = d['events'].index('tick 13')
        i = max(j for j in range(i) if d['events'][j].startswith('take '))
        d['events'][i] = d['events'][i].replace('take ', 'drop ')
        with self.assertRaisesRegex(ValueError, 'route'):
            replay(d)
        row = d['raw'][14].split(',')
        row[4] = str(1-int(row[4]))
        d['raw'][14] = ','.join(row)
        fields = d['events'][i].split()
        fields[:2] = ['take', row[4]]
        d['events'][i] = ' '.join(fields)
        with self.assertRaisesRegex(ValueError, 'route'):
            replay(d)

    def test_cli(self):
        def cli(*args):
            return subprocess.run([sys.executable,'-B','-m','verify.source_bytes',*args],
                                  cwd=ROOT, capture_output=True, text=True, timeout=10)
        clean = cli(HERE/'hold_pulse.json', HERE/'ingress.csv', HERE/'ingress.events')
        self.assertEqual(clean.returncode, 0, clean.stderr)
        self.assertFalse(json.loads(clean.stdout)['samples'])
        bad = cli(FIXTURE,'--case','balance')
        self.assertEqual(bad.returncode, 1, bad.stderr)
        self.assertEqual(json.loads(bad.stdout), REPLAYS['balance']['report'])
        self.assertEqual(cli(FIXTURE,'--case','unknown').returncode, 2)
