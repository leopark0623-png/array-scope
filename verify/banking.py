"""Turn matrix coordinates into per-bank queues, then transpose them into clocks."""
from collections import defaultdict
from itertools import zip_longest
from .edges import require
from .return_path import audit


def response_config(run):
    """Reject invalid masks before using them to schedule edges."""
    if 'responses' not in run:
        audit(run,{})
        return {}
    channel = run['responses']
    require(run.get('banking') and isinstance(channel,dict) and
            channel.get('mode') in ('serial','elastic'),'unexpected response channel')
    mask = channel.get('mask')
    require(isinstance(mask,str) and 1 <= len(mask) <= 64 and '1' in mask and
            set(mask) <= {'0','1'},'invalid response mask')
    audit(run,channel)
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


def calendar(plan, begin, holds, mode, mask, link=None, *, skip_refill=None):
    """Reserve the earliest legal service slot for each precomputed bank round.

    A row contains the mesh phase, active diagonal, issues and visible response.
    A test may suppress one local elastic refill by absolute clock.
    Refill can annotate a previous row without advancing its diagonal again.
    """
    if skip_refill is not None:
        require(not link and mode=="elastic" and type(skip_refill) is int and skip_refill>=0,
                "invalid refill injection")
    if link and link.get('credits')==2:
        from .dual import calendar as dual_calendar
        return dual_calendar(plan,begin,holds,mask,link)
    rows = []
    for step,groups in enumerate(plan):
        if holds and step%5 == 2:
            rows.append(['stall',step,[],None])
        for group in groups:
            if not group or not mode:
                rows.append(['stall',step,group,None])
                continue
            if (mode!='elastic' or not rows or rows[-1][3] is None
                    or begin+len(rows)-1==skip_refill):
                rows.append(['stall',step,[],None])
            if link:
                # A second cancelled packet can occupy the live slot until
                # the first discard. The remaining one competes for returns.
                admission = link['release'] if link['policy']=='drain' else link.get('admit',-1)
                while begin+len(rows)-1 < admission:
                    rows.append(['stall',step,[],None])
                # Rotate the forbidden slot into the replacement calendar.
                tick = begin+len(rows)-1
                learner = link.get('learner')
                while (learner.block(link['origin']+tick) if learner else tick%64==link.get('forbidden')):
                    if link['waits'] is not None:
                        link['waits'].append(link['origin']+begin+len(rows)-1)
                    rows.append(['stall',step,[],None])
                    tick += 1
            rows[-1][2] = group
            issued = begin+len(rows)-1
            times = link['times'] if link else [1]
            if link and link.get('motion'):
                cut,delta = link['motion']
                # The table is already relative to the calendar origin.
                offset = delta if link['origin']+issued>=cut else 0
                due = issued+times[(issued-offset)%len(times)]
            else:
                due = issued+times[issued%len(times)]
            # Reserve the first available slot. An earlier current packet
            # can move the old reservation once, even across a tile boundary.
            if link and due <= link['release']:
                # A fault replay can explicitly give the newer issue a tie.
                if due > link['due'] or (due==link['due'] and not link.get('reverse_tie')):
                    due = link['release']+1
                elif '1' not in ''.join(mask[t%len(mask)] for t in range(due,link['release'])):
                    release = link['release']+1
                    off = release%len(mask)
                    link['release'] = release+(mask+mask).index('1',off)-off
            rows.extend(['stall',step,[],None] for _ in range(due-issued-1))
            offset = due%len(mask)
            wait = (mask+mask).index('1',offset)-offset
            if link and link.get('learner'):
                start = link['origin']
                link['learner'].observe(start+issued,start+due,start+due+wait)
            payload = [[lane,value] for lane,_,_,value in group]
            for elapsed in range(wait+1):
                response = dict(issued=issued,ready=elapsed==wait,lanes=payload)
                rows.append(['stall',step,[],response])
        rows[-1][0] = 'mac'
    return rows
