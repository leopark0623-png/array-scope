"""Verify every clock before embedding the window around the slowest byte."""
from pathlib import Path
import json
import sys
from test_output_port import check_port
from store_bound import audit, deadline, witness


def window(gap):
    cfg = witness(gap)
    run = check_port(cfg)
    stores,history = audit(cfg,run)
    t = cfg['reader_start']
    stop = t+1+deadline(cfg['read'],cfg['reader_ready'],cfg['write'])
    if (t+1,stop,1 if gap==64 else 2) not in stores:
        raise AssertionError('missing tight example')
    e = run['trace'][t+1]
    return [t,e['offset'],e['data'],history[t:stop+1]]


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
