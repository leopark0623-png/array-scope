"""Compare two read ports with and without split-word reuse."""
from packed_bytes import case, capture


def job(mask='0000111',ports='reuse',bus='parallel'):
    return dict(case(bus=bus),write=mask,commit='1',ports=ports)


def reads(run):
    return sum(z>=0 for row in run['collections'] for z in row[-2:])


if __name__=='__main__':
    for mode in ('reread','reuse'):
        result = capture(**job(ports=mode))
        print(mode,len(result['trace']),'cycles',reads(result),'word reads')
        print('clock generation tile byte_offset buffered port0 port1')
        for sample in result['collections']:
            print(*sample)
        print('accept clocks', [t for t,*_ in result['offers'] if result['trace'][t]['ready']])
