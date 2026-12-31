"""Independent tile geometry, panel history, bus allocation and PE observations."""
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'examples'))
import tile_carry as demo


def reference(a,b,side=2,width=8,stage=0,cache=2,stalls=0,reset=-1,order='row'):
    m,k,n = len(a),len(b),len(b[0])
    tiles = list(product(range(0,m,side),range(0,n,side)))
    if order == 'col':
        tiles.sort(key=lambda ij: ij[::-1])
    if order == 'snake':
        tiles.sort(key=lambda ij: (ij[0], ij[1]*(-1)**(ij[0]//side)))

    # Read the last distinct tags backward. Enumerate all subsets of misses
    # that fit in the preceding compute window and staging storage.
    history, bus, events = [], [], []
    reads = peak = hidden = clock = 0
    previous = window = 0
    cells = range(side*side)
    blank = [(-1,0,-1,0,0,0)]*len(cells)
    for t,(i,j) in enumerate(tiles):
        h,w = min(m-i,side),min(n-j,side)
        resident = list(dict.fromkeys(reversed(history)))[:cache]
        tags = [('A',i),('B',j)]
        misses = [(p,count) for (p,pos),count in zip(tags,(h*k,w*k))
                  if (p,pos) not in resident]
        history.extend(tags)
        beats = {p:(count+width-1)//width for p,count in misses}
        reads += sum(count for _,count in misses)
        choices = []
        for mask in product((0,1),repeat=len(misses)):
            subset = [pair for use,pair in zip(mask,misses) if use]
            cost = sum(count for _,count in subset)
            saved = sum(beats[p] for p,_ in subset)
            if cost <= stage and saved <= window:
                choices.append((saved,-cost,mask))
        saved,neg_cost,chosen = max(choices)
        peak = max(peak,-neg_cost)
        hidden += saved
        cursor = previous
        events.append(('begin',clock,t,-1,blank))
        for early,(p,count) in zip(chosen,misses):
            start = cursor if early else clock
            bus.append([p,start,start+beats[p],t,count,early])
            if early:
                cursor += beats[p]
            else:
                for _ in range(beats[p]):
                    events.append(('load'+p,clock,t,-1,blank))
                    clock += 1
        previous = clock
        state = blank
        for step in range(k+h+w-2):
            if stalls and step%5 == 2:
                events.append(('stall',clock,t,step,state))
                clock += 1
            state = []
            for z in cells:
                r,c = divmod(z,side)
                q = step-r-c
                valid = r<h and c<w
                count = min(k,max(0,q+1)) if valid else 0
                subtotal = sum(a[i+r][u]*b[u][j+c] for u in range(count))
                links = (q,a[i+r][q],q,b[q][j+c]) if valid and 0<=q<k else (-1,0,-1,0)
                state.append((*links,count,subtotal))
            events.append(('mac',clock,t,step,state))
            clock += 1
        window = clock-previous
        finish = clock+(4*h*w+width-1)//width
        bus.append(['C',clock,finish,t,4*h*w,0])
        while clock<finish:
            events.append(('store',clock,t,-1,state))
            clock += 1
    events.append(('end',clock,-1,-1,blank))
    outputs = [sum(x*y for x,y in zip(row,col)) for row in a for col in zip(*b)]
    totals = [clock,reads,4*m*n,hidden,peak,m*k*n]
    return sorted(bus,key=lambda x:x[1]) if stage else [],events,totals,outputs


def compare(case, actual):
    bus,events,stats,out = reference(**case)
    if actual[0] != bus:
        raise AssertionError('bus')
    for mode,(rows,totals) in actual[1].items():
        if len(rows)!=len(events):
            raise AssertionError('sample count')
        prior = [(0,0,0)]*len(events[0][-1])
        data = peak = control = 0
        for row,(phase,clock,t,step,state) in zip(rows,events):
            expected = [phase,clock,t,step]
            flips = edges = 0
            for z,cell in enumerate(state):
                l,r,en = prior[z]
                x,y = l,r
                if phase=='end' or (phase=='begin' and
                                    (mode=='clear' or t==case.get('reset',-1))):
                    x,y = 0,0
                add = int(phase=='mac' and cell[1]*cell[3]!=0)
                if add:
                    x,y = cell[1],cell[3]
                flips += sum(bin((u^v)&255).count('1') for u,v in ((l,x),(r,y)))
                edges += en!=add
                prior[z] = x,y,add
                expected.extend((*cell,x,y,add))
            expected.extend((flips,edges))
            if row!=expected:
                raise AssertionError((mode,clock,phase,row,expected))
            data += flips
            peak = max(peak,flips)
            control += edges
        if totals != stats+[data,peak,control]+out:
            raise AssertionError(('totals',mode,totals))
    if actual[1]['carry'][1][6] > actual[1]['clear'][1][6]:
        raise AssertionError('unexpected extra transitions')


class TileCarry(unittest.TestCase):
    def check(self,**cfg):
        actual = demo.capture(**cfg)
        compare(cfg,actual)
        return actual[1]

    def test_sweep(self):
        for params in demo.sweep():
            runs = self.check(**demo.fixture(*params))
            if params == ('repeat','snake',8,64,0):
                self.assertEqual(runs['carry'][1][:9],[177,272,100,26,32,400,142,54,400])
            if params == ('dense','row',8,64,0):
                self.assertEqual(runs['clear'][1][6:9],[3280,37,50])
                self.assertEqual(runs['carry'][1][6:9],[3120,42,50])

    def test_normal_binary(self):
        for params in demo.sweep():
            cfg = demo.fixture(*params)
            args = [demo.ROOT/'build/arrayscope','--size','2','--trace','1',
                    '--stage',str(cfg['stage']),'--bandwidth',str(cfg['width']),
                    '--order',cfg['order'],'--stalls',str(cfg['stalls'])]
            matrix = demo.encode(**cfg).split(maxsplit=7)[-1]
            normal = json.loads(subprocess.check_output(args,text=True,input=matrix))
            bus,runs = demo.capture(**cfg)
            self.assertEqual(bus,[[x[key] for key in ('panel','begin','end','tile','bytes','early')]
                                  for x in normal.get('transfers',[])])
            for rows,total in runs.values():
                self.assertEqual(total[9:],[v for row in normal['c'] for v in row])
                frames = [r for r in rows if r[0] not in ('begin','end')]
                self.assertEqual(len(frames),len(normal['trace']))
                for row,f in zip(frames,normal['trace']):
                    self.assertEqual(row[:4],[f['phase'],f['cycle'],f['tile'],f['step']])
                    if row[0]=='mac':
                        cells = [None if row[j]<0 else [row[j],row[j+1],row[j+3],row[j+5]]
                                 for j in range(4,len(row)-2,9)]
                        self.assertEqual(cells,f['cells'])

    def test_peak_and_reset(self):
        cfg = dict(a=[[1]],b=[[-16,15]],side=1)
        runs = self.check(**cfg)
        self.assertEqual(runs['clear'][1][6:],[20,5,4,-16,15])
        self.assertEqual(runs['carry'][1][6:],[18,8,4,-16,15])
        reset = self.check(**cfg,reset=1)
        self.assertEqual(reset['clear'],reset['carry'])

    def test_boundaries(self):
        self.check(a=[[-128]*128],b=[[-128]]*128,width=1,side=4,stalls=1)
        self.check(a=[[0]],b=[[0]*8],side=1,stage=1024,reset=7)
        self.check(a=[[1],[-1],[0]],b=[[-1,1,0]],side=2,stage=1,cache=4)
        self.check(a=[[1]],b=[[1,0,1]],side=1,stage=1)

    def test_seeded(self):
        rng = random.Random(278)
        for _ in range(128):
            m,n,k,d = [rng.randint(1,v) for v in (8,8,23,4)]
            def matrix(h,w):
                return [[rng.choice([0,-128,127,rng.randrange(-128,128)])
                         for _ in range(w)] for _ in range(h)]
            self.check(a=matrix(m,k),b=matrix(k,n),side=d,width=rng.choice([1,3,8,64]),
                       order=rng.choice(['row','snake','col']),stalls=rng.randrange(2),
                       reset=rng.randrange(-1,((m+d-1)//d)*((n+d-1)//d)),
                       cache=rng.randrange(2,9),stage=rng.choice([0,1,k,2*k,64,1024]))

    def test_bad_input(self):
        valid = demo.encode([[1]],[[2]]).split()
        for i,bad in enumerate(['0','0','-1','1','2','1','bad','0','129','9','-129','128']):
            words = valid.copy()
            words[i] = bad
            p = subprocess.run([demo.EXE],input=' '.join(words),capture_output=True,text=True)
            self.assertEqual((p.returncode,p.stdout),(1,''))
            self.assertTrue(p.stderr)

    def test_detect_faults(self):
        cfg = dict(a=[[1]],b=[[-16,15]],side=1,stage=1)
        bus,runs = demo.capture(**cfg)
        rows,totals = runs['carry']
        begin = next(x for x in rows if x[0]=='begin' and x[2]==1)
        for record,index in [(bus[0],2),(begin,9),(begin,11),(begin,12),(totals,7)]:
            record[index] += 1
            with self.assertRaises(AssertionError):
                compare(cfg,(bus,runs))
            record[index] -= 1

    def test_panel(self):
        html = (demo.ROOT/'tile-carry.html').read_text()
        payload = html.split('id="traces">')[1].split('</script>')[0]
        self.assertEqual(json.loads(payload),json.loads(json.dumps(demo.panel())))
