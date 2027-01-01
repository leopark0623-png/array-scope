"""Replay the same traffic with three policies for the output collector."""
from pack_ahead import shared, capture

POLICIES = (None, 1, 'guarded')


def chain(mask='10110', phase=6, bus='priority'):
    # Four tiles, with only one active column in the last tile.
    return dict(shared(mask, phase, bus), a=[[1, 1], [2, 2]],
                b=[list(range(1, 8)) for _ in range(2)], width=2)


def pending():
    # A second input blocks after collection has already started.
    return dict(shared(), size=4, width=12, a=[[i]*13 for i in range(4)],
                b=[list(range(1, 6)) for _ in range(13)],
                read='0'*26+'1', write='0000001', reset=9999)


def gain():
    return dict(shared(), a=[[1]*13, [2]*13], b=[list(range(1, 8)) for _ in range(13)],
                width=3, read='00001', write='1001')


if __name__ == '__main__':
    print('case      policy    clocks    denied input clocks')
    for job in (shared, chain, gain, pending):
        for policy in POLICIES:
            r = capture(**dict(job(), pack_ahead=policy))
            denied = [e['cycle'] for e in r['trace'] if e.get('input', {}).get('contended')]
            print(f"{job.__name__:9} {str(policy):9} {len(r['trace']):6}    {denied}")
