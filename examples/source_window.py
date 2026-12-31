"""Render the source/value detection window directly from the checked replay."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def render():
    page = (ROOT/'byte-replay.html').read_text()
    runs = json.loads(page.split('id="runs">')[1].split('</script>')[0])
    case, = [r for r in runs['cases'] if r['cut']==56 and r['first']==1]
    first = case['reused'][0][0]
    last = case['errors'][0][0]
    writes = {(t,a):v for t,a,v in case['writes']}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 420" role="img" aria-labelledby="title">',
           f'<title id="title">Stale source at clock {first}, first wrong value at clock {last}</title>',
           '<rect width="960" height="420" rx="18" fill="#0a1723"/>',
           '<g font-family="system-ui,sans-serif" fill="#eaf2fb">']

    def text(x,y,s,size=18,color='#eaf2fb',anchor='start',bold=False):
        weight = 700 if bold else 400
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                   f'font-weight="{weight}" fill="{color}">{s}</text>')

    mint,amber,dim = '#77e0cc','#ffbd73','#b4c6dc'
    text(34,40,'ARRAYSCOPE   /   SYNTHETIC C++ REPLAY',15,mint,bold=True)
    text(34,85,f'Source tracking flags reuse {last-first} clocks earlier',32,bold=True)
    text(34,122,f"Reset at clock {case['cut']}   ·   Two bytes per transfer   ·   Tile 0",18,dim)
    for y,label in [(178,'Write clock'),(217,'Source clock'),(254,'Byte addresses'),
                    (301,'Expected'),(340,'Stored'),(386,'Value comparison')]:
        text(34,y,label,17,dim)
    stamps = sorted({r[0] for r in case['reused']})
    if len(stamps)!=3:
        raise ValueError('expected three sampled transfers')
    for x,t in zip((335,564,793),stamps):
        entries = [r for r in case['reused'] if r[0]==t]
        wanted = ' '.join(f'{writes[t,a]:02X}' for _,a,*_ in entries)
        actual = ' '.join(f'{writes[src,a]:02X}' for _,a,_,src,*_ in entries)
        same = wanted==actual
        svg.append(f'<rect x="{x-104}" y="145" width="208" height="258" rx="10" fill="#152b3f"/>')
        text(x,178,str(t),22,anchor='middle',bold=True)
        text(x,217,f'G0 · {entries[0][3]}',19,amber,'middle',True)
        text(x,254,' / '.join(str(r[1]) for r in entries),18,dim,'middle')
        text(x,301,wanted,23,anchor='middle',bold=True)
        text(x,340,actual,23,mint if same else amber,'middle',True)
        text(x,386,'Match' if same else 'Mismatch',17,mint if same else amber,'middle',True)
    return '\n'.join(svg+['</g></svg>',''])


if __name__=='__main__':
    result = render()
    if sys.argv[1:]==['--check']:
        if result!=(ROOT/'examples/source_window.svg').read_text():
            raise SystemExit('source-window figure is out of date')
    else:
        print(result,end='')
