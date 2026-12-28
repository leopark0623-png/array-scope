"""All placements of zero to six holds among five advances."""
import itertools
import json
import subprocess
import unittest

from examples.masked import HERE, ROOT
from verify import edges, pins, replay


def schedules():
    for width in range(5,12):
        for active in itertools.combinations(range(width),5):
            yield ''.join('1' if t in active else '0' for t in range(width))


class HoldTest(unittest.TestCase):
    def test_all_placements(self):
        epoch = json.loads((HERE/'masked-case.json').read_text())['epochs'][0]
        self.sweep(epoch,'signed')
        self.sweep(dict(epoch,a=[[0]*3 for _ in range(2)],b=[[0]*2 for _ in range(3)]),'zero')

    def sweep(self,epoch,mode):
        masks = list(schedules())
        self.assertEqual(len(masks),924)
        traces = {}
        for start in range(0,len(masks),200):
            epochs = [dict(epoch,enable=m) for m in masks[start:start+200]]
            batch = dict(size=3,epochs=epochs)
            source = pins.vectors(batch)
            self.assertEqual(replay.decode(3,source),batch)
            packed = replay.drive(3,source)
            self.assertEqual(packed,edges.drive(batch))
            self.assertIsNone(edges.compare(batch,packed)['first'])
            records = iter(packed.splitlines()[1:])
            for e in epochs:
                mask = e['enable']
                lines = [edges.HEADER]
                for t in range(len(mask)+1):
                    for _ in range(9):
                        lines.append(str(t)+','+next(records).split(',',1)[1])
                traces[mask] = (pins.vectors(dict(size=3,epochs=[e])), '\n'.join(lines)+'\n')
            self.assertIsNone(next(records,None))
        subprocess.run(['node','tests/masked-holds.cjs',mode],cwd=ROOT,input=json.dumps(traces),
                       text=True,check=True,timeout=60)
