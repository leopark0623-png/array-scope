"""Check the memory calendar and every PE on every committed clock."""
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

from test_stream import oracle
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples'))
import stream_pins as demo

FIELDS = 'left right add sum count east_q east south_q south'.split()
ZERO = [0,0,0,0,0,-1,0,-1,0]


def check_pins(cfg,mode,frames,origins,events,cells=None):
    """Index into the original input panels, independent of the C++ shift links."""
    a,b,d = cfg['a'],cfg['b'],cfg['size']
    if cells is None:
        cells = [ZERO]*(d*d)
    generation = 0
    if len(frames)!=len(events):
        raise AssertionError('pin sample count')
    for e,frame in zip(events,frames):
        phase,step,tile = e['phase'],e['step'],e['tile']
        label = f"clock {e['cycle']} tile {tile} {phase}"
        advance = phase=='mac'
        if len(frame)!=2+d*d or frame[:2]!=[generation,int(advance)]:
            raise AssertionError(label+' generation or advance')
        if phase=='reset':
            cells = [ZERO]*(d*d)
            generation += 1
        elif advance:
            i,j = origins[tile]
            updated = []
            for z,old in enumerate(cells):
                r,c = divmod(z,d)
                q = step-r-c
                live = i+r<len(a) and j+c<len(b[0])
                n = min(len(b),max(0,q+1)) if live else 0
                total = sum(a[i+r][u]*b[u][j+c] for u in range(n))
                tag = q if live and 0<=q<len(b) else -1
                x,y = (a[i+r][q],b[q][j+c]) if tag>=0 else (0,0)
                l,v = (0,0) if step==0 and mode=='clear' else old[:2]
                if x*y:
                    l,v = x,y
                updated.append([l,v,int(x*y!=0),total,n,tag,x,tag,y])
            cells = updated
        else:
            # Loads precede the next tile's initialization. Keep the old
            # registers visible on these clocks, with addition disabled.
            cells = [p[:2]+[0]+p[3:] for p in cells]
        for z,(got,want) in enumerate(zip(frame[2:],cells)):
            if len(got)!=len(want):
                raise AssertionError(label+' cell width')
            if got!=want:
                j = next(i for i in range(len(want)) if got[i]!=want[i])
                raise AssertionError(f'{label} PE {z} {FIELDS[j]} expected {want[j]} got {got[j]}')
    return cells


class StreamPinTests(unittest.TestCase):
    def compare(self,cfg,tap=True):
        output,origins,events,stats = oracle(**cfg)
        normal = demo.capture(**cfg,tap=tap,mode=None,exe=demo.ROOT/'build/arrayscope')
        self.assertEqual(normal['c'],output)
        self.assertEqual(normal['origins'],origins)
        self.assertEqual(normal['stats'],stats)
        self.assertEqual(len(normal['trace']),len(events))
        for observed,expected in zip(normal['trace'],events):
            self.assertEqual(observed,expected)
        for mode in ('clear','carry'):
            got = demo.capture(**cfg,mode=mode,tap=tap)
            pins = got.pop('pins')
            check_pins(cfg,mode,pins,origins,events)
            # Includes tap lanes, inspection, byte offsets and final stores.
            self.assertEqual(got,normal)
        return pins

    def test_reset_sweep(self):
        for clock in range(138):
            with self.subTest(reset=clock):
                self.compare(dict(demo.CASE,reset=clock))

    def test_random(self):
        rng = random.Random(279)
        def matrix(h,w):
            return [[rng.choice([0,-128,127,rng.randrange(-128,128)]) for _ in range(w)]
                    for _ in range(h)]
        def ready():
            return ''.join(rng.choices('01',k=rng.randrange(8)))+'1'
        for seed in range(96):
            m,n,k = rng.randint(1,7),rng.randint(1,7),rng.randint(1,10)
            cfg = dict(a=matrix(m,k),b=matrix(k,n),size=rng.randint(1,5),
                       order=rng.choice(['row','col','snake']),cache=rng.randint(2,6),
                       width=rng.choice([1,2,3,7,64]),space=rng.choice([0,1,5,32,4096]),
                       holds=seed%2,read=ready(),write=ready(),reset=rng.randrange(-1,150))
            with self.subTest(seed=seed):
                self.compare(cfg,tap=seed%3!=0)

    def test_extremes(self):
        self.compare(dict(demo.CASE,a=[[-128]*128],b=[[-128]]*128,size=1,width=64))
        self.compare(dict(demo.CASE,a=[[0]],b=[[0,-1]],size=1,read='0'*63+'1'))
        self.compare(dict(demo.CASE,a=[[1]],b=[[3,0]],size=1,read='1',write='1'))

    def test_demonstration(self):
        for space,reset,metrics in [(16,-1,[137,91,14,12]),(16,46,[185,127,18,17]),
                                    (0,-1,[155,88,0,0])]:
            cfg = dict(demo.CASE,space=space,reset=reset)
            self.compare(cfg)
            self.assertEqual(demo.metrics(demo.capture(**cfg)),metrics)

    def test_fault_localization(self):
        cfg = dict(demo.CASE,reset=46)
        run = demo.capture(**cfg)
        frames = run['pins']
        for clock,field in [(41,3),(42,2),(45,4),(46,0),(47,1)]:
            cell = frames[clock][2]
            cell[field] += 1
            with self.assertRaisesRegex(AssertionError,f'clock {clock} .* PE 0 {FIELDS[field]} '):
                check_pins(cfg,'carry',frames,run['origins'],run['trace'])
            cell[field] -= 1
        with self.assertRaisesRegex(AssertionError,'sample count'):
            check_pins(cfg,'carry',frames[:-1],run['origins'],run['trace'])

    def test_reject(self):
        flags = '--resume 1 --trace 1 --stream-pins carry'
        for opts in ['--resume 1 --trace 1', '--stream-pins carry',flags+' --wire 1',
                     flags+' --read-ready 0',flags.replace('carry','unknown'),
                     flags+' --tap 1',flags+' --reset-at -1',flags+' --stream-pins clear',
                     flags+' --size 16 --bandwidth 1 --read-ready '+'0'*63+'1']:
            text = '1 8 1 '+'1 '*16
            p = subprocess.run([demo.EXE,*opts.split()],input=text,text=True,capture_output=True)
            self.assertNotEqual(p.returncode,0,opts)
            self.assertEqual(p.stdout,'')
            self.assertTrue(p.stderr)
            if '--size 16' in opts:
                self.assertIn('pin trace exceeds',p.stderr)

    def test_offline(self):
        html = (demo.ROOT/'stream-pins.html').read_text()
        payload = html.split('id="traces">')[1].split('</script>')[0]
        self.assertEqual(json.loads(payload),demo.panel())
