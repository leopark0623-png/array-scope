"""Coverage and explicit limits of a nine-bit event recording."""
import itertools
import json
import subprocess
import sys
import unittest

from examples.mac_loss import HERE, ROOT, jobs
from verify import edges, pins
from verify.mac_events import compare, explain, signature


def capture(case):
    source = pins.vectors(case)
    return subprocess.check_output([ROOT/'build/replay',str(case['size']),'--commits'],
                                   text=True,input=source,timeout=15)


class Events(unittest.TestCase):
    def test_extreme_and_interrupted(self):
        for p in (1,2,4,16):
            def tile(h,w,k,mask):
                return dict(a=[[-128]*k for _ in range(h)],b=[[-128]*w for _ in range(k)],
                            enable=mask)
            cases = [tile(p,p,1,'1'),tile(1,p,1,''),tile(1,1,1,'00'),
                     tile(1,p,128,'10'*(127+p)),tile(p,p,31,'1'*31+'00')]
            case = dict(size=p,epochs=cases)
            recording = capture(case)
            self.assertIsNone(compare(case,recording)['first'])
            # With uniformly positive products, sum changes independently
            # identify the exact set of cells that committed.
            expected = []
            for _,action,_,grid in edges.expected(case):
                totals = [pe[4] for pe in grid]
                if action=='R':
                    previous = totals
                ids = [i for i,x in enumerate(totals) if x!=previous[i]]
                expected.append(signature(ids))
                previous = totals
            self.assertEqual([int(x,16) for x in recording.splitlines()],expected)

    def test_every_single_and_pair(self):
        full = {i:30-i//16-i%16 for i in range(256)}
        self.assertEqual(signature(full),0)
        for index in full:
            issue = explain(16,full,signature(full.keys()-{index}))
            self.assertEqual((issue['row'],issue['col'],issue['term']),
                             (*divmod(index,16),full[index]))
        for a,b in itertools.combinations(full,2):
            issue = explain(16,full,signature(full.keys()-{a,b}))
            self.assertEqual(issue['verdict'],'inconsistent with one missing MAC')

    def test_alias(self):
        expected = {0:2,1:1,2:1,3:0}
        self.assertEqual(signature({0,1,2}),signature({3}))
        self.assertEqual(explain(2,expected,signature({3}))['row'],1)
        self.assertIsNone(explain(2,expected,signature([])))
        self.assertNotIn('row',explain(3,{0:0},3))

    def test_reset_hold_and_malformed(self):
        case = dict(size=1,epochs=[dict(a=[[0]],b=[[0]],enable='01')])
        self.assertEqual(capture(case),'000\n000\n100\n')
        self.assertIsNone(compare(case,'000\r\n000\r\n100\r\n')['first'])
        for t in range(2):
            rows = ['000','000','100']
            rows[t] = '100'
            result = compare(case,'\n'.join(rows)+'\n')
            self.assertEqual(result['first']['clock'],t)
            self.assertNotIn('row',result['first'])
        for bad in ['','000\n','000\n000\n100','000\n000\n100\n\n',
                    '000\n0F0\n100\n','000\n200\n100\n','000\n000\n1x0\n']:
            with self.assertRaises(ValueError):
                compare(case,bad)
        result = subprocess.run([ROOT/'build/replay','1','--commits'],
                                input=pins.vectors(case)+'0\n',text=True,capture_output=True,timeout=10)
        self.assertEqual((result.returncode,result.stdout),(2,''))

    def test_example_cli(self):
        cmd = [sys.executable,'-B','-m','verify.mac_events','3',HERE/'mac-loss-pins.txt']
        res = subprocess.run([*cmd,HERE/'mac-loss-trace.txt'],cwd=ROOT,capture_output=True,timeout=10)
        self.assertEqual(res.returncode,1,res.stderr)
        result = json.loads(res.stdout)
        self.assertEqual(result['mismatches'],1)
        self.assertEqual([result['first'][x] for x in ('clock','row','col','term')],[5,1,2,0])
        bad = subprocess.run([*cmd,HERE/'mac-loss-pins.txt'],cwd=ROOT,capture_output=True,timeout=10)
        self.assertEqual(bad.returncode,2)
        self.assertNotIn(b'Traceback',bad.stderr)

    def test_population(self):
        data = json.loads((HERE/'mac-loss-data.js').read_text().split('=',1)[1].strip()[:-1])
        self.assertEqual([x['name'] for x in data],[name for name,_ in jobs()])
        for row in data:
            n = row['counts']
            self.assertEqual(n['cases'],row['h']*row['k']*row['w'])
            self.assertEqual(n['cases'],n['next']+n['retire'])
            self.assertEqual(n['cases'],n['zero']+n['sumChanges'])
            self.assertEqual(n['cases'],n['planned']+n['untapped']+n['masked'])
            self.assertEqual(n['cases'],n['fixed']+n['fixedUntapped']+n['fixedMasked'])
            self.assertLessEqual(n['neighbor'],n['fixedMasked'])
            self.assertEqual(n['cases'],n['signature'])
