"""The reference labels each capture with its unbounded input clock."""
from collections import deque
from itertools import product
import json
import random
import subprocess
import unittest

from examples import timer_fifo as model
from examples.calendar_switch import flight
from examples.phase_chain import EXPECTED


def reference(depth,events):
    queue = deque()
    ticket = None
    resets = 0
    clock = -1
    rows = []
    for skip,reset,ready,value,deadline in events:
        clock += skip+1
        ident,tag,payload = queue[0] if queue else (-1,-1,-1)
        take = bool(queue and ready and not reset)
        apply = take and ident==ticket
        if reset:
            resets += 1
        if take:
            queue.popleft()
        if deadline or reset or apply:
            ticket = None
        stored = value>=0 and len(queue)<depth
        if stored:
            ticket = clock
            queue.append((ticket,resets%2,value))
        rows.append((clock,tag,payload,int(take),int(apply),int(stored),len(queue)))
    return rows


def legal(events):
    # A new attempt may follow cancellation or a deadline.
    issued = False
    for _,reset,_,sample,due in events:
        if reset or due:
            issued = False
        if sample>=0:
            if issued:
                return False
            issued = True
    return True


class TimerTest(unittest.TestCase):
    def compare(self,streams):
        for (d,events),rows in zip(streams,model.run(streams),strict=True):
            self.assertEqual(rows,reference(d,events),(d,events[:6]))

    def test_short(self):
        actions = [(0,r,ready,x,end) for ready in (0,1)
                   for r,x,end in [(0,-1,0),(0,0,0),(0,-1,1),(1,-1,0)]]
        batch = []
        count = 0
        for events in product(actions,repeat=5):
            if not legal(events):
                continue
            for d in range(1,5):
                batch.append((d,events))
                count += 1
                if len(batch)==1024:
                    self.compare(batch)
                    batch.clear()
        if batch:
            self.compare(batch)
        self.assertEqual(count,99840)
        print('five-edge streams',count)

    def test_long(self):
        rng = random.Random(275)
        streams = []
        for depth in range(1,5):
            events = []
            for i in range(1000):
                value = rng.choice([0,65535,10861,10862,rng.randrange(65536)])
                events.append((0,0,rng.randrange(2),value,0))
                for _ in range(rng.randrange(5)):
                    events.append((0,0,rng.randrange(2),-1,0))
                reset = rng.randrange(2)
                events.append((0,reset,rng.randrange(2),-1,1-reset))
            streams.append((depth,events+[(0,0,1,-1,0)]*depth))
        self.compare(streams)
        print('long stream edges',sum(len(s) for _,s in streams))

    def test_same_payload_and_tag(self):
        events = [(0,0,0,65535,0),(0,1,1,-1,0),(0,1,1,-1,0),
                  (0,0,0,65535,0),(17,0,0,-1,0),(0,0,1,-1,0),(0,0,1,-1,1)]
        rows, = model.run([(2,events)])
        self.assertEqual(rows,reference(2,events))
        self.assertEqual([r[1:5] for r in rows[-2:]],[(0,65535,1,0),(0,65535,1,1)])

    def test_invalid(self):
        for line in ['','0 0 0 1 1 0','5 0 0 1 1 0','1','1 -1 0 0 0 0',
                     '2 1000000 0 0 -1 0','2 0 2 0 -1 0','2 0 1 0 1 0',
                     '2 0 0 1 1 1','2 0 0 2 -1 0','2 0 0 0 65536 0',
                     '2 0 0 0 -2 0','2 0 0 0 0 0 0 0 0 1 0','1 0 0 0 0 0 x',
                     '2 0 1 1 -1 1','2 0 1 1 -1','2 0 1 1 -1 2']:
            r = subprocess.run([model.BINARY],input=line+'\n',text=True,capture_output=True)
            self.assertEqual((r.returncode,r.stdout),(2,''),line)

    def test_restart(self):
        c = model.table(),model.stationary()
        data = model.dataset(c)
        html = (model.ROOT/'timer-fifo.html').read_text()
        self.assertEqual(data,json.loads(html.split('id="data">')[1].split('</script>')[0]))
        self.assertEqual(len(data),240)
        self.assertEqual(sum(r['safe']!=r['naive'] for r in data),32)
        self.assertEqual(sum(r['safe_pause']!=r['naive_pause'] for r in data),26)
        for r in data:
            final,n,d,age = (r[k] for k in ('final','resets','depth','opening'))
            sample = [10832,10986][final]
            due = [3702,3666][final]
            stale = min(n,d)
            removed = int(age==0 and stale>0)
            admitted = stale-removed<d
            arrival = max(1,age)+stale-removed
            delivered = admitted and arrival<=due
            self.assertEqual((r['sample'],r['due'],r['stored'],r['safe']),
                             (sample,due,admitted,sample if delivered else -1))
            self.assertEqual(r['safe_pause'],59 if delivered and not final else 55)
            self.assertEqual(r['safe_total'],58778 if final else 58754 if delivered else 58942)
            self.assertEqual(r['edges'][-1][-1],0)
        for i,(p,a,b) in enumerate(model.PAIR):
            case = next(r for r in data if (r['final'],r['resets'],r['depth'],r['opening'])==(i,2,3,1))
            self.assertEqual(case['naive_total']-case['safe_total'],[188,336][i])
            for path in ('safe','naive'):
                jobs = model.timeline(model.calendar(c,0,a,b),p,True,(20,47,case[path+'_pause']))
                for j,(start,length,_) in enumerate(jobs,1):
                    run = flight(start,8 if j==1 else 0,'progress',not a<j<=b)
                    self.assertEqual((len(run['trace']),run['c']),(length,EXPECTED))
                self.assertEqual(jobs[-1][2]+1-p,case[path+'_total'])
