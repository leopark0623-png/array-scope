"""Compare the fixed-rate calendars with fresh signed C++ captures."""
import json
from pathlib import Path
import sys

from test_output_port import check_port
from commit_schedule import designs, landmarks, witness


def compare(base, other, lock):
    if ([r[2] for r in base['snapshots']] != [r[2] for r in other['snapshots']]
            or base['reader']['owner'] != other['reader']['owner']):
        raise AssertionError('different products or reader owner')
    if lock:
        # A different free-running slot bit is allowed before a commit.
        # Include the final store and every earlier transfer and stall.
        stop = max(e['cycle'] for e in base['trace'] if e['panel']=='C')
        def prefix(r):
            return [{k:v for k,v in e.items() if k!='commit_slot'}
                    for e in r['trace'][:stop+1]]
        if prefix(base)!=prefix(other) or base['reader']!=other['reader']:
            raise AssertionError('changed prefix')


def generate():
    target = witness(3)
    start = target['reader_start']
    plan = designs([landmarks(job,check_port(job),start+1) for job in
                    (target,dict(target,reader_start=start+1))])
    chosen = plan[3][2]
    sweep = []
    for gap in (*range(1,33),64):
        cfg = witness(gap)
        t = cfg['reader_start']
        pair = []
        for shift in (0,1):
            job = dict(cfg,reader_start=t+shift)
            base = check_port(job)
            row = landmarks(job,base,t+1)
            for fire,_,mask in (plan if gap==3 else [plan[3]]):
                alt = dict(job,commit=mask)
                run = check_port(alt)
                compare(base,run,gap==3)
                end = landmarks(alt,run,t+1)['finish']
                if gap==3 and end!=(fire if shift else row['finish']):
                    raise AssertionError('unexpected scheduled publication')
                if mask==chosen:
                    row['changed'] = end
            pair.append(row)
        sweep.append(pair)
    return dict(plan=plan,sweep=sweep)


def check_page(data,write=False):
    page = Path(__file__).resolve().parents[1]/'store-bound.html'
    tag = '<script id="policy" type="application/json">'
    prefix,rest = page.read_text().split(tag)
    saved,suffix = rest.split('</script>',1)
    payload = json.dumps(data,separators=(',',':'))
    if write:
        page.write_text(prefix+tag+payload+'</script>'+suffix)
    elif payload!=saved:
        raise AssertionError('stale publication replay')


if __name__=='__main__':
    check_page(generate(),sys.argv[1:]==['--write'])
