"""Lost origins, clipped tiles, reset-drain overlap and malformed captures."""
from itertools import combinations
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples import tile_origin as study
from examples.mutations import replace_once
from verify.tile_origin import FRAMES, MODES, diagnose, template

ROOT = study.ROOT


class TileOriginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clean,cls.events = study.captures()

    def test_groups(self):
        counts = [(1,120,65),(3,1650,3442),(14,1680,3442)]
        for mode,(clean,flips,writes) in zip(MODES,counts,strict=True):
            summary = study.compare(self.clean,self.events,mode)
            self.assertEqual(summary,dict(clean=clean,recorder=flips,write=writes,total=5136))
        self.assertEqual(len(self.events),3442)
        self.assertEqual(sum(len(e[2])==1 for e in self.events),14*11*4+2*63)
        self.assertEqual([i for i,f in enumerate(FRAMES) if f.aborted],[0,8])
        self.assertEqual(sum(e[1]==14 for e in self.events),12)

    def test_distance(self):
        groups = set(map(bytes,self.clean))
        self.assertEqual(len(groups),5)
        self.assertEqual(min(sum(x!=y for x,y in zip(a,b)) for a,b in combinations(groups,2)),5)
        tags = [f.tag('protected') for f in FRAMES if f.width==f.height==4]
        self.assertEqual(len(tags),8)
        self.assertTrue(all(0<=tag<64 for tag in tags))
        self.assertEqual(min((a^b).bit_count() for a,b in combinations(tags,2)),3)
        # Six identical bodies need distance three. With five bits, parity
        # extension forces total distance >= 60 but at most 54.
        self.assertEqual(self.clean.count(self.clean[1]),6)
        self.assertGreater(4*15,6*3*3)

    def test_bad_reset(self):
        # Compile a copy with only pending-product cancellation removed.
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            header = (ROOT/'build'/'deferred_mesh.hpp').read_text()
            (d/'deferred_mesh.hpp').write_text(replace_once(header,'for (int& x : pending) x = 0;',''))
            exe = d/'mutant'
            subprocess.run(shlex.split(os.environ.get('CXX','c++'))+
                           ['-std=c++17','-I',str(d),'-Ibuild','tests/tile_origin.cpp','-o',exe],
                           cwd=ROOT,check=True)
            run = subprocess.run([exe],text=True,stdout=subprocess.DEVNULL,
                                 stderr=subprocess.PIPE,timeout=20)
            self.assertEqual(run.returncode,2)
            self.assertIn('injection at 14 leaked to clock 16, expected byte 9, got 27',run.stderr)

    def test_boundaries(self):
        for i,f in enumerate(FRAMES):
            ref = template(i,'protected')[0]
            self.assertEqual(ref[1:],bytes(self.clean[i][1:]))
            for word in range(256):
                result = diagnose(bytes([word])+ref[1:])
                fits = [j for j,g in enumerate(FRAMES) if self.clean[i]==self.clean[j]
                        and (word^g.tag('protected')).bit_count()<=1]
                self.assertEqual([c['attempt'] for c in result['candidates']],fits)
                self.assertEqual(result['status'],'unique' if fits else 'unexplained')
        # Two reset-bit flips turn rank 2 into a one-bit neighbor of rank 3.
        raw = bytearray(template(2,'protected')[0])
        raw[0] ^= 3
        self.assertEqual(diagnose(raw)['candidates'],[dict(attempt=4,tile=3,aborted=False,
                                                          kind='recorder',clock=0,bit=2)])
        raw[1] ^= 1
        self.assertEqual(diagnose(raw)['status'],'unexplained')
        for bad in (bytes(14),bytes(16),[0]*15,None):
            with self.assertRaises(ValueError):
                diagnose(bad)
        with self.assertRaises(ValueError):
            diagnose(bytes(15),'bad')

    def test_cli(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)/'demo'
            cmd = [sys.executable,'-B']
            subprocess.run(cmd+['examples/tile_origin.py','--example',dest],cwd=ROOT,check=True)
            self.assertEqual(len(list(dest.iterdir())),9)
            def decode(mode,kind,rc):
                proc = subprocess.run(cmd+['-m','verify.tile_origin',dest/f'{mode}-{kind}.bin',
                                           '--mode',mode],cwd=ROOT,capture_output=True)
                self.assertEqual(proc.returncode,rc)
                if rc!=2:
                    return json.loads(proc.stdout)['candidates']
            self.assertEqual(len(decode('raw','write',1)),6)
            self.assertEqual(len(decode('binary','recorder',1)),4)
            self.assertEqual(decode('protected','write',1)[0]['cells'],[[0,4],[1,5]])
            self.assertEqual(decode('protected','clean',0)[0]['attempt'],2)
            (dest/'raw-clean.bin').write_bytes(bytes(16))
            decode('raw','clean',2)


if __name__=='__main__':
    unittest.main()
