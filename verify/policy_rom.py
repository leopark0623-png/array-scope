"""Compile preview certificates into bit-packed issue controllers."""
from .edges import require

MODES = ('tree','merged','trim','pruned')
ACTIONS = 'BIW'


def compile_rom(edges,lead,mode='trim',*,indexed=False):
    """Use implicit tree children or explicit backward links in a DAG."""
    require(type(lead) is int and 0<=lead<=63 and mode in MODES,'bad ROM format')
    require(1<=len(edges)<=512,'bad certificate length')
    require(type(indexed) is bool and (not indexed or mode=='pruned'),'index needs pruned tree')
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
    if indexed:
        # A breadth-first numbering keeps siblings consecutive. Their
        # destinations are still the (one-based) positions of their rows.
        groups = [[] for _ in range(states)]
        for parent,slot,bits,action,child in raw:
            groups[parent].append((slot,bits,action,child))
        order = [0]
        rows = []
        ends = []
        for src,node in enumerate(order):
            for slot,bits,action,child in groups[node]:
                rows.append((src,slot,bits,action,len(order)))
                order.append(child)
            ends.append(len(rows))
        require(len(order)==states,'disconnected policy')
        raw = rows
    kind = 3 if indexed else MODES.index(mode)
    header = (0xA<<28)|(kind<<26)|(lead<<20)|(states<<10)|len(raw)
    fields = [format(header,'032b')]
    if indexed:
        # The last two state ends always equal the row count.
        fields.extend(format(end,f'0{width}b') for end in ends[:-2])
    for parent,slot,bits,action,child in raw:
        prefix = '' if indexed else format(parent,f'0{width}b')
        fields.append(f'{prefix}{slot+1:02b}{bits}{ACTIONS.index(action):02b}')
        if not indexed and mode!='tree':
            fields.append(format(child,f'0{width}b'))
    s = ''.join(fields)
    blob = int(s+'0'*(-len(s)%8),2).to_bytes((len(s)+7)//8,'big')
    return blob,(states,len(raw),len(blob))
