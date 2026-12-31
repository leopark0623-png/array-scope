"""Reproduce a split INT32 write across reset and compare arbitration policies."""
from stream_pins import CASE, capture


def study(bus, width):
    cfg = dict(CASE,width=width,bus=bus)
    rows = capture(**cfg)['trace']
    both = sum(1 for r in rows if r['ready'] and r.get('input',{}).get('ready'))
    held = [r['cycle']+1 for r in rows if r['pending']%4 and 'input' in r
            and not r['ready'] and not r['input']['ready']]
    return len(rows), both, held


if __name__=='__main__':
    print('bus width clocks simultaneous_grants reset_after_both_held_with_split_word')
    for width in (1,2,3):
        for bus in ('parallel','priority'):
            print(bus,width,*study(bus,width))
    for bus in ('parallel','priority'):
        job = capture(**dict(CASE,reset=51),bus=bus)
        print(bus,job['stats'],job['sink'])
        for row in job['trace'][49:53]:
            print(row)
