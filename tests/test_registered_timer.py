"""Compare the physical ring with a single ordered list of distinct replies."""
from collections import deque
from itertools import product
import json
import random
import subprocess
import unittest

from examples import registered_timer as model
from examples.calendar_switch import flight
from examples.phase_chain import EXPECTED
from examples.sample_time import calendar
from examples.calendar_switch import timeline

EMPTY = ((),False,False,0,0)


def advance(state,d,move,event):
    # The only live transaction, if any, is the youngest distinct reply.
    # Visibility is a flag on the oldest reply. No slot IDs or copies.
    queue,visible,live,tag,retired = state
    reset,ready,x,due = event
    label,value = queue[0] if visible else (-1,-1)
    take = visible and ready and not reset
    use = take and live and len(queue)==1
    if take:
        queue = queue[1:]
        retired = (retired+1)%d
    if reset or due or use:
        live = False
    loaded = bool(queue) and not reset and (not visible or take)
    visible = (visible and not take) or loaded
    store = x>=0 and len(queue)<d+int(move and visible)
    if store:
        queue += ((tag,x),)
        live = True
    result = (label,value,take,use,store,len(queue),loaded)
    return (queue,visible,live,tag^reset,retired),result


def paths(d,move):
    seen = {EMPTY}
    todo = deque([(EMPTY,[])])
    while todo:
        state,path = todo.popleft()
        choices = [(0,-1,0),(1,-1,0),(0,-1,1)]
        if not state[2]:
            choices.append((0,10832,0))
        for ready,(reset,x,due) in product((0,1),choices):
            event = (reset,ready,x,due)
            nxt,_ = advance(state,d,move,event)
            yield path+[event]
            if nxt not in seen:
                seen.add(nxt)
                todo.append((nxt,path+[event]))


def stream(d,move,inputs):
    lines = [str(d)+' '+ ' '.join('0 '+' '.join(map(str,e)) for e in path) for path in inputs]
    out = subprocess.check_output([model.ROOT/'build/timer-fifo','--move' if move else '--reserve'],
                                  input='\n'.join(lines)+'\n',text=True)
    blocks = out.split('end\n')
    if blocks.pop():
        raise AssertionError('truncated response')
    for path,block in zip(inputs,blocks,strict=True):
        state = EMPTY
        for i,(event,line) in enumerate(zip(path,block.splitlines(),strict=True)):
            state,result = advance(state,d,move,event)
            actual = tuple(map(int,line.split()))
            if actual!=(i,*result):
                raise AssertionError((d,move,i,event,actual,result,path[:i+1]))


