"""Compact the checked C++ event captures for local playback."""
import json
from pathlib import Path
from slot_rom import fixture,compare

PAGE = Path(__file__).resolve().parents[1]/'slot-rom.html'
TAG = '<script id="runs" type="application/json">'


def payload(base,results):
    data = {}
    def events(r):
        return [r[5],r[0],r[7],r[1],r[9],r[2]]
    for k in sorted(base):
        gap,phase,shift = k
        serial,parallel,shared,slow = [results[name] for name in ('serial','parallel','shared','slow')]
        row = [events(base[k]),events(serial[0][k]),parallel[0][k][:3],
               parallel[1][k][0],parallel[1][k][1],shared[1][k][0],slow[1][k][0]]
        for rows,meta in (parallel,shared,slow):
            selected = base[k] if meta[k][2] else parallel[0][k]
            if selected!=rows[k] or rows[k][5::2]!=base[k][5::2]:
                raise AssertionError(('cannot compress',k))
        data.setdefault(gap,[]).append(row)
    return json.dumps(data,separators=(',',':'))


def check_page(base,results,write=False):
    head,tail = PAGE.read_text(encoding='utf-8').split(TAG)
    old,body = tail.split('</script>',1)
    data = payload(base,results)
    if write:
        PAGE.write_text(head+TAG+data+'</script>'+body,encoding='utf-8')
    elif data!=old:
        raise AssertionError('stale lookup replay')


if __name__=='__main__':
    import sys
    jobs,base,profiles,table = fixture()
    check_page(base,compare(jobs,base,profiles,table),sys.argv[1:]==['--write'])
