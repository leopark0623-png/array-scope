from itertools import product
import json
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from examples.receiver import choices,graph
from verify.receiver import ROOT,Ledger,IDLE,RESET,check,decode,encode,reference,replay,vectors

LOW = (0,0,0,1,-1,0)
HIGH = (0,1,1,1,-1,0)
WAIT = (0,-1,0,0,0,0)
TAKE = (0,-1,0,0,0,1)


class ReceiverTest(unittest.TestCase):
    def test_simultaneous(self):
        stream = [LOW,(0,1,1,1,0,1),IDLE,(0,-1,0,0,1,1),IDLE]
        expected = [(1,0,0,0),(2,0,2,1),(2,0,2,0),(0,0,0,2),(0,0,0,0)]
        self.assertEqual(list(reference(stream)),expected)
        self.assertEqual(replay(stream),encode(expected))

    def test_repeated_reset_and_reuse(self):
        stream = [LOW,WAIT]+[RESET]*256+[WAIT,TAKE,LOW,TAKE]
        result = list(decode(replay(stream),4))
        self.assertEqual(result[-4:],[(1,1,0,0),(0,0,0,0),(1,0,0,0),(0,0,0,1)])
        check(stream,encode(result))

    def test_out_of_order(self):
        stream = [LOW,HIGH,(0,-1,0,0,1,1),WAIT,TAKE]
        self.assertEqual([r[-1] for r in decode(replay(stream),4)],[0,0,2,0,1])
        check(stream,replay(stream))

    def test_illegal_producer(self):
        for stream in ([TAKE],[LOW,LOW],[HIGH],[LOW,(0,0,1,1,0,1)],
                       [LOW,WAIT,IDLE],[(0,0,0,0,-1,0),IDLE],
                       [(1,0,0,0,-1,0)],[(0,-1,0,1,-1,0)],[LOW,HIGH,TAKE,TAKE]):
            with self.subTest(stream=stream), self.assertRaises(ValueError):
                list(reference(stream))

    def test_driver_errors(self):
        for data in ('','0 0 -1 0 0 0 1','0 0 0 0 2 -1 0','0 0 2 0 1 -1 0',
                     '0 0 -1 0 0 -1 0 x','0 0 x 0 0 -1 0',encode([LOW])+encode([LOW])):
            self.assertEqual(subprocess.run([ROOT/'build/receiver'],input=data,text=True,
                                            capture_output=True).returncode,2)

    def test_full_capture(self):
        pins = [LOW,WAIT,TAKE,IDLE]
        text = replay(pins)
        for bad in ('',text[:-5],text+'4 0 0 0 0\n',text.replace('1 1','1 X'),
                    text.replace('2 0','1 0'),text.replace('3 0 0 0 0','3 0 0 0 1')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check(pins,bad)
        with self.assertRaisesRegex(ValueError,'clock 1 write expected 0 got 1'):
            check(pins,text.replace('1 1 0 0 0','1 1 0 0 1'))

    def test_enumeration(self):
        count,paths = graph()
        self.assertEqual((count,len(paths)),(105,540))
        # Independently try every encoding at a representative of each state.
        seen = set()
        for path in paths:
            start = tuple(path[:-1])
            if start in seen:
                continue
            seen.add(start)
            state = Ledger()
            for pins in start:
                state,_ = state.step(pins)
            legal = set()
            for pins in product(range(2),range(-1,2),range(2),range(2),range(-1,2),range(2)):
                try:
                    state.step(pins)
                except ValueError:
                    continue
                legal.add(pins)
            self.assertEqual(legal,set(choices(state)))
        self.assertEqual(len(seen),count)

    def test_export(self):
        with TemporaryDirectory() as folder:
            target = Path(folder)/'input.txt'
            cmd = [sys.executable,'-B','-m','verify.receiver','export','examples/shadow-control.json',
                   'examples/shadow-plan.json','--slots','2',str(target)]
            subprocess.run(cmd,cwd=ROOT,check=True)
            job = json.loads((ROOT/'examples/shadow-control.json').read_text())
            self.assertEqual(target.read_text(),encode(vectors(job)))
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True).returncode,2)
            pins = list(decode(target.read_text(),6))
            check(pins,replay(pins))
