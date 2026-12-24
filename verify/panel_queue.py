"""Calendar-based oracle for delayed, out-of-order split-K input reads."""
import heapq


def transfers(a, b, target, width, depth, masks, mode, queue, clock, reset, reserve=None):
    slots, delays, ready = queue
    read, _, enable = masks
    m, n = len(a), len(b[0])

    # Enumerate physical byte addresses on actual enabled ingress clocks.
    # No dependency on the C++ slot scan or its closed-form release rule.
    consumed = {}
    ingress = {}
    cursor = clock
    if target:
        for step in range(depth+m+n-2):
            while enable[cursor%len(enable)]=='0':
                cursor += 1
            ingress[cursor] = set()
            for side, count in [('A',m),('B',n)]:
                for lane in range(count):
                    q = step-lane
                    if 0<=q<depth:
                        address = lane*depth+q if side=='A' else q*n+lane
                        consumed[side,address] = cursor
                        ingress[cursor].add(side)
            cursor += 1

    packed = {'A':[x for row in a for x in row[target:target+width]],
              'B':[x for row in b[target:target+width] for x in row]}
    beats = []
    for side in ('BA' if target else 'AB'):
        for pos in range(0,len(packed[side]),8):
            data = packed[side][pos:pos+8]
            release = max(consumed[side,i] for i in range(pos,pos+len(data))) if target else -1
            beats.append((side,data,release))

    pending = []
    buffered = set()
    sent = step = 0
    drain = False
    while pending or buffered or (not drain and (sent<len(beats) or clock<cursor)):
        if clock in reset:
            yield ['X',0,0,0,1,0,0], None
            drain = True
            buffered.clear()
            clock += 1
            continue
        used = len(pending)+len(buffered)
        request = sent if not drain and used<slots and sent<len(beats) else -1
        grant = int(request>=0 and read[clock%len(read)]=='1')
        response = pending[0][1] if pending and pending[0][0]<=clock else -1
        accept = int(response>=0 and ready[clock%len(ready)]=='1')
        if reserve:
            accept = reserve(clock, response)
        busy = ingress.get(clock,()) if mode=='shared' else ()
        install = min((j for j in buffered if beats[j][2]<clock and beats[j][0] not in busy),
                      default=-1)
        side, data, _ = beats[response] if response>=0 else (None,[],None)
        advance = int(not drain and clock in ingress)
        yield ['D' if drain else 'Q',target,step,advance,request,grant,response,accept,
               install,used,data], side
        if install>=0:
            buffered.remove(install)
        if accept:
            heapq.heappop(pending)
            if not drain:
                buffered.add(response)
        if grant:
            heapq.heappush(pending,(clock+delays[sent%len(delays)],sent))
            sent += 1
        step += advance
        clock += 1
