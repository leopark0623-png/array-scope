"""Build transfer intervals from the set of eligible absolute clocks."""
from pin_reference import check


def verify(cfg,run):
    # Validates all snapshots against fresh products and an independent
    # publication calendar, including the reset and the final clock.
    check(cfg,run)
    _,old,new = run['snapshots']
    first = max(cfg['reader_start'],old[0])
    _,owner,matrix = old if first<new[0] else new
    width = cfg.get('reader_width',1)
    mask = cfg.get('reader_ready','1')
    words = sum(matrix,[])
    reader = run['reader']
    if (reader['owner'],reader['rows'],reader['cols'])!=(owner,len(matrix),len(matrix[0])):
        raise AssertionError('reader owner or shape')
    packets = [words[i:i+width] for i in range(0,len(words),width)]
    stop = first+len(packets)*len(mask)
    slots = (t for t in range(first,stop) if mask[t%len(mask)]=='1')
    observed = iter(reader['beats'])
    begin = first
    for i,packet in enumerate(packets):
        end = next(slots)
        for t in range(begin,end+1):
            visible = old[1] if t<new[0] else new[1]
            held = visible!=owner and (i+1<len(packets) or t!=end)
            expected = [t,owner,visible,i*width,t==end,4*len(words)*held,packet]
            got = next(observed,None)
            if expected!=got:
                raise AssertionError(f'clock {t} expected {expected} got {got}')
        begin = end+1
    if next(observed,None) is not None:
        raise AssertionError('extra reader offer')
