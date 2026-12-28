"""Independent arithmetic for every ordered subset of the signed corner tile."""
import json
import unittest
from collections import Counter

from examples.masked import HERE, matrices, stream
from test_stream import oracle
from verify import edges, masked, pins, replay


def load():
    return json.loads((HERE/'masked-data.js').read_text().split('=',1)[1].strip()[:-1])


class MaskedTest(unittest.TestCase):
    def test_analytic_residuals(self):
        # Zero extension adds 256 to each negative A. No clock simulation here.
        a,b = matrices()
        data = load()
        self.assertEqual(data['matrix'],[[sum(x*y for x,y in zip(row,col))
                                         for col in zip(*b)] for row in a])
        counts = Counter()
        self.assertEqual(len(data['residuals']),256)
        for mask in range(512):
            if not mask & 2:
                continue
            terms = [i for i in range(9) if mask & (1<<i)]
            error = [256*sum(b[k][c] for k in terms if a[r][k]<0)
                     for r in (3,4) for c in (3,4)]
            self.assertEqual(data['residuals'][str(mask)],error)
            counts[len(terms),'tried'] += 1
            counts[len(terms),'cell'] += int(not error[0])
            counts[len(terms),'tile'] += int(not any(error))
        for row in data['reduction']['counts']:
            for name in ('tried','cell','tile'):
                self.assertEqual(row[name],counts[row['depth'],name])
        self.assertEqual(data['reduction']['best'],[1,4,6])
        self.assertEqual(data['reduction']['decoy'],[1,2])
        self.assertEqual([counts[i,'tile'] for i in range(1,4)],[0,0,1])

    def test_stream_clock_mapping(self):
        trace = oracle(*matrices(),3,'snake',2,4,12,1,'101','001',-1)[2]
        self.assertEqual(trace,stream(edges.ROOT/'build'/'arrayscope')['trace'])
        corners = [e['cycle'] for e in trace if e['tile']==2 and e['phase'] in ('mac','stall')]
        self.assertEqual([None]+corners,load()['absolute'])
        self.assertEqual(trace[100]['step'],1)
        self.assertEqual(trace[101]['phase'],'stall')

    def test_first_and_last(self):
        data = load()
        self.assertEqual((data['cycles'],data['samples'],data['mismatches']),(159,549,25))
        self.assertEqual((data['issue']['cycle'],data['first']['clock']),(100,34))
        self.assertEqual([data['issue']['sources'][p]['accepted'] for p in 'AB'],[66,21])
        for v in data['variants']:
            t = v['trial']
            self.assertEqual(masked.signature(t),(0,0,v['terms'].index(1),-128,2,512))
            self.assertEqual(len(t['frames'][-1][4]),3 if v['key']=='decoy' else 0)
            self.assertFalse(edges.compare(t['case'],edges.drive(t['case']))['first'])
        original = data['variants'][0]['trial']
        i = original['first']['clock']
        self.assertEqual(data['absolute'][i],100)
        self.assertEqual(data['clocks'][i],34)
        self.assertEqual(original['frames'][i][2:],original['frames'][i+1][2:])
        self.assertEqual(original['frames'][i+1][1],'0')

    def test_replay(self):
        case = json.loads((HERE/'masked-case.json').read_text())
        source = (HERE/'masked-pins.txt').read_text()
        self.assertEqual(replay.decode(3,source),case)
        self.assertEqual(pins.verify_boundary(case,source),replay.drive(3,source))
        raw = (HERE/'masked-observed.csv').read_text()
        self.assertEqual(edges.compare(case,raw),load()['variants'][2]['trial'])
        witness = json.loads((HERE/'masked-witness.json').read_text())
        self.assertEqual(edges.validate(witness['case']),35)
        self.assertEqual(witness['first'],load()['first'])
        with self.assertRaises(ValueError):
            edges.compare(case,raw.rstrip().rsplit('\n',1)[0])

    def test_reject_invalid_search(self):
        data = load()
        t = data['variants'][2]['trial']
        with self.assertRaisesRegex(ValueError,'visible'):
            masked.search(data['variants'][1]['trial'],edges.drive)
        with self.assertRaisesRegex(ValueError,'no fully masked'):
            masked.search(t,edges.drive)
        epoch = t['case']['epochs'][0]
        for bad in ([],[1,1],[2,0],[3],[-1]):
            with self.assertRaises(ValueError):
                masked.project(3,epoch,bad)
        epoch['enable'] = '1'
        with self.assertRaisesRegex(ValueError,'incomplete'):
            masked.search(t,edges.drive)
        epoch.update(a=[[1]*11],b=[[1]]*11,enable='1'*11)
        with self.assertRaisesRegex(ValueError,'depth'):
            masked.search(t,edges.drive)
