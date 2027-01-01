"""Synthetic cases for one-transfer output lookahead."""
from bank_timing import workload, capture


def shared(mask='11001', phase=6, bus='priority', ahead=None, cut=999):
    # The final byte of the next tile's B panel competes with C.
    a = [[1]*6,[2]*6]
    b = [[1,2,3] for _ in range(6)]
    read = ''.join('1' if i==phase else '0' for i in range(7))
    return dict(workload(mask,'pipeline',bus=bus),a=a,b=b,replacement=([[-128]],[[127]]),
                size=2,space=128,read=read,order='row',width=5,reset=cut,pack_ahead=ahead)


def wide(mask='0001110', ahead=None, cut=999):
    return dict(workload(mask,'pipeline'),reset=cut,pack_ahead=ahead,
                replacement=([[-128]],[[127]]))


if __name__=='__main__':
    for name,case in [('wide',wide),('shared',shared)]:
        for ahead in (None,1):
            run = capture(**case(ahead=ahead))
            print(name,'ahead' if ahead else 'baseline',len(run['trace']),'clocks')
            print('clock  held bytes  cursor  buffered  outstanding  complete')
            for row in run.get('pack_state',[]):
                print(row[0],*row[3:])
            for e in run['trace']:
                if e.get('input',{}).get('contended'):
                    print('input lost arbitration at',e['cycle'])
