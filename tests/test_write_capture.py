"""Test the recorder against whole C++ captures and an independent event table."""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import unittest

from examples import write_capture as study
from verify.write_capture import WIRING, baseline, diagnose

DEMO = study.DEMO


class WriteCaptureTests(unittest.TestCase):
    def test_cost(self):
        labels = WIRING[8]
        self.assertEqual(sum(x.bit_count() for x in labels),34)
        self.assertEqual(max(sum(x>>bit & 1 for x in labels) for bit in range(8)),5)
        # With 11 two-tap labels on 8 bits, even the most balanced
        # degree sequence has more paths and edges than unordered ends.
        q,r = divmod(22,8)
        self.assertGreater(11 + (8-r)*q*(q-1)//2 + r*q*(q+1)//2,28)
        searches = study.bounds()
        self.assertEqual(searches['location'][11],21000)
        # Positive controls for both search modes.
        for width in (6,8):
            values = sorted(set(WIRING[width]))
            self.assertEqual(len(values),12)
            self.assertTrue(study.extend((),values,width==8,defaultdict(int)))

    def test_replay(self):
        cases = list(study.scenarios())
        for control in (DEMO,'1'*10+'0','0010'*10,'0'*245+'1'*10+'0'):
            runs = []
            for j in range(0,len(cases),32):
                runs.extend(study.captures(control,cases[j:j+32],extended=True))
            for run in runs:
                for row,byte in zip(run['low'],run['packed'],strict=True):
                    expected = 0
                    while row:
                        expected ^= WIRING[8][(row&-row).bit_length()-1]
                        row &= row-1
                    self.assertEqual(byte,expected)
            report = study.campaign(control,runs)
            for width,mixed,ambiguous,unique in [(5,63,19,13),(6,0,0,15),(8,0,0,258)]:
                self.assertEqual(report[width],dict(mixed=mixed,ambiguous_flips=ambiguous,
                    unique_pairs=unique,flips=width*(len(control)+1)))

    def test_every_byte(self):
        # Build the map by walking every multiply, independent of decoder windows.
        clocks = [i for i,ch in enumerate(DEMO,1) if ch=='1']
        active = defaultdict(list)
        for z in range(16):
            for q in range(4):
                active[clocks[z//4+z%4+q]].append(z)
        clean = baseline(DEMO,8)
        for t,start in enumerate(clean):
            table = {start^(1<<i):dict(kind='recorder',bit=i) for i in range(8)}
            for n in (1,2):
                for group in combinations(active[t],n):
                    word = start
                    for z in group:
                        word ^= WIRING[8][z]
                    self.assertNotIn(word,table)
                    self.assertNotEqual(word,start)
                    table[word] = dict(kind='write',cells=[list(divmod(z,4)) for z in group])
            for word in range(256):
                data = bytearray(clean)
                data[t] = word
                result = diagnose(DEMO,8,data)
                status = 'unique' if word in table else 'match' if word==start else 'unexplained'
                self.assertEqual(result['status'],status)
                self.assertEqual(result['causes'],[table[word]] if word in table else [])

    def test_outside_contract(self):
        # Two recorder flips can look exactly like writes at (0,0) and (1,1).
        clean,pair = study.captures(DEMO,[(0,()),(2,(0,5))],extended=True)
        damaged = study.flip(study.flip(clean['packed'],3,1),3,3)
        self.assertEqual(damaged,pair['packed'])
        self.assertEqual(diagnose(DEMO,8,damaged)['causes'][0]['kind'],'write')
        self.assertEqual(diagnose(DEMO,8,study.flip(damaged,4,2))['status'],'unexplained')
        self.assertEqual(study.flip(bytes(clean['trace']),3,1),bytes(pair['trace']))

    def test_errors(self):
        for w in (4,7,9,True,6.0):
            with self.assertRaises(ValueError):
                baseline(DEMO,w)
        for control in ('','1'*10,DEMO+'X','1'*10+'0'*247):
            with self.assertRaises(ValueError):
                baseline(control,8)
        for bad in (bytes(14),bytes(16),bytes([32])*15,[1]*15):
            with self.assertRaises(ValueError):
                diagnose(DEMO,5,bad)

    def test_cli(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)/'sample'
            cmd = [sys.executable,'-B']
            subprocess.run(cmd+['examples/write_capture.py','--example',dest],
                           cwd=study.ROOT,check=True)
            def check(w,name,rc):
                result = subprocess.run(cmd+['-m','verify.write_capture',DEMO,
                    dest/f'{name}-{w}.bin','--width',str(w)],cwd=study.ROOT,capture_output=True)
                self.assertEqual(result.returncode,rc)
                if rc!=2:
                    return json.loads(result.stdout)
            for w in (5,6,8):
                self.assertEqual(check(w,'clean',0)['status'],'match')
                for name in ('pair','recorder'):
                    obs = check(w,name,1)
                    self.assertEqual(obs['clocks'],[3])
                    self.assertEqual(obs['status'],'ambiguous' if w==5 else 'unique')
                (dest/f'clean-{w}.bin').write_bytes(bytes(258))
                check(w,'clean',2)


if __name__=='__main__':
    unittest.main()
