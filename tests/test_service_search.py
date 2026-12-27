from dataclasses import replace
from itertools import permutations
import subprocess
import unittest
import sys

from examples.service_search import (BINARY, DESIGNS, REQUESTS, RESPONSES, audit,
                                     baseline, clocks, decode, replay, setting, summarize)


class Search(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = baseline()
        cls.original = (2,'Head','101','0011')
        cls.winner = (2,'Head','101','1010')
        cls.lines = clocks([cls.original, cls.winner])

    def test_space(self):
        for source, masks in [('101',REQUESTS),('0011',RESPONSES)]:
            self.assertEqual(set(masks), {''.join(x) for x in permutations(source)})
        self.assertEqual(len(set(DESIGNS)),72)

    def test_bound(self):
        results = [summarize(line) for line in self.lines]
        self.assertEqual([v['worst'] for v in results], [151,152,148,149,150,141,142,143,144,145])
        self.assertEqual([v['misses'] for v in results[:5]], [506,348,1535,915,442])
        self.assertEqual(sum(v['misses'] for v in results[5:]),0)
        self.assertEqual(results[-1]['pair'],[30,44])

    def test_prefix_closure(self):
        rows = dict(decode(self.lines[1]))
        first = range(rows[()])
        self.assertEqual(set(rows), {()} | {(a,) for a in first} |
                         {(a,b) for a in first for b in range(a+1,rows[a,])})
        self.assertIn((51,111),rows)
        self.assertNotIn((51,111),dict(decode(self.lines[6])))
        self.assertEqual(rows[63,98],152)

    def test_collision(self):
        def witness(mask):
            cfg = replace(setting((2,'Head','101',mask),1), resets=(63,98))
            return replay(self.src,cfg)[0]
        old, rotated, spread = map(witness,('0011','0110','1010'))
        self.assertEqual([old.joint,rotated.joint,spread.joint],[152,147,142])
        self.assertEqual([old.publish,rotated.publish,spread.publish],[92]*3)
        self.assertEqual([old.replies[1][0],spread.replies[1][0]],[26,24])
        self.assertEqual([old.deliveries[1],spread.deliveries[1]],[31,26])
        self.assertIn((98,5,0,1),old.replies)
        self.assertIn((98,6,0,1),spread.replies)

    def test_outside_bound(self):
        args = [sys.executable,'-B',str(BINARY.parents[1]/'examples/service_search.py'),
                '--replay','2','Head','101','1010','4','30','44']
        for suffix,end in [([],145), (['--third','76'],170)]:
            proc = subprocess.run(args+suffix, text=True,capture_output=True,check=True)
            self.assertTrue(proc.stdout.strip().endswith('joint '+str(end)))
        proc = subprocess.run(args+['--third','44'], text=True,capture_output=True)
        self.assertEqual(proc.returncode,2)

    def test_bad_rows(self):
        line = self.lines[0]
        for bad in ('', '91', '1001', '92 0', line.rsplit(' ',1)[0], line+' 142'):
            with self.assertRaises(ValueError):
                list(decode(bad))
        words = line.split()
        words[2] = str(int(words[2])+1)
        with self.assertRaisesRegex(ValueError,'92|Head'):
            audit((self.original,0,' '.join(words)))

    def test_bad_inputs(self):
        for row in ('', '2 1 101 0011 -1', '2 1 101 1111 1', '3 2 011 1001 5',
                    '2 1 1X1 0011 0','2 0 110 0011 1','4 1 110 0101 0','3 2 011'):
            proc = subprocess.run([BINARY,'--windows'],text=True,capture_output=True,
                                  input='1 2 3 4 5 6 7 8 '+row)
            self.assertEqual(proc.returncode,2)
        for p in (-1,True,5):
            with self.assertRaises(ValueError):
                setting(self.winner,p)
