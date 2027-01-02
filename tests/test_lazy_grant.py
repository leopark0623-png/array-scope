"""Exercise first use, rejected candidates, partial tables and exact budgets."""
import subprocess
import unittest

import batch_pair
from decision_work import check_prefix, cost, score
from drain_sweep import READER, SCALAR, WIDE, workloads
from lazy_grant import capture, experiment, run, sync
from test_grant_reuse import construction
from lookahead import finish
from test_shape_sweep import choose
from test_tile_forecast import rectangles, validate


class FirstUse(unittest.TestCase):
    def test_every_probe(self):
        # With all masks '1', the phase test touches the reader but never
        # needs its population. The indexed policy needs its period.
        key,pair = next(workloads())
        for kind,need,starts,width in ((1,14,[0,2],1),(2,21,[0,5,16],3)):
            for cap in range(need+2):
                rows,logs,setup = run({key:pair},0,kind,limit=cap)
                spent = sum(max(0,min(width,cap-t)) for t in starts)
                ready = sum(1<<i for i,t in enumerate(starts) if cap>=t+width)
                self.assertEqual(setup[key],(0,0,spent,ready))
                self.assertEqual(logs[key],[(241,min(cap,need),0,1 if cap>=need else -1)])
                self.assertEqual(rows[key][0][2],241 if cap>=need else 242)

    def test_long_period(self):
        key,(a,b) = next(workloads())
        for bits in ('1'*64,'0'*63+'1','10'*32):
            for kind,n in ((1,64),(2,construction(bits))):
                pairs = {i:(a,dict(b,read=bits)) for i in range(n+1)}
                fixed = capture(pairs,0,-1,3,matrix=True,drain=True)
                rows,logs,setup = run(pairs,0,kind,limit={i:i for i in pairs})
                self.assertEqual(rows,fixed)
                clock,_ = choose(fixed[0][0][9]+2,0,0,3,key[2],bits,b["write"])
                for i in pairs:
                    self.assertEqual(setup[i],(0,0,i,int(i==n)))
                    self.assertEqual(logs[i],[(clock,i,0,-1)])

    def test_rejections(self):
        key = (3,4,(1,1,2),'0100011','10',READER[3],(SCALAR,WIDE))
        pairs = {key:dict(workloads())[key]}
        fixed = capture(pairs,0,-1,3,matrix=True,drain=True)
        full = run(pairs,0,2)
        build = sum(map(construction,key[3:6]))
        self.assertEqual(build,578)
        self.assertEqual(full[1][key],[(311,265+build,115,0),(312,265,115,0),(313,8,0,1)])
        for cap in (957,958,959,1337,1338,1345,1346):
            limited = run(pairs,0,2,limit=cap)
            check_prefix(fixed,full[:2],limited[:2],{key:cap})
            self.assertEqual(limited[2][key],(0,0,578,7))

    def test_mixed(self):
        pairs = dict(rectangles())
        for pause,delay in ((0,0),(17,2),(64,8)):
            fixed = capture(pairs,pause,-1,3,matrix=True,drain=True)
            ref = capture(pairs,pause,delay,7,matrix=True,drain=True)
            validate(pairs,pause,delay,ref)
            for kind in (1,2):
                full = run(pairs,pause,kind,delay)
                self.assertEqual(full[0],ref)
                for k,(_,job) in pairs.items():
                    masks = job['read'],job['write'],job['reader_ready']
                    charge = len if kind==1 else construction
                    mask = full[2][k][3]
                    expected = sum(charge(m) for i,m in enumerate(masks) if mask & (1<<i))
                    self.assertEqual(full[2][k],(0,0,expected,mask))
                    if len(job['a'])>2 or len(job['b'][0])>2 or not full[1][k]:
                        self.assertEqual(mask,0)
                for delta in (-1,0):
                    limits = {k:max(0,cost(log)+delta) for k,log in full[1].items()}
                    trial = run(pairs,pause,kind,delay,limits)
                    check_prefix(fixed,full[:2],trial[:2],limits)

    def test_last_gain(self):
        key = (2,2,(2,1,2),'11000','11000',READER[3],(WIDE,WIDE))
        pairs = {key:dict(workloads())[key]}
        for cap,events,code,pub,end in ((1346,215,-1,242,570),(1347,216,1,239,562)):
            rows,logs,setup = run(pairs,0,2,limit=cap)
            self.assertEqual(setup[key],(0,0,584,7))
            self.assertEqual(logs[key],[(239,1131,events,code)])
            self.assertEqual((rows[key][0][2],finish(rows[key])),(pub,end))

    def test_contract(self):
        a,b = next(workloads())[1]
        for cap,kind in ((-1,2),(512,0),(512,-1),(512,3)):
            data = f'1\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 {cap} {kind}\n'
            data += batch_pair.request(a)+batch_pair.request(b)
            out = subprocess.run([batch_pair.EXE,'--lazy-pair'],input=data,text=True,capture_output=True)
            self.assertEqual(out.returncode,1)
            self.assertIn('decision',out.stderr)
        with self.assertRaises(ValueError):
            capture({},0,0,7,lazy=True)

    def test_sweep(self):
        data = [experiment(d,validate,verify=True) for d in (0,4)]
        sync(data)
        self.assertEqual(score(data[0][3],1346)[2],44004)
        self.assertEqual(score(data[0][3],1347)[2],44012)
        for group,target in zip(data,(44012,26974)):
            for row in group:
                self.assertEqual(sum(c for n,g,c in row['bins']),25200)
                self.assertEqual(score(row,1000000)[0:3:2],(0,target))
            for eager,lazy in zip(group[::2],group[1::2]):
                self.assertLess(lazy['setup'],eager['setup'])
                self.assertLessEqual(score(lazy,512)[2],score(eager,512)[2])
                self.assertEqual(score(lazy,1000000)[3]-lazy['setup'],
                                 score(eager,1000000)[3])
