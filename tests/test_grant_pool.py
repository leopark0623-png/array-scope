"""Check bounded storage, rollback and allocation without future information."""
import subprocess
import unittest

import batch_pair
from decision_work import FULL, check_prefix
from drain_sweep import SCALAR, WIDE, READER, workloads
from grant_pool import (capture, choose, curve, eligible, experiment, finish,
                        holdout, measure, ORDERS, run, sync, widths)
from staged_grant import run as staged
from test_tile_forecast import rectangles, validate


class Pool(unittest.TestCase):
    def test_one_more_byte(self):
        fixtures = dict(workloads())
        a = (2,2,(2,3,2),'1','10',READER[3],((2,2,3),(1,1,2)))
        b = (3,4,SCALAR,'10','10001',READER[2],(WIDE,WIDE))
        pairs = {k:fixtures[k] for k in (a,b)}
        for policy,space,selected,end in ((9,29,3,570),(9,30,7,578),(11,30,3,570)):
            rows,logs,info = run(pairs,0,policy,space)
            self.assertEqual(finish(rows[b]),end)
            self.assertEqual(info[b][4:],(selected,7 if selected==3 else 30))
            self.assertEqual(logs[b][-1][-1],-1 if end==578 else 1)
        for space,end in ((1,419),(2,378),(44,378)):
            self.assertEqual(finish(run(pairs,0,11,space)[0][a]),end)

    def test_widths(self):
        k,(left,right) = next(workloads())
        # Force three independent 64-byte slices and both endpoints.
        bits = ['10'*32,'100'*21+'0','0'*63+'1']
        job = dict(right,read=bits[0],write=bits[1],reader_ready=bits[2])
        pairs = {i:(left,job) for i in range(193)}
        limits = {i:i for i in pairs}
        ref = staged(pairs,0,3,16)
        for p,order in enumerate(ORDERS[:3],8):
            rows,logs,report = run(pairs,0,p,limits,FULL)
            self.assertEqual(rows,ref[0])
            self.assertEqual(logs[192],ref[1][192])
            for i in pairs:
                self.assertEqual(report[i][4:],(sum(1<<j for j in order[:i//64]),(i//64)*64))
        self.assertEqual(report[192][3],7)

    def test_mixed(self):
        pairs = dict(rectangles())
        fixed = capture(pairs,0,-1,3,matrix=True,drain=True)
        ref = capture(pairs,0,0,7,matrix=True,drain=True)
        validate(pairs,0,0,ref)
        limits = {k:(37*i)%193 for i,k in enumerate(pairs)}
        for advance in (0,16,192):
            full = run(pairs,0,11,limits,FULL,advance)
            self.assertEqual(full[0],ref)
            for k,report in full[2].items():
                mask = choose(widths(k),ORDERS[3],eligible(k,advance),limits[k])
                self.assertEqual(report[4],mask)
                self.assertLessEqual(report[5],limits[k])
                if max(k[2][::2])>2:
                    self.assertEqual(report,(0,0,0,0,0,0))
            budgets = {k:(i*59)%700 for i,k in enumerate(pairs)}
            limited = run(pairs,0,11,limits,budgets,advance)
            check_prefix(fixed,full[:2],limited[:2],budgets)
            for k,r in limited[2].items():
                self.assertEqual(r[4:],full[2][k][4:])
                self.assertFalse(r[3] & ~full[2][k][3])

    def test_unread_suffix(self):
        # At advance 4 the two descriptors have identical visible prefixes.
        _,(a,b) = next(workloads())
        jobs = {s:(a,dict(b,read='1111'+s,write='10',reader_ready='01'))
                for s in ('1111','0000')}
        for ahead,expected in ((4,[3,3]),(8,[2,3])):
            _,_,info = run(jobs,0,11,10,0,ahead)
            self.assertEqual([r[4] for r in info.values()],expected)
            self.assertTrue(all(r[3]==0 for r in info.values()))

    def test_unseen_store(self):
        masks = ('100011','1'*17,'0'*47+'1')
        pairs = {k:v for k,v in holdout() if k[3:6]==masks}
        self.assertEqual(len(pairs),1)
        key = next(iter(pairs))
        for space,mask,need,end in ((16,1,496,431),(17,2,552,479),
                                    (23,3,530,479),(57,3,530,479),(71,7,435,431)):
            rows,logs,info = run(pairs,3,11,space,FULL)
            self.assertEqual(info[key][4],mask)
            self.assertEqual(sum(p+e for _,p,e,_ in logs[key]),need)
            self.assertEqual(finish(rows[key]),431)
            limited = run(pairs,3,11,space)
            self.assertEqual(finish(limited[0][key]),end)

    def test_bad_contract(self):
        a,b = next(workloads())[1]
        for kind,space in ((-1,8),(12,8),(11,-1),(9,193)):
            header = f'1\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 512 {kind} 16 {space}\n'
            data = header+batch_pair.request(a)+batch_pair.request(b)
            out = subprocess.run([batch_pair.EXE,'--pool-pair'],input=data,text=True,capture_output=True)
            self.assertEqual(out.returncode,1)
            self.assertIn('pool descriptor',out.stderr)
        with self.assertRaises(ValueError):
            capture({},0,0,7,pool=0)

    def test_projection(self):
        pairs = dict(holdout(60))
        data = curve([measure(pairs,3,validate)])
        for i,series in enumerate(data['series']):
            for b,v in enumerate(series):
                self.assertLessEqual(v[3],b*len(pairs))
                best = data['series'][4][b]
                self.assertLessEqual(best[0],v[0])
                self.assertGreaterEqual(best[2],v[2])
        for b in (0,5,19,53,97,191,192):
            for p in range(8,12):
                rows,logs,report = run(pairs,3,p,b)
                fixed = capture(pairs,3,-1,3,matrix=True,drain=True)
                expected = [sum(r[0] for r in report.values())+
                            sum(q+e for trace in logs.values() for _,q,e,_ in trace),
                            sum(t[-1]<0 for trace in logs.values() for t in trace),
                            sum(finish(fixed[k])-finish(rows[k]) for k in pairs),
                            sum(r[5] for r in report.values())]
                self.assertEqual(data['series'][p-8][b],expected)

    def test_sweep(self):
        groups = experiment(validate)
        self.assertEqual([g['pairs'] for g in groups],[25200,1200])
        self.assertEqual(groups[0]['series'][0][192][:3],[2103059,706,40005])
        self.assertEqual(groups[0]['series'][0][0][:3],[2452553,1987,29504])
        self.assertEqual(groups[0]['series'][3][57][:3],[2092769,680,40165])
        self.assertEqual([groups[0]['series'][2][b][2] for b in (41,42)],[38735,38435])
        self.assertEqual([groups[1]['series'][3][b][2] for b in (16,17,71,192)],
                         [768,736,913,881])
        sync(groups)
