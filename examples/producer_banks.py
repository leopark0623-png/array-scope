"""Three uninterrupted jobs with an independent, backpressured result reader."""
from bank_reader import request, capture


def sequence(banks=2, width=1, ready='000001', start=64):
    return dict(request(-1,start,width,ready),producer_banks=banks)


def metrics(run):
    begin = run['snapshots'][2][0]+1
    launch = next(e['cycle'] for e in run['trace'][begin:] if e['phase']!='bank_wait')
    f = run['footprint']
    return dict(release=run['reader']['beats'][-1][0],launch=launch,wait=launch-begin,
                commit=run['transaction']['commit_cycle'],
                output=f['bank_a']+f['bank_b']+f['bank_c'],capacity=f['capacity'],
                peak=f['peak_live'])


if __name__=='__main__':
    for width,ready in [(1,'000001'),(1,'110011'),(4,'111111')]:
        for banks in (2,3):
            print(width,ready,banks,metrics(capture(**sequence(banks,width,ready))))
