"""Data, timing, alignment and negative checks for the trace comparator."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import batch_pair
from pair_trace import PAGE, HEADER, collect, csv, demo, difference, fixture, parse

ROOT = PAGE.parent


class PairTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = demo()
        cls.base = cls.data[0]['rows']

    def test_grid(self):
        text = subprocess.check_output([ROOT/'build/retry-probe'],text=True)
        *lines,summary = text.splitlines()
        self.assertEqual(len(lines),1134)
        self.assertTrue(summary.startswith('total '))
        clocks = dual = transfers = 0
        for line in lines:
            key,pair,pause,release,_ = fixture(line)
            with self.subTest(index=key[-1]):
                run = collect(pair,pause,release)
                for row in run['rows']:
                    clocks += 1
                    dual += row[7]!='-'
                    transfers += int(row[2] in ('A','B','C') and row[5])+row[10]
        self.assertEqual((clocks,dual,transfers),(216108,3713,65830))

    def test_replay(self):
        data = PAGE.read_text().split('id="pairData">')[1].split('</script>')[0]
        self.assertEqual(json.loads(data),json.loads(json.dumps(self.data)))
        self.assertEqual([difference(self.base,r['rows']) for r in self.data],
                         [None,[547,'ready',1,0],[542,'byte',128,129],
                          [540,'coverage',542,540],None])
        self.assertEqual([r['finish'] for r in self.data],[674,674,674,658,674])
        self.assertEqual([r['publish'] for r in self.data],[538,538,538,536,538])
        self.assertEqual(self.data[3]['ready'],532)
        self.assertEqual(self.data[4]['target'],-1)
        self.assertEqual(self.data[4]['trials'][-1][-1],-1)
        for r,t,c,value in zip(self.data,[547,548,547],[563,567,563],[1,1,128]):
            accepted = [x for x in r['rows'] if x[5]]
            self.assertEqual(accepted[0][0],t)
            store = next(x for x in accepted if x[2]=='C')
            self.assertEqual((store[0],store[6]),(c,value))

    def test_coverage(self):
        self.assertEqual(difference(self.base,self.base[:-1]),[674,'coverage',674,None])
        self.assertEqual(difference(self.base[1:],self.base),[542,'coverage',543,542])
        self.assertEqual(parse(csv(self.base).replace('\n','\r\n')),self.base)
        for text in ('',HEADER,csv(self.base).replace(',128,',',x,',1),
                     csv(self.base[:3]+self.base[4:]),csv(self.base[:3]+self.base[2:]),
                     csv(self.base).replace(',128,',',256,',1),
                     csv(self.base).replace(',0,128,',',2,128,',1),
                     csv(self.base).replace(',A,',',?,',1),HEADER+'\n1,2'):
            with self.assertRaises(ValueError):
                parse(text)
        with self.assertRaises(ValueError):
            batch_pair.capture({},0,0,7,traces={})

    def test_cli(self):
        def invoke(*args):
            return subprocess.run(['python3','-B',ROOT/'tests/pair_trace.py',*args],
                                  capture_output=True,text=True)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(invoke('--export',d).returncode,0)
            for name,code in [('baseline',0),('late',0),('grant',1),('payload',1),('early',1),('missing',2)]:
                self.assertEqual(invoke('--compare',Path(d)/(name+'.csv')).returncode,code)
