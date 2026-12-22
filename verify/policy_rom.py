"""Compile preview certificates into bit-packed issue controllers."""
from .edges import require

MODES = ('tree','merged','trim','pruned')
ACTIONS = 'BIW'


def compile_rom(edges,lead,mode='trim'):
    """Use implicit tree children or explicit backward links in a DAG."""
    require(type(lead) is int and 0<=lead<=63 and mode in MODES,'bad ROM format')
    require(1<=len(edges)<=512,'bad certificate length')
    tree = [{} for _ in range(len(edges)+1)]
    raw = []
    for child,line in enumerate(edges,1):
        parent,slot,bits,action = line.split()
        parent,slot = int(parent),int(slot)
        key = (slot,bits)
        require(0<=parent<child and -1<=slot<=1 and key not in tree[parent] and
                len(bits)==1+lead and set(bits)<=set('01') and
                len(action)==1 and action in ACTIONS,'bad certificate')
        tree[parent][key] = (action,child)
        raw.append((parent,slot,bits,action,child))

    states = len(tree)
    if mode=='pruned':
        # Mark ancestors of waits, then keep the original topological order.
        needed = set()
        for parent,_,_,action,child in reversed(raw):
            if action=='W' or child in needed:
                needed.add(parent)
        ids = {0:0}
        keep = []
        for parent,slot,bits,action,child in raw:
            if action=='W' or child in needed:
                ids[child] = len(ids)
                keep.append((ids[parent],slot,bits,action,ids[child]))
        raw = keep
        states = len(ids)
        # Reuse the empty default-only encoding when there are no waits.
        mode = 'tree' if raw else 'trim'
    elif mode!='tree':
        # State 0 means issue whenever eligible for the rest of the job.
        ids = {():0}
        labels = {}
        raw = []
        for parent in reversed(range(len(tree))):
            exits = []
            for (slot,bits),(action,child) in sorted(tree[parent].items()):
                dest = labels[child]
                if mode=='trim' and dest==0 and action!='W':
                    continue
                exits.append((slot,bits,action,dest))
            signature = tuple(exits)
            if signature not in ids:
                ids[signature] = len(ids)
                raw.extend((ids[signature],*e) for e in exits)
            labels[parent] = ids[signature]
        states = len(ids)
        require(labels[0]==states-1,'invalid root')

    width = (states-1).bit_length()
    header = (0xA<<28)|(MODES.index(mode)<<26)|(lead<<20)|(states<<10)|len(raw)
    fields = [format(header,'032b')]
    for parent,slot,bits,action,child in raw:
        fields.append(f'{parent:0{width}b}{slot+1:02b}{bits}{ACTIONS.index(action):02b}')
        if mode!='tree':
            fields.append(format(child,f'0{width}b'))
    s = ''.join(fields)
    blob = int(s+'0'*(-len(s)%8),2).to_bytes((len(s)+7)//8,'big')
    return blob,(states,len(raw),len(blob))
