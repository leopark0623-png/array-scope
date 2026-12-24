"""Encode synthetic C++ register traces as VCD. No HDL tools are invoked."""
import argparse
from io import StringIO
import json
from pathlib import Path

from verify import edges, pins, wave
from verify.edges import require

# A separate layout for the fixture writer, with single-character VCD codes.
LANES = [('ev',1),('east',8),('sv',1),('south',8),('acc',32)]


def layout(p):
    buses = [('clk',1),('reset',1),('advance',1),('height',5),('width',5),
             ('wv',p),('nv',p),('west',8*p),('north',8*p)]
    buses.extend((name, p*p*width) for name,width in LANES)
    return {name:(chr(65+i),width) for i,(name,width) in enumerate(buses)}


def pack(case, csv):
    d = case['size']
    rows = iter(csv.splitlines())
    require(next(rows) == edges.HEADER, 'missing header')
    result = []
    for t in range(edges.validate(case)):
        buses = {name:0 for name,_ in LANES}
        for pos in range(d*d):
            tick,r,c,*sample = map(int,next(rows).split(','))
            require((tick,r,c) == (t,*divmod(pos,d)), 'bad row order')
            for (name,width),value in zip(LANES,sample,strict=True):
                buses[name] |= (value % (2**width)) << (width*pos)
        result.append(buses)
    require(next(rows,None) is None, 'trailing data')
    return result


def encode(p, stimulus, frames):
    ports = layout(p)
    lines = ['$version Synthetic ArrayScope CSV replay $end', '$timescale 1 ps $end',
             '$scope module tb $end']
    for name,(code,width) in ports.items():
        suffix = '' if width == 1 else f' [{width-1}:0]'
        lines.append(f'$var wire {width} {code} {name}{suffix} $end')
    lines.extend(['$upscope $end','$enddefinitions $end','#0','$dumpvars','0A'])
    last = {}

    def emit(name,value):
        if name in last and last[name] == value:
            return
        last[name] = value
        code,width = ports[name]
        bits = 'x' if value is None else format(value,'b')
        lines.append(bits+code if width == 1 else 'b'+bits+' '+code)

    for t,(row,frame) in enumerate(zip(stimulus.splitlines()[1:],frames,strict=True)):
        for i,(name,word) in enumerate(zip(list(ports)[1:9],row.split(),strict=True)):
            emit(name,int(word,10 if i < 4 else 16))
        if t == 0:
            for name,_ in LANES:
                emit(name,None)
            lines.append('$end')
        lines += [f'#{10000*t+5000}','1A']
        for name,value in frame.items():
            emit(name,value)
        lines += [f'#{10000*(t+1)}','0A']
    return '\n'.join(lines)+'\n'


def sweep(case, stimulus, frames):
    """Flip one bit for one edge, restoring that bit even across a hold."""
    p = case['size']
    hits = 0
    for t,frame in enumerate(frames):
        for (bus,width),field in zip(LANES,edges.FIELDS):
            for bit in range(width*p*p):
                changed = frames.copy()
                changed[t] = dict(frame, **{bus:frame[bus] ^ (1<<bit)})
                vcd = encode(p, stimulus, changed)
                csv,_,_,_ = wave.decode(case, StringIO(vcd), 5000)
                report = edges.compare(case,csv)
                first = report['first']
                require(report['mismatches'] == 1 and first['clock'] == t and
                        first['fields'] == [field] and
                        (first['row'],first['col']) == divmod(bit//width,p),
                        f'missed bit {bit} of {bus} at {t}')
                # The sign bit has a negative weight in a signed byte or word.
                index = edges.FIELDS.index(field)
                value = first['expected'][index]
                offset = bit % width
                weight = 1 << offset
                if width != 1 and offset == width-1:
                    weight = -weight
                wanted = value - weight if (value >> offset) & 1 else value + weight
                require(first['observed'][index] == wanted, 'incorrect signed bit weight')
                hits += 1
    return hits


def study(folder, exhaustive, check_page=False):
    recordings = {}
    for base,stem,edge in [('tile','tile',1),('case','observed',50)]:
        case = json.loads((folder/(base+'.json')).read_text())
        stimulus = (folder/('pins.txt' if base=='case' else 'tile.txt')).read_text()
        clean = pins.verify_boundary(case,stimulus)
        for suffix,csv in [('clean',clean),('fault',(folder/(stem+'.csv')).read_text())]:
            frames = pack(case,csv)
            vcd = encode(case['size'],stimulus,frames)
            report,restored = wave.check(case,StringIO(vcd),5000)
            require(restored == csv,'round trip changed CSV')
            first = report['first']
            if suffix == 'clean':
                require(first is None, 'clean trace failed')
            else:
                require(report['mismatches']==1 and first['clock']==edge and
                        first['fields']==['sum'] and first['expected'][4]==6059 and
                        first['observed'][4]==6060,'fault moved')
            recordings[base,suffix] = report
            name = f'{base}-{suffix}.vcd'
            with (folder/name).open('x',encoding='ascii') as f:
                f.write(vcd)
            print(name,report['samples'],report['wave'],flush=True)
            if exhaustive and suffix == 'clean':
                print(base,sweep(case,stimulus,frames),'single-bit changes located',flush=True)


    for name,src in [('wave.json','tile.json'),('transient.vcd','tile-fault.vcd')]:
        require((edges.ROOT/'examples'/name).read_text()==(folder/src).read_text(), 'stale '+name)
    page = edges.render([dict(recordings['case','fault'],label='replayWave'),
                         dict(recordings['tile','fault'],label='tileWave'),
                         dict(recordings['case','clean'],label='cleanWave')])
    if check_page:
        require((edges.ROOT/'wave.html').read_text()==page, 'stale wave.html')
    with (folder/'wave.html').open('x',encoding='utf8') as f:
        f.write(page)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path,help='fresh export from examples/pin_study.py')
    parser.add_argument('--sweep',action='store_true')
    parser.add_argument('--check',action='store_true',help='check the bundled offline page')
    args = parser.parse_args()
    study(args.folder,args.sweep,args.check)
