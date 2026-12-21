"""Export fresh C++ edges for the browser replay audit, one start at a time."""
import json
from arbitration import MASKS, ROOT
from disturbance import capture, MASKS as BASE
from ports import policies


def edges(run):
    for f in run['trace']:
        if f['generation']!=2 or f['phase'] in ('switch','wait','commit'):
            continue
        inp = f.get('input',f)
        rd = inp['panel'] in ('A','B')
        wr = f['panel']=='C'
        yield [f['cycle'],f['tile'],f['phase'],
               [inp['target'],inp['panel'],inp['offset']] if rd else None,
               rd and inp['ready'],inp.get('contended',False),
               f['offset'] if wr else -1,wr and f['ready']]


def cases():
    caps = policies()['pair'][1]
    for pattern in MASKS:
        rows = json.loads((ROOT/'build'/('arb-'+pattern+'.json')).read_text())
        masks = BASE[:6]+(pattern,)+BASE[7:]
        for i,row in enumerate(rows):
            # Rotate through all seventeen faults and the clean case.
            selected = {i%18}
            if pattern=='00011101' and i in (38,41,57):
                selected.update((16,17))
            if pattern=='000111' and i==7:
                selected.add(9)
            if pattern=='01' and i==5:
                selected.add(0)
            for j in sorted(selected):
                for m,record in enumerate(row['events'][j]):
                    run = capture(ROOT/'build/arrayscope',row['key'],record[1] if j else None,
                                  masks=masks,repeat=6,prepare=True,dual=m>0,priority=m==2,caps=caps)
                    if len(run['trace'])!=record[0]:
                        raise ValueError('stale arbitration sweep')
                    yield [pattern,i,j-1,m,list(edges(run))]


if __name__=='__main__':
    with (ROOT/'build/arb-edges.jsonl').open('w') as out:
        for case in cases():
            out.write(json.dumps(case,separators=(',',':'))+'\n')
