"""Schedule whole descriptor transactions, independent of the C++ slot machine."""
from typing import NamedTuple
from itertools import count


def validate(tags, descriptor, fetch):
    if (not descriptor or fetch is not None or len(tags)!=3 or
            any(type(v) is not int for v in tags) or tags[0] not in (1,2)
            or not all(1<=d<=64 for d in tags[1:])):
        raise ValueError('expected one or two tags and two positive delays up to 64')


class Request(NamedTuple):
    due: int
    issue: int
    tag: int
    owner: int
    offset: int
    x: int
    y: int


class Bookings:
    def __init__(self,tags,defer=False):
        self.defer = defer
        self.capacity,*self.delays = tags
        self.old = []
        self.peak = self.dropped = self.count = self.waits = 0

    def plan(self,start,pulse,owner,fields,read,port,events,trace):
        # Until X, posted spills have first claim on every enabled edge.
        # Dates beyond X are speculative and discarded with the calendar.
        port.before(start)
        occupied = set()
        cursor = start
        for due,*_ in sorted(port.due):
            t = max(cursor,due)
            t += port.phase[t%len(port.phase)]
            occupied.add(t)
            cursor = t+1

        def schedule():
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
            if self.defer and index==0:
                # Enumerate read opportunities until either nominal transfer
                # moves. Compare sorted service dates, independent of tag ID.
                def dates_for(second):
                    a,b = sorted((issue+delay,second+self.delays[1]))
                    a += port.phase[a%len(port.phase)]
                    b = max(a+1,b)
                    return a,b+port.phase[b%len(port.phase)]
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
