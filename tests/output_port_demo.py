"""Rebuild the event replay from independently checked C++ runs."""
import json
from pathlib import Path
import sys

from test_output_port import checked, check_port
from output_port import POLICIES, trial, timing


def collect(cfg):
    run = check_port(cfg) if cfg['output_port'] else checked(cfg)
    reader = run['reader']
    beats = {b[0]:b for b in reader['beats']}
    wins = dict(reader.get('conflicts',[]))
    clocks = []
    times = timing(run)
    for t in range(cfg['reader_start'],times[-1]+1):
        beat = beats.get(t)
        row = run['trace'][t] if t<len(run['trace']) else None
        store = row and row['panel']=='C'
        write = ('write' if row['ready'] else 'held') if store else 'idle'
        read = 'done' if not beat else 'read' if beat[4] else 'blocked'
        phase = row['phase'] if row else 'done'
        if row and row['commit_fire']:
            phase = 'publish '+str(row['generation'])
        clocks.append([read,beat[6][0] if beat else None,write,
                       row['offset'] if store else None,phase,wins.get(t)])
    return dict(times=times,clocks=clocks)


def data():
    return [dict(banks=n,start=start,mask=mask,
                 runs=[collect(trial(p,n,start,mask)) for p in POLICIES])
            for n,start,mask in [(2,55,'010001'),(3,64,'000110'),(3,64,'000010')]]


if __name__=='__main__':
    page = Path(__file__).resolve().parents[1]/'output-port.html'
    tag = '<script id="data" type="application/json">'
    prefix,rest = page.read_text().split(tag)
    saved,suffix = rest.split('</script>',1)
    payload = json.dumps(data(),separators=(',',':'))
    if sys.argv[1:]==['--write']:
        page.write_text(prefix+tag+payload+'</script>'+suffix)
    elif saved!=payload:
        raise AssertionError('stale output port replay')
