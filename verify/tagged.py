"""Schedule whole descriptor transactions, independent of the C++ slot machine."""
from typing import NamedTuple
from itertools import count


def validate(tags, descriptor, fetch):
    if (not descriptor or fetch is not None or len(tags)!=3 or
            any(type(v) is not int for v in tags) or tags[0] not in (1,2)
            or not all(1<=d<=64 for d in tags[1:])):
        raise ValueError('expected one or two tags and two positive delays up to 64')


def validate_policy(tags,defer,forecast,feedback):
    enabled = int(bool(defer)) + (forecast is not None) + (feedback is not None)
    if enabled and (enabled!=1 or not tags or tags[0]!=2):
        raise ValueError('select one policy with two tags')
    if forecast is not None and (not isinstance(forecast,str) or len(forecast)>32
                                 or set(forecast)-set('01') or '1' not in forecast):
        raise ValueError('invalid forecast mask')
    if feedback is not None and (type(feedback) is not int or not 1<=feedback<=32):
        raise ValueError('feedback timeout outside 1..32')


class Request(NamedTuple):
    due: int
    issue: int
    tag: int
    owner: int
    offset: int
    x: int
    y: int


class Bookings:
    def __init__(self,tags,defer=False,forecast=None,feedback=None,dedicated=False,reply_burst=None):
        self.reply_burst = reply_burst
        self.dedicated = dedicated
        self.feedback = feedback
        self.defer = defer or forecast is not None
        self.prediction = None if forecast is None else [
            (forecast+forecast).index('1',i)-i for i in range(len(forecast))]
        self.capacity,*self.delays = tags
        self.old = []
        self.peak = self.dropped = self.count = self.waits = 0

    def plan(self,start,pulse,owner,fields,read,port,events,trace):
        # By default spills have first claim until X.
        # Dates beyond X are speculative and discarded with the calendar.
        port.before(start)
        occupied = set()
        cursor = start
        contenders = () if self.dedicated else sorted(port.due)
        for due,*_ in (() if self.reply_burst else contenders):
            t = max(cursor,due)
            t += port.phase[t%len(port.phase)]
            occupied.add(t)
            cursor = t+1

        def burst_dates():
            # Jump from offer to grant. Compare the two earliest possible
            # offer dates before rounding the winner to an open edge.
            desc = sorted(requests,reverse=True)
            spill = [entry[0] for entry in reversed(contenders)]
            cursor = start
            dates = {}
            remaining = self.reply_burst
            while desc:
                d = max(cursor,desc[-1].due)
                s = max(cursor,spill[-1]) if spill else float('inf')
                first = min(s,d)
                grant = first+port.phase[first%len(port.phase)]
                if d<s or (d==s and remaining>0):
                    remaining = max(0,remaining-1)
                    dates[desc.pop()] = grant
                else:
                    remaining = self.reply_burst
                    spill.pop()
                cursor = grant+1
            return dates

        def schedule():
            if self.reply_burst:
                return burst_dates()
            dates = {}
            cursor = start
            for q in sorted(requests):
                t = max(cursor,q.due)
                t += port.phase[t%len(port.phase)]
                while t in occupied:
                    t += 1
                    t += port.phase[t%len(port.phase)]
                dates[q] = t
                cursor = t+1
            return dates

        requests = list(self.old)
        offers = {}
        cursor = start
        for index,delay in enumerate(self.delays):
            # A future request cannot displace a return before its own issue.
            free = [cursor]*self.capacity
            for q,retired in schedule().items():
                free[q.tag] = max(free[q.tag],retired+1)
            t = min(free)
            tag = free.index(t)
            issue = t+(read+read).index('1',t%len(read))-t%len(read)
            for clock in range(t,min(issue+1,pulse)):
                offers[clock] = (8*index,tag,int(clock==issue))
            if issue>=pulse:
                break
            requests.append(Request(issue+delay,issue,tag,owner,8*index,*fields[2*index:2*index+2]))
            self.count += 1
            cursor = issue+1
            if self.feedback and index==0:
                # A trailing B cannot change an earlier observed transfer.
                first = min(t for t in schedule().values() if t>=issue)
                cursor = min(first+1,issue+self.feedback)
            if self.defer and index==0:
                phase = self.prediction if self.prediction is not None else port.phase
                # Enumerate read opportunities until either nominal transfer
                # moves. Compare sorted service dates, independent of tag ID.
                def dates_for(second):
                    a,b = sorted((issue+delay,second+self.delays[1]))
                    a += phase[a%len(phase)]
                    b = max(a+1,b)
                    return a,b+phase[b%len(phase)]
                baseline = None
                for edge in count(issue+1):
                    if read[edge%len(read)]=='0':
                        continue
                    pair = dates_for(edge)
                    if baseline is not None and pair!=baseline:
                        break
                    baseline = pair
                    cursor = edge

        dates = schedule()
        complete = len(requests)-len(self.old)==2
        end = min(pulse,max(dates.values())+1) if complete else pulse
        if self.reply_burst:
            # Commit only descriptor grants before the next reset.
            for t in dates.values():
                if t<end:
                    port.before(t)
                    port.lane = t+1
        replies = {}
        cursor = start
        self.old = []
        for q,retired in dates.items():
            for t in range(max(cursor,q.due),min(end,retired+1)):
                replies[t] = (q.tag,int(t==retired),q.owner,q.offset,q.x,q.y)
            cursor = retired+1
            if retired>=end:
                self.old.append(q)
            elif q.owner!=owner:
                self.dropped += 1
        for t in range(start,end):
            req = offers.get(t,(-1,-1,0))
            rsp = replies.get(t,(-1,0,-1,-1,0,0))
            self.waits += not (req[2] or rsp[1])
            self.peak = max(self.peak,sum(q.issue<=t<r for q,r in dates.items()))
            if trace:
                events.append(['G',owner,*req,*rsp])
        return end
