"""Build the offline inspector from checked executions and an interval model."""
import json
import sys

from pin_reference import check
from test_stream_pins import demo
from packed_bytes import case


def layout(width):
    # Dense live cells in tile order, with physical holes in the right tail.
    for tile,cells in enumerate(((0,1,2,3),(0,2),(0,),(0,1))):
        sequence = [(tile,z,lane) for z in cells for lane in range(4)]
        for start in range(0,len(sequence),width):
            yield sequence[start:start+width]


def inspect(width,phase):
    j = dict(case(width=width),write='0'*phase+'1'+'0'*(4-phase))
    r = demo.capture(**j)
    check(j,r)
    groups = {}
    for t,x,g,tile,z,completed,lane in r['routes']:
        groups.setdefault(t,[]).append((tile,z,lane))
    if list(groups.values())!=list(layout(width)):
        raise AssertionError('physical order')
    fires = [(first,t) for t,g,first,tile,x in r['offers'] if r['trace'][t]['ready']]
    if list(groups)!=[first for first,_ in fires]:
        raise AssertionError('acceptance order')
    beats = []
    for first,t in fires:
        if t%5!=phase:
            raise AssertionError('ready mask')
        beats.append([first,t,r['trace'][t]['data']])
    words = []
    for _,x,g,tile,z,completed,lane in r['routes']:
        if lane==0:
            i,k = r['origins'][tile]
            pe = r['pins'][completed][2+z]
            words.append([tile,z,i+z//2,k+z%2,completed,pe[3]])
    # Widths need not align to words. Each distinct PE in a beat
    # contributes a separate source word regardless of lane count.
    fan = [len({z for tile,z,lane in group}) for group in groups.values()]
    return [len(r['trace']),max(fan),sum(fan),beats,words]


def export():
    return [[inspect(w,p) for p in range(5)] for w in range(1,17)]


if __name__=='__main__':
    data = export()
    if sys.argv[1:]==['--json']:
        print(json.dumps(data,separators=(',',':')))
    else:
        page = (demo.ROOT/'packing.html').read_text()
        if data!=json.loads(page.split('id="runs">')[1].split('</script>')[0]):
            raise AssertionError('stale dashboard')
        print('Width, peak words, total word selections, cycles for phases 0 through 4')
        for w,runs in enumerate(data,1):
            print(w,*runs[0][1:3],*[r[0] for r in runs])
