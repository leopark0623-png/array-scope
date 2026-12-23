"""Transport timing, schedule inversions and malformed parity captures."""
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.parity_study import HERE, ROOT, WATCH, cases, chart, reference
from verify.source_bytes import audit
from verify.watch import Case, check, predict
from verify.witness import parse


class Parity(unittest.TestCase):
    def test_schedule_modes(self):
        for oldest, mode in [(False,'direct'),(True,'direct'),(True,'overlap'),(True,'serial')]:
            for width in range(1,5):
                with self.subTest(oldest=oldest, mode=mode, width=width):
                    c = replace(cases()['tiles'],oldest=oldest,timing=mode,width=width)
                    raw, base = reference(WATCH,c,False)
                    protected, packed = reference(WATCH,c,True)
                    self.assertEqual(base[-1].split()[2:], packed[-1].split()[2:])
                    self.assertTrue(raw and protected)
                    with self.assertRaises(ValueError):
                        check(c, packed)
                    with self.assertRaises(ValueError):
                        check(c, base, packed=True)

    def test_control_flags(self):
        for flags in (['--packed','--sideband'], ['--sideband']*2, ['--ingress']*2,
                      ['--unknown'], ['--packed']):
            with self.subTest(flags=flags):
                p = subprocess.run([WATCH,*flags],input=Case(2,4,'1',3,8).line(),
                                   text=True,capture_output=True,timeout=10)
                self.assertEqual(p.returncode,2)
                self.assertNotIn('end ',p.stdout)
        with self.assertRaises(ValueError):
            list(predict(Case(2,4,'1',3,8),packed=True))

    def test_cost_and_phase(self):
        result = json.loads((HERE/'parity.json').read_text())
        self.assertEqual(chart(result['phase']), (HERE/'parity.svg').read_text())
        self.assertEqual(len(result['costs']),12)
        for row in result['costs']:
            self.assertEqual(row['sideband']['bytes'],150)
            self.assertEqual(row['packed']['bytes'],203)
            self.assertEqual(row['extra_queue_bits']+row['extra_copy_bits'],4*(row['depth']+2))
        phase = {(r['delay'],r['start']):r for r in result['phase']}
        self.assertEqual(len(phase),18)
        for key, pair in [((2,20),(28,31)), ((59,20),(86,31)), ((59,18),(28,91))]:
            row = phase[key]
            self.assertEqual(tuple(row[m]['clocks'] for m in ('sideband','packed')),pair)
        for m, t in [('sideband',20), ('packed',23)]:
            self.assertEqual(phase[59,20][m]['issues'][6], t)

    def test_packed_cli_and_beat_damage(self):
        c = cases()['tiles']
        raw, events = reference(WATCH,c,True)
        with TemporaryDirectory() as tmp:
            files = [Path(tmp)/name for name in ('case.json','raw.csv','events.txt')]
            files[0].write_text(json.dumps(dict(stimulus=c.line())))
            for f, lines in zip(files[1:],(raw,events)):
                f.write_text('\n'.join(lines)+'\n')
            p = subprocess.run([sys.executable,'-B','-m','verify.source_bytes',
                                '--packed',*files],cwd=ROOT,text=True,capture_output=True,timeout=10)
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertFalse(json.loads(p.stdout)['first'])
        i = next(i for i,x in enumerate(events) if x.startswith('beat '))
        events[i] = events[i].replace('beat 1','beat 2')
        with self.assertRaisesRegex(ValueError,'control mismatch'):
            audit(c,raw,events,packed=True)
