"""Exhaust all single-byte edits, using independent packed and matrix drivers."""
import copy
import json
import random
import subprocess
import unittest

from examples.masked import HERE, ROOT
from verify import edges, pins, replay


class CaptureImport(unittest.TestCase):
    def test_every_byte(self):
        ref = json.loads((HERE/'masked-case.json').read_text())
        base = ref['epochs'][0]
        sweep = []
        for port in ('a', 'b'):
            for i, row in enumerate(base[port]):
                for j, old in enumerate(row):
                    epochs = []
                    for value in range(-128,128):
                        e = copy.deepcopy(base)
                        e[port][i][j] = value
                        epochs.append(e)
                    batch = dict(size=3, epochs=epochs)
                    source = pins.vectors(batch)
                    packed = replay.drive(3,source)
                    self.assertEqual(packed, edges.drive(batch))
                    self.assertIsNone(edges.compare(batch,packed)['first'])
                    # The reset at each epoch lets us renumber each independent CSV.
                    records = packed.splitlines()[1:]
                    for idx, e in enumerate(epochs):
                        rows = [edges.HEADER]
                        for line in records[idx*54:(idx+1)*54]:
                            t, rest = line.split(',',1)
                            rows.append(f'{int(t)-idx*6},{rest}')
                        csv = '\n'.join(rows)+'\n'
                        fixed = edges.compare(ref,csv)['mismatches']
                        self.assertEqual(bool(fixed),idx-128!=old)
                        drive = pins.vectors(dict(size=3, epochs=[e]))
                        lane = i if port=='a' else j
                        sweep.append([drive,csv,fixed,dict(clock=1+i+j, lane=lane,
                            bus='west' if port=='a' else 'north',old=old,value=idx-128)])
        self.assertEqual(len(sweep),3072)
        subprocess.run(['node','tests/masked-sweep.cjs'],cwd=ROOT,input=json.dumps(sweep),
                       text=True,check=True,timeout=60)

    def test_simultaneous_changes(self):
        rng = random.Random(177)
        base = json.loads((HERE/'masked-case.json').read_text())
        cases = []
        for n in range(128):
            edited = copy.deepcopy(base)
            e = edited['epochs'][0]
            for row in e['a'] + e['b']:
                for i in range(len(row)):
                    row[i] = (-128, 127, 0)[n] if n < 3 else rng.randrange(-128,128)
            drive = pins.vectors(edited)
            csv = replay.drive(3,drive)
            self.assertIsNone(edges.compare(edited,csv)['first'])
            cases.append([drive,csv,edges.compare(base,csv)['mismatches']])
        subprocess.run(['node','tests/masked-sweep.cjs','multi'],cwd=ROOT,
                       input=json.dumps(cases),text=True,check=True,timeout=60)
