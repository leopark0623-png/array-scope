"""Check raw receiver samples against an unbounded request history."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RESET = (1,-1,0,0,-1,0)
IDLE = (0,-1,0,0,-1,0)
FIELDS = ('busy','killed','upper','write')


@dataclass(frozen=True)
class Ledger:
    generation: int = 0
    pending: tuple = (None,None)
    issued: int = 0
    request: int = -1
    response: int = -1

    def masks(self):
        occupied = killed = upper = 0
        for tag,entry in enumerate(self.pending):
            if entry is not None:
                owner,word = entry
                occupied += 1<<tag
                killed += (owner!=self.generation)<<tag
                upper += word<<tag
        return occupied,killed,upper

    def step(self,pins):
        reset,req,word,send,rsp,take = pins
        if reset:
            if pins!=RESET:
                raise ValueError('reset must suppress transfers')
            return Ledger(self.generation+1,self.pending),0
        if (req not in (-1,0,1) or rsp not in (-1,0,1) or
                send not in (0,1) or take not in (0,1) or word not in (0,1) or
                (req<0 and (send or word)) or (rsp<0 and take)):
            raise ValueError('invalid pins')
        if ((self.request>=0 and req!=self.request) or
                (self.response>=0 and rsp!=self.response)):
            raise ValueError('changed stalled offer')
        entries = list(self.pending)
        if req>=0 and (entries[req] is not None or word!=self.issued):
            raise ValueError('busy tag or incorrect request order')
        if rsp>=0 and entries[rsp] is None:
            raise ValueError('unsolicited response')
        write = 0
        if take:
            origin,position = entries[rsp]
            if origin==self.generation:
                write = 1<<position
            entries[rsp] = None
        if send:
            entries[req] = self.generation,word
        return Ledger(self.generation,tuple(entries),self.issued+send,
                      -1 if send else req,-1 if take else rsp),write


def vectors(job):
    for e in job['events']:
        if e[0]=='X':
            yield RESET
        elif e[0]=='G':
            yield (0,e[3],int(e[2]==8),e[4],e[5],e[6])
        else:
            yield IDLE


def encode(rows):
    return ''.join(' '.join(map(str,(t,*row)))+'\n' for t,row in enumerate(rows))


def decode(text,width):
    if not text:
        raise ValueError('empty stream')
    for t,line in enumerate(text.splitlines()):
        fields = line.split()
        if len(fields)!=width+1 or any(not re.fullmatch(r'-?[0-9]+',v) for v in fields):
            raise ValueError(f'clock {t} malformed row')
        tick,*values = map(int,fields)
        if tick!=t:
            raise ValueError(f'clock {t} got clock {tick}')
        yield tuple(values)


def reference(stream):
    state = Ledger()
    for t,pins in enumerate(stream):
        try:
            state,write = state.step(pins)
        except ValueError as exc:
            raise ValueError(f'clock {t} {exc}') from exc
        yield (*state.masks(),write)


def check(stream,samples):
    observed = iter(decode(samples,4))
    for t,want in enumerate(reference(stream)):
        got = next(observed,None)
        if got is None:
            raise ValueError(f'clock {t} missing capture')
        for field,a,b in zip(FIELDS,want,got):
            if a!=b:
                raise ValueError(f'clock {t} {field} expected {a} got {b}')
    if next(observed,None) is not None:
        raise ValueError('extra capture')


def replay(stream,binary=ROOT/'build/receiver'):
    return subprocess.check_output([binary],input=encode(stream),text=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action',required=True)
    exp = sub.add_parser('export')
    exp.add_argument('job',type=Path)
    exp.add_argument('plan',type=Path)
    exp.add_argument('--slots',type=int,required=True)
    exp.add_argument('output',type=Path)
    audit = sub.add_parser('check')
    audit.add_argument('pins',type=Path)
    audit.add_argument('samples',type=Path)
    args = parser.parse_args()
    try:
        if args.action=='export':
            from verify.diagnose import diagnose
            job = json.loads(args.job.read_text())
            plan = json.loads(args.plan.read_text())
            diagnose(job,args.slots,'both',plan,require_shadow=True)
            stream = list(vectors(job))
            list(reference(stream))
            with args.output.open('x') as file:
                file.write(encode(stream))
        else:
            stream = list(decode(args.pins.read_text(),6))
            check(stream,args.samples.read_text())
            print(len(stream),'clocks matched')
    except (OSError,ValueError) as exc:
        parser.error(str(exc))


if __name__=='__main__':
    main()
