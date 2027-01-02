"""Test budget exhaustion before, between and inside candidate trials."""
import subprocess
import unittest

from batch_pair import EXE, capture, request
from decision_work import check_prefix, cost, experiment, measure, score, sync
from drain_sweep import workloads, READER, SCALAR, WIDE
from test_tile_forecast import rectangles, validate


class Budget(unittest.TestCase):
    def test_exact_cut(self):
        # Four grant queries and four period tests. Each query costs two
        # probes. For a one-bit mask, a period test costs two or one.
        k,pair = next(workloads())
        pairs = {k:pair}
        for indexed,need in ((False,16),(True,12)):
            for cap in range(need+2):
                rows,logs = measure(pairs,0,indexed,cap)
                self.assertEqual(logs[k],[(241,min(cap,need),0,1 if cap>=need else -1)])
                self.assertEqual(rows[k][0][2],241 if cap>=need else 242)

    def test_rejected_candidates(self):
        k = (3,4,(1,1,2),'0100011','10',READER[3],(SCALAR,WIDE))
        pairs = {k:dict(workloads())[k]}
        full = measure(pairs,0,True)
        self.assertEqual(full[1][k],[(311,265,115,0),(312,265,115,0),(313,8,0,1)])
        base = capture(pairs,0,-1,3,matrix=True,drain=True)
        for cap in (0,1,379,380,381,759,760,767,768,769):
            rows,logs = limited = measure(pairs,0,True,cap)
            check_prefix(base,full,limited,{k:cap})
            self.assertEqual(rows[k][0][2],314 if cap<768 else 313)
            self.assertEqual(cost(logs[k]),min(cap,768))

    def test_last_gain(self):
        # Each fixture loses its final event just below the sweep threshold.
        for indexed,r,u,probes,end,early in (
                (True,'11000',READER[2],551,578,570),
                (False,'10000',READER[3],2761,730,714)):
            prefix = (2,2) if indexed else (3,4)
            k = (*prefix,(2,1,2),r,'11000',u,(WIDE,WIDE))
            pairs = {k:dict(workloads())[k]}
            cap = probes+216
            for n,events,ok,finish in ((cap-1,215,-1,end),(cap,216,1,early)):
                rows,logs = measure(pairs,11,indexed,n)
                self.assertEqual(logs[k][0][1:],(probes,events,ok))
                self.assertEqual(max(rows[k][1][2:4]),finish)

    def test_varied_shapes(self):
        pairs = dict(rectangles())
        for pause,delay in ((0,0),(17,2),(64,8)):
            base = capture(pairs,pause,-1,3,matrix=True,drain=True)
            scan = measure(pairs,pause,False,delay=delay)
            index = measure(pairs,pause,True,delay=delay)
            validate(pairs,pause,delay,index[0])
            self.assertEqual(scan[0],index[0])
            for indexed,full in enumerate((scan,index)):
                for offset in (-1,0):
                    limits = {k:max(0,cost(log)+offset) for k,log in full[1].items()}
                    limited = measure(pairs,pause,indexed,limits,delay)
                    check_prefix(base,full,limited,limits)

    def test_bad_work_contract(self):
        a,b = next(workloads())[1]
        for mode,spec in ((7,'-1 1'),(7,'512 2'),(7,'0 -1'),(6,'512 1'),(7,'invalid')):
            data = f'1\n0 0 {mode} 1 1 1 1 1 1 1 1 1 3 2 3 {spec}\n'+request(a)+request(b)
            res = subprocess.run([EXE,'--work-pair'],input=data,text=True,capture_output=True)
            self.assertEqual(res.returncode,1)
            self.assertIn('decision',res.stderr)

    def test_tradeoff(self):
        data = experiment(verify=True)
        sync(data)
        for i,peak,spent,saved in ((0,2977,6046437,11242),(1,767,2074539,36277)):
            series = [group[i] for group in data]
            def total(cap):
                return tuple(map(sum,zip(*(score(s,cap) for s in series))))
            self.assertEqual(total(1000000),(0,3816,44012,spent))
            self.assertEqual(total(512)[2],saved)
            self.assertEqual(total(peak)[2],44012)
            self.assertLess(total(peak-1)[2],44012)
            self.assertEqual(total(0)[1:],(0,0,0))
