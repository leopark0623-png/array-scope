"""Turn matrix coordinates into per-bank queues, then transpose them into clocks."""
from collections import defaultdict
from itertools import zip_longest
from .edges import require


def response_config(run):
    """Reject invalid masks before using them to schedule edges."""
    if 'responses' not in run:
        return {}
    channel = run['responses']
    require(run.get('banking') and isinstance(channel,dict) and
            channel.get('mode') in ('serial','elastic'),'unexpected response channel')
    mask = channel.get('mask')
    require(isinstance(mask,str) and 1 <= len(mask) <= 64 and '1' in mask and
            set(mask) <= {'0','1'},'invalid response mask')
    return channel


def rounds(left, top, d, count, skew_a, skew_b):
    h, k, w = len(left), len(top), len(top[0])
    schedule = [defaultdict(list) for _ in range(k+h+w-2)]
    for side, matrix, skew in [(0,left,skew_a),(1,top,skew_b)]:
        for row, values in enumerate(matrix):
            for col, value in enumerate(values):
                lane = d+col if side else row
                address = row*len(values)+col
                word, byte = divmod(address,count)
                bank = (byte+skew*word)%count
                schedule[row+col][side,bank].append([lane,bank,address,value])
    for groups in schedule:
        queues = [sorted(q) for q in groups.values()]
        yield [sorted(item for item in row if item is not None)
               for row in zip_longest(*queues)] or [[]]


def calendar(plan, begin, holds, mode, mask):
    """Reserve the earliest legal service slot for each precomputed bank round.

    A row contains the mesh phase, active diagonal, issues and visible response.
    Refill can annotate a previous row without advancing its diagonal again.
    """
    rows = []
    for step,groups in enumerate(plan):
        if holds and step%5 == 2:
            rows.append(['stall',step,[],None])
        for group in groups:
            if not group or not mode:
                rows.append(['stall',step,group,None])
                continue
            if mode!='elastic' or not rows or rows[-1][3] is None:
                rows.append(['stall',step,[],None])
            rows[-1][2] = group
            issued = begin+len(rows)-1
            offset = (issued+1)%len(mask)
            wait = (mask+mask).index('1',offset)-offset
            payload = [[lane,value] for lane,_,_,value in group]
            for elapsed in range(wait+1):
                response = dict(issued=issued,ready=elapsed==wait,lanes=payload)
                rows.append(['stall',step,[],response])
        rows[-1][0] = 'mac'
    return rows
