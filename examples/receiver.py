"""Exercise each reachable control transition and isolate a stalled reply."""
from collections import deque
from pathlib import Path
import json
import os
import shlex
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.shadow import scenario
from verify.diagnose import diagnose,require
from verify.handoff import make_plan
from verify.receiver import Ledger,RESET,check,decode,encode,reference,replay,vectors
from verify.split_k import compare,expected,run


def options(tags,held):
    if held<0:
        yield -1,0
    for tag in tags:
        if held in (-1,tag):
            yield tag,0
            yield tag,1


def choices(state):
    yield RESET
    free = [i for i,r in enumerate(state.pending) if r is None and state.issued<2]
    busy = [i for i,r in enumerate(state.pending) if r is not None]
    for req,send in options(free,state.request):
        for rsp,take in options(busy,state.response):
            yield (0,req,state.issued if req>=0 else 0,send,rsp,take)


def graph():
    # Ages can be merged only when the slot's relation to this job agrees.
    # No later soft reset can turn an old generation back into the current one.
    seen = set()
    queue = deque([(Ledger(),[])])
    paths = []
    while queue:
        state,path = queue.popleft()
        key = state.masks(),state.issued,state.request,state.response
        if key in seen:
            continue
        seen.add(key)
        for pins in choices(state):
            successor,_ = state.step(pins)
            paths.append(path+[pins])
            queue.append((successor,paths[-1]))
    return len(seen),paths


def play(paths,binary):
    raw = subprocess.check_output([binary,'--batch'],text=True,
                                  input=''.join(map(encode,paths)))
    lines = raw.splitlines()
    offset = 0
    for path in paths:
        end = offset+len(path)
        yield '\n'.join(lines[offset:end])+'\n'
        offset = end
    require(offset==len(lines),'wrong batch length')


def campaign(write):
    from wide_mutation import mutant
    states,paths = graph()
    for path,text in zip(paths,play(paths,ROOT/'build/receiver'),strict=True):
        check(path,text)
    args,opts = scenario((1,2),tags=(2,3,1),ack='000001')
    plan = make_plan(args,opts)
    good = run(*args,**opts,observe=True)
    compare(good,expected(*args,**opts))
    diagnose(good,2,'both',plan,require_shadow=True)
    stream = list(vectors(good))
    correct = replay(stream)
    check(stream,correct)

    with mutant('early') as binary:
        # Build both the complete accelerator and its pin driver with the
        # same changed header. Using the original driver path would include
        # the unmodified header next to it.
        bad = run(*args,binary=binary,**opts,observe=True)
        require(good==bad,'early write became visible in the sparse trace')
        driver = binary.parent/'receiver'
        shutil.copyfile(ROOT/'src/receiver.cpp',driver.with_suffix('.cpp'))
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17',
                        driver.with_suffix('.cpp'),'-o',driver],check=True)
        early = replay(stream,driver)
        affected = []
        for path,text in zip(paths,play(paths,driver),strict=True):
            rows = list(decode(text,4))
            expected_rows = list(reference(path))
            require(len(rows)==len(path),'incomplete capture')
            for i,(pins,got,want) in enumerate(zip(path,rows,expected_rows)):
                tag = pins[4]
                # A stalled live reply is the only place this mutation may act.
                stalled = tag>=0 and not pins[5] and not (want[1] & (1<<tag))
                value = 1+int(bool(want[2] & (1<<tag))) if stalled else want[3]
                require(got==(*want[:3],value),'unexpected fault signature')
                if got!=want and i==len(path)-1:
                    affected.append((path,text))

    shortest,short_fault = min(affected,key=lambda item:len(item[0]))
    samples = list(decode(correct,4))
    injected = list(decode(early,4))
    faults = [t for t,(a,b) in enumerate(zip(samples,injected,strict=True)) if a!=b]
    require(faults==[6,7,8,9,10,12,13,14,15,16] and good['commit']==[2,33],
            'changed early-write witness')
    for pins,capture,clock in [(stream,early,6),(shortest,short_fault,1)]:
        try:
            check(pins,capture)
        except ValueError as exc:
            require(str(exc)==f'clock {clock} write expected 0 got 1',str(exc))
        else:
            raise ValueError('missed write under backpressure')
    require((states,len(paths),len(affected))==(105,540,52),'changed state coverage')
    print(states,'states',len(paths),'transitions',len(affected),'affected transitions',
          len(shortest),'edges in shortest failure')
    print('same full JSON',len(stream),'clocks, early writes',faults)
    def save(name,content):
        path = ROOT/'examples'/('receiver-'+name)
        if write:
            path.write_text(content)
        require(path.read_text()==content,'stale fixture '+name)
    save('stimulus.txt',encode(stream))
    save('control.txt',correct)
    save('early.txt',early)
    save('minimal.txt',encode(shortest))
    save('minimal-early.txt',short_fault)
    demo = dict(pins=stream,control=samples,fault=injected,commit=good['commit'],result=good['c'])
    save('data.js','const receiverData = '+json.dumps(demo,separators=(',',':'))+';\n')


if __name__=='__main__':
    campaign('--write' in sys.argv)
