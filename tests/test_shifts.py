"""Exercise the rotated write calendar and the exact beat that flips the winner."""
import csv
import json
import subprocess
import unittest

from examples.shifts import DESIGNS, PAIRS, SOURCE, ROOT, calendar, check, predict, replay, rotate
from test_model import EXE
from test_stream import oracle


def mask(pair):
    return ''.join('0' if i in pair else '1' for i in range(64))


class ShiftTests(unittest.TestCase):
    def test_invalid(self):
        for shift in (-1,64,True,3.5):
            with self.assertRaises(ValueError):
                rotate((0,63),shift)
        for args in (['--shift'],['--phase','1'],['--shift','64'],['--shift','-1'],
                     ['--shift','3x'],['--shift','99999999999']):
            run = subprocess.run([ROOT/'build/holes',*args],input=SOURCE.read_bytes(),
                                 capture_output=True,timeout=10)
            self.assertEqual((run.returncode,run.stdout),(2,b''))
        self.assertEqual(rotate((0,63),1),(0,1))

    def test_compiled_rotation_and_wrong_counter(self):
        log = subprocess.check_output([ROOT/'build/holes','--shift','3'],
                                      input=SOURCE.read_bytes(),timeout=120).decode()
        ports = {h:calendar(h) for h in PAIRS}
        rows = list(check(log,3,ports))
        with SOURCE.with_name('shifts.csv').open() as f:
            saved = [tuple(map(int,row.values())) for row in csv.DictReader(f) if row['shift']=='3']
        self.assertEqual(rows,saved)
        first = log.splitlines()[0]
        for corrupt in ('',first.rsplit(' ',1)[0]+' 0'):
            with self.assertRaisesRegex(ValueError,'shift 3'):
                list(check(corrupt,3,ports))

    def test_full_trace(self):
        data = SOURCE.read_bytes()
        raw = [list(map(int,line.split())) for line in data.splitlines()]
        a,b = raw[1:25],raw[25:]
        cases = [(23,44,d) for d in (0,1,2,3,4)]
        cases += [(31,44,3),(31,52,3),(43,56,57),(43,60,58),(0,63,1),(0,32,63),(12,13,12)]
        for x,y,d in cases:
            pair = (x,y)
            shifted = rotate(pair,d)
            read,write = mask(pair),mask(shifted)
            for p,s in DESIGNS:
                args = [EXE,'--resume','1','--trace','1','--cache','2','--order','snake',
                        '--size',str(p),'--stage',str(s),'--bandwidth','2',
                        '--read-ready',read,'--write-ready',write]
                run = json.loads(subprocess.check_output(args,input=data,timeout=20))
                expected = oracle(a,b,p,'snake',2,2,s,0,read,write,-1)
                log = run['trace']
                self.assertEqual((run['c'],run['origins'],log,run['stats']),expected)
                waits = 0
                for i,e in enumerate(log):
                    if e['phase']=='store' and not e['ready']:
                        waits += 1
                        for field in ('valid','panel','target','offset','data'):
                            self.assertEqual(e[field],log[i+1][field])
                stats = run['stats']
                actual = tuple(stats[k] for k in ('cycles','blocked','drain','prefetched'))
                self.assertEqual((*actual,waits),predict(calendar(pair),p,s,write=calendar(shifted)))
                if (x,y,p,s)==(23,44,8,16) and d in (2,3):
                    self.assertEqual((log[602]['offset'],log[602]['data'],log[602]['ready']),
                                     (0,'7805',d==2))
                    self.assertEqual(stats['cycles'],2053 if d==2 else 2056)
                    if d==3:
                        self.assertTrue(log[603]['ready'])
                        for i in (791,1452):
                            self.assertEqual((log[i]['phase'],log[i]['ready']),('load',False))

    def test_replay(self):
        self.assertEqual(replay().encode(),SOURCE.with_name('reversal.csv').read_bytes())

    def test_summary(self):
        with SOURCE.with_name('shifts.csv').open() as f:
            rows = [tuple(map(int,r.values())) for r in csv.DictReader(f)]
        self.assertEqual([r[:2] for r in rows],[(d,s) for d in range(64) for s in (14,16,18)])
        for r in rows:
            self.assertEqual(r[2],2016)
            self.assertEqual(sum(r[3:6]),2016)
        medium = rows[1::3]
        self.assertEqual([(r[0],r[5]) for r in medium if r[5]],[(3,3),(57,1),(58,1)])
        self.assertEqual(sum(r[4] for r in medium),79)
        self.assertEqual(min(r[6] for r in rows[2::3]),6)
