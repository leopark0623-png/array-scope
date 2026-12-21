"""Validate last-use recycling against independent schedules and a fixed byte pool."""
from copy import deepcopy
import json
from pathlib import Path
import random
import unittest

from test_model import encode, invoke, operands
from test_stream import oracle
from verify import recycle, residency


def mask(period, closed):
    return ''.join('0' if slot in closed else '1' for slot in range(period))


class RecycleTests(unittest.TestCase):
    def compare(self, job, d, width, stage, holds=0, read='1', write='1', enabled=True):
        args = (f'--resume 1 --order snake --trace 1 --inspect 1 --tap 1 --cache 2 '
                f'--size {d} --bandwidth {width} --stage {stage} --stalls {holds} '
                f'--read-ready {read} --write-ready {write} --recycle {int(enabled)}')
        proc = invoke(encode(*job), *args.split())
        self.assertEqual(proc.returncode, 0, proc.stderr)
        run = json.loads(proc.stdout)
        c, origins, log, stats = oracle(*job, d, 'snake', 2, width, stage, holds,
                                        read, write, -1, recycle=enabled)
        self.assertEqual(run['c'], c)
        self.assertEqual(run['origins'], origins)
        self.assertEqual(len(run['trace']), len(log))
        for got, expected in zip(run['trace'], log):
            self.assertEqual(got, expected)
        self.assertEqual(run['stats'], stats)
        self.assertEqual(residency.check(run, [job])['mismatches'], [])
        if enabled:
            recycle.check(run)
        else:
            self.assertNotIn('recycle', run)
        return run

    def test_fixed_budget(self):
        source = Path(__file__).resolve().parents[1]/'examples/scale-24x16x24.txt'
        data = [list(map(int, row.split())) for row in source.read_text().splitlines()]
        job = data[1:25], data[25:]
        for read, write, expected in [('1', '1', [1994, 1994, 1982, 1926]),
                                      (mask(62, [1,56]), mask(62, [16,19]), [2041,2041,2044,1984])]:
            runs = [self.compare(job, d, 2, space, 0, read, write, enabled)
                    for d, space in [(6,52),(8,20)] for enabled in (False,True)]
            self.assertEqual([x['stats']['cycles'] for x in runs], expected)
            self.assertEqual(runs[-1]['recycle'], dict(input_budget=276, releases=8,
                                                       live_peak=276, borrowed_peak=14))
            self.assertEqual(runs[1]['recycle']['borrowed_peak'], 0)
            for before, after in (runs[:2], runs[2:]):
                for key, field in [('inspection','cells'), ('boundary','lanes')]:
                    self.assertEqual([f[field] for f in before[key]], [f[field] for f in after[key]])

    def test_last_offer_can_hurt(self):
        job = ([[-128,127],[1,0]], [[2,3,4,5],[6,7,8,9]])
        runs = [self.compare(job, 2, 2, 0, read='000111', enabled=b) for b in (False,True)]
        self.assertEqual([(r['stats']['cycles'], r['stats']['drain']) for r in runs],
                         [(36,0),(40,2)])
        for field, reason in [('data','wrong input'), ('offset','wrong early read')]:
            bad = deepcopy(runs[1])
            beat = next(e for e in bad['trace'] if e['early'] and e['ready'])
            beat[field] = 'ffff' if field == 'data' else 1
            with self.assertRaisesRegex(ValueError, reason):
                recycle.check(bad)

    def test_clipped_turns_holds_and_tail_beats(self):
        rng = random.Random(734)
        for i in range(96):
            d = 1+i%8
            k = rng.randint(1,9)
            width = rng.choice([1,2,3,5,17,65536])
            job = operands(rng.randint(1,13), k, rng.randint(1,13), rng)
            with self.subTest(i=i):
                self.compare(job,d,width,rng.choice([0,1,3,d*k-1,d*k,4096]),
                             rng.randrange(2),rng.choice(['1','001','10011','000001']), '011')

    def test_options(self):
        for flags in ('--order snake','--resume 1','--resume 1 --order snake --cache 3',
                      '--resume 1 --order snake --reset-at 1','--resume 1 --order snake --delays 1',
                      '--resume 1 --order snake --recycle 1'):
            proc = invoke('1 1 1 1 1','--recycle','1',*flags.split())
            self.assertEqual((proc.returncode,proc.stdout), (2,''))

    def test_all_common_offsets(self):
        """Keep closure separations fixed and rotate both channels together."""
        import csv
        root = Path(__file__).resolve().parents[1]/'examples'
        data = [list(map(int,row.split())) for row in (root/'scale-24x16x24.txt').read_text().splitlines()]
        a,b = data[1:25],data[25:]
        source = encode(a,b)
        rows = []
        for offset in range(62):
            read, write = [mask(62, [(x-offset)%62 for x in slots])
                           for slots in ((1,56),(16,19))]
            times = []
            for d, space, enabled in ((6,52,0),(8,20,0),(8,20,1)):
                args = (f'--resume 1 --order snake --trace 1 --size {d} --bandwidth 2 '
                        f'--stage {space} --read-ready {read} --write-ready {write} --recycle {enabled}')
                proc = invoke(source, *args.split())
                self.assertEqual(proc.returncode,0,proc.stderr)
                got = json.loads(proc.stdout)
                c, origins, log, stats = oracle(a,b,d,'snake',2,2,space,0,read,write,-1,
                                               recycle=bool(enabled))
                self.assertEqual(got['c'],c)
                self.assertEqual(got['origins'],origins)
                self.assertEqual(got['stats'],stats)
                self.assertEqual(len(got['trace']),len(log))
                for actual, expected in zip(got['trace'], log):
                    self.assertEqual(actual,expected)
                times.append(stats['cycles'])
            rows.append([offset,*times])
        with (root/'recycle-offsets.csv').open() as stream:
            reader = csv.reader(stream)
            self.assertEqual(next(reader), ['offset','fixed6','fixed8','recycle8'])
            self.assertEqual(rows, [list(map(int,r)) for r in reader])
