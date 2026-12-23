"""Replay one byte from a cancelled read on the next use of its wire ID."""
from dataclasses import replace
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.shape_study import BASE, capture
from verify.edges import require
from verify.witness import diagnose, restore


def stimulus(scale):
    def job(g):
        a = [(53*i+37*q+g)%256-128 for i in range(5) for q in range(5)]
        b = [127-(61*j+19*q+g)%256 for q in range(5) for j in range(3)]
        if g==2:
            b[2*3+2] = scale
        return tuple(a+b)
    return replace(BASE,shape=(5,5,3),skew='auto',first=11,second=25,
                   delay=9,mask='1011',stalls=1,data=tuple(map(job,range(3))))


def mutant(tmp):
    # Inject before the consumer and observer. Each Stream has independent state.
    source = (ROOT/'src/stream.hpp').read_text()
    hook = 'const bool old=receive_wire(reply,ready,now);'
    tap = 'if (observer) observer->ingress(now,false,ready,&reply);'
    require(source.count(tap) == 1, 'ingress moved')
    state = 'class Stream {'
    require(source.count(hook)==source.count(state)==1,'injection points changed')
    before = """
        const bool match=reply.tag==1 && reply.slot==1 && reply.sequence==0;
        if (match && armed) {
            reply.lanes.at(0).second=cancelled_byte;
            if (ready) armed=false;
        }
    """
    after = """
        const bool old=receive_wire(reply,ready,now);
        if (match && ready && old) {
            armed=true;
            cancelled_byte=reply.lanes.at(0).second;
        }
    """
    changed = source.replace(state,state+' bool armed=false; int cancelled_byte=0;')
    return compile_probe(tmp, changed.replace(tap, before+tap).replace(hook, after))


def compile_probe(tmp, stream):
    (tmp/'stream.hpp').write_text(stream)
    probe = (ROOT/'tests/watch.cpp').read_text()
    require(probe.count('"../src/stream.hpp"')==1,'probe include changed')
    (tmp/'watch.cpp').write_text(probe.replace('"../src/stream.hpp"','"stream.hpp"'))
    exe = tmp/'fault'
    subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17','-O0',
                    '-I',str(ROOT/'src'),str(tmp/'watch.cpp'),'-o',str(exe)],check=True)
    return exe


def outputs(binary):
    with TemporaryDirectory() as tmp:
        bad = mutant(Path(tmp))
        for scale in (0,1):
            c = stimulus(scale)
            _,t,_,clean = next(capture(binary,[c]))
            raw = subprocess.check_output([bad],input=c.line(),text=True,timeout=10).splitlines()
            doc = diagnose(c,raw)
            require(doc and restore(doc,binary.with_name('watch'))==raw,'failed round trip')
            first = doc['first']
            issue = first['reference_request']
            require(first['edge']==55 and first['field']=='value' and issue['issued']==52
                    and issue['previous_id']==20 and issue['tile']==[0,2],'wrong owner')
            require(t==127 and len(clean)==len(raw) and
                    [i for i,(x,y) in enumerate(zip(clean,raw)) if x!=y]==
                    [first['record']]+([len(raw)-1] if scale else []),'unexpected effects')
            expected = list(map(int,clean[-1].split()[2:]))
            actual = list(map(int,raw[-1].split()[2:]))
            expected[2] -= scale
            require(actual==expected,'wrong product delta')
            if scale==0:
                yield 'cancelled.json',json.dumps(doc,indent=2)+'\n'
            else:
                print('Exposed case, C[0,2] changed from',expected[2]+1,'to',actual[2],file=sys.stderr)


if __name__=='__main__':
    for name,text in outputs(ROOT/'build/watch'):
        if sys.argv[1:]==['--check']:
            require((ROOT/'examples'/name).read_bytes()==text.encode(),'stale witness')
            print('Verified',name)
        else:
            require(not sys.argv[1:],'expected --check or no arguments')
            print(text,end='')
