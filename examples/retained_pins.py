"""Three different matrix shapes on one continuous clock."""
from stream_pins import capture


def job(reset=9999):
    return dict(a=[[2,-3],[1,4]], b=[[5,-2],[7,6]],
                update=([[1,2,3],[-2,4,5]],[[1,0,1],[2,-1,0],[-3,2,7]]),
                replacement=([[-128]],[[127,0,-128]]),
                size=2,order='snake',cache=2,width=3,space=16,holds=0,
                read='101',write='1001',commit='00100000',
                commit_mode='observed',bus='fair',reset=reset)


def cold_update(cfg,start):
    """Replay only the second job and retry, with no old visible result."""
    control = dict(cfg,reset=cfg['reset']-start)
    control['a'],control['b'] = control.pop('update')
    for name in ('read','write','commit'):
        mask = cfg[name]
        shift = start%len(mask)
        control[name] = mask[shift:]+mask[:shift]
    return control


if __name__=='__main__':
    for cut in (66,67):
        run = capture(**job(cut))
        print('reset',cut,run['snapshots'],run['sink'],run['footprint'])
        start = run['snapshots'][1][0]+1
        control = capture(**cold_update(job(cut),start))
        print('clocks from update launch with and without prior result',
              len(run['trace'])-start,len(control['trace']))
