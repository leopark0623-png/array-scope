"""Channel deadlines, shared counter errors and actual flight replays."""
from itertools import product
import json
import subprocess
import unittest

from examples.calendar_switch import flight
from examples.late_feedback import ROOT, source, stationary, table
from examples.phase_chain import EXPECTED
from examples.read_cost import BINARY, DEMO, dataset, independent, traces
from examples.sample_time import calendar
from test_pause_frontier import optimum


def request(case,block=0,delay=0,busy=0,origin=0,errors=(0,0,0,0,0)):
    return (*case,block,delay,busy,origin,*errors)


def check_clock(c,record):
    # Step the producer and receiver separately until the decision edge.
    p,a,b,block,delay,busy,origin,_,_,zero,mid,end = record
    rows = calendar(c,0,a,b)
    now = p
    jobs = []
    last = 55
    accepted = False
    for j,row in enumerate(rows,1):
        start = now
        t = row[now%len(row)][3 if j==1 else 1]
        now += t
        stall = 0
        if j==39:
            stamp = (origin+now-p+mid)&65535
            assert ((stamp-(origin+zero))&65535)//16 in range(2251,2258)
        if j==51:
            value = (origin+now-p+end-stamp)&65535
            issue = now
            age = 0
            if block:
                while age<delay+busy:
                    stall += 1
                    age += 1
                now += stall
        if j==55:
            slack = now-issue
            for cycle in range(slack+1):
                valid = cycle>=delay
                ready = cycle-delay>=busy
                if valid and ready:
                    accepted = True
                    if value<=10861:
                        last = 59
                    break
        pause = 2 if j in (20,47,last) else 0
        jobs.append((start,t,pause,stall))
        now += pause
    return (value,delay,delay+busy,slack,int(accepted),last,now-p),jobs


class ReadCost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()

    def test_shared_edges(self):
        # All three offsets matter, including the timestamp used twice.
        cases = [request(DEMO[0],0,3555,1,origin,(4,-4,x,y,z))
                 for origin,x,y,z in product((0,30000,65535),range(-2,3),range(-2,3),range(-2,3))]
        for record,actual in zip(cases,traces(self.c,cases),strict=True):
            self.assertEqual(actual,check_clock(self.c,record))
            self.assertEqual(actual[0][4:6],(1,59))

    def test_deadline_and_backpressure(self):
        records = []
        for case,deadline in zip(DEMO,(3556,3702,3588),strict=True):
            for age in (0,1,deadline-1,deadline,deadline+1,65535):
                for busy in {0,age,age//2}:
                    records.append(request(case,0,age-busy,busy))
            records.extend(request(case,1,n//2,n-n//2) for n in range(9))
        records.append(request(DEMO[1],1,65535,65535))
        for record,actual in zip(records,traces(self.c,records),strict=True):
            self.assertEqual(actual,check_clock(self.c,record))

    def test_flight(self):
        p,a,b = DEMO[2]
        fast,slow = traces(self.c,[request(DEMO[2],block,0,1) for block in (0,1)])
        self.assertEqual(fast[1][:50],slow[1][:50])
        self.assertEqual([x[0][5:] for x in [fast,slow]],[(55,58624),(55,58912)])
        self.assertEqual(optimum(calendar(self.c,0,a,b),p),57560)
        for state,jobs in (fast,slow):
            self.assertEqual(state[0],10892)
        self.assertEqual([jobs[51][:2] for _,jobs in (fast,slow)],[(47044,892),(47045,881)])
        ends = [[s+t-p for s,t,_,_ in jobs[51:53]] for _,jobs in (fast,slow)]
        self.assertEqual(ends,[[47900,48788],[47890,48818]])
        first = []
        for _,jobs in (fast,slow):
            for j,(start,t,_,_) in enumerate(jobs,1):
                r = flight(start,8 if j==1 else 0,'progress',not a<j<=b)
                self.assertEqual(len(r['trace']),t)
                self.assertEqual(r['c'],EXPECTED)
                if j==52:
                    first.append(r['trace'])
        self.assertEqual(first[0][0],first[1][0])
        self.assertEqual([(r[1]['cycle'],r[1]['sample_read']) for r in first],[(1,False),(1,True)])

    def test_rejected(self):
        valid = request(DEMO[0])
        bad = [valid[:-1],request((2017,19,21))]
        for pos,value in enumerate([2112,1,64,2,-1,65536,-1,5,-5,-3,3,-3]):
            bad.append((*valid[:pos],value,*valid[pos+1:]))
        for record in bad:
            r = subprocess.run([BINARY,'--read-trace'],text=True,capture_output=True,
                               input=source(self.c)+' '.join(map(str,record))+'\n')
            self.assertEqual((r.returncode,r.stdout),(2,''),record)

    def test_grid(self):
        actual = dataset(self.c)
        demo = (ROOT/'read-channel.html').read_text()
        embedded = demo.split('<script type="application/json" id="data">')[1].split('</script>')[0]
        self.assertEqual(actual,json.loads(embedded))
        ref = independent(self.c)
        self.assertEqual(actual['deadlines'],[12197,3548,3772])
        self.assertEqual(actual['deadlines'],ref['deadlines'])
        self.assertEqual(actual['steps'],ref['steps'])
        self.assertEqual([row[:4]+row[5:7] for row in actual['stalls']],ref['stalls'])
        self.assertEqual([v[4] for v in actual['stalls']],[1570,1570,1600,1570,1578,1600,1578,1578,1578])
        self.assertEqual(actual['stalls'][1],[1,5029,5630,1538,1570,-416678,288,36,52,61])
        self.assertEqual(sum(x[2] for x in actual['steps']),145760)
        for case in actual['examples']:
            p,a,b,rows = case
            for index,run in enumerate(rows):
                rec = request((p,a,b),int(index>=2),65535 if index==1 else max(0,index-1))
                state,jobs = check_clock(self.c,rec)
                self.assertEqual(run,[state[0],state[3],state[5],state[6],*[s+t-p for s,t,_,_ in jobs[50:]]])
