"""Small reproducible jobs for the two-channel replacement probe."""
from stream_pins import CASE, capture


def job(bus='parallel', reset=51, first=-128):
    x = [row[:] for row in CASE['a']]
    x[0][0] = first
    if first==1:
        # B rows 0 and 2 cancel at column 0 and differ at column 1.
        x[0][2] = 1
    return dict(CASE,reset=reset,replacement=(x,CASE['b']),bus=bus,commit='00100')


if __name__=='__main__':
    for bus in ('parallel','priority'):
        for cut in (51,127,128):
            result = capture(**job(bus,cut))
            print(bus,cut,result['sink'],result['c'][0][0])
