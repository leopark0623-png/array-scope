"""Render the second accepted transfer and whole-job statistics."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]


def render():
    page = (ROOT/'packing.html').read_text()
    runs = json.loads(page.split('id="runs">')[1].split('</script>')[0])
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 620" width="1120" height="620">',
           '<title>Seven versus eight bytes per transfer at write phase four</title>',
           '<rect width="1120" height="620" rx="20" fill="#091723"/>',
           '<g font-family="DejaVu Sans, sans-serif">']
    white,dim,green = '#eff5ff','#b4c8dd','#7ee1cb'

    def text(x,y,value,size=20,color=white,weight=400,anchor='start'):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{value}</text>')

    text(42,48,'ARRAYSCOPE    /    OUTPUT PACKING',18,green,700)
    text(42,103,'A wider transfer can use fewer source words',39,white,700)
    text(42,147,'Second transfer of tile 0   ·   Packed at clock 15   ·   Accepted at clock 19',22,dim)
    colors = ['#78d6cb','#ffc079','#79caff','#c5a6ff']
    for index,w in enumerate((7,8)):
        cycles,peak,total,beats,words = runs[w-1][4]
        start,end,data = beats[1]
        if (start,end)!=(15,19):
            raise ValueError('refresh clock caption')
        y = 177+index*182
        out.append(f'<rect x="36" y="{y}" width="1048" height="163" rx="12" fill="#14293c"/>')
        text(60,y+51,f'{w} bytes',28,white,700)
        text(60,y+91,f'{cycles} cycles',24,green,700)
        text(60,y+126,f'{len(beats)} transfers',20,dim)
        for n,value in enumerate(bytes.fromhex(data)):
            x = 274+n*98
            word,lane = divmod(w+n,4)
            cell = words[word][1]
            out.append(f'<rect x="{x}" y="{y+18}" width="90" height="88" rx="8" fill="{colors[cell]}"/>')
            text(x+45,y+50,f'PE {cell}',17,'#102234',700,'middle')
            text(x+45,y+87,f'{value:02X}',28,'#102234',700,'middle')
        text(274,y+140,f'Peak of {peak} words per transfer    ·    {total} word selections across the job',20,dim)
    text(42,568,'3 × 3 result   /   2 × 2 array   /   Ready at clocks 4, 9, 14, …   /   Bytes in wire order',20,white)
    text(42,598,'Synthetic C++ model. Width changes reads and writes. Source counts assume no reuse across transfers.',17,dim)
    return '\n'.join(out+['</g>','</svg>',''])


if __name__=='__main__':
    chart = render()
    if sys.argv[1:]==['--check']:
        if chart!=(ROOT/'examples/packing.svg').read_text():
            raise AssertionError('stale chart')
    else:
        print(chart,end='')
