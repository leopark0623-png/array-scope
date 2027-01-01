"""Profile periodic commit gates for the three-bank, observed-commit fixture."""
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations


@lru_cache(maxsize=1024)
def delays(bits):
    if not isinstance(bits, str) or not 1 <= len(bits) <= 64 or '1' not in bits or set(bits)-set('01'):
        raise ValueError('need a nonempty service mask with a grant')
    return tuple((bits+bits).index('1', i)-i for i in range(len(bits)))


def grant(bits, t):
    if type(t) is not int or t < 0:
        raise ValueError('invalid clock')
    return t + delays(bits)[t % len(bits)]


def jump_range(bits, shift):
    """Exact signed extrema over all phases of a shifted first request."""
    if type(shift) is not int:
        raise ValueError('expected integer shift')
    wait = delays(bits)
    jumps = [shift + wait[(i+shift) % len(wait)] - d for i,d in enumerate(wait)]
    return min(jumps), max(jumps)


def policies():
    """All 4-of-32 masks with at most eight consecutive closed clocks."""
    for s in combinations(range(32), 4):
        if max(b-a for a,b in zip(s, s[1:]+(32+s[0],))) <= 9:
            yield ''.join('1' if i in s else '0' for i in range(32))


@dataclass(frozen=True)
class Profile:
    read: str
    request: int
    release: int
    first: tuple
    stores: tuple
    pubs: tuple

    def __post_init__(self):
        if not isinstance(self.read,str):
            raise ValueError("expected read mask")
        for clocks in (self.first, self.stores, self.pubs):
            if len(clocks)!=3 or any(type(t) is not int or t<0 for t in clocks):
                raise ValueError('need three nonnegative event clocks')
        if (type(self.request) is not int or type(self.release) is not int or
                not self.pubs[0] <= self.request <= self.release < self.pubs[1]):
            raise ValueError('reader must stay inside the middle job')
        for i,(start, end, pub) in enumerate(zip(self.first,self.stores,self.pubs)):
            launch = self.pubs[i-1]+1 if i else 0
            if (grant(self.read,launch)!=start or start>=end
                    or grant('00100000',end+2)!=pub):
                raise ValueError('inconsistent baseline timing')

    def project(self, bits):
        """Return three publication clocks or None if replay is required."""
        p,q,r = (grant(bits,t+2) for t in self.stores)
        if p>self.request or q<=self.release:
            return None
        if grant(self.read,p+1)!=self.first[1] or grant(self.read,q+1)!=self.first[2]:
            return None
        return p,q,r


def choose(profiles, candidates):
    """Use one mask for all supplied profiles. Keep baseline on aggregate ties."""
    profiles = tuple(profiles)
    if not profiles:
        raise ValueError('empty group')
    best = (0, 8, '00100000'*4)
    for bits in candidates:
        if len(bits)!=32 or bits.count('1')!=4 or max(delays(bits))>8:
            raise ValueError('outside slot budget')
        total = 0
        for profile in profiles:
            clocks = profile.project(bits)
            if clocks is None or clocks[2]>profile.pubs[2]:
                break
            total += profile.pubs[2]-clocks[2]
        else:
            if total>0:
                best = min(best, (-total, max(delays(bits))+1, bits))
    return best[2]


def pack(masks):
    """Encode a fixed-order table. Bit zero denotes clock zero in each word."""
    masks = tuple(masks)
    book = sorted(set(masks))
    if not 1 <= len(book) <= 255:
        raise ValueError('expected 1..255 distinct schedules')
    width = (len(book)-1).bit_length()
    data = bytearray([len(book)])
    for bits in book:
        if len(bits)!=32 or bits.count('1')!=4 or max(delays(bits))>8:
            raise ValueError('invalid schedule')
        data.extend(int(bits[::-1],2).to_bytes(4,'little'))
    index = {bits:i for i,bits in enumerate(book)}
    codes = sum(index[m] << (width*i) for i,m in enumerate(masks))
    return bytes(data) + codes.to_bytes((width*len(masks)+7)//8,'little')


def lookup(data, count, i):
    """One or two bytes for the index and four bytes for the chosen mask."""
    if not data or not data[0] or not 0 <= i < count:
        raise ValueError('invalid header or position')
    width = (data[0]-1).bit_length()
    offset = 1 + 4*data[0]
    if len(data)!=offset+(width*count+7)//8:
        raise ValueError('wrong table length')
    pos,shift = divmod(width*i, 8)
    code = (int.from_bytes(data[offset+pos:offset+pos+2],'little') >> shift) & ((1<<width)-1)
    if code>=data[0]:
        raise ValueError('invalid schedule index')
    start = 1 + 4*code
    return format(int.from_bytes(data[start:start+4],'little'),'032b')[::-1]
