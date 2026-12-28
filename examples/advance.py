"""Check timing signatures against dot products and a second C++ packed replay."""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify import edges, pins
from verify.advance import check

DEMO = '11110111111000'
DATA = ROOT/'examples'/'advance.js'


def operands(n, calibrated):
    a = [[(127,-3)[(i+j)%2] for j in range(n)] for i in range(n)]
    b = [[(-1,5)[(i+j)%2] for j in range(n)] for i in range(n)]
    if calibrated and n>=3:
        a[0][-1] = -128
    return a,b


def taps(n):
    return sorted({(0,0),(n-1,n-1)} | ({(0,n-1)} if n>=3 else set()))


def masks():
    for holds in combinations(range(14),4):
        yield ''.join('0' if i in holds else '1' for i in range(14))


def capture(n, calibrated, controls, shift=-1):
    data = f'{n} {int(calibrated)} {shift}\n'+'\n'.join(controls)+'\n'
    result = subprocess.run([ROOT/'build'/'advance'], input=data,text=True,check=True,
                            capture_output=True,timeout=30)
    a,b = operands(n,calibrated)
    product = [sum(x*y for x,y in zip(row,col)) for row in a for col in zip(*b)]
    traces = []
    for line,control in zip(result.stdout.splitlines(),controls,strict=True):
        trace,*matrix = line.split()
        if list(map(int,matrix))!=product or len(trace)!=len(control)+1:
            raise AssertionError('retired matrix or sample count disagrees')
        traces.append(trace)
    return traces,product


def replay(n, calibrated, controls, traces):
    a,b = operands(n,calibrated)
    # Respect both the epoch and PE sample bounds of the independent driver.
    batch = min(256,200000//(n*n*(1+max(map(len,controls)))))
    for start in range(0,len(controls),batch):
        epochs = [dict(a=a,b=b,enable=s) for s in controls[start:start+batch]]
        case = dict(size=n,epochs=epochs)
        inputs = pins.vectors(case)
        reference = pins.verify_boundary(case,inputs)
        actual = subprocess.run([ROOT/'build'/'replay',str(n)],input=inputs,
                                capture_output=True,check=True,text=True,timeout=30).stdout
        if reference!=actual:
            raise AssertionError('packed replay differs from matrix driver')
        rows = iter(actual.splitlines()[1:])
        for index,e in enumerate(epochs,start):
            signature = ''
            for _ in range(len(e['enable'])+1):
                sums = [int(next(rows).rsplit(',',1)[1]) for _ in range(n*n)]
                signature += str(sum(sums[i*n+j] for i,j in taps(n))%2)
            if signature!=traces[index]:
                raise AssertionError('sampled bits differ from packed register capture')


def experiment(calibrated):
    controls = list(masks())
    traces,product = capture(4,calibrated,controls)
    replay(4,calibrated,controls,traces)
    if calibrated and any(check(4,s,t)['status']!='match' for s,t in zip(controls,traces)):
        raise AssertionError('unrecovered control')
    counts = Counter(traces)
    print('calibrated', calibrated, 'schedules',len(controls),'distinct',len(counts),
          'unique',sum(k==1 for k in counts.values()),'largest group',max(counts.values()))
    faulty,_ = capture(4,calibrated,[DEMO],3)
    moved = DEMO[:3]+'01'+DEMO[5:]
    if faulty[0]!=traces[controls.index(moved)]:
        raise AssertionError('fault did not delay the fourth advance')
    observed = []
    for s in (DEMO,moved):
        a,b = operands(4,calibrated)
        case = dict(size=4,epochs=[dict(a=a,b=b,enable=s)])
        frames = edges.compare(case,edges.drive(case))['frames']
        observed.append([[grid[4*i+j][-1] for i,j in taps(4)] for _,_,_,grid,_ in frames])
    return dict(distinct=len(counts),unique=sum(k==1 for k in counts.values()),
                final=product,sums=observed,reference=traces[controls.index(DEMO)],fault=faulty[0])


def chart(results):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="466" viewBox="0 0 920 466" role="img" aria-labelledby="title">',
           '<title id="title">The same one-clock delay before and after changing one byte of A</title>',
           '<rect width="920" height="466" rx="18" fill="#102f3a"/>',
           '<g fill="#f5faf8" font-family="sans-serif" font-size="17">',
           '<text x="35" y="43" font-size="15" fill="#8ce5cf" letter-spacing="2">ARRAYSCOPE  /  4 × 4 MESH</text>',
           '<text x="35" y="85" font-size="32" font-weight="bold">Right answer, wrong clock</text>',
           '<text x="35" y="119">The fourth advance moves from clock 4 to 5. All 16 final sums still match.</text>',
           '<rect x="428" y="144" width="41" height="267" rx="5" fill="#385463"/>',
           '<text x="35" y="168" fill="#a9cbd3">Clock</text>']
    for i in range(15):
        svg.append(f'<text x="{276+43*i}" y="168" fill="#ceebea" text-anchor="middle">{i or "R"}</text>')
    for j,run in enumerate(results):
        y = 204+j*118
        label = ['All odd','One even byte'][j]
        svg.append(f'<text x="35" y="{y}" font-size="19" font-weight="bold">{label}</text>')
        svg.append(f'<text x="277" y="{y}" fill="#a9cbd3">{run["unique"]:,} of 1,001 schedules uniquely identified</text>')
        for k,(name,signal,color) in enumerate([('Expected',run['reference'],'#83ead0'),
                                                ('Delayed',run['fault'],'#ffc579')]):
            base = y+38+36*k
            path = ''.join(('M256 ' if not i else 'V')+str(base-19*int(bit))+'h43'
                           for i,bit in enumerate(signal))
            svg.append(f'<text x="35" y="{base-3}" fill="{color}">{name}</text>')
            svg.append(f'<path stroke="{color}" stroke-width="3" fill="none" d="{path}"/>')
    svg.append('<text x="35" y="443" fill="#c0d7dc" font-size="15">Synthetic C++ traces · XOR of three accumulator low bits · R marks reset</text>')
    return '\n'.join([*svg,'</g></svg>',''])


def main():
    results = [experiment(b) for b in (False,True)]
    payload = dict(control=DEMO,shift=3,runs=results)
    text = 'const advanceData = '+json.dumps(payload)+';\n'
    for path,content in [(DATA,text),(DATA.with_suffix('.svg'),chart(results))]:
        if sys.argv[1:]==['--write']:
            path.write_text(content,encoding='utf-8')
        elif sys.argv[1:] or path.read_text(encoding='utf-8')!=content:
            raise SystemExit('check arguments or regenerate the demo with --write')


if __name__=='__main__':
    main()
