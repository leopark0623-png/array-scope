"""Response-only checks. Unknown values and incomplete frames must fail closed."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from verify.hold import audit
from verify.witness import restore

ROOT = Path(__file__).resolve().parents[1]
PACKET = '1 1 0 0 -128 2 127'


def stream(*events):
    for t, name in enumerate(events):
        if name not in ('idle', 'reset'):
            yield name+' '+PACKET
        yield f'reset {t}' if name == 'reset' else f'tick {t}'
    yield f'end {len(events)} 0'


class Holds(unittest.TestCase):
    def test_three_classes_across_reset(self):
        for initial, stalled, final in [('hold', 'old', 'drop'), ('old', 'old', 'drop'),
                                        ('hold-copy', 'hold-copy', 'discard')]:
            result = audit(stream(initial, 'reset', 'reset', stalled, final, 'take'))
            self.assertEqual(result, dict(edges=6, stalls=2, transfers=2,
                                          resets_held=2, checks=2, first=None))

    def test_post_publish_copy(self):
        self.assertIsNone(audit(['hold-copy '+PACKET, 'tick 0', 'discard '+PACKET,
                                 'tail 1', 'end 1 14'])['first'])

    def test_first_difference(self):
        for key, replacement in [('ID', '0 1 0 0 -128 2 127'), ('ID', '1 0 0 0 -128 2 127'),
                                 ('ID', '1 1 1 0 -128 2 127'), ('lanes', '1 1 0 0 -128'),
                                 ('lanes', '1 1 0 0 -128 3 127'),
                                 ('payload', '1 1 0 0 -128 2 -128')]:
            lines = list(stream('hold', 'reset', 'old', 'drop'))
            lines[3] = 'old '+replacement
            lines[5] = 'take '+PACKET
            first = audit(lines)['first']
            self.assertEqual((first['start'], first['edge'], first['reason']), (0, 2, key))

    def test_classification_and_missing_valid(self):
        for events, reason in [(('hold', 'reset', 'take'), 'classification'),
                               (('hold-copy', 'drop'), 'classification'),
                               (('old', 'idle', 'drop'), 'withdrawn'),
                               (('hold', 'reset'), 'unresolved at end')]:
            self.assertEqual(audit(stream(*events))['first']['reason'], reason)

    def test_malformed(self):
        for rows in [[], ['tick 0'], ['tick 1', 'end 2 0'], ['tick 0', 'end 3 0'],
                     ['tail 0', 'tick 1', 'end 0 0'], ['unproven'], ['unknown', 'tick 0', 'end 1 0'],
                     ['take '+PACKET, 'reset 0', 'end 1 0'],
                     ['take '+PACKET, *stream('take')], [*stream('idle'), 'tick 1'],
                     ['tick 0', 'take '+PACKET, 'end 1 0']]:
            with self.assertRaises(ValueError):
                audit(rows)
        for payload in ['0 1 X 0 2', '0 1 0 0 -129', '0 1 0 0 128', '0 0 0 4 1',
                        '0 0 0 0 1 0 2', '0 0 0 1 0 0 1', '0 0 0', '0 2 0 0 0']:
            with self.assertRaises(ValueError):
                audit(['hold '+payload, 'tick 0', 'end 1 0'])

    def test_cli(self):
        def replay(name):
            doc = json.loads((ROOT/'examples'/name).read_text())
            return restore(doc, ROOT/'build/watch')
        pulse = replay('hold_pulse.json')
        stable = replay('reply_flex_exposed.json')
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/'capture.txt'
            for rows, code in [(stable, 0), (pulse, 1), (pulse[:-1], 2)]:
                path.write_text('\n'.join(rows)+'\n')
                result = subprocess.run([sys.executable, '-B', '-m', 'verify.hold', path],
                                        cwd=ROOT, text=True, capture_output=True)
                self.assertEqual(result.returncode, code, result.stderr)
                if code == 1:
                    first = json.loads(result.stdout)['first']
                    self.assertEqual((first['start'], first['edge']), (41, 42))
                    self.assertEqual((first['expected'][4], first['observed'][4]), (-15, -16))