class Registered(unittest.TestCase):
    def test_reference_transitions(self):
        n = 0
        for d,move in product(range(1,5),(0,1)):
            batch = list(paths(d,move))
            for i in range(0,len(batch),500):
                stream(d,move,batch[i:i+500])
            n += len(batch)
        print(n,'directed paths through reference states')

    def test_long(self):
        rng = random.Random(276)
        for d,move in product(range(1,5),(0,1)):
            events = []
            for _ in range(1000):
                events.append((0,rng.randrange(2),rng.choice([0,65535,10861,10862]),0))
                events.extend((0,rng.randrange(2),-1,0) for _ in range(rng.randrange(7)))
                reset = rng.randrange(2)
                events.append((reset,rng.randrange(2),-1,1-reset))
            stream(d,move,[events])

    def test_equal_capacity(self):
        # Run identical edge streams, including immediate reuse, through
        # two physical layouts for each logical capacity.
        rng = random.Random(117)
        for d in range(1,4):
            events = []
            for _ in range(500):
                events.append((0,0,rng.randrange(2),rng.randrange(65536),0))
                reset = rng.randrange(2)
                events.append((0,reset,rng.randrange(2),-1,1-reset))
                if rng.randrange(3)==0:
                    events.append((rng.randrange(8),0,1,-1,0))
            events.extend([(0,0,1,-1,0)]*6)
            a = model.edges(d,1,events)
            self.assertEqual(len(a),len(events))
            self.assertEqual(a,model.edges(d+1,0,events))
            self.assertEqual(a[-1][6],0)

    def test_alias(self):
        for resets in (1,2):
            # Both replies use ring cell zero. Even checking the tag fails
            # after the second reset. Expiry and register loading can coincide.
            seq = [(0,0,0,65535,0)]+[(0,1,1,-1,0)]*resets+[(0,0,0,0,0)]
            for due in (0,1):
                r = model.edges(1,1,seq+[(0,0,1,-1,due),(0,0,1,-1,1-due)])
                self.assertEqual(r[-3][5:],[1,2,1])
                self.assertEqual(r[-2][1:],[0,65535,1,0,0,1,1])
                self.assertEqual(r[-1][1:],[resets%2,0,1,1-due,0,0,0])
        # Quiet clocks can move a word into the output. A reset while
        # blocked keeps that word intact, even with ready asserted.
        rows = model.edges(1,1,[(0,0,0,7,0),(7,1,1,-1,0),(0,0,1,-1,0)])
        self.assertEqual(rows[1][:5],[8,0,7,0,0])
        self.assertEqual(rows[2][:5],[9,0,7,1,0])

    def test_invalid(self):
        for mode in ('--reserve','--move','--unknown'):
            for line in ['0 0 0 1 1 0','5 0 0 1 1 0','2 0 1 0 7 0','1 0 0 1 65536 0',
                         '1 0 0 1 2 1','1 0 0 0 7 0 0 0 0 -1 0 0 0 1 8 0','2 0 1 0 -1']:
                r = subprocess.run([model.ROOT/'build/timer-fifo',mode],text=True,
                                   input=line+'\n',capture_output=True)
                self.assertEqual((r.returncode,r.stdout),(2,''),line)
        c = model.table(),model.stationary()
        for args in [(1,1,1,1,0),(1,1,5,0,1),(1,2,0,0,1)]:
            with self.assertRaises(subprocess.CalledProcessError):
                model.batches(c,[(*args,*model.PAIR[0],*model.PAIR[1])])

    def test_controller(self):
        c = model.table(),model.stationary()
        # A different launch phase, switch pair and deadline. With one
        # cancelled reply the second service edge decides the last gap.
        x = (36,34,37)
        records = [(1,1,1,t,4,*x,*model.PAIR[1]) for t in (3552,3553)]
        for row,last in zip(model.batches(c,records),(59,55),strict=True):
            self.assertEqual((row['sample'],row['due'],row['pause']),(10838,3556,last))
            self.assertEqual(row['clocks'],58556 if last==59 else 58648)
        grid = model.grid(c)
        self.assertEqual(len(grid),1208)
        html = (model.ROOT/'registered-timer.html').read_text()
        self.assertEqual(json.loads(html.split('id="data">')[1].split('</script>')[0]),model.demo(grid))
        for (i,n,d,stride,opening),pair in grid.items():
            if d<4:
                self.assertEqual(pair[1],grid[i,n,d+1,stride,opening][0])
            for move,row in enumerate(pair):
                capacity = d+move
                old = min(n,capacity)
                admitted = old<capacity or opening==0
                # The old words are already staged by the time of capture.
                # The new word has to wait at least two edges.
                t = opening+old*stride
                while t<2:
                    t += stride
                limit = [3702,3666][i]
                delivered = admitted and t<=limit
                sample = [10832,10986][i]
                change = delivered and not i
                self.assertEqual(row,dict(sample=sample,stored=int(admitted),due=limit,
                    age=t if delivered else -1,value=sample if delivered else -1,
                    discarded=old+int(admitted and not delivered),pause=59 if change else 55,
                    clocks=58778 if i else 58754 if change else 58942,left=0))
        self.assertEqual(model.summary(grid),[[d,302,a,b,x,x+32,16,0]
            for d,a,b,x in [(1,80,134,72),(2,134,190,104),(3,190,246,136),(4,246,302,168)]])
        for i,(p,a,b) in enumerate(model.PAIR):
            for row in grid[i,1,1,1,1]:
                jobs = timeline(calendar(c,0,a,b),p,True,(20,47,row['pause']))
                for j,(start,length,_) in enumerate(jobs,1):
                    result = flight(start,8 if j==1 else 0,'progress',not a<j<=b)
                    self.assertEqual((len(result['trace']),result['c']),(length,EXPECTED))
                self.assertEqual(jobs[-1][2]+1-p,row['clocks'])
