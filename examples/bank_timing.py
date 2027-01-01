"""Two 24-byte transfers with a row crossing in each."""
from output_banks import job, capture

TIMINGS = (None,'serial','pipeline')


def workload(mask='1', timing=None, layout='stripe', bus='parallel'):
    a,b = [[2],[-3],[0],[-128]], [[1,2,-127]]
    return dict(job(3,mask,'reuse',layout),a=a,b=b,replacement=(a,b),
                width=24,size=4,bank_timing=timing,bus=bus)


if __name__=='__main__':
    for layout in ('linear','stripe'):
        for timing in TIMINGS:
            run = capture(**workload(timing=timing,layout=layout))
            print(layout,timing or 'direct',len(run['trace']),'clocks')
            print('clock  issued  returned  offered')
            for t,_,_,off,_,u,v in run['collections']:
                issued = [w for w in (u,v) if w>=0]
                arrived = [r[4] for r in run.get('bank_returns',[]) if r[0]==t]
                print(f'{t:5}  {str(issued):7} {str(arrived if timing else issued):9}',
                      off if run['trace'][t]['panel']=='C' else '-')
