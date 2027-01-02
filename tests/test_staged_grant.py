"""Compare the split budgets against full transfers and exact cutoffs."""
import subprocess
import unittest

import batch_pair
from decision_work import check_prefix, cost
from drain_sweep import READER, WIDE, SCALAR, workloads
from lookahead import finish
from staged_grant import capture, experiment, POLICIES, run, score, sync
from test_tile_forecast import rectangles, validate


class Staged(unittest.TestCase):
    def test_prefix(self):
        key,pair = next(workloads())
        for a in range(5):
            need = 14-min(a,2)
            for cap in range(need+2):
                rows,logs,report = run({key:pair},0,3,a,cap)
                self.assertEqual(logs[key],[(241,min(cap,need),0,1 if cap>=need else -1)])
                self.assertEqual(rows[key][0][2],241 if cap>=need else 242)
                outside,inside,mask,tables = report[key]
                self.assertEqual((outside,tables),(min(a,3),0))
                if cap>=need:
                    self.assertEqual((inside,mask),(2-min(a,2),7 if a>=3 else 3))

    def test_resume(self):
        key,(a,b) = next(workloads())
        # A single late grant. An incomplete count can be resumed even
        # when the prefix has not yet encountered a single set bit.
        for bits in ('0'*63+'1','1'+'0'*63,'10'*32):
            pairs = {key:(a,dict(b,read=bits))}
            fixed = capture(pairs,0,-1,3,matrix=True,drain=True)
            for ahead in (0,1,31,63,64):
                for cap in {0,max(0,63-ahead),64-ahead}:
                    rows,logs,report = run(pairs,0,2,ahead,cap)
                    self.assertEqual(rows,fixed)
                    self.assertEqual(report[key],(ahead,cap,int(ahead+cap==64),0))
                    self.assertEqual(logs[key][-1][1:],(cap,0,-1))

    def test_reader_tradeoff(self):
        cases = [
            ((2,2,(2,3,2),'1','10',READER[3],((2,2,3),(1,1,2))),
             [551,495,381],[419,378,378]),
            ((3,4,SCALAR,'10','10001',READER[2],(WIDE,WIDE)),
             [741,495,521],[578,570,578])]
        fixtures = dict(workloads())
        pairs = {k:fixtures[k] for k,_,_ in cases}
        for j,ch in enumerate(POLICIES):
            rows,logs,_ = run(pairs,0,ch,16)
            validate(pairs,0,0,rows)
            limited,trials,_ = run(pairs,0,ch,16,512)
            for k,needs,ends in cases:
                self.assertEqual(cost(logs[k]),needs[j])
                self.assertEqual(cost(trials[k]),min(512,needs[j]))
                self.assertEqual(finish(limited[k]),ends[j])

        # Both replays count all masks. Check both sides of every
        # threshold projected by the advance slider, including saturation.
        for a in range(65):
            for j,ch in enumerate(POLICIES):
                for delta in (-1,0):
                    limits = {k:needs[j]+16-min(a,sum(map(len,k[3:6])))+delta
                              for k,needs,_ in cases}
                    rows,logs,_ = run(pairs,0,ch,a,limits)
                    for k,_,ends in cases:
                        self.assertEqual(cost(logs[k]),limits[k])
                        self.assertEqual(finish(rows[k]),max(ends) if delta else min(ends))

    def test_partial_table(self):
        key = (3,4,SCALAR,'10','10001',READER[2],(WIDE,WIDE))
        pairs = {key:dict(workloads())[key]}
        fixed = capture(pairs,0,-1,3,matrix=True,drain=True)
        # Stop after each possible number of accesses in the first trial.
        copies = {i:pairs[key] for i in range(523)}
        rows,logs,report = run(copies,0,3,16,{i:i for i in copies})
        for i in copies:
            self.assertEqual(cost(logs[i]),min(i,521))
            if i<521:
                self.assertEqual(rows[i],fixed[key])
                self.assertEqual(logs[i][-1][-1],-1)
            else:
                self.assertEqual(finish(rows[i]),570)
                self.assertEqual(report[i],(16,74,7,7))
            if i:
                self.assertIn(report[i][1]-report[i-1][1],(0,1))
                for j in (2,3):
                    self.assertEqual(report[i][j] & report[i-1][j],report[i-1][j])

    def test_mixed(self):
        pairs = dict(rectangles())
        for pause,delay in ((0,0),(17,2),(64,8)):
            fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
            ref = capture(pairs,pause,delay,7,matrix=True,drain=True)
            validate(pairs,pause,delay,ref)
            for channels,ahead in ((0,5),(2,16),(3,192)):
                rows,logs,report = run(pairs,pause,channels,ahead,delay=delay)
                self.assertEqual(rows,ref)
                for k,(_,job) in pairs.items():
                    if len(job['a'])>2 or len(job['b'][0])>2:
                        self.assertEqual(report[k],(0,0,0,0))
                limits = {k:max(0,cost(log)-1) for k,log in logs.items()}
                trial = run(pairs,pause,channels,ahead,limits,delay)
                check_prefix(fixed,(rows,logs),trial[:2],limits)

    def test_contract(self):
        a,b = next(workloads())[1]
        for fields in ('512 2 -1','512 1 16','512 4 0','-1 3 16'):
            data = f'1\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 {fields}\n'
            data += batch_pair.request(a)+batch_pair.request(b)
            cmd = [batch_pair.EXE,'--staged-pair']
            result = subprocess.run(cmd,input=data,text=True,capture_output=True)
            self.assertEqual(result.returncode,1)
            self.assertRegex(result.stderr,'staged descriptor|decision budget')
        with self.assertRaises(ValueError):
            capture({},0,0,7,advance=0)

    def test_sweep(self):
        groups = [experiment(d,validate,verify=True) for d in (0,4)]
        sync(groups)
        for group,target in zip(groups,(44012,26974)):
            for series in group['series']:
                self.assertEqual(sum(n for needed,work,gain,n in series),25200)
            for a in range(65):
                for row in score(group,a,1000000):
                    self.assertEqual((row[3],row[5]),(0,target))
        self.assertEqual([r[5] for r in score(groups[0],16,512)],[29504,36779,40005])
