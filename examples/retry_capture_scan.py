"""Regenerate the retry corpus, check the online C++ sampler and replay a word."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.order_replay import compare, PAGE
from examples.double_reset import require
from retry_capture import (capture, diagnose, index, minimum, responses,
                           selection, target)

BINARY = ROOT/'build/retry-sample'
FULL = tuple(range(1,16))
SPARSE = (1,2,5,7,14)
ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_'


def replay():
    result = {}
    for lag in range(25,65):
        for phase in range(64):
            lat = [24]*64
            lat[phase] = lag
            result[lag,phase] = responses(compare('1',lat))
    return result


def sample(keys,positions,width,exe=BINARY):
    mask = selection(positions)
    payload = ''.join(f'{lag} {phase} {width} {mask}\n' for lag,phase in keys)
    words = subprocess.check_output([exe],input=payload,text=True,timeout=180).splitlines()
    require(len(words)==len(keys),'missing sample')
    return words


def verify(catalog,exe=BINARY):
    require(list(catalog)==[(d,p) for d in range(25,65) for p in range(64)],'catalog order')
    for width,positions in [(5,FULL),(6,SPARSE),(6,FULL)]:
        words = sample(catalog,positions,width,exe)
        for key,word in zip(catalog,words):
            require(word==capture(catalog[key],positions,width), ('sampler mismatch',key))
    require(minimum(catalog,5) is None, 'five-bit alias lost')
    require(minimum(catalog,6)==SPARSE, 'sparse optimum')
    require(minimum(catalog,6,True)==FULL[:14], 'contiguous optimum')
    # Even with full clocks no four samples can distinguish the labels.
    require(all(max(t) < 1024 for times in catalog.values() for t in times),'ten-bit overflow')
    require(minimum(catalog,10)==SPARSE,'full-clock optimum')
    small = {k:v for k,v in catalog.items() if k[0]==60}
    require(minimum(small,3)==(1,5,7,11),'single-delay calibration')
    groups = index(catalog,SPARSE,6)
    require(len(groups)==540,'distinct sample count')
    for times in catalog.values():
        result = diagnose(groups,capture(times,SPARSE,6))
        require(result['candidates']==[target(times)],'ambiguous sparse word')
    print('2560 pairs, 3 sampler configurations, 540 distinct sparse words')
    return groups


def encode(catalog):
    # One character per six-bit observation. Label is ground truth from full
    # clocks, stored separately from the observation key used for matching.
    return [''.join(ALPHABET[x % 64] for side in zip(*times) for x in side)
            + ALPHABET[target(times)] for times in catalog.values()]


def saved_groups(html):
    words = json.loads(html.split('id="observations">')[1].split('</script>')[0])
    require(len(words)==2560,'incomplete catalog')
    groups = {}
    for n,row in enumerate(words):
        require(len(row)==31 and ALPHABET.index(row[-1])<=15,'invalid sample')
        bits = ''.join(format(ALPHABET.index(row[i+p-1]),'06b') for i in (0,15) for p in SPARSE)
        groups.setdefault(bits,{}).setdefault(ALPHABET.index(row[-1]),[]).append((25+n//64,n%64))
    return groups


def check_page(catalog,write=False):
    html = PAGE.read_text(encoding='utf-8')
    mark = 'id="observations">'
    start = html.index(mark)+len(mark)
    end = html.index('</script>',start)
    data = json.dumps(encode(catalog),separators=(',',':'))
    if write:
        PAGE.write_text(html[:start]+data+html[end:],encoding='utf-8')
    else:
        require(data==html[start:end],'stale response observations')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='refresh embedded records after verification')
    parser.add_argument('--decode',help='classify a 60-bit sparse word against the saved corpus')
    args = parser.parse_args()
    if args.decode is not None:
        if args.write:
            parser.error('choose either --decode or --write')
        groups = saved_groups(PAGE.read_text(encoding='utf-8'))
        try:
            print(json.dumps(diagnose(groups,args.decode)))
        except ValueError as exc:
            parser.error(str(exc))
    else:
        records = replay()
        verify(records)
        check_page(records,args.write)
