"""Due-time order, circular boundary, identity and timing regressions."""
import itertools
import json
import subprocess
import sys
import unittest

from latency_order import analyse
from examples import order_replay as replay
from examples.fixed_bank import BATCH, predict


class Order(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['make','build/flight','build/free-slot'],check=True,stdout=subprocess.PIPE)

    def test_wrap_and_ties(self):
        self.assertEqual(analyse([1,1,5]),dict(reversals=[2],padded=[4,3,5],added=5))
        self.assertEqual(analyse([2,1,1])['reversals'],[])
        self.assertEqual(analyse([64])['padded'],[64])
        self.assertEqual(analyse([1]*63+[64])['padded'],list(range(63,0,-1))+[64])

    def test_all_short_tables(self):
        for n in range(1,7):
            for raw in itertools.product(range(1,5),repeat=n):
                # Every candidate must respect every preceding due clock.
                ref = [max(raw[(i-k)%n]-k for k in range(n)) for i in range(n)]
                result = analyse(raw)
                self.assertEqual(result['padded'],ref)
                self.assertEqual(result['added'],sum(ref)-sum(raw))
                self.assertEqual(analyse(ref),dict(reversals=[],padded=ref,added=0))

    def test_invalid(self):
        for invalid in (None,[],[1]*65,[0],[65],[1,True],[1.5],['3'],'3'):
            with self.assertRaises(ValueError):
                analyse(invalid)
        for mask,delay,rule in [('0',1,'all'),('01a',1,'all'),('1',0,'first'),('1',5,'any')]:
            with self.assertRaises(ValueError):
                predict(mask,delay,rule,False)
        for arg in ('1,,2','-1','65',''):
            r = subprocess.run([sys.executable,'latency_order.py',arg],capture_output=True)
            self.assertEqual((r.returncode,r.stdout),(2,b''))

    def test_cli(self):
        cli = [sys.executable,'latency_order.py','1,1,5']
        self.assertEqual(json.loads(subprocess.check_output(cli)),analyse([1,1,5]))
        self.assertEqual(subprocess.check_output(cli+['--emit']),b'4,3,5\n')

    def test_batch_mode(self):
        bad = subprocess.run([BATCH,'--typo'],capture_output=True)
        self.assertEqual(bad.returncode,2)
        # The first reply is due exactly on the second reset. Reset wins.
        out = subprocess.check_output([BATCH,'--fixed'],input='1 11 9 19\n',text=True)
        rows = [tuple(map(int,line.split())) for line in out.splitlines()]
        self.assertEqual(rows,[predict('1',11,rule,flag) for rule in ('first','all')
                               for flag in (False,True)])
        self.assertEqual(rows[0][6:],(9,21,19,30))

    def test_late_reversal(self):
        raw = [24]*64
        raw[17] = 60
        pair = replay.compare('1',raw)
        self.assertTrue(all(r[2] < r[4] for r in pair['rows'][:6]))
        self.assertEqual(pair['rows'][6],[1,209,269,211,235])
        self.assertEqual(pair['commit'],[481,445])
        self.assertEqual(replay.compare('1',analyse(raw)['padded'])['commit'],[619,619])
        self.assertEqual(replay.compare('1',[24])['commit'],[445,445])

    def test_response_identity(self):
        g = dict(cycle=1,generation=3,grants=[[0,0,0,-1]],tile=0,step=0)
        r = dict(response=dict(ready=True,issued=1),cycle=2)
        for rows in ([g],[r],[g,r,r]):
            with self.assertRaises(AssertionError):
                replay.events(dict(trace=rows))
