"""Audit output writes against signed products, tile ordering and publication."""
import argparse
import json
from pathlib import Path
from struct import pack


def need(ok, message):
    if not ok:
        raise ValueError(message)


def jobs_from(text, count=2):
    values = iter(map(int,text.split()))
    jobs = []
    for _ in range(count):
        m,k,n = [next(values,None) for _ in range(3)]
        need(all(x is not None and 1<=x<=128 for x in (m,k,n)), 'bad dimensions')
        def matrix(h,w):
            rows = [[next(values,None) for _ in range(w)] for _ in range(h)]
            need(all(x is not None and -128<=x<=127 for r in rows for x in r),'bad input')
            return rows
        jobs.append((matrix(m,k),matrix(k,n)))
    need(next(values,None) is None,'trailing input')
    return jobs


def reference(job,size,order):
    """List physical byte addresses in producer order, independent of C++ tiles."""
    a,b = job
    cols = list(zip(*b))
    c = [[sum(x*y for x,y in zip(row,col)) for col in cols] for row in a]
    data = b''.join(pack('<i',v) for row in c for v in row)
    m,n = len(a),len(cols)
    groups = {}
    for r in range(m):
        for j in range(n):
            groups.setdefault((r//size,j//size),[]).extend(range(4*(r*n+j),4*(r*n+j+1)))
    def rank(tile):
        i,j = tile
        if order=='col':
            return j,i
        return i,-j if order=='snake' and i%2 else j
    return c,data,[groups[k] for k in sorted(groups,key=rank)]


def audit(run,jobs):
    """Reject malformed traffic. Report first bad stored and published bytes separately."""
    cuts = run.get('return_path',{}).get('resets',[run['reset_at']])
    need('stores' in run and 'transaction' in run and len(jobs)==len(cuts)+1,'need audited replacement')
    tx = run['transaction']
    size,width,order = run['size'],run['bandwidth'],run['order']
    need(1<=size<=16 and 1<=width<=65536 and order in ('row','col','snake'),'bad config')
    masks = {'C':run['write_ready'],'K':tx['commit_ready']}
    need(all('1' in s and set(s)<=set('01') for s in masks.values()),'bad masks')
    stores = iter(run['stores'])
    gen = tile = off = count = lost = 0
    result,raw,route = reference(jobs[0],size,order)
    held = first = visible = prior = None
    writes = {}
    log = run['trace']
    need(log and len(log)==run['stats']['cycles'] and run['reset_at']>=0,'bad duration')
    for t,e in enumerate(log):
        need(e['cycle']==t and e['generation']==gen,'wrong clock or generation')
        panel = e['panel']
        reset = t in cuts
        need((e['phase']=='reset')==reset,'reset timing')
        if reset:
            need(panel=='-' and not e['valid'] and not e['ready'] and not e['data']
                 and e['pending']==0 and e['visible']==-1,'reset priority')
            lost += count
            prior = writes
            writes = {}
            held = None
            gen += 1
            tile = off = count = 0
            result,raw,route = reference(jobs[gen],size,order)
            continue
        if held is not None:
            need((panel,e['target'],e['offset'],e['data'])==held,'withdrawn output')
        need(panel in ('A','B','C','K','-') and e['valid']==(panel!='-'),'invalid panel')
        if panel in masks:
            mask = masks[panel]
            need(e['valid'] and not e['early'] and e['ready']==(mask[t%len(mask)]=='1'),
                 'wrong output handshake')
            held = None if e['ready'] else (panel,e['target'],e['offset'],e['data'])
        if panel=='C':
            need(e['phase']=='store' and tile<len(route) and e['target']==e['tile']==tile
                 and e['offset']==off,'wrong output destination')
            addresses = route[tile][off:off+width]
            need(e['data']==bytes(raw[i] for i in addresses).hex(),f'wrong bus data at {t}')
            if e['ready']:
                for lane,address in enumerate(addresses):
                    entry = next(stores,None)
                    need(isinstance(entry,list) and len(entry)==3 and all(type(x)==int for x in entry)
                         and entry[:2]==[t,address] and 0<=entry[2]<=255,'bad store event')
                    value = entry[2]
                    writes[address] = (t,value)
                    if value!=raw[address] and first is None:
                        row,col = divmod(address//4,len(result[0]))
                        first = dict(clock=t,generation=gen,address=address,lane=lane,
                                     row=row,col=col,byte=address%4,expected=raw[address],
                                     stored=value,previous=prior.get(address) if prior else None)
                count += len(addresses)
                off += len(addresses)
                if off==len(route[tile]):
                    tile += 1
                    off = 0
        elif panel=='K':
            need(e['phase']=='commit' and not e['data'] and e['target']==e['tile']==-1
                 and e['offset']==0 and count==len(raw),'invalid commit')
            if e['ready']:
                need(t==len(log)-1,'premature visibility')
                visible = gen
                count = 0
        else:
            need(e['phase'] not in ('commit','store') and not off and tile<len(route),
                 'interrupted output')
        need(e['pending']==count and e['visible']==(-1 if visible is None else visible),
             'bank visibility drift')
    need(visible==gen and next(stores,None) is None and len(run['stores'])==lost+len(raw),
         'incomplete publication or extra writes')
    need(tx['discarded_bytes']==lost and tx['generation']==gen and tx['committed_bytes']==len(raw)
         and tx['commit_cycle']==len(log)-1 and run['stats']['write_bytes']==lost+len(raw)
         and run['stats']['resets']==gen,'wrong publication totals')
    a,b = jobs[gen]
    need((run['m'],run['k'],run['n'])==(len(a),len(b),len(b[0])),'wrong job dimensions')
    c = run['c']
    need(len(c)==len(result) and all(len(row)==len(result[0]) for row in c),'bad output shape')
    need(all(type(v)==int and -2**31<=v<2**31 for row in c for v in row),'bad INT32')
    actual = b''.join(pack('<i',v) for row in c for v in row)
    bank = bytes(writes[i][1] for i in range(len(raw)))
    mismatches = [i for i,v in enumerate(actual) if v!=raw[i]]
    return dict(first_store=first,visible_errors=mismatches,
                snapshot_drift=[i for i,v in enumerate(actual) if v!=bank[i]],
                committed_at=len(log)-1,expected=raw.hex(),published=actual.hex())


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('jobs',type=Path)
    parser.add_argument('capture',type=Path)
    args = parser.parse_args()
    capture = json.loads(args.capture.read_text())
    count = 1+len(capture.get('return_path',{}).get('resets',[0]))
    report = audit(capture,jobs_from(args.jobs.read_text(),count))
    print(json.dumps(report,indent=2))
    if report['first_store'] or report['visible_errors'] or report['snapshot_drift']:
        raise SystemExit(1)
