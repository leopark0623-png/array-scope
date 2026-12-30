"""Cross-check retry recorder faults or decode two validity flags and 60 time bits."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.retry_capture_scan import ALPHABET, PAGE, SPARSE, saved_groups
from examples.double_reset import require
from retry_capture import diagnose

BINARY = ROOT/'build/retry-integrity'
MASK = (1 << 30) - 1


def decode(groups,frame):
    if len(frame) != 62 or set(frame)-set('01'):
        raise ValueError('expected two error flags followed by sixty binary digits')
    faults = [name for name,bit in zip(('direct','registered'),frame) if bit=='1']
    if faults:
        return dict(state='reject',runs=faults,candidates=[])
    return diagnose(groups,frame[2:])


def mappings():
    # Edit a list of source identities, independent of the streaming sender.
    ids = list(range(15))
    yield (0,0,0), ids
    for length in range(1,8):
        for a in range(16-length):
            for b in range(16-length):
                if abs(a-b) < length:
                    continue
                expanded = ids[:b]+ids[b:b+length]+ids[b:]
                received = [i for i in expanded if not a <= i < a+length]
                yield (length,a+1,b+1), received


def square_free(prefix='',length=15,alphabet='012'):
    """First sequence with no adjacent equal nonempty blocks."""
    if len(prefix)==length:
        return prefix
    for ch in alphabet:
        trial = prefix+ch
        if all(trial[-n:]!=trial[-2*n:-n] for n in range(1,len(trial)//2+1)):
            result = square_free(trial,length,alphabet)
            if result is not None:
                return result
    return None


def profiles():
    tags = square_free()
    for scenario,ids in mappings():
        require(len(ids)==15,'bad reference length')
        flags = sum(1 << bit for bit,m in [(30,2),(31,4)]
                    if any((i-src)%m for i,src in enumerate(ids)))
        flags |= int(''.join(tags[i] for i in ids)!=tags) << 32
        slots = tuple(ids[p-1] for p in SPARSE)
        yield scenario,flags,slots


def pack(values):
    a,b,c,d,e = values
    return (a<<24) | (b<<18) | (c<<12) | (d<<6) | e


def sweep():
    html = PAGE.read_text(encoding='utf-8')
    groups = saved_groups(html)
    known = {int(word,2):next(iter(labels)) for word,labels in groups.items()}
    require(len(known)==540 and all(len(g)==1 for g in groups.values()),'clean catalog')
    rows = json.loads(html.split('id="observations">')[1].split('</script>')[0])
    cases = list(profiles())
    require(len(cases)==617,'fault set')
    keys = [(25+i//64,i%64) for i in range(len(rows))]
    results = subprocess.check_output([BINARY],text=True,timeout=180,
                                      input=''.join(f'{d} {p}\n' for d,p in keys)).splitlines()
    require(len(results)==len(rows),'missing simulation')
    counts = {n:Counter() for n in range(1,8)}
    witness = {}
    for key,row,line in zip(keys,rows,results):
        times = list(map(ALPHABET.index,row))
        label,*reports = map(int,line.split())
        require(len(reports)==2*len(cases) and label==times[30],('reference',key))
        direct,reg = reports[0],reports[len(cases)]
        clean = (direct<<30) | reg
        require(decode(groups,f'00{clean:060b}')['candidates']==[label],('clean word',key))
        for side in (0,1):
            t = times[15*side:15*side+15]
            for j,((length,lost,replayed),flags,slots) in enumerate(cases):
                report = reports[j+side*len(cases)]
                a,b,c,d,e = slots
                if report != flags | pack((t[a],t[b],t[c],t[d],t[e])):
                    raise AssertionError((key,side,length,lost,replayed,report))
                if not length:
                    continue
                word = (((report & MASK)<<30) | reg) if not side else ((direct<<30) | (report & MASK))
                predicted = known.get(word)
                state = ('unchanged' if word==clean else 'unknown' if predicted is None
                         else 'correct' if predicted==label else 'wrong')
                counter = counts[length]
                counter[state] += 1
                counter['toggle'] += (report>>30)&1
                counter['mod4'] += (report>>31)&1
                counter['schedule'] += report>>32
                # Only two error flags and the 60-bit payload reach the host.
                flags_out = (report>>32) << (1-side)
                result = decode(groups,f'{flags_out:02b}{word:060b}')
                if result['state']!='reject' or result['candidates']:
                    raise AssertionError(('accepted fault',key,side,length,lost,replayed))
                if state=='wrong':
                    counter['lost_first' if lost<replayed else 'repeat_first'] += 1
                    if length not in witness:
                        witness[length] = (key,side,lost,replayed,label,predicted,f'{flags_out:02b}{word:060b}')
    print('2560 clean pairs, 5120 C++ runs, all source labels and receiver reports matched')
    for n,stats in counts.items():
        total = 5120*(16-2*n)*(17-2*n)
        require(sum(stats[k] for k in ('unchanged','unknown','correct','wrong'))==total,
                ('coverage',n))
        require(stats['toggle']==total*(n%2) and stats['mod4']==total*(n%4!=0)
                and stats['schedule']==total,('tag coverage',n))
        require(stats['wrong']==[16089,6,19589,108,34,95,27][n-1],('wrong diagnoses',n))
        print('length',n,dict(stats),'first wrong lookup',witness[n])
    print('Rejected',sum(c['schedule'] for c in counts.values()),'damaged frames,',
          sum(c['wrong'] for c in counts.values()),'wrong unguarded lookups')
    return counts


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decode',help='direct and registered error flags, then payload')
    args = parser.parse_args()
    if args.decode is None:
        sweep()
    else:
        try:
            print(json.dumps(decode(saved_groups(PAGE.read_text(encoding='utf-8')),args.decode)))
        except ValueError as exc:
            parser.error(str(exc))
