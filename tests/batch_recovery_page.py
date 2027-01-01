"""Export real paired stream events for the offline replay."""
import json
from pathlib import Path
import sys

from batch_pair import cases, compare

PAGE = Path(__file__).resolve().parents[1]/'batch-recovery.html'


def payload(data):
    out = {}
    for pause,policies in data.items():
        for k in policies[0]:
            if k[:2]!=(2,2):
                continue
            rows = []
            for policy in policies:
                a,b = policy[k]
                rows.append([a[2],b[4],b[5]+2,b[0],b[6],b[1],b[8],b[2]])
            out[f'{pause}-{k[2]}-{k[3]}'] = rows
    return json.dumps(out,separators=(',',':'))


def check(data,write=False):
    mark = '<script id="events" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(mark)
    saved,end = rest.split('</script>',1)
    text = payload(data)
    if write:
        PAGE.write_text(head+mark+text+'</script>'+end,encoding='utf8')
    elif text!=saved:
        raise AssertionError('stale batch replay')


if __name__=='__main__':
    selected = {k:v for k,v in cases() if k[:2]==(2,2)}
    check({p:compare(selected,p) for p in (0,1,2,10,11,20,29)},'--write' in sys.argv)
