"""Replay the extreme cases from the capacity sweep and plot placement costs."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.capacity import HERE, parse, require
from examples.elastic_view import trace


def export(result):
    runs = []
    for key,which,labels in [
            ('stage1_vs_deeper','worst',['2 reads','1 read + stage']),
            ('stage1_vs_deeper','best',['2 reads','1 read + stage']),
            ('stage2_to_rr','best',['Fixed · 2 + stage','Rotating · 2 + stage']),
            ('stage3_to_rr','worst',['Fixed · 3 + stage','Rotating · 3 + stage'])]:
        case = result['changes'][key][which]
        jobs = [parse(s) for s in case['lines']]
        pair = [trace(c,case['packed'],0) for c in jobs]
        for run,side in zip(pair,('before','after'),strict=True):
            require(run['end']==case[side]['clocks'] and len(run['rows'])==case[side]['edges'],
                    'witness timing changed')
        require(pair[0]['out']==pair[1]['out'],'witness products differ')
        runs.append(dict(lines=case['lines'],labels=labels,
                         args=('--packed' if case['packed'] else '--sideband')+' --slow-read 0',
                         pair=pair))
    return 'captures.push(...'+json.dumps(runs,separators=(',',':'))+');\n'


def chart(result):
    t = result['totals']
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 505" role="img" aria-labelledby="title">',
           '<title id="title">Response stage versus second queue entry on 768 matched inputs</title>',
           '<rect width="940" height="505" rx="16" fill="#0e1e32"/>',
           '<g font-family="DejaVu Sans,sans-serif" fill="#f0f6ff">']

    def label(x,y,s,size=16,color='#e7f1ff',bold=False):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}">{s}</text>')

    label(32,46,'Where should the second packet go?',31,bold=True)
    label(32,81,'Total simulated clocks to result   /   768 matched inputs   /   Fixed tag priority   /   Lower is better',16,'#bcd1e9')
    for i,(key,title,cap,color) in enumerate([
            ('queue1','One read entry',1,'#a9bfda'),
            ('capped1','One + stage, capped',1,'#a9bfda'),
            ('stage1','One + stage',2,'#ffbf75'),
            ('queue2','Two read entries',2,'#72e1c3')]):
        y = 142+i*57
        clocks = t[key]['clocks']
        label(32,y,title,18)
        label(242,y,f'Limit {cap}',15,'#c0d5ed')
        svg.append(f'<rect x="330" y="{y-18}" width="{450*clocks/80000:.2f}" height="21" rx="3" fill="{color}"/>')
        label(798,y,f'{clocks:,}',19,color,True)
    for tick in range(0,81,20):
        x = 330+450*tick/80
        label(x-8,348,str(tick)+'k',14,'#bcd1e9')
    label(32,396,'Two outstanding packets allowed',19,bold=True)
    r = result['changes']['stage1_vs_deeper']
    for x,k,color,caption in [(32,'slower','#72e1c3','two reads faster'),(354,'same','#bcd1e9','ties'),
                               (565,'faster','#ffbf75','stage faster')]:
        label(x,438,str(r[k]),29,color,True)
        label(x+76,437,caption,18)
    label(32,478,'The stage accepts completed replies only. A read entry can hold a request while memory is busy.',16,'#bcd1e9')
    return '\n'.join(svg+['</g></svg>',''])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    data = json.loads((HERE/'capacity.json').read_text())
    for name,text in [('capacity_cases.js',export(data)),('capacity.svg',chart(data))]:
        if args.check:
            require((HERE/name).read_text()==text,'stale '+name)
        else:
            (HERE/name).write_text(text)
