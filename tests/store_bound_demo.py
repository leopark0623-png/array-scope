"""Verify every clock before embedding the window around the slowest byte."""
from pathlib import Path
import json
import sys
from test_output_port import check_port
from store_bound import audit, deadline, witness
from store_forecast import replay
from output_port import timing


def window(gap):
    cfg = witness(gap)
    run = check_port(cfg)
    stores,history = audit(cfg,run)
    t = cfg['reader_start']
    stop = t+1+deadline(cfg['read'],cfg['reader_ready'],cfg['write'])
    if (t+1,stop,1 if gap==64 else 2) not in stores:
        raise AssertionError('missing tight example')
    e = run['trace'][t+1]
    # Change only the request clock. Verify both prefixes predict the
    # observed grants for the same byte before exporting the paired view.
    cases = []
    for shift in (0,1):
        job = dict(cfg,reader_start=t+shift)
        actual = check_port(job) if shift else run
        trace = audit(job,actual)[1] if shift else history
        other = actual['trace'][t+1]
        if any(e[k]!=other[k] for k in ('generation','target','offset','data','panel')):
            raise AssertionError('different store')
        _,cap,pred = next(row for row in replay(job,actual) if row[0]==t+1)
        end = stop if gap==64 or not shift else t+gap
        if (cap.clock,pred.clock,pred.protected)!=(stop,end,'I' if shift else 'IR'):
            raise AssertionError('unexpected paired forecast')
        if [j for j in range(t+1,end) if trace[j][2]]!=list(pred.blocked):
            raise AssertionError('incorrect denial clocks')
        release,_,_,_,finish = timing(actual)
        cases.append([trace[t:end+1],pred.clock,pred.protected,release,finish])
    if gap==32 and [row[3:] for row in cases]!=[[1728,3298],[1792,3298]]:
        raise AssertionError('changed reader vs batch tradeoff')
    return [t,e['offset'],e['data'],stop,cases]


if __name__=='__main__':
    path = Path(__file__).resolve().parents[1]/'store-bound.html'
    tag = '<script id="data" type="application/json">'
    prefix,rest = path.read_text().split(tag)
    saved,suffix = rest.split('</script>',1)
    payload = json.dumps([window(i) for i in (*range(1,33),64)],separators=(',',':'))
    if sys.argv[1:]==['--write']:
        path.write_text(prefix+tag+payload+'</script>'+suffix)
    elif payload!=saved:
        raise AssertionError('stale grant timing replay')
