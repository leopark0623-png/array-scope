"""Compare the descriptor registers to values reconstructed from the job plan."""
from verify.receiver import Ledger,vectors

NAMES = ('clock','generation','valid','pending.M','pending.K','pending.N','pending.D',
         'selected','active.M','active.K','active.N','active.D')


def check_data(job,operands,depths):
    """Run after setup validation. Never use the returned data as the oracle."""
    rows = job['descriptor_state']
    if not isinstance(rows,list):
        raise ValueError('expected descriptor samples')
    records = [(len(a),len(b),len(b[0]),d) for (a,b),d in zip(operands,depths)]
    ledger = Ledger()
    empty = (0,0,0,0)
    active = empty
    selected = -1
    valid = index = 0
    pending = list(empty)
    for t,(event,pins) in enumerate(zip(job['events'],vectors(job))):
        op = event[0]
        if op not in ('G','X','I'):
            continue
        ledger,write = ledger.step(pins)
        generation = ledger.generation
        if op=='X':
            pending = list(empty)
            valid = 0
        if write:
            start = 2 if write==2 else 0
            pending[start:start+2] = records[generation][start:start+2]
            valid |= write
        if op=='I':
            if valid!=3 or any(ledger.pending):
                raise ValueError(f'clock {t} incomplete setup')
            active = records[generation]
            selected = generation
        want = (t,generation,valid,*pending,selected,*active)
        if (index>=len(rows) or not isinstance(rows[index],list) or len(rows[index])!=len(want)
                or any(type(x) is not int for x in rows[index])):
            raise ValueError(f'clock {t} missing or malformed data sample')
        for key,expected,value in zip(NAMES,want,rows[index]):
            if expected!=value:
                raise ValueError(f'clock {t} job {generation} {key} expected {expected} got {value}')
        index += 1
    if len(rows)!=index:
        raise ValueError('extra data sample')
