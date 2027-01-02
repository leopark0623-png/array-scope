"""Regenerate the scalar reader-phase controls from C++ handshakes."""
import json
import sys

from batch_pair import pulse
from batch_recovery_page import PAGE
from drain_sweep import SCALAR, sweep, workloads


def examples():
    k = (3,4,SCALAR,'1','1','1',(SCALAR,SCALAR))
    a,b = dict(workloads())[k]
    for period in range(1,33):
        for offset in range(period):
            u = pulse(period,offset)
            yield (*k[:5],u,k[6]),(a,dict(b,reader_ready=u))


def payload(rows):
    out = []
    for key in rows[0]:
        record = []
        for table in (rows[0],rows[1],rows[3]):
            a,b = table[key]
            record.append([a[2],b[0],b[-1][0][0],b[3],b[2],max(b[2:4])])
        out.append(record)
    return json.dumps(out,separators=(',',':'))


def check(rows,write=False):
    tag = '<script id="captures" type="application/json">'
    head,rest = PAGE.read_text(encoding='utf8').split(tag)
    saved,end = rest.split('</script>',1)
    data = payload(rows)
    if write:
        PAGE.write_text(head+tag+data+'</script>'+end,encoding='utf8')
    elif data!=saved:
        raise AssertionError('reader captures differ from C++')


if __name__=='__main__':
    check(sweep(dict(examples()),0),'--write' in sys.argv)
