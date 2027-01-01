"""Build transfer intervals from the set of eligible absolute clocks."""
from pin_reference import check


def verify(cfg,run):
    # Validates all snapshots against fresh products and an independent
    # publication calendar, including the reset and the final clock.
    check(cfg,run)
    published = run['snapshots'][1:]

    def latest(clock):
        return next(row for row in reversed(published) if row[0]<=clock)

    first = max(cfg['reader_start'],published[0][0])
    _,owner,matrix = latest(first)
    width = cfg.get('reader_width',1)
    mask = cfg.get('reader_ready','1')
    words = sum(matrix,[])
    reader = run['reader']
    if (reader['owner'],reader['rows'],reader['cols'])!=(owner,len(matrix),len(matrix[0])):
        raise AssertionError('reader owner or shape')
    packets = [words[i:i+width] for i in range(0,len(words),width)]
    # Physical store addresses were checked above. Count a multi-byte
    # store once and exclude only the clocks with an actual transfer.
    writes = {t for t,_,_ in run['stores']} if cfg.get('output_port') else set()
    stop = first+(len(packets)+len(writes))*len(mask)
    slots = (t for t in range(first,stop) if mask[t%len(mask)]=='1' and t not in writes)
    observed = iter(reader['beats'])
    begin = first
    for i,packet in enumerate(packets):
        end = next(slots)
        for t in range(begin,end+1):
            visible = latest(t)[1]
            held = visible!=owner and (i+1<len(packets) or t!=end)
            expected = [t,owner,visible,i*width,t==end,4*len(words)*held,packet]
            got = next(observed,None)
            if expected!=got:
                raise AssertionError(f'clock {t} expected {expected} got {got}')
        begin = end+1
    if next(observed,None) is not None:
        raise AssertionError('extra reader offer')
